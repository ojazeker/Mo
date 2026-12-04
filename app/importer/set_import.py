"""Set import orchestrator: stage → validate → publish.

Requirements implemented here (see docs/v2-import-workflow.md):

- Incremental: cards already in the index with a dithered image are skipped;
  cards missing either piece are repaired without creating duplicates.
- Idempotent: re-running an import never duplicates index entries, token
  metadata or images.
- Recoverable: new BMPs are validated in data/staging/<SET>/ before publish.
  An interrupted publish may have added some files; retry resumes safely.
- Observable: progress and failures go to the job log; the summary records
  added/repaired/skipped/failed counts.
"""

from __future__ import annotations

import os
import re
import shutil
import tempfile

from PIL import Image

from . import dither, index, mtgjson, scryfall, state
from .extract import EXCLUDED_SET_TYPES, extract_set_cards, index_entry
from .naming import normalize_name, safe_filename
from .paths import IMAGES_DITHERED, IMAGES_RAW, STAGING_DIR


def _dithered_path(card: dict):
    return IMAGES_DITHERED / card['card_type'] / str(card['image_cmc']) / \
        f"{safe_filename(card['name'])}.bmp"


def _staged_path(set_code: str, card: dict):
    return STAGING_DIR / set_code / card['card_type'] / str(card['image_cmc']) / \
        f"{safe_filename(card['name'])}.bmp"


def _normalize_token_text(text: str) -> str:
    text = str(text).lower().replace("'", '').replace('\u2019', '')
    return re.sub(r'[^a-z0-9]+', ' ', text).strip()


def valid_set_code(set_code: str) -> bool:
    return bool(re.fullmatch(r'[A-Za-z0-9]{2,8}', set_code))


def _usable_staged_image(path) -> bool:
    if not path.exists():
        return False
    try:
        with Image.open(path) as image:
            if image.format != 'BMP' or image.mode != '1' or image.width != dither.PRINTER_WIDTH:
                raise ValueError('Not a printable BMP')
            image.load()
        return True
    except (OSError, ValueError, SyntaxError):
        path.unlink()
        return False


def _publish_image(staged, dest) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=str(dest.parent), prefix=f'.{dest.name}.', suffix='.tmp')
    try:
        with os.fdopen(fd, 'wb') as output, staged.open('rb') as source:
            shutil.copyfileobj(source, output)
        os.replace(temporary, dest)
        staged.unlink()
    except BaseException:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


def import_set(job, set_code: str, *, brightness: int = dither.DEFAULT_BRIGHTNESS_BOOST,
               keep_raw: bool = False) -> dict:
    """Import or update one set. Returns the summary dict for the job record."""
    if not valid_set_code(set_code):
        raise ValueError('Invalid set code')
    set_code = set_code.upper()
    staging_root = STAGING_DIR / set_code

    # ── Stage 1: set data ────────────────────────────────────────────────────
    job.log(f'Fetching MTGJSON data for {set_code}...')
    payload = mtgjson.fetch_set(set_code)
    data = payload.get('data', {}) or {}
    set_type = data.get('type', '')
    if set_type in EXCLUDED_SET_TYPES:
        raise ValueError(f'Set {set_code} is a {set_type} set and cannot be imported')
    set_name = data.get('name', set_code)
    source_version = (payload.get('meta') or {}).get('version', '')
    job.log(f'Set: {set_name} ({set_code}), MTGJSON version {source_version or "unknown"}')

    cards = extract_set_cards(payload)
    job.log(f'{len(cards)} importable cards in set')

    # ── Stage 2: plan work (incremental) ─────────────────────────────────────
    current_index = index.load_index()
    known = index.known_names_by_type(current_index)

    need_image = []      # cards whose dithered BMP is missing
    new_entries = []     # cards not yet in the text index
    skipped = 0
    for card in cards:
        in_index = normalize_name(card['name']) in known.get(card['card_type'], set())
        has_image = _dithered_path(card).exists() or _usable_staged_image(_staged_path(set_code, card))
        if not in_index:
            new_entries.append(index_entry(card))
        if not has_image:
            need_image.append(card)
        if in_index and has_image:
            skipped += 1
    job.log(f'Plan: {len(need_image)} image(s) to fetch, '
            f'{len(new_entries)} index entrie(s) to add, {skipped} already complete')

    # ── Stage 3: download + dither into staging ──────────────────────────────
    failed_cards = []
    downloaded = 0
    if need_image:
        job.log('Resolving cards on Scryfall...')
        resolved = scryfall.collection_lookup(
            [{'oracle_id': c['oracle_id'], 'name': c['name']} for c in need_image])
        for i, card in enumerate(need_image, 1):
            api_card = resolved.get(card['oracle_id']) or resolved.get(normalize_name(card['name']))
            if not api_card:
                job.log(f'  ✗ not found on Scryfall: {card["name"]}')
                failed_cards.append(card['name'])
                continue
            try:
                img = scryfall.fetch_card_image(api_card)
                if img is None:
                    raise ValueError('no image available')
                dest = _staged_path(set_code, card)
                dither.dither_to_file(img, dest, brightness)
                if keep_raw:
                    raw = IMAGES_RAW / card['card_type'] / str(card['image_cmc']) / \
                        f"{safe_filename(card['name'])}.jpg"
                    raw.parent.mkdir(parents=True, exist_ok=True)
                    img.save(raw, 'JPEG', quality=92)
                downloaded += 1
                if i % 25 == 0 or i == len(need_image):
                    job.log(f'  {i}/{len(need_image)} images processed')
            except Exception as e:
                job.log(f'  ✗ {card["name"]}: {e}')
                failed_cards.append(card['name'])

    # ── Stage 4: tokens ──────────────────────────────────────────────────────
    # Only a genuine token set: falling back to the set's own code would
    # import regular cards as tokens (Scryfall set:<code> returns the cards).
    token_set_code = data.get('tokenSetCode') or ''
    new_tokens, failed_tokens = _stage_tokens(job, set_code, token_set_code, brightness)

    # ── Stage 5: validate staging ────────────────────────────────────────────
    # Validate resumed and newly staged images before publishing. Index
    # entries for failed cards are withheld.
    failed_names = {normalize_name(n) for n in failed_cards}
    publishable_entries = [
        e for e in new_entries if normalize_name(e['name']) not in failed_names
    ]
    invalid = []
    for card in cards:
        if normalize_name(card['name']) in failed_names:
            continue
        staged = _staged_path(set_code, card)
        if _dithered_path(card).exists():
            continue
        if not _usable_staged_image(staged):
            invalid.append(card['name'])
    for token in new_tokens:
        staged = staging_root / 'token' / f"{token['id']}.bmp"
        if not (IMAGES_DITHERED / 'token' / staged.name).exists() and not _usable_staged_image(staged):
            invalid.append(token['name'])
    if invalid:
        raise RuntimeError(
            f'Validation failed: {len(invalid)} staged image(s) missing or corrupt '
            f'(e.g. {invalid[:3]}). Live library not modified; retry the import.')
    job.log(f'Validation OK: {downloaded} staged image(s), '
            f'{len(publishable_entries)} index entrie(s), {len(new_tokens)} token(s)')

    # ── Stage 6: publish ─────────────────────────────────────────────────────
    published_images = 0
    staged_images = [_staged_path(set_code, card) for card in cards
                     if normalize_name(card['name']) not in failed_names]
    staged_images.extend(staging_root / 'token' / f"{token['id']}.bmp" for token in new_tokens)
    for staged in staged_images:
        dest = IMAGES_DITHERED / staged.relative_to(staging_root)
        if staged.exists() and not dest.exists():
            _publish_image(staged, dest)
            published_images += 1
    added_entries = index.merge_entries(publishable_entries)
    added_tokens = index.merge_token_metadata(new_tokens)
    if staging_root.exists():
        shutil.rmtree(staging_root)

    summary = {
        'set': set_code,
        'setName': set_name,
        'cardsInSet': len(cards),
        'imagesAdded': published_images,
        'indexEntriesAdded': added_entries,
        'tokensAdded': added_tokens,
        'skipped': skipped,
        'failedCards': failed_cards,
        'failedTokens': failed_tokens,
    }
    state.record_set_import(
        set_code,
        set_name=set_name,
        release_date=data.get('releaseDate', ''),
        source_version=source_version,
        summary=summary,
    )
    job.log(f'Published: {published_images} image(s), {added_entries} index entrie(s), '
            f'{added_tokens} token(s); {len(failed_cards)} card failure(s)')
    if failed_cards:
        job.log('Failed cards can be retried by re-running this import.')
    return summary


