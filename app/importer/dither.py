"""Floyd-Steinberg dithering for thermal printing.

Identical processing to scripts/build/dither_for_printer.py +
add_cards.py: resize to 384 px, grayscale, auto-brighten dark images,
optional fixed boost, 1-bit Floyd-Steinberg, BMP output.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from PIL import Image, ImageEnhance, ImageOps, ImageStat

PRINTER_WIDTH = 384
DEFAULT_BRIGHTNESS_BOOST = 15


def _auto_brightness_factor(gray: Image.Image, dark_threshold=100, target_lum=140) -> float:
    mean_lum = ImageStat.Stat(gray).mean[0]
    if mean_lum >= dark_threshold or mean_lum < 1:
        return 1.0
    return target_lum / mean_lum


def dither(img: Image.Image, brightness_boost: int = DEFAULT_BRIGHTNESS_BOOST) -> Image.Image:
    """Colour PIL image → 384 px wide 1-bit dithered image."""
    img = img.convert('RGB')
    new_h = int(PRINTER_WIDTH * img.height / img.width)
    img = img.resize((PRINTER_WIDTH, new_h), Image.Resampling.LANCZOS)
    gray = ImageOps.grayscale(img)
    factor = _auto_brightness_factor(gray) + (brightness_boost / 100.0)
    if factor > 1.0:
        gray = ImageEnhance.Brightness(gray).enhance(factor)
    return gray.convert('1', dither=Image.Dither.FLOYDSTEINBERG)


def dither_to_file(img: Image.Image, dest: Path,
                   brightness_boost: int = DEFAULT_BRIGHTNESS_BOOST) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(dest.parent), prefix=f'.{dest.name}.', suffix='.tmp')
    try:
        with os.fdopen(fd, 'wb') as output:
            dither(img, brightness_boost).save(output, 'BMP')
        os.replace(tmp, dest)
    except BaseException:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        raise
