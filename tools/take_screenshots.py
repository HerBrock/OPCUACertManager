"""Take the screenshots of the user manual.

The script builds a demo project in a temporary folder (a two-level CA and a
few server, client, and user certificates), opens every screen of the
application, and saves a PNG of each one in ``docs/images/manual/<lang>/``.
It never touches your own settings or projects: the per-user data folder is
redirected to a temporary folder as well.

Run it on Windows for the final pictures, so they show the real fonts::

    python tools/take_screenshots.py                    # English and Spanish, light theme
    python tools/take_screenshots.py --theme dark --out shots-dark
    python tools/take_screenshots.py --lang es --only server ca

On Linux it needs a display (``xvfb-run -a python tools/take_screenshots.py``).
Requires Pillow (``pip install pillow``) for the screen capture.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    import tkinter as tk

    from opcuacertmanager.ui.main_window import CertApp

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "docs" / "images" / "manual"
LANGUAGES = ("en", "es")
WINDOW_SIZE = (1120, 780)

DEMO_CSV = """cert_name;Type;Country;State/Province;Locality;Organization;CN;SAN;Validity days;key size
Ewon_Server;server;AR;Buenos Aires;Coronel Suarez;MyCompany;ewon-flexy-01;URI:urn:localhost:ewon:ewontags,IP:192.168.1.50;730;2048
Kepware_Server;server;AR;Buenos Aires;Coronel Suarez;MyCompany;kepware-server.local;URI:urn:kepware-server.local:Kepware.KEPServerEX.V6,DNS:kepware-server.local,IP:192.168.1.100;365;2048
Ignition_Server;server;AR;Buenos Aires;Coronel Suarez;MyCompany;ignition-gateway.local;URI:urn:ignition-gateway.local:ignition,DNS:ignition-gateway.local;20;2048
UaExpert_Client;client;AR;Buenos Aires;Coronel Suarez;MyCompany;uaexpert-client;URI:urn:engineering-pc:UnifiedAutomation:UaExpert,DNS:engineering-pc;365;nistP256
Ewon_Client;client;AR;Buenos Aires;Coronel Suarez;MyCompany;ewon-flexy-01;URI:urn:HMS:IOServer:Client:C0,IP:192.168.1.50;365;2048
operator;user;AR;Buenos Aires;Coronel Suarez;MyCompany;operator;;365;2048
Old_Panel;client;AR;Buenos Aires;Coronel Suarez;MyCompany;old-panel;URI:urn:old-panel:opcua:client,IP:192.168.1.80;365;2048
"""
REVOKED = "Old_Panel"  # revoked in the demo, so the log and the CRL show a revocation

NEW_LINE_CSV = """cert_name;Type;Country;State/Province;Locality;Organization;CN;SAN;Validity days;key size
Line2_PLC;server;AR;Buenos Aires;Coronel Suarez;MyCompany;plc-line2;URI:urn:plc-line2:opcua,IP:192.168.2.10;730;2048
Line2_HMI;client;AR;Buenos Aires;Coronel Suarez;MyCompany;hmi-line2;URI:urn:hmi-line2:opcua:client,IP:192.168.2.20;730;2048
Line2_Ewon;client;AR;Buenos Aires;Coronel Suarez;MyCompany;ewon-flexy-02;URI:urn:HMS:IOServer:Client:C0,IP:192.168.2.50;730;nistP256
shift_lead;user;AR;Buenos Aires;Coronel Suarez;MyCompany;shift-lead;;365;2048
"""
SUBJECT = {"country": "AR", "state": "Buenos Aires", "locality": "Coronel Suarez", "organization": "MyCompany"}

# Screens of the main window, in the order of the manual: (file name, view key).
MAIN_SCREENS = (
    ("overview", "overview"),
    ("ca", "ca"),
    ("server", "server"),
    ("user", "user"),
    ("csr", "csr"),
    ("batch", "batch"),
    ("certificates", "inventory"),
    ("log", "log"),
)
ALL_SHOTS = ("start", *(name for name, _key in MAIN_SCREENS), "preferences", "help")


def build_demo_project(parent: Path, language: str) -> Path:
    """Create the demo project with a two-level CA and a few certificates."""
    from opcuacertmanager.core.batch_generator import BatchGenerator, CertType
    from opcuacertmanager.core.ca import create_ca
    from opcuacertmanager.core.project_manager import (
        add_recent_project,
        create_project_structure,
        load_project_config,
        save_project_config,
    )

    def _offline_folder(base: Path) -> Path:
        folder = base / f"usb-{language}"  # stands for the USB stick with the root key
        folder.mkdir(exist_ok=True)
        return folder

    name = "Planta Norte" if language == "es" else "North Plant"
    project = create_project_structure(parent / name.replace(" ", "_"), name)
    save_project_config(project, {**load_project_config(project), **SUBJECT})
    result = create_ca(
        project / "certs" / "ca",
        country_name="AR",
        state_name="Buenos Aires",
        locality_name="Coronel Suarez",
        organization_name="MyCompany",
        common_name="MyCompany OPC UA CA",
        two_level=True,
        root_key_folder=_offline_folder(parent),
        root_key_password="demo-root-password",
    )
    if not result["success"]:
        raise RuntimeError(result["error"])
    csv_path = parent / "demo.csv"
    csv_path.write_text(DEMO_CSV, encoding="utf-8")
    certs = project / "certs"
    generator = BatchGenerator(
        project,
        certs / "ca",
        certs / "server",
        CertType.SERVER,
        folders={CertType.CLIENT: certs / "client", CertType.USER: certs / "user"},
    )
    loaded, errors = generator.load_from_csv(csv_path)
    if errors or not loaded:
        raise RuntimeError(f"demo CSV rejected: {errors}")
    results = generator.generate_all()
    failed = [r for r in results if not r.success]
    if failed:
        raise RuntimeError(f"demo certificates failed: {failed}")
    revoked = next(r for r in results if r.certificate_name == REVOKED)
    revoke_demo_certificate(project, revoked.certificate_name, revoked.certificate_type, str(revoked.file_path))
    add_recent_project(project)
    (parent / "line2.csv").write_text(NEW_LINE_CSV, encoding="utf-8")
    write_demo_csr(parent / "plc-line3.csr")
    return project


def revoke_demo_certificate(project: Path, name: str, kind: str, path: str) -> None:
    """Revoke a certificate the way the Revoke Selected button does."""
    from opcuacertmanager.core.ca import format_name, revoke_certificate
    from opcuacertmanager.core.project_manager import log_certificate
    from opcuacertmanager.utils.cert_export import load_certificate

    cert = load_certificate(path)
    revoke_certificate(project / "certs" / "ca", cert)
    log_certificate(
        project,
        name,
        kind,
        path,
        cert.not_valid_after_utc.isoformat(),
        format_name(cert.subject),
        format_name(cert.issuer),
        "revoked",
    )


def write_demo_csr(path: Path) -> None:
    """Write the kind of request a PLC exports: its own key, CN, ApplicationUri, and IP."""
    import ipaddress

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = x509.Name(
        [
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "MyCompany"),
            x509.NameAttribute(NameOID.COMMON_NAME, "plc-line3"),
        ]
    )
    san = x509.SubjectAlternativeName(
        [
            x509.UniformResourceIdentifier("urn:plc-line3:opcua:server"),
            x509.IPAddress(ipaddress.ip_address("192.168.3.10")),
        ]
    )
    csr = x509.CertificateSigningRequestBuilder().subject_name(subject).add_extension(san, critical=False)
    path.write_bytes(csr.sign(key, hashes.SHA256()).public_bytes(serialization.Encoding.PEM))


def capture(window: tk.Misc, path: Path) -> None:
    """Save the client area of a Tk window as a PNG."""
    from PIL import ImageGrab

    window.update_idletasks()
    window.update()
    x, y = window.winfo_rootx(), window.winfo_rooty()
    box = (x, y, x + window.winfo_width(), y + window.winfo_height())
    image = ImageGrab.grab(bbox=box, all_screens=sys.platform == "win32")
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, optimize=True)
    print(f"  {path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}")


def settle(root: tk.Tk, delay_ms: int = 400) -> None:
    """Let Tk draw everything (and background tasks finish) before a capture."""
    root.update()
    root.after(delay_ms, root.quit)
    root.mainloop()
    root.update()


def run_one(language: str, theme_mode: str, out: Path, only: set[str], workdir: Path | None) -> None:
    """Take every screenshot for one language and theme (runs in its own process)."""
    import tkinter as tk

    from opcuacertmanager.utils.config import load_config, save_config

    config = load_config()
    config.update({"language": language, "theme": theme_mode, "default_export_format": "PEM"})
    save_config(config)

    if workdir:
        work = workdir / language
        if work.exists():
            raise SystemExit(f"{work} already exists: choose an empty --workdir")
        work.mkdir(parents=True)
    else:
        work = Path(tempfile.mkdtemp(prefix="opcua-shots-"))
    project = build_demo_project(work, language)
    folder = out / language
    wanted: Callable[[str], bool] = lambda name: not only or name in only  # noqa: E731

    from opcuacertmanager.utils.i18n import set_language

    set_language(language)
    root = tk.Tk()
    if wanted("start"):
        from opcuacertmanager.ui.start_screen import StartScreen

        StartScreen(root, lambda _path: None)
        settle(root)
        capture(root, folder / "start.png")
        for child in root.winfo_children():
            child.destroy()

    from opcuacertmanager.ui.main_window import CertApp

    app = CertApp(root, project)
    root.geometry("{}x{}+0+0".format(*WINDOW_SIZE))
    fill_forms(app, work)
    for name, key in MAIN_SCREENS:
        if not wanted(name):
            continue
        if key == "batch":
            from opcuacertmanager.ui.views import BatchView

            batch = cast(BatchView, app.views["batch"])
            batch._set_csv(str(work / "line2.csv"))
            batch.import_csv()
        app.navigator.select(key)
        settle(root)
        capture(root, folder / f"{name}.png")
        if key == "batch":
            app.status.show("")

    if wanted("preferences"):
        app.navigator.select("overview")
        from opcuacertmanager.ui.settings_dialog import show_settings_dialog

        dialog = show_settings_dialog(root)
        settle(root)
        capture(dialog.dialog, folder / "preferences.png")
        dialog.dialog.destroy()

    if wanted("help"):
        from opcuacertmanager.ui.help_window import open_help

        manual = "USER_GUIDE.md"
        window = open_help(root, manual, "issuing-certificates-in-batch")
        window.window.geometry("1080x720+0+0")
        settle(root, 800)
        capture(window.window, folder / "help.png")
    root.destroy()


def fill_forms(app: CertApp, work: Path) -> None:
    """Put realistic values in the forms, as a technician would before pressing Create."""
    from opcuacertmanager.ui.views import CertificateView, CsrView

    views = {key: cast(CertificateView, app.views[key]) for key in ("server", "client", "user")}
    server = views["server"]
    ewon = next(
        (label for label, preset in server.presets.items() if "ewon" in preset.key and "server" in preset.key), None
    )
    if ewon:
        server.product.set(ewon)
        server.apply_preset()
    for view, cn in (
        (server, "ewon-flexy-02"),
        (views["client"], "scada-client"),
        (views["user"], "maintenance"),
    ):
        view.common_name.delete(0, "end")
        view.common_name.insert(0, cn)
        view._follow_cn()
    server.ip_addresses.delete(0, "end")
    server.ip_addresses.insert(0, "192.168.1.51")
    csr = cast(CsrView, app.views["csr"])
    csr.csr_entry.delete(0, "end")
    csr.csr_entry.insert(0, str(work / "plc-line3.csr"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lang", choices=LANGUAGES, action="append", help="language (default: both)")
    parser.add_argument("--theme", default="light", choices=("light", "dark"), help="colour theme (default: light)")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output folder (default: docs/images/manual)")
    parser.add_argument("--workdir", type=Path, help="empty folder for the demo projects (default: a temporary folder)")
    parser.add_argument("--only", nargs="*", default=[], choices=ALL_SHOTS, metavar="NAME", help="take only these")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    out = args.out.resolve()

    if args.worker:  # one language per process: a language change rebuilds all Tk state
        run_one(args.lang[0], args.theme, out, set(args.only), args.workdir)
        return 0

    for language in args.lang or LANGUAGES:
        print(f"{language} / {args.theme}:")
        with tempfile.TemporaryDirectory(prefix="opcua-home-") as home:
            env = {**os.environ, "OPCUACERTMANAGER_HOME": home, "PYTHONPATH": str(ROOT)}
            command = [sys.executable, __file__, "--worker", "--lang", language, "--theme", args.theme]
            command += ["--out", str(out), *(["--only", *args.only] if args.only else [])]
            if args.workdir:
                command += ["--workdir", str(args.workdir.resolve())]
            if subprocess.run(command, env=env, check=False).returncode:
                return 1
    print(json.dumps({"saved_to": str(out)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
