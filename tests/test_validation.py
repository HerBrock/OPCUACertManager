"""Checks used by the forms while the user types."""

from __future__ import annotations

import pytest

from opcuacertmanager.utils import validation as v


def test_required_and_lengths() -> None:
    assert v.required("  ") == "Required."
    assert v.required("x") is None
    assert v.common_name("a" * 64) is None
    assert v.common_name("a" * 65) == "At most 64 characters."
    assert v.max_length(3)("") is None
    assert v.max_length(3, optional=False)("") == "Required."


@pytest.mark.parametrize(("value", "ok"), [("ES", True), ("ar", True), ("", True), ("ESP", False), ("E1", False)])
def test_country(value: str, ok: bool) -> None:
    assert (v.country(value) is None) is ok


@pytest.mark.parametrize(
    ("value", "ok"), [("365", True), ("0", False), ("-1", False), ("1.5", False), ("36501", False)]
)
def test_positive_days(value: str, ok: bool) -> None:
    assert (v.positive_days(value) is None) is ok


@pytest.mark.parametrize(
    ("value", "ok"),
    [
        ("urn:kepware-server.local:Kepware.KEPServerEX.V6", True),
        ("urn:HMS:IOServer:Client:C0", True),
        ("http://plant/app", True),
        ("", False),
        ("kepware", False),
        ("urn:with space", False),
    ],
)
def test_application_uri(value: str, ok: bool) -> None:
    assert (v.application_uri(value) is None) is ok


def test_host_names_and_ip_addresses() -> None:
    assert v.host_names("") is None
    assert v.host_names("server.local, plc-01 DNS:ewon") is None
    assert v.host_names("bad_name!") == '"bad_name!" is not a valid host name.'
    assert "IP addresses" in (v.host_names("192.168.1.10") or "")
    assert v.host_names("-bad.local") is not None
    assert v.ip_addresses("192.168.1.10; fe80::1, IP:10.0.0.1") is None
    assert v.ip_addresses("192.168.1.300") == '"192.168.1.300" is not an IP address.'


def test_san_entries() -> None:
    assert v.san_entries("a.local, DNS:b", "10.0.0.1\nIP:10.0.0.2") == [
        "DNS:a.local",
        "DNS:b",
        "IP:10.0.0.1",
        "IP:10.0.0.2",
    ]


def test_project_name() -> None:
    assert v.project_name("Plant 1") is None
    assert v.project_name("a/b") is not None
    assert v.project_name("") == "Required."
