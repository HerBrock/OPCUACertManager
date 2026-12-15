"""Recolour the sv-ttk sprite sheets with the brand accent.

sv-ttk draws accent buttons, check boxes, radio buttons, switches, sliders and
progress bars from one PNG sprite sheet per theme, in the Windows blue. This
tool copies the sheets of the installed ``sv_ttk`` package, replaces the blue
pixels with the brand graphite (light theme) or light slate (dark theme), keeps
their lightness steps (hover, pressed, focus) and anti-aliasing, and writes them
to ``opcuacertmanager/ui/assets/``. The application loads them at start-up, so
Pillow is only needed to run this tool, not the application.

Run it again after upgrading sv-ttk::

    python tools/brand_sprites.py
"""

from __future__ import annotations

import colorsys
from pathlib import Path

import sv_ttk
from PIL import Image

OUTPUT = Path(__file__).resolve().parents[1] / "opcuacertmanager" / "ui" / "assets"

# (sv-ttk accent, brand accent) per theme, as RGB.
ACCENTS = {
    "light": ((0, 95, 184), (0x33, 0x41, 0x55)),
    "dark": ((87, 200, 255), (0xCB, 0xD5, 0xE1)),
}


def _hls(rgb: tuple[int, int, int]) -> tuple[float, float, float]:
    return colorsys.rgb_to_hls(*(channel / 255 for channel in rgb))


def recolor_pixel(
    pixel: tuple[int, int, int, int], source: tuple[int, int, int], target: tuple[int, int, int]
) -> tuple[int, int, int, int]:
    """Move a blue accent pixel to the target colour; leave other pixels alone."""
    red, green, blue, alpha = pixel
    if alpha == 0:
        return pixel
    hue, lightness, saturation = colorsys.rgb_to_hls(red / 255, green / 255, blue / 255)
    if saturation < 0.15 or not 0.5 <= hue <= 0.7:
        return pixel
    _source_h, source_l, source_s = _hls(source)
    target_h, target_l, target_s = _hls(target)
    new_l = min(1.0, max(0.0, target_l + (lightness - source_l)))
    new_s = min(1.0, target_s * saturation / source_s)
    new = colorsys.hls_to_rgb(target_h, new_l, new_s)
    return (*(round(channel * 255) for channel in new), alpha)  # type: ignore[return-value]


def main() -> None:
    source_dir = Path(sv_ttk.__file__).with_name("theme")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for name, (source, target) in ACCENTS.items():
        image = Image.open(source_dir / f"spritesheet_{name}.png").convert("RGBA")
        pixels = image.load()
        assert pixels is not None
        for y in range(image.height):
            for x in range(image.width):
                pixels[x, y] = recolor_pixel(pixels[x, y], source, target)  # type: ignore[arg-type]
        path = OUTPUT / f"spritesheet_{name}.png"
        image.save(path, optimize=True)
        print(f"Wrote {path}")


if __name__ == "__main__":
    main()
