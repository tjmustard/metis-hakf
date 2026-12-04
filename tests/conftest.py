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
    """Skip ``live`` tests unless HAKF_LIVE=1; handle ``extras`` tests (see _extras_hook)."""
    _extras_hook(config, items)
    if os.environ.get("HAKF_LIVE") == "1":
        return
    skip = pytest.mark.skip(reason="live test: set HAKF_LIVE=1 to run")
    for item in items:
        if "live" in item.keywords or "live_offline" in item.keywords:
            item.add_marker(skip)


def _extras_hook(config, items):
    """Plain run: skip ``extras`` tests if the extra is absent. ``-m extras``: they fail instead."""
    import importlib.util

    selected = "extras" in (config.getoption("-m") or "")
    present = all(importlib.util.find_spec(m) for m in ("slack_sdk", "gidgethub"))
    if present:
        return
    for item in items:
        if "extras" not in item.keywords:
            continue
        if selected:
            item.add_marker(pytest.mark.usefixtures("_extras_missing"))
        else:
            item.add_marker(pytest.mark.skip(reason="extras not installed (use -m extras)"))


@pytest.fixture
def _extras_missing():
    pytest.fail("slack-sdk / gidgethub missing: use .venv-extras with --extra slack --extra github")


@pytest.fixture(autouse=True)
def _cassette_env(request, monkeypatch):
    """Offline runs ignore the caller's cassette settings (R32-08); live runs keep them."""
    if os.environ.get("HAKF_LIVE") == "1" and request.node.get_closest_marker("live"):
        return
    for name in ("HAKF_CASSETTE_MODE", "HAKF_CASSETTE_PRIOR_RUN", "HAKF_CASSETTE_STRICT"):
        monkeypatch.delenv(name, raising=False)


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


@pytest.fixture(autouse=True)
def _tty_guard(monkeypatch):
    """Fail, never hang, when a test would open the real ``/dev/tty`` of the pytest process.

    A test's own ``os.open`` patch is applied later and wins. Child processes are unaffected.
    """
    real_open = os.open

    def guarded(path, *args, **kwargs):
        if os.fsdecode(path) == "/dev/tty":
            raise AssertionError("a test reached the real /dev/tty")
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(os, "open", guarded)


# --- synthetic secrets and the no-leak harness (OPR.0.3.0.2) --------------------------------------
# Tokens are assembled at run time from fragments so no token-shaped literal is committed, and they
# are padded with fixed filler so no real credential can be produced.


def _fake(*parts: str) -> str:
    return "".join(parts)


def synthetic_tokens() -> dict[str, str]:
    """Return one clearly fake token per scanner ``pattern_id``."""
    import random

    rnd = random.Random(20261125)
    hexrun = rnd.randbytes(20).hex()  # 40 hex chars
    b64 = "".join(
        rnd.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789")
        for _ in range(70)
    )
    fill = "FAKE" * 16
    return {
        "slack_token": _fake("xo", "xb-", "0000000000-", fill[:16]),
        "slack_app_token": _fake("xa", "pp-", "1-", "0000000000-", fill[:16]),
        "slack_webhook": _fake(
            "https://hooks.", "slack.com/", "services/", "T0FAKE0/B0FAKE0/", fill[:24]
        ),
        "github_token": _fake("gh", "p_", fill[:36]),
        "github_pat": _fake("github", "_pat_", fill[:30]),
        "gitlab_pat": _fake("gl", "pat-", fill[:24]),
        "anthropic_key": _fake("sk", "-ant-", fill[:30]),
        "sk_key": _fake("sk", "-proj-", fill[:30]),
        "stripe_key": _fake("sk", "_live_", fill[:30]),
        "hf_token": _fake("hf", "_", fill[:34]),
        "aws_access_key": _fake("AS", "IA", fill[:16].upper()),
        "google_api_key": _fake("AI", "za", fill[:35]),
        "npm_token": _fake("np", "m_", fill[:36]),
        "pypi_token": _fake("py", "pi-AgE", fill[:56]),
        "private_key": _fake("-----BEGIN ", "RSA PRIVATE", " KEY-----"),
        "pem_body": "\n".join([b64[:64], b64[3:67], b64[6:70]]),
        "jwt": _fake("ey", "Jhbgcifakes", ".", "ey", "Jzdwifake00", ".", "fakesignature"),
        "url_credentials": _fake(
            "postgres", "://", "fakeuser", ":", "fakepassw0rd", "@", "db.example"
        ),
        "high_entropy": _fake("api_", "token", "=", hexrun),
        "oversize": "a" * (1024 * 1024 + 1),
    }


@pytest.fixture
def fake_tokens() -> dict[str, str]:
    """One synthetic token per ``pattern_id`` (see ``synthetic_tokens``)."""
    return synthetic_tokens()


@pytest.fixture
def assert_no_leak():
    """Return ``check(root, token, caplog, capsys, exceptions=())``: fail if ``token`` leaked.

    It checkpoints the WAL, then raw-byte searches every file under ``root`` (the SQLite file, its
    ``-wal`` and ``-shm``, ``flags.jsonl``, the staging dir), the captured log, stdout, stderr and
    the ``str``/``repr`` of each exception. A failure names where, never the token.
    """
    import sqlite3
    from pathlib import Path

    def check(root, token, caplog, capsys, exceptions=()):
        needle = token.encode("utf-8")
        where = []

        def scan_files(phase):
            for path in sorted(Path(root).rglob("*")):
                if path.is_file() and needle in path.read_bytes():
                    where.append(f"{phase}:{path.relative_to(root)}")

        scan_files("before-checkpoint")
        for db in Path(root).rglob("*.sqlite"):
            conn = sqlite3.connect(db)
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            conn.close()
        scan_files("after-checkpoint")
        if token in caplog.text or any(token in r.getMessage() for r in caplog.records):
            where.append("log")
        out = capsys.readouterr()
        if token in out.out:
            where.append("stdout")
        if token in out.err:
            where.append("stderr")
        for exc in exceptions:
            if token in str(exc) or token in repr(exc):
                where.append("exception")
        if where:
            pytest.fail("a secret reached: " + ", ".join(where), pytrace=False)

    return check
