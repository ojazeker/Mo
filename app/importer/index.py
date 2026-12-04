"""Incremental, atomic updates of card_text_index.json and token_data.json."""

from __future__ import annotations

from .extract import entry_dedupe_key
from .naming import normalize_name
from .paths import INDEX_PATH, TOKEN_DATA_PATH, read_json, write_json_atomic


def load_index() -> list[dict]:
    index = read_json(INDEX_PATH, [])
    return index if isinstance(index, list) else []


def known_names_by_type(index: list[dict]) -> dict[str, set[str]]:
    """{card_type: {normalized names}} for fast membership checks."""
    known: dict[str, set[str]] = {}
    for entry in index:
        slug = entry.get('card_type', 'creature')
        known.setdefault(slug, set()).add(normalize_name(entry.get('name', '')))
    return known


def merge_entries(new_entries: list[dict]) -> int:
    """Append index entries that aren't exact duplicates; atomic write.

    Returns the number of entries actually added. Never rewrites or reorders
    existing entries, so a crash mid-import can only ever lose the new set.
    """
    index = load_index()
    seen = {entry_dedupe_key(e) for e in index}
    added = 0
    for entry in new_entries:
        key = entry_dedupe_key(entry)
        if key in seen:
            continue
        seen.add(key)
        index.append(entry)
        added += 1
    if added:
        write_json_atomic(INDEX_PATH, index, compact=True)
    return added


def load_token_data() -> list[dict]:
    data = read_json(TOKEN_DATA_PATH, [])
    return data if isinstance(data, list) else []


def merge_token_metadata(new_tokens: list[dict]) -> int:
    """Append token metadata for unseen oracle_ids; atomic write."""
    tokens = load_token_data()
    known = {t.get('oracle_id') for t in tokens}
    added = 0
    for token in new_tokens:
        if token.get('oracle_id') in known:
            continue
        known.add(token.get('oracle_id'))
        tokens.append(token)
        added += 1
    if added:
        write_json_atomic(TOKEN_DATA_PATH, tokens)
    return added
