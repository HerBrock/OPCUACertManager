# PyInstaller spec for the Windows executable (one file, no console).
#
# Build from the repository root:
#     pyinstaller --noconfirm --clean packaging/opcuacertmanager.spec
# The result is dist/OPCUACertManager.exe (dist/OPCUACertManager on Linux,
# which is only used to check the spec). See docs/DEVELOPMENT.md.

import re
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

ROOT = Path(SPECPATH).resolve().parent  # noqa: F821 - SPECPATH is set by PyInstaller
NAME = "OPCUACertManager"
VERSION = re.search(r'__version__ = "([^"]+)"', (ROOT / "opcuacertmanager" / "__version__.py").read_text()).group(1)

# Files read at run time, at the same paths relative to the bundle root as in the repository.
datas = [
    (str(ROOT / "opcuacertmanager" / "locales" / "*.json"), "opcuacertmanager/locales"),
    (str(ROOT / "opcuacertmanager" / "ui" / "assets" / "*.png"), "opcuacertmanager/ui/assets"),
    (str(ROOT / "assets" / "brand" / "*.png"), "assets/brand"),
    (str(ROOT / "assets" / "brand" / "*.ico"), "assets/brand"),
    (str(ROOT / "docs" / "*.md"), "docs"),
    (str(ROOT / "docs" / "*.csv"), "docs"),
    (str(ROOT / "docs" / "es" / "*.md"), "docs/es"),
    (str(ROOT / "LICENSE.txt"), "."),
    *collect_data_files("sv_ttk"),
]
# Screenshots shown in the manuals (tools/take_screenshots.py writes them).
for language in ("en", "es"):
    if (ROOT / "docs" / "images" / "manual" / language).is_dir():
        datas.append((str(ROOT / "docs" / "images" / "manual" / language / "*.png"), f"docs/images/manual/{language}"))

version_file = None
if sys.platform == "win32":
    from PyInstaller.utils.win32.versioninfo import (
        FixedFileInfo,
        StringFileInfo,
        StringStruct,
        StringTable,
        VarFileInfo,
        VarStruct,
        VSVersionInfo,
    )

    numbers = (*(int(part) for part in VERSION.split(".")), 0)
    version_file = VSVersionInfo(
        ffi=FixedFileInfo(filevers=numbers, prodvers=numbers),
        kids=[
            StringFileInfo(
                [
                    StringTable(
                        "040904B0",
                        [
                            StringStruct("CompanyName", "HerBrock"),
                            StringStruct("FileDescription", "OPC UA Certificate Manager"),
                            StringStruct("FileVersion", VERSION),
                            StringStruct("InternalName", NAME),
                            StringStruct("LegalCopyright", "AGPL-3.0"),
                            StringStruct("OriginalFilename", f"{NAME}.exe"),
                            StringStruct("ProductName", "OPC UA Certificate Manager"),
                            StringStruct("ProductVersion", VERSION),
                        ],
                    )
                ]
            ),
            VarFileInfo([VarStruct("Translation", [1033, 1200])]),
        ],
    )

a = Analysis(  # noqa: F821 - provided by PyInstaller
    [str(ROOT / "packaging" / "launcher.py")],
    pathex=[str(ROOT)],
    datas=datas,
    hiddenimports=[],
    excludes=["pytest", "asyncua", "mypy", "ruff", "PIL"],
    noarchive=False,
)
pyz = PYZ(a.pure)  # noqa: F821
exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name=NAME,
    icon=str(ROOT / "assets" / "brand" / "app-icon.ico"),
    version=version_file,
    console=False,
    upx=False,
    runtime_tmpdir=None,
)
