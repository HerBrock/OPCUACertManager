"""Checks of the logo and icon files in assets/brand/."""

from __future__ import annotations

import struct
import xml.etree.ElementTree as ET

from opcuacertmanager.ui import theme


def test_brand_files_exist() -> None:
    names = ["logo.svg", "logo-dark.svg", "logo-mono.svg", "app-icon.svg", "app-icon.ico"]
    names += [f"app-icon-{size}.png" for size in theme.ICON_SIZES]
    for name in names:
        assert (theme.BRAND_DIR / name).is_file(), name


def test_svgs_are_valid_and_use_brand_colours() -> None:
    for name in ("logo.svg", "logo-dark.svg", "logo-mono.svg", "app-icon.svg"):
        ET.parse(theme.BRAND_DIR / name)
    assert theme.BRAND_GRAPHITE in (theme.BRAND_DIR / "logo.svg").read_text(encoding="utf-8")
    assert theme.BRAND_GRAPHITE_LIGHT in (theme.BRAND_DIR / "logo-dark.svg").read_text(encoding="utf-8")
    assert theme.BRAND_GREEN in (theme.BRAND_DIR / "app-icon.svg").read_text(encoding="utf-8")


def test_windows_icon_has_all_sizes() -> None:
    data = (theme.BRAND_DIR / "app-icon.ico").read_bytes()
    reserved, kind, count = struct.unpack_from("<HHH", data)
    assert (reserved, kind) == (0, 1)
    sizes = {data[6 + 16 * i] or 256 for i in range(count)}
    assert {16, 24, 32, 48, 256} <= sizes
