"""Card classification and index-entry extraction from MTGJSON set files.

Mirrors the filtering rules of scripts/build/build_card_text_index.py and
scripts/build/add_cards.py so incrementally imported sets produce exactly
the entries a full desktop rebuild would.
"""

from __future__ import annotations

from .naming import normalize_name

# Priority-ordered type classification (first match wins) — identical results
# to both desktop scripts.
CARD_TYPE_CHECKS = [
    ('creature',     lambda t: 'Creature'     in t),
    ('planeswalker', lambda t: 'Planeswalker' in t),
    ('battle',       lambda t: 'Battle'       in t),
    ('land',         lambda t: 'Land'         in t),
    ('instant',      lambda t: 'Instant'      in t),
    ('sorcery',      lambda t: 'Sorcery'      in t),
    ('artifact',     lambda t: 'Artifact'     in t),
    ('enchantment',  lambda t: 'Enchantment'  in t),
]

ALL_TYPES = [slug for slug, _ in CARD_TYPE_CHECKS]

# Sets of these types are never imported (matches SetList-based exclusion)
EXCLUDED_SET_TYPES = {'funny', 'alchemy'}


def card_type_slug(type_str: str):
    for slug, test in CARD_TYPE_CHECKS:
        if test(type_str or ''):
            return slug
    return None  # Conspiracy, Dungeon, etc.


def is_importable_card(card: dict) -> bool:
    """Paper-legal, non-Alchemy, non-funny, printable card."""
    name = card.get('name', '')
    if not name or name.startswith('A-'):
        return False
    if card.get('isFunny'):
        return False
    availability = card.get('availability', [])
    if availability and 'paper' not in availability:
        return False
    if card.get('layout') in ('meld', 'scheme'):
        return False
    return True


def index_entry(card: dict) -> dict:
    """The card_text_index.json entry for a card (field set must not change)."""
    return {
        'name':      card.get('name', ''),
        'manaValue': card.get('manaValue', 0),
        'text':      (card.get('text') or '').strip(),
        'type':      card.get('type', ''),
        'card_type': card_type_slug(card.get('type', '')),
        'manaCost':  card.get('manaCost', ''),
        'power':     card.get('power', '?'),
        'toughness': card.get('toughness', '?'),
    }


def entry_dedupe_key(entry: dict) -> tuple:
    """Exact-duplicate key used by the index builder."""
    return (
        normalize_name(entry.get('name', '')),
        entry.get('manaValue', 0),
        entry.get('text', ''),
        entry.get('power', '?'),
        entry.get('toughness', '?'),
    )


def extract_set_cards(set_payload: dict) -> list[dict]:
    """Importable cards from a per-set MTGJSON payload, deduped by name+type.

    Each returned card dict gains `card_type` (slug), int `image_cmc` and
    `oracle_id` keys for the download/dither stages.
    """
    data = set_payload.get('data', {}) or {}
    cards = data.get('cards', [])
    result = []
    seen: set[tuple] = set()
    for card in cards:
        if not isinstance(card, dict) or not is_importable_card(card):
            continue
        slug = card_type_slug(card.get('type', ''))
        if slug is None:
            continue
        key = (normalize_name(card.get('name', '')), slug)
        if key in seen:
            continue
        seen.add(key)
        enriched = dict(card)
        enriched['card_type'] = slug
        enriched['image_cmc'] = int(float(card.get('manaValue', 0)))
        enriched['oracle_id'] = str(
            (card.get('identifiers') or {}).get('scryfallOracleId')
            or card.get('scryfallOracleId')
            or ''
        )
        result.append(enriched)
    return result
