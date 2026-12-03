"""
Self-hosted, procedurally generated live-TV channel icons.

Draws a simple gradient card with the channel's initials, full name, and a
small generic category glyph (broadcast waves / ball / play triangle / star /
camera frame - all basic shapes drawn with Pillow primitives, nothing
borrowed, downloaded, or trademarked). This replaces solid-color
placehold.co tiles, which were rendering their default "WIDTHxHEIGHT" text
label instead of anything channel-specific and reading as broken/placeholder
content to app-store reviewers.

Results are cached in memory since the channel catalog is static.
"""

from __future__ import annotations

import io
import math
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

_WIDTH = 400
_HEIGHT = 225
_WHITE = (255, 255, 255)

# category_id -> (gradient top, gradient bottom, glyph name)
_CATEGORY_STYLE: dict[str, dict] = {
    "1": {"colors": ((26, 35, 126), (57, 73, 171)), "glyph": "waves"},  # News
    "2": {"colors": ((27, 94, 32), (67, 160, 71)), "glyph": "ball"},  # Sports
    "3": {"colors": ((74, 20, 140), (142, 36, 170)), "glyph": "play"},  # Entertainment
    "4": {"colors": ((230, 81, 0), (251, 140, 0)), "glyph": "star"},  # Kids
    "5": {"colors": ((55, 71, 79), (96, 125, 139)), "glyph": "frame"},  # Documentary
}
_DEFAULT_STYLE = {"colors": ((55, 71, 79), (96, 125, 139)), "glyph": "waves"}


def _initials(name: str) -> str:
    words = [w for w in name.replace("&", " ").split() if w[:1].isalpha()]
    letters = "".join(w[0] for w in words[:2])
    return (letters or name[:2]).upper()[:2]


def _gradient(
    width: int, height: int, top: tuple[int, int, int], bottom: tuple[int, int, int]
) -> Image.Image:
    img = Image.new("RGB", (width, height), top)
    draw = ImageDraw.Draw(img)
    for y in range(height):
        t = y / max(height - 1, 1)
        color = tuple(round(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        draw.line([(0, y), (width, y)], fill=color)
    return img


def _draw_glyph(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    r: float,
    glyph: str,
    color: tuple[int, int, int],
) -> None:
    if glyph == "waves":
        for rad in (r, r * 0.66, r * 0.33):
            draw.arc(
                [cx - rad, cy - rad, cx + rad, cy + rad],
                start=225,
                end=315,
                fill=color,
                width=3,
            )
    elif glyph == "ball":
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color, width=3)
        draw.line([cx - r, cy, cx + r, cy], fill=color, width=2)
        draw.arc(
            [cx - r, cy - r, cx + r, cy + r], start=60, end=120, fill=color, width=2
        )
        draw.arc(
            [cx - r, cy - r, cx + r, cy + r], start=240, end=300, fill=color, width=2
        )
    elif glyph == "play":
        draw.polygon(
            [(cx - r * 0.6, cy - r), (cx - r * 0.6, cy + r), (cx + r, cy)],
            fill=color,
        )
    elif glyph == "star":
        pts = []
        for i in range(10):
            ang = math.pi / 2 + i * math.pi / 5
            rad = r if i % 2 == 0 else r * 0.45
            pts.append((cx + rad * math.cos(ang), cy - rad * math.sin(ang)))
        draw.polygon(pts, fill=color)
    elif glyph == "frame":
        draw.rounded_rectangle(
            [cx - r, cy - r * 0.7, cx + r, cy + r * 0.7],
            radius=6,
            outline=color,
            width=3,
        )
        draw.ellipse(
            [cx - r * 0.3, cy - r * 0.3, cx + r * 0.3, cy + r * 0.3],
            outline=color,
            width=3,
        )


@lru_cache(maxsize=64)
def generate_channel_icon(name: str, category_id: str) -> bytes:
    style = _CATEGORY_STYLE.get(category_id, _DEFAULT_STYLE)
    top, bottom = style["colors"]
    img = _gradient(_WIDTH, _HEIGHT, top, bottom)
    draw = ImageDraw.Draw(img)

    draw.rectangle([1, 1, _WIDTH - 2, _HEIGHT - 2], outline=_WHITE, width=1)
    _draw_glyph(draw, _WIDTH - 46, 46, 20, style["glyph"], _WHITE)

    draw.text(
        (30, 46), _initials(name), font=ImageFont.load_default(size=92), fill=_WHITE
    )
    draw.text((32, 158), name, font=ImageFont.load_default(size=24), fill=_WHITE)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
