"""Draw the disk image background: imgIO 660x420, and a 2x copy for Retina.

The background is generated rather than committed so the colours and wording
stay in version control as a short file, not as a binary nobody can edit.

    python packaging/macos/make_dmg_background.py build/dmg
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 660, 420
TOP = (245, 246, 248)
BOTTOM = (233, 235, 239)
INK = (31, 35, 40)
MUTED = (107, 114, 128)
ARROW = (180, 186, 194)
CAPTION = "Drag imgIO to Applications"

FONTS = (
    "/System/Library/Fonts/SFNS.ttf",
    "/System/Library/Fonts/HelveticaNeue.ttc",
    "/System/Library/Fonts/Helvetica.ttc",
)


def font(size: int) -> ImageFont.FreeTypeFont:
    for path in FONTS:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default(size)


def draw(scale: int) -> Image.Image:
    """One background at `scale` times 660x420."""
    rows = HEIGHT * scale
    column = Image.new("RGB", (1, rows))
    for y in range(rows):
        t = y / (rows - 1)
        column.putpixel((0, y), tuple(round(a + (b - a) * t) for a, b in zip(TOP, BOTTOM)))
    image = column.resize((WIDTH * scale, rows), Image.BILINEAR)

    pen = ImageDraw.Draw(image)
    s = scale

    # Arrow between the two icon slots, drawn as a shaft plus a solid head.
    y = 190 * s
    pen.line((300 * s, y, 412 * s, y), fill=ARROW, width=3 * s)
    pen.polygon(
        [(412 * s, y - 9 * s), (432 * s, y), (412 * s, y + 9 * s)],
        fill=ARROW,
    )

    label = font(13 * s)
    box = pen.textbbox((0, 0), CAPTION, font=label)
    pen.text(
        ((WIDTH * s - (box[2] - box[0])) / 2, 300 * s),
        CAPTION,
        font=label,
        fill=MUTED,
    )
    return image


def main(argv: list[str]) -> int:
    out = Path(argv[1]) if len(argv) > 1 else Path("build/dmg")
    out.mkdir(parents=True, exist_ok=True)
    draw(1).save(out / "background.png")
    draw(2).save(out / "background@2x.png")
    print(f"wrote {out / 'background.png'} and {out / 'background@2x.png'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
