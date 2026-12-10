# Brand

Logo and colours of OPC UA Certificate Manager. The full palette and where each colour goes are in the [UI Modernization Plan](../../docs/UI_MODERNIZATION_PLAN.md#brand); the colour constants are `BRAND_*` in `opcuacertmanager/ui/theme.py`.

## Logo: "Interlock"

Two rounded brackets that only fit into each other: a client and a server that trust each other.

| File | Use |
|---|---|
| `logo.svg` | Source, for light backgrounds: graphite `#334155` and green `#22C55E`. |
| `logo-dark.svg` | Source, for dark backgrounds: light graphite `#CBD5E1` and green. |
| `logo-mono.svg` | One colour (`currentColor`), for print or single-colour use. |
| `logo-128.png`, `logo-256.png`, `logo-dark-128.png`, `logo-dark-256.png` | Exports for the README and the start screen. |
| `app-icon.svg` | Source of the application icon: the logo on a graphite tile, readable on light and dark taskbars. |
| `app-icon-16.png` … `app-icon-256.png` | Window icon (`opcuacertmanager/ui/theme.py`, `set_app_icon`). |
| `app-icon.ico` | Windows icon with 16, 24, 32, 48, 64, 128, and 256-pixel images, for the window and the future `.exe`. |

Rules:

- Keep clear space around the logo of at least a quarter of its width.
- Do not rotate, stretch, recolour, or add effects. On a coloured or busy background use the app icon (tile) instead.
- Below 32 pixels use the app icon, not the bare logo.

## Regenerating the exports

The SVG files are the sources. After changing one, export the PNG files at the same sizes (for example with Inkscape: `inkscape app-icon.svg -w 256 -o app-icon-256.png`) and rebuild the `.ico` from the PNG files (for example with Pillow: `Image.save("app-icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])`). `tests/test_brand.py` checks that every file is present and that the icon has all its sizes.
