"""Offline test harness: block INET sockets unless a test is marked ``live`` and HAKF_LIVE=1.

``live_offline`` tests need live inputs but no network, so the guard stays on for them (R209).
"""

import os
import socket

import pytest


class NetworkBlocked(RuntimeError):
    """Raised when a test tries to open an internet socket."""


_INET = (socket.AF_INET, socket.AF_INET6)
_real_connect = socket.socket.connect
_real_connect_ex = socket.socket.connect_ex


def _blocked_connect(self, address):
    if self.family in _INET:
        raise NetworkBlocked(f"network blocked in tests: connect {address!r}")
    return _real_connect(self, address)


def _blocked_connect_ex(self, address):
    if self.family in _INET:
        raise NetworkBlocked(f"network blocked in tests: connect_ex {address!r}")
    return _real_connect_ex(self, address)


_real_getaddrinfo = socket.getaddrinfo


def _blocked_getaddrinfo(host, port, family=0, *args, **kwargs):
    if family in (0, *_INET):
        raise NetworkBlocked(f"network blocked in tests: getaddrinfo {host!r}")
    return _real_getaddrinfo(host, port, family, *args, **kwargs)


def pytest_collection_modifyitems(config, items):
    """Skip ``live`` and ``live_offline`` tests unless HAKF_LIVE=1."""
    if os.environ.get("HAKF_LIVE") == "1":
        return
    skip = pytest.mark.skip(reason="live test: set HAKF_LIVE=1 to run")
    for item in items:
        if "live" in item.keywords or "live_offline" in item.keywords:
            item.add_marker(skip)


@pytest.fixture(autouse=True)
def _offline_guard(request, monkeypatch):
    """Patch socket entry points for every test except live ones under HAKF_LIVE=1."""
    if request.node.get_closest_marker("live") and os.environ.get("HAKF_LIVE") == "1":
        yield
        return
    monkeypatch.setattr(socket.socket, "connect", _blocked_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", _blocked_connect_ex)
    monkeypatch.setattr(socket, "getaddrinfo", _blocked_getaddrinfo)
    yield
