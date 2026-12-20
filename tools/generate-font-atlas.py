#!/usr/bin/env python3
"""Generate the 96-cell transparent PNG font atlas used by Ploader."""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def build_atlas(font_path: Path, output_path: Path, size: int) -> None:
    font = ImageFont.truetype(str(font_path), size=size)
    glyphs = [chr(codepoint) for codepoint in range(32, 127)] + ["?"]
    if len(glyphs) != 96:
        raise RuntimeError("Ploader requires exactly 96 glyph cells")

    probe = Image.new("RGBA", (1, 1), (0, 0, 0, 0))
    probe_draw = ImageDraw.Draw(probe)
    bounds = [
        probe_draw.textbbox((0, 0), glyph, font=font, anchor="ls")
        for glyph in glyphs
    ]
    max_width = max(right - left for left, _top, right, _bottom in bounds)
    ascent, descent = font.getmetrics()
    cell_width = max_width + 4
    image_height = ascent + descent + 4
    baseline = ascent + 2

    atlas = Image.new(
        "RGBA", (cell_width * len(glyphs), image_height), (0, 0, 0, 0)
    )
    draw = ImageDraw.Draw(atlas)
    for index, (glyph, bbox) in enumerate(zip(glyphs, bounds, strict=True)):
        left, _top, _right, _bottom = bbox
        x = index * cell_width + 2 - min(left, 0)
        draw.text((x, baseline), glyph, font=font, fill=(0, 0, 0, 255), anchor="ls")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    atlas.save(output_path, format="PNG", optimize=True, compress_level=9)

    if atlas.width % 96 != 0:
        raise RuntimeError("generated atlas width is not divisible by 96")
    print(
        f"wrote {output_path}: {atlas.width}x{atlas.height}, "
        f"{cell_width}px per glyph cell"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("font", type=Path, help="source TrueType/OpenType font")
    parser.add_argument("output", type=Path, help="output PNG atlas")
    parser.add_argument("--size", type=int, default=20, help="font size (default: 20)")
    args = parser.parse_args()
    build_atlas(args.font, args.output, args.size)


if __name__ == "__main__":
    main()
