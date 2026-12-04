"""Per-set library state: which sets are installed, when, and the outcome."""

from __future__ import annotations

from datetime import datetime, timezone

from .paths import LIBRARY_STATE_PATH, read_json, write_json_atomic


def load_state() -> dict:
    state = read_json(LIBRARY_STATE_PATH, {})
    if not isinstance(state, dict):
        state = {}
    state.setdefault('sets', {})
    return state


def record_set_import(set_code: str, *, set_name: str, release_date: str,
                      source_version: str, summary: dict) -> None:
    state = load_state()
    state['sets'][set_code.upper()] = {
        'name': set_name,
        'releaseDate': release_date,
        'sourceVersion': source_version,
        'importedAt': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'summary': summary,
    }
    write_json_atomic(LIBRARY_STATE_PATH, state)


def installed_sets() -> dict:
    return load_state()['sets']
