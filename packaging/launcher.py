"""Entry point of the packaged executable (PyInstaller runs this file as a script).

``OPCUACertManager.exe --self-test <report file>`` checks the bundle without
showing anything for long: it loads the translations, both manuals, the
brand images, and the theme, creates a project with a CA and a certificate in
a temporary folder, opens the main window, and closes it. It writes the
result to the report file and exits with 0 when everything works. The
release workflow runs it before publishing the executable.
"""

from __future__ import annotations

import sys
import tempfile
import traceback
from pathlib import Path


def self_test(report: Path) -> int:
    lines: list[str] = []
    try:
        import os
        import tkinter as tk

        with tempfile.TemporaryDirectory() as folder:
            os.environ["OPCUACERTMANAGER_HOME"] = str(Path(folder) / "home")
            from opcuacertmanager.__version__ import __version__
            from opcuacertmanager.core.ca import create_ca
            from opcuacertmanager.core.project_manager import create_project_structure
            from opcuacertmanager.core.server_cert import create_server_certificate
            from opcuacertmanager.ui import theme
            from opcuacertmanager.ui.main_window import CertApp
            from opcuacertmanager.utils.help_docs import docs_dir, load_manuals
            from opcuacertmanager.utils.i18n import set_language, tr

            lines.append(f"version {__version__}")
            for language in ("en", "es"):
                set_language(language)
                assert tr("nav.overview") != "nav.overview", f"no translations for {language}"
                topics = load_manuals(language=language)
                assert len(topics) > 10, f"manual {language} has {len(topics)} topics"
                lines.append(f"{language}: {len(topics)} manual topics")
            assert (docs_dir() / "batch_certificates_example.csv").is_file(), "sample CSV missing"
            set_language("en")

            project = create_project_structure(Path(folder) / "project", "Self test")
            ca = project / "certs" / "ca"
            assert create_ca(ca, common_name="Self test CA")["success"]
            cert = create_server_certificate(project / "certs" / "server", ca, san_list=["URI:urn:self:test"])
            assert cert["success"], cert["error"]

            root = tk.Tk()
            root.withdraw()
            assert theme.set_app_icon(root), "application icon missing"
            assert theme.logo_image(root, 32) is not None, "logo missing"
            app = CertApp(root, project)
            app.navigator.select("inventory")
            root.update()
            lines.append(f"theme {root.tk.call('ttk::style', 'theme', 'use')}")
            root.destroy()
        lines.append("OK")
        code = 0
    except Exception:  # noqa: BLE001 - everything goes to the report
        lines.append(traceback.format_exc())
        lines.append("FAILED")
        code = 1
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return code


def run() -> None:
    if len(sys.argv) >= 3 and sys.argv[1] == "--self-test":
        sys.exit(self_test(Path(sys.argv[2])))
    from opcuacertmanager.ui.main_window import main

    project = sys.argv[1] if len(sys.argv) > 1 and Path(sys.argv[1]).is_dir() else None
    main(project)


if __name__ == "__main__":
    run()
