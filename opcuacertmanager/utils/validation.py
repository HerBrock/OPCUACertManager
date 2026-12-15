"""
Checks of form values, used to show errors next to a field while the user types.

Each check takes the text of a field and returns ``None`` when it is valid, or
the error message (already translated) when it is not. The certificate
functions in ``opcuacertmanager/core`` check the same rules again, so these
checks only make the forms friendlier; they are not the last line of defence.
"""

from __future__ import annotations

import ipaddress
import re
from collections.abc import Callable
from urllib.parse import urlparse

from opcuacertmanager.utils.i18n import tr

Check = Callable[[str], str | None]

# Upper bounds of RFC 5280 for subject attributes.
MAX_COMMON_NAME = 64
MAX_ORGANIZATION = 64
MAX_LOCALITY = 128
MAX_DAYS = 36500  # 100 years

_HOST_LABEL = re.compile(r"^(?!-)[A-Za-z0-9_-]{1,63}(?<!-)$")


def split_list(text: str, prefix: str = "") -> list[str]:
    """Split a list typed by the user on commas, semicolons, spaces, or new lines.

    A ``prefix`` such as ``DNS:`` that the user typed out of habit is removed.
    """
    values = [value for value in re.split(r"[\s,;]+", text) if value]
    if prefix:
        values = [value[len(prefix) :] if value.upper().startswith(prefix) else value for value in values]
    return values


def _is_ip(value: str) -> bool:
    try:
        ipaddress.ip_address(value)
    except ValueError:
        return False
    return True


def required(text: str) -> str | None:
    return None if text.strip() else tr("validation.required")


def max_length(limit: int, optional: bool = True) -> Check:
    """Return a check for a text of at most ``limit`` characters."""

    def check(text: str) -> str | None:
        value = text.strip()
        if not value:
            return None if optional else tr("validation.required")
        return tr("validation.too_long", limit=limit) if len(value) > limit else None

    return check


def common_name(text: str) -> str | None:
    return required(text) or max_length(MAX_COMMON_NAME)(text)


def country(text: str) -> str | None:
    """Two letters (ISO 3166), or empty."""
    value = text.strip()
    if not value:
        return None
    return None if re.fullmatch(r"[A-Za-z]{2}", value) else tr("validation.country")


def positive_days(text: str) -> str | None:
    value = text.strip()
    if not value.isdigit() or int(value) <= 0:
        return tr("validation.positive_integer")
    return tr("validation.too_many_days", limit=MAX_DAYS) if int(value) > MAX_DAYS else None


def application_uri(text: str) -> str | None:
    """A URI with a scheme, such as ``urn:host:product``."""
    value = text.strip()
    if not value:
        return tr("validation.required")
    if any(character.isspace() for character in value):
        return tr("validation.uri_spaces")
    parsed = urlparse(value)
    if not parsed.scheme or not (parsed.netloc or parsed.path):
        return tr("validation.uri")
    return None


def host_name(value: str) -> bool:
    """Return True for a DNS name such as ``server.local`` or ``plc-01``."""
    name = value.rstrip(".")
    if not name or len(name) > 253:
        return False
    return all(_HOST_LABEL.match(label) for label in name.split("."))


def host_names(text: str) -> str | None:
    """A list of DNS names; empty is allowed."""
    for value in split_list(text, "DNS:"):
        if _is_ip(value):
            return tr("validation.ip_in_host_names", value=value)
        if not host_name(value):
            return tr("validation.host_name", value=value)
    return None


def ip_addresses(text: str) -> str | None:
    """A list of IPv4 or IPv6 addresses; empty is allowed."""
    for value in split_list(text, "IP:"):
        if not _is_ip(value):
            return tr("validation.ip_address", value=value)
    return None


def san_entries(host_text: str, ip_text: str) -> list[str]:
    """Build the ``DNS:`` and ``IP:`` entries of the Subject Alternative Name."""
    hosts = [f"DNS:{value}" for value in split_list(host_text, "DNS:")]
    return hosts + [f"IP:{value}" for value in split_list(ip_text, "IP:")]


def project_name(text: str) -> str | None:
    value = text.strip()
    if not value:
        return tr("validation.required")
    if any(character in value for character in '\\/:*?"<>|'):
        return tr("validation.project_name")
    return None
