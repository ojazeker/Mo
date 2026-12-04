"""Card-name → filename rules.

The sanitised card name (plus card type and CMC) is the de-facto primary key
joining card_text_index.json to the image library. These rules exist in the
app (helpers.py, utils.py) and the desktop scripts (add_cards.py,
pipeline.py); this module is the importer's single source of truth and must
stay byte-for-byte compatible with them.
"""


def safe_filename(name: str) -> str:
    """Card name as stored on disk: `/`, `\"` and `'` stripped."""
    return (name or '').replace('/', '').replace('"', '').replace("'", '')


def normalize_name(name: str) -> str:
    """Case/punctuation-insensitive key for matching card names."""
    return safe_filename(name).strip().lower()
