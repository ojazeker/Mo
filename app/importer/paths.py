"""Central filesystem locations for the importer."""

import json
import os
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

# Live library (deployed to / present on the Pi)
IMAGES_DITHERED = PROJECT_ROOT / 'images_dithered'
IMAGES_RAW = PROJECT_ROOT / 'images'  # desktop-only staging of colour JPGs
INDEX_PATH = PROJECT_ROOT / 'app' / 'data' / 'card_text_index.json'
TOKEN_DATA_PATH = PROJECT_ROOT / 'app' / 'data' / 'token_data.json'

# Runtime state — never committed, excluded from deploys
DATA_DIR = PROJECT_ROOT / 'data'
SETS_CACHE_DIR = DATA_DIR / 'sets'
STAGING_DIR = DATA_DIR / 'staging'
JOBS_DIR = DATA_DIR / 'jobs'
LIBRARY_STATE_PATH = DATA_DIR / 'library_state.json'
SET_LIST_CACHE = DATA_DIR / 'SetList.json'


def read_json(path: Path, default=None):
    if not path.exists():
        return default
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def write_json_atomic(path: Path, payload, *, compact: bool = False) -> None:
    """Write JSON via a temp file + rename so readers never see partial data."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=f'.{path.name}.', suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            if compact:
                json.dump(payload, f, ensure_ascii=False, separators=(',', ':'))
            else:
                json.dump(payload, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
