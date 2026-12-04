"""Scryfall lookups and image downloads for the importer.

Same conventions as scripts/build/add_cards.py: batched /cards/collection
lookups by oracle_id (name fallback), 'large' images, double-faced cards
stacked vertically into one image.
"""

from __future__ import annotations

import time
from io import BytesIO

import requests
from PIL import Image

COLLECTION_URL = 'https://api.scryfall.com/cards/collection'
SEARCH_URL = 'https://api.scryfall.com/cards/search'
BATCH_SIZE = 70
BATCH_DELAY = 0.1  # seconds between requests (Scryfall rate-limit courtesy)
# Scryfall rejects requests without a descriptive User-Agent/Accept (HTTP 400).
HEADERS = {'User-Agent': 'MomirPrinter/2.0', 'Accept': '*/*'}


def _face_image_urls(api_card: dict, size: str = 'large') -> list[str]:
    single = (api_card.get('image_uris') or {}).get(size)
    if single:
        return [single]
    urls = []
    for face in api_card.get('card_faces') or []:
        url = (face.get('image_uris') or {}).get(size)
        if url:
            urls.append(url)
    return urls


def _download_image(url: str) -> Image.Image:
    resp = requests.get(url, timeout=15, headers=HEADERS)
    resp.raise_for_status()
    return Image.open(BytesIO(resp.content)).convert('RGB')


def fetch_card_image(api_card: dict) -> Image.Image | None:
    """The printable image for a Scryfall card: single face, or faces stacked."""
    urls = _face_image_urls(api_card)
    if not urls:
        return None
    if len(urls) == 1:
        return _download_image(urls[0])
    imgs = [_download_image(u) for u in urls[:2]]
    width = max(i.width for i in imgs)
    resized = [
        i if i.width == width else i.resize((width, int(i.height * width / i.width)), Image.LANCZOS)
        for i in imgs
    ]
    stacked = Image.new('RGB', (width, sum(i.height for i in resized)), 'white')
    y = 0
    for img in resized:
        stacked.paste(img, (0, y))
        y += img.height
    return stacked


def collection_lookup(cards: list[dict]) -> dict[str, dict]:
    """Resolve cards (with `oracle_id`/`name`) to Scryfall API cards.

    Returns {oracle_id_or_normalized_name: api_card}. Caller matches by
    oracle_id first, then by name.
    """
    from .naming import normalize_name

    resolved: dict[str, dict] = {}
    for i in range(0, len(cards), BATCH_SIZE):
        batch = cards[i:i + BATCH_SIZE]
        identifiers = [
            {'oracle_id': c['oracle_id']} if c.get('oracle_id') else {'name': c['name']}
            for c in batch
        ]
        resp = requests.post(
            COLLECTION_URL, json={'identifiers': identifiers}, timeout=15, headers=HEADERS,
        )
        resp.raise_for_status()
        for api_card in resp.json().get('data', []):
            if api_card.get('oracle_id'):
                resolved[api_card['oracle_id']] = api_card
            resolved.setdefault(normalize_name(api_card.get('name', '')), api_card)
        if i + BATCH_SIZE < len(cards):
            time.sleep(BATCH_DELAY)
    return resolved


def search_set_tokens(token_set_code: str) -> list[dict]:
    """All printings in a token set, or [] if the set doesn't exist."""
    resp = requests.get(
        SEARCH_URL,
        params={'q': f'set:{token_set_code.lower()}', 'unique': 'prints', 'order': 'name'},
        timeout=15,
        headers=HEADERS,
    )
    if resp.status_code == 404:
        return []
    resp.raise_for_status()
    tokens = []
    payload = resp.json()
    tokens.extend(payload.get('data', []))
    # Follow pagination if present (token sets can exceed one page)
    while payload.get('has_more') and payload.get('next_page'):
        time.sleep(BATCH_DELAY)
        resp = requests.get(payload['next_page'], timeout=15, headers=HEADERS)
        resp.raise_for_status()
        payload = resp.json()
        tokens.extend(payload.get('data', []))
    return tokens


def token_image_url(api_card: dict, size: str = 'normal'):
    uris = api_card.get('image_uris') or {}
    if uris.get(size):
        return uris[size]
    for face in api_card.get('card_faces') or []:
        furi = face.get('image_uris') or {}
        if furi.get(size):
            return furi[size]
    return None


def download_token_image(url: str) -> Image.Image:
    return _download_image(url)
