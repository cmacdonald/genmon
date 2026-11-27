"""PNG history graphs, modelled on the original GD output."""

from __future__ import annotations

import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, Tuple

from .logstore import Entry

RGB = Tuple[int, int, int]

COLORS: Dict[str, RGB] = {
    "white": (0xFF, 0xFF, 0xFF),
    "gray": (0xAA, 0xAA, 0xAA),
    "darkgray": (0x40, 0x40, 0x40),
    "black": (0x00, 0x00, 0x00),
    "ok": (0x00, 0xE6, 0x00),
    "slow": (0xF0, 0xF0, 0x00),
    "warn": (0xFF, 0x88, 0x00),
    "down": (0xF0, 0x00, 0x00),
    "panic": (0xFF, 0x00, 0xFF),
}

# A tiny 3x5 font, used for the hour labels.  The original used GD's
# gdTinyFont, so a bitmap font keeps the same compact look.
FONT = {
    "0": ("111", "101", "101", "101", "111"),
    "1": ("010", "110", "010", "010", "111"),
    "2": ("111", "001", "111", "100", "111"),
    "3": ("111", "001", "111", "001", "111"),
    "4": ("101", "101", "111", "001", "001"),
    "5": ("111", "100", "111", "001", "111"),
    "6": ("111", "100", "111", "101", "111"),
    "7": ("111", "001", "001", "001", "001"),
    "8": ("111", "101", "111", "101", "111"),
    "9": ("111", "101", "111", "001", "111"),
    "h": ("101", "111", "101", "101", "101"),
}


def pillow_available() -> bool:
    """Return True when Pillow can be imported."""

    try:
        import PIL  # noqa: F401
    except ImportError:
        return False
    return True


def _draw_text(draw: object, x: int, y: int, text: str, fill: RGB) -> None:
    cursor = x
    for character in text:
        glyph = FONT.get(character)
        if glyph is None:
            cursor += 4
            continue
        for row, bits in enumerate(glyph):
            for column, bit in enumerate(bits):
                if bit == "1":
                    draw.rectangle(
                        [cursor + column, y + row, cursor + column, y + row],
                        fill=fill,
                    )
        cursor += 4


def render_image(
    path: Path,
    entries: Iterable[Entry],
    *,
    now: int,
    width: int,
    height: int,
    minutes_per_pixel: float,
) -> None:
    """Render a history graph to a PNG file."""

    try:
        from PIL import Image, ImageDraw
    except ImportError as exc:  # pragma: no cover - depends on environment
        raise RuntimeError(
            "Pillow is required to generate images (pip install Pillow)"
        ) from exc

    if width <= 0 or height <= 0:
        raise ValueError("graph width and height must be positive")
    if minutes_per_pixel <= 0:
        raise ValueError("graph minutes_per_pixel must be positive")

    image = Image.new("RGB", (width, height), COLORS["white"])
    draw = ImageDraw.Draw(image)

    baseline = height // 2 + 1
    plot_bottom = max(0, baseline - 1)
    tick_bottom = min(height - 1, baseline + 4)
    label_y = min(max(0, baseline + 6), max(0, height - 5))

    draw.line((0, baseline, width - 1, baseline), fill=COLORS["gray"])

    range_minutes = width * minutes_per_pixel
    step = 3600 if minutes_per_pixel <= 5 else 14400
    quarter = step // 4
    last_quarter = now - (now % quarter)
    end = now - range_minutes * 60

    marker = last_quarter
    while marker > end:
        x = int((now - marker) / (60 * minutes_per_pixel))
        if 0 <= x < width:
            if marker % step == 0:
                draw.line(
                    (x, baseline, x, tick_bottom), fill=COLORS["down"]
                )
                hour = datetime.fromtimestamp(marker).hour
                _draw_text(
                    draw,
                    max(x - 2, 0),
                    label_y,
                    "%dh" % hour,
                    COLORS["black"],
                )
            else:
                draw.line(
                    (x, baseline, x, tick_bottom), fill=COLORS["gray"]
                )
        marker -= quarter

    for entry in entries:
        minutes_ago = int((now + 20 - entry.timestamp) / 60)
        if not 0 <= minutes_ago < range_minutes:
            continue

        x0 = int(minutes_ago / minutes_per_pixel)
        if x0 >= width:
            continue
        x1 = min(width - 1, x0 + 1)

        if entry.value > 0:
            color = COLORS["ok"]
        elif entry.value < 0:
            color = COLORS["slow"]
        else:
            color = COLORS["down"]

        draw.rectangle([x0, 0, x1, plot_bottom], fill=color)

    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=path.name + ".", suffix=".tmp", dir=str(path.parent)
    )
    try:
        with os.fdopen(descriptor, "wb") as handle:
            image.save(handle, format="PNG", optimize=True)
        os.replace(temporary_name, path)
    except BaseException:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
        raise
