"""Fetching and caching MTGJSON data (SetList and per-set files)."""

from __future__ import annotations

import time

import requests

from .paths import SET_LIST_CACHE, SETS_CACHE_DIR, read_json, write_json_atomic

MTGJSON_BASE = 'https://mtgjson.com/api/v5'
HEADERS = {'User-Agent': 'MomirPrinter/2.0', 'Accept': 'application/json'}
SET_LIST_MAX_AGE = 24 * 3600  # refresh at most daily


def fetch_set_list(force: bool = False) -> list[dict]:
    """SetList entries (code, name, type, releaseDate, ...), cached in data/.

    Falls back to a stale cache when MTGJSON is unreachable.
    """
    if not force and SET_LIST_CACHE.exists():
        age = time.time() - SET_LIST_CACHE.stat().st_mtime
        if age < SET_LIST_MAX_AGE:
            cached = read_json(SET_LIST_CACHE, {})
            if cached.get('data'):
                return cached['data']
    try:
        resp = requests.get(f'{MTGJSON_BASE}/SetList.json', timeout=30, headers=HEADERS)
        resp.raise_for_status()
    except requests.RequestException:
        stale = read_json(SET_LIST_CACHE, {})
        if stale.get('data'):
            return stale['data']
        raise
    payload = resp.json()
    write_json_atomic(SET_LIST_CACHE, payload, compact=True)
    return payload.get('data', [])


def fetch_set(set_code: str, force: bool = False) -> dict:
    """Per-set MTGJSON payload, cached in data/sets/<CODE>.json."""
    code = set_code.upper()
    cache_path = SETS_CACHE_DIR / f'{code}.json'
    if not force:
        cached = read_json(cache_path)
        if cached and cached.get('data'):
            return cached
    resp = requests.get(f'{MTGJSON_BASE}/{code}.json', timeout=60, headers=HEADERS)
    if resp.status_code == 404:
        raise ValueError(f'Set {code} not found on MTGJSON')
    resp.raise_for_status()
    payload = resp.json()
    write_json_atomic(cache_path, payload, compact=True)
    return payload
