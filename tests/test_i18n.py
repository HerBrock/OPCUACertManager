"""Every visible text comes from the locale files, in English and Spanish."""

from __future__ import annotations

import json
import re
import string
from pathlib import Path

import pytest

from opcuacertmanager.utils.i18n import Translator, current_language, set_language, tr

LOCALES = Path("opcuacertmanager/locales")
UI_SOURCES = [*Path("opcuacertmanager/ui").rglob("*.py"), Path("opcuacertmanager/utils/validation.py")]


def _flatten(data: dict, prefix: str = "") -> dict[str, str]:
    result: dict[str, str] = {}
    for key, value in data.items():
        if isinstance(value, dict):
            result.update(_flatten(value, f"{prefix}{key}."))
        else:
            result[f"{prefix}{key}"] = value
    return result


def _locale(language: str) -> dict[str, str]:
    return _flatten(json.loads((LOCALES / f"{language}.json").read_text(encoding="utf-8")))


def _fields(text: str) -> set[str]:
    return {name for _literal, name, _spec, _conv in string.Formatter().parse(text) if name}


def test_locales_have_the_same_keys_and_placeholders() -> None:
    english, spanish = _locale("en"), _locale("es")
    assert set(english) == set(spanish)
    for key, text in english.items():
        assert _fields(text) == _fields(spanish[key]), key


def test_spanish_is_translated() -> None:
    english, spanish = _locale("en"), _locale("es")
    allowed = {"app.title", "settings.error", "field.application_uri", "field.common_name", "header.ca", "kind.ca"}
    allowed |= {"nav.ca", "batch.col.cn", "summary.key", "ca.crl_status", "batch.progress", "csr.detail.uri"}
    same = sorted(key for key in english if english[key] == spanish[key] and key not in allowed)
    assert not same, f"Not translated: {same}"


def test_every_key_used_in_the_code_exists() -> None:
    english = _locale("en")
    pattern = re.compile(r'\btr\(\s*"([a-z_.]+)"')
    used = {key for path in UI_SOURCES for key in pattern.findall(path.read_text(encoding="utf-8"))}
    assert used
    missing = sorted(used - set(english))
    assert not missing, f"Keys missing from en.json: {missing}"


@pytest.mark.parametrize("language", ["en", "es"])
def test_every_screen_has_a_sidebar_title(language: str) -> None:
    """Built from ``ui.views.__all__``, so a new screen cannot be left without a title."""
    from opcuacertmanager.ui import views

    texts = _locale(language)
    keys = {getattr(views, name).title_key for name in views.__all__ if name != "View"} - {""}
    keys |= {f"nav.{kind}" for kind in ("server", "client", "user")}  # CertificateView sets its own
    missing = sorted(key for key in keys if key not in texts)
    assert not missing, f"{language}: {missing}"


@pytest.mark.parametrize("language", ["en", "es"])
def test_dynamic_keys_exist(language: str) -> None:
    texts = _locale(language)
    for prefix, names in {
        "nav": ("overview", "ca", "server", "client", "user", "csr", "batch", "inventory", "log", "preferences"),
        "kind": ("server", "client", "user"),
        "theme": ("system", "light", "dark"),
        "ca_state": ("missing", "unreadable", "valid_until", "expiring_until", "expired_until"),
        "buttons": ("create_server", "create_client", "create_user", "new_user"),
        "overview.count": ("server", "client", "user", "revoked"),
    }.items():
        for name in names:
            assert f"{prefix}.{name}" in texts, f"{prefix}.{name}"
    for kind in ("server", "client", "user"):
        for name in ("title", "subtitle", "error_title"):
            assert f"{kind}.{name}" in texts
        assert f"dialog.select_{kind}_folder" in texts


def test_no_hard_coded_labels_in_the_interface() -> None:
    """Widget texts and message boxes use tr(); a quoted English sentence there is a mistake."""
    label = re.compile(r'\b(?:text|title|label)="([A-Z][a-z][^"]*)"')
    message = re.compile(r'messagebox\.\w+\(\s*"([^"]+)"')
    found = []
    for path in UI_SOURCES:
        source = path.read_text(encoding="utf-8")
        found += [f"{path.name}: {text}" for text in label.findall(source) + message.findall(source)]
    assert not found, found


def test_tr_formats_and_switches_language() -> None:
    assert tr("status.created", names="a.pem") == "Created a.pem"
    set_language("es")
    try:
        assert current_language() == "es"
        assert tr("nav.overview") == "Resumen"
        assert tr("batch.progress", done=1, total=4) == "1 de 4"
    finally:
        set_language("en")


@pytest.mark.parametrize("language", ["en", "es"])
def test_available_languages(language: str) -> None:
    codes = {item["code"] for item in Translator(language).get_available_languages()}
    assert codes == {"en", "es"}
