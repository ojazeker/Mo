"""Library-wide validation: every index entry must have a printable image."""

from __future__ import annotations

from .index import load_index
from .naming import safe_filename
from .paths import IMAGES_DITHERED


def validate_library() -> tuple[int, list[str]]:
    """Returns (total index entries, entries without a dithered image).

    Slightly stricter than the app's runtime lookup (which also matches
    case-insensitively): checks the exact stem plus the front face of
    double-faced names.
    """
    index = load_index()
    missing = []
    for entry in index:
        card_type = entry.get('card_type', 'creature')
        cmc = int(float(entry.get('manaValue', 0)))
        name = entry.get('name', '')
        folder = IMAGES_DITHERED / card_type / str(cmc)
        candidates = [safe_filename(name)]
        if ' // ' in name:
            candidates.append(safe_filename(name.split(' // ')[0]))
        if not any((folder / f'{stem}.bmp').exists() for stem in candidates):
            missing.append(f'{card_type}/{cmc}/{name}')
    return len(index), missing