def _is_token(api_card: dict) -> bool:
    """Genuine token/emblem printings only (token sets also hold art cards etc.)."""
    if api_card.get('layout') in ('token', 'double_faced_token', 'emblem'):
        return True
    type_line = api_card.get('type_line', '')
    return 'Token' in type_line or 'Emblem' in type_line


def _stage_tokens(job, set_code: str, token_set_code: str, brightness: int):
    """Download/dither genuinely new tokens into staging; published with the set.

    Tokens are keyed by Scryfall card id (file name) and oracle_id (dedupe),
    exactly as scripts/build/add_cards.py does.
    """
    if not token_set_code:
        return [], []
    job.log(f'Checking token set {token_set_code}...')
    try:
        all_tokens = scryfall.search_set_tokens(token_set_code)
    except Exception as e:
        job.log(f'  Token lookup failed (continuing without tokens): {e}')
        return [], [f'token set {token_set_code}: {e}']

    known_oids = {t.get('oracle_id') for t in index.load_token_data()}
    new = [
        t for t in all_tokens
        if t.get('oracle_id') not in known_oids and _is_token(t)
    ]
    if not new:
        job.log(f'  No new tokens ({len(all_tokens)} all known)')
        return [], []

    staged_meta, failures = [], []
    token_dir = STAGING_DIR / set_code / 'token'
    for api_card in new:
        url = scryfall.token_image_url(api_card)
        if not url:
            failures.append(api_card.get('name', 'unknown'))
            job.log(f'  ✗ token {api_card.get("name")}: no image available')
            continue
        token_id = api_card['id']
        dest = token_dir / f'{token_id}.bmp'
        try:
            if not (IMAGES_DITHERED / 'token' / f'{token_id}.bmp').exists() and not _usable_staged_image(dest):
                img = scryfall.download_token_image(url)
                dither.dither_to_file(img, dest, brightness)
            staged_meta.append({
                'id':          token_id,
                'oracle_id':   api_card.get('oracle_id'),
                'name':        api_card.get('name', 'Unknown Token'),
                'type_line':   api_card.get('type_line', 'Token'),
                'image_url':   url,
                'search_text': _normalize_token_text(
                    f"{api_card.get('name', '')} {api_card.get('type_line', '')} "
                    f"{' '.join(api_card.get('keywords', []))}"),
                'colors':      api_card.get('colors', []),
                'power':       api_card.get('power', ''),
                'toughness':   api_card.get('toughness', ''),
                'keywords':    api_card.get('keywords', []),
                'oracle_text': api_card.get('oracle_text', ''),
            })
            job.log(f'  ✓ token: {api_card.get("name")}')
        except Exception as e:
            job.log(f'  ✗ token {api_card.get("name")}: {e}')
            failures.append(api_card.get('name', 'unknown'))
    return staged_meta, failures
