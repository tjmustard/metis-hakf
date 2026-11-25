"""Connector HTTP transport, credentials, backoff and the no-leak guarantees (OPR.0.3.0.3).

No test opens a socket: ``UrllibTransport`` runs against a fake opener, and everything else against
``FixtureTransport`` or a stub transport. Tokens are assembled at run time and clearly fake.
"""

import copy
import http.client
import io
import json
import logging
import pickle
import re
import urllib.error
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path

import pytest

from hakf import __version__
from hakf.connectors import http as http_mod
from hakf.connectors.http import (
    ConnectorError,
    FixtureTransport,
    HttpResponse,
    UrllibTransport,
    quiet_http_loggers,
    with_backoff,
)
from hakf.connectors.secrets import MissingCredential, Secret, read_token
from hakf.core.clock import FixedClock

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "connectors"
SRC = Path(__file__).resolve().parents[2] / "src" / "hakf"
T0 = datetime(2026, 11, 25, 12, 0, 0, tzinfo=timezone.utc)


def _planted() -> str:
    """A fake, run-time-assembled token no real credential can equal."""
    return "".join(["xo", "xb-", "0000000000-", "FAKE" * 4, "-planted"])


# --- Secret and read_token ------------------------------------------------------------------------


def test_secret_never_prints_its_value():
    value = _planted()
    s = Secret(value)
    for text in (
        repr(s),
        str(s),
        f"{s}",
        f"{s!r}",
        "%s" % s,  # noqa: UP031 - the %-format path must not leak either
        format(s, ""),
        repr([s]),
        repr({1: s}),
    ):
        assert value not in text
        assert "***" in text
    assert s.reveal() == value


def test_secret_equality_is_identity_only():
    value = _planted()
    a, b = Secret(value), Secret(value)
    assert a == a
    assert a != b
    assert a != value
    assert value != a
    assert len({a, b}) == 2


def test_secret_cannot_be_pickled_or_copied():
    s = Secret(_planted())
    for dump in (pickle.dumps, copy.copy, copy.deepcopy):
        with pytest.raises(TypeError) as ei:
            dump(s)
        assert _planted() not in str(ei.value)
    assert not hasattr(s, "__dict__")


def test_read_token_reads_only_the_environment(monkeypatch):
    value = _planted()
    monkeypatch.setenv("HAKF_TEST_TOKEN", value)
    secret = read_token("HAKF_TEST_TOKEN")
    assert isinstance(secret, Secret)
    assert secret.reveal() == value


@pytest.mark.parametrize("raw", [None, "", "   "])
def test_read_token_missing_or_empty_names_the_variable_only(monkeypatch, raw):
    if raw is None:
        monkeypatch.delenv("HAKF_TEST_TOKEN", raising=False)
    else:
        monkeypatch.setenv("HAKF_TEST_TOKEN", raw)
    with pytest.raises(MissingCredential) as ei:
        read_token("HAKF_TEST_TOKEN")
    assert "HAKF_TEST_TOKEN" in str(ei.value)
    assert ei.value.env_name == "HAKF_TEST_TOKEN"


def test_read_token_never_opens_a_file(monkeypatch, tmp_path):
    monkeypatch.delenv("HAKF_TEST_TOKEN", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / ".cache" / "huggingface").mkdir(parents=True)
    (tmp_path / ".cache" / "huggingface" / "token").write_text(_planted())
    opened = []
    real_open = io.open

    def spy(file, *a, **k):
        opened.append(str(file))
        return real_open(file, *a, **k)

    monkeypatch.setattr("builtins.open", spy)
    with pytest.raises(MissingCredential):
        read_token("HAKF_TEST_TOKEN")
    assert opened == []


# --- UrllibTransport against a fake opener --------------------------------------------------------


class FakeResponse:
    def __init__(self, status=200, headers=None, body=b""):
        self.status = status
        self.headers = http.client.HTTPMessage()
        for k, v in (headers or {}).items():
            self.headers[k] = v
        self._body = body
        self.closed = False

    def read(self):
        return self._body

    def close(self):
        self.closed = True


class FakeOpener:
    def __init__(self, *results):
        self.results = list(results)
        self.requests = []
        self.timeouts = []

    def open(self, request, timeout=None):
        self.requests.append(request)
        self.timeouts.append(timeout)
        result = self.results.pop(0)
        if isinstance(result, BaseException):
            raise result
        return result


def test_urllib_transport_adds_user_agent_and_bearer_and_returns_the_response():
    token = _planted()
    opener = FakeOpener(FakeResponse(200, {"X-Thing": "1"}, b'{"ok": true}'))
    t = UrllibTransport(timeout=7, opener=opener)
    resp = t.request(
        "GET",
        "https://api.example/v1/things",
        headers={"Accept": "application/json"},
        params={"b": "2", "a": "1"},
        auth=Secret(token),
    )
    req = opener.requests[0]
    assert req.get_method() == "GET"
    assert req.full_url == "https://api.example/v1/things?a=1&b=2"
    assert req.get_header("Authorization") == f"Bearer {token}"
    assert req.get_header("User-agent") == f"hakf/{__version__}"
    assert req.get_header("Accept") == "application/json"
    assert opener.timeouts == [7]
    assert (resp.status, resp.body) == (200, b'{"ok": true}')
    assert resp.headers["x-thing"] == "1"


def test_urllib_transport_keeps_the_token_off_redirects():
    """The bearer goes in an unredirected header so urllib never forwards it to another host."""
    opener = FakeOpener(FakeResponse())
    UrllibTransport(opener=opener).request(
        "GET", "https://api.example/x", headers={}, params=None, auth=Secret(_planted())
    )
    req = opener.requests[0]
    assert "Authorization" not in req.headers
    assert "Authorization" in req.unredirected_hdrs


def test_urllib_transport_without_auth_sends_no_authorization():
    opener = FakeOpener(FakeResponse())
    UrllibTransport(opener=opener).request(
        "GET", "https://api.example/x", headers={}, params=None, auth=None
    )
    assert opener.requests[0].get_header("Authorization") is None


@pytest.mark.parametrize("name", ["Authorization", "authorization", "AUTHORIZATION"])
def test_urllib_transport_refuses_a_caller_authorization_header(name):
    opener = FakeOpener(FakeResponse())
    with pytest.raises(ConnectorError) as ei:
        UrllibTransport(opener=opener).request(
            "GET",
            "https://api.example/x?secret=1",
            headers={name: "Bearer " + _planted()},
            params=None,
            auth=None,
        )
    assert opener.requests == []
    assert _planted() not in str(ei.value) + repr(ei.value)


def test_urllib_transport_returns_http_errors_as_responses():
    err = urllib.error.HTTPError(
        "https://api.example/x", 429, "Too Many", {"Retry-After": "3"}, io.BytesIO(b"slow")
    )
    resp = UrllibTransport(opener=FakeOpener(err)).request(
        "GET", "https://api.example/x", headers={}, params=None, auth=None
    )
    assert resp.status == 429
    assert resp.headers["retry-after"] == "3"
    assert resp.body == b"slow"


def test_urllib_transport_wraps_network_errors_without_leaking(caplog):
    token = _planted()
    opener = FakeOpener(urllib.error.URLError(f"boom {token}"))
    with pytest.raises(ConnectorError) as ei:
        UrllibTransport(opener=opener).request(
            "GET", "https://api.example/p/q?k=v", headers={}, params={"z": "9"}, auth=Secret(token)
        )
    text = str(ei.value) + repr(ei.value)
    assert token not in text
    assert "k=v" not in text and "z=9" not in text
    assert "/p/q" in text
    assert ei.value.__cause__ is None


def test_response_repr_shows_the_body_length_only():
    r = HttpResponse(200, {"x": "y"}, b"super secret body")
    assert "super" not in repr(r) and "secret" not in repr(r)
    assert str(len(b"super secret body")) in repr(r)


def test_connector_error_message_has_id_path_and_status_only():
    e = ConnectorError("slack", "https://h.example/api/conv.history?token=abc&channel=C1#frag", 500)
    msg = str(e)
    assert "slack" in msg and "/api/conv.history" in msg and "500" in msg
    for banned in ("token", "abc", "channel", "C1", "frag", "?"):
        assert banned not in msg
    assert (e.connector_id, e.status) == ("slack", 500)
    assert ConnectorError("slack", "/x").status is None


def test_only_the_urllib_transport_unwraps_a_secret():
    sites = []
    for path in sorted(SRC.rglob("*.py")):
        for n, line in enumerate(path.read_text().splitlines(), 1):
            if re.search(r"\.reveal\(", line) and not line.lstrip().startswith(("#", '"')):
                sites.append(f"{path.relative_to(SRC)}:{n}")
    # Exactly two unwrap sites, and no other (R339): the HTTP transport's bearer header, and the
    # Socket Mode client's app token (slack-sdk takes it as a string).
    allowed = {"connectors/http.py", "connectors/slack_socket.py"}
    assert {s.split(":")[0] for s in sites} <= allowed | {"connectors/secrets.py"}
    assert len([s for s in sites if s.startswith("connectors/http.py")]) == 1
    assert len([s for s in sites if s.startswith("connectors/slack_socket.py")]) == 1


def test_tls_verification_is_never_disabled():
    source = Path(http_mod.__file__).read_text()
    for banned in (
        "_create_unverified_context",
        "CERT_NONE",
        "check_hostname = False",
        "verify=False",
    ):
        assert banned not in source


# --- FixtureTransport -----------------------------------------------------------------------------


def _write_fixture(root: Path, name: str, **envelope) -> None:
    (root / name).write_text(json.dumps(envelope))


def test_fixture_transport_serves_a_file_by_method_path_and_sorted_params(tmp_path):
    _write_fixture(
        tmp_path,
        "GET__api_conversations.history__channel=C1&limit=2.json",
        status=200,
        headers={"X-Page": "1"},
        body={"ok": True, "messages": []},
    )
    t = FixtureTransport(tmp_path)
    resp = t.request(
        "get",
        "https://slack.example/api/conversations.history",
        headers={"Accept": "x"},
        params={"limit": "2", "channel": "C1"},
        auth=Secret(_planted()),
    )
    assert resp.status == 200
    assert resp.headers["x-page"] == "1"
    assert json.loads(resp.body) == {"ok": True, "messages": []}


def test_fixture_transport_no_params_text_body_and_default_status(tmp_path):
    _write_fixture(tmp_path, "GET__ping.json", body="pong")
    resp = FixtureTransport(tmp_path).request("GET", "/ping", headers={}, params=None, auth=None)
    assert (resp.status, resp.body) == (200, b"pong")


def test_fixture_transport_ships_a_readme_and_a_sample():
    assert "file-naming" in (FIXTURES / "README.md").read_text().lower()
    resp = FixtureTransport(FIXTURES).request(
        "GET", "https://api.example/ping", headers={}, params=None, auth=None
    )
    assert resp.status == 200


def test_fixture_transport_records_calls_with_auth_masked(tmp_path):
    token = _planted()
    _write_fixture(tmp_path, "GET__ping.json", body="pong")
    t = FixtureTransport(tmp_path)
    t.request("GET", "/ping", headers={"Accept": "x"}, params=None, auth=Secret(token))
    t.request("GET", "/ping", headers={}, params=None, auth=None)
    assert t.calls[0]["auth"] == "***"
    assert t.calls[1]["auth"] is None
    assert token not in repr(t.calls)


def test_fixture_transport_raises_if_it_sees_an_authorization_header(tmp_path):
    _write_fixture(tmp_path, "GET__ping.json", body="pong")
    with pytest.raises(ConnectorError) as ei:
        FixtureTransport(tmp_path).request(
            "GET",
            "/ping",
            headers={"authorization": "Bearer " + _planted()},
            params=None,
            auth=None,
        )
    assert _planted() not in str(ei.value)


def test_fixture_transport_missing_fixture_names_no_query_values(tmp_path):
    with pytest.raises(ConnectorError) as ei:
        FixtureTransport(tmp_path).request(
            "GET", "/nope", headers={}, params={"secret": "hunter2"}, auth=None
        )
    assert "/nope" in str(ei.value)
    assert "hunter2" not in str(ei.value) and "secret" not in str(ei.value)


# --- backoff --------------------------------------------------------------------------------------


class StubTransport:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = 0

    def request(self, method, url, *, headers=None, params=None, auth=None):
        self.calls += 1
        return self.responses.pop(0)


def _resp(status, **headers):
    return HttpResponse(status, {k.lower().replace("_", "-"): v for k, v in headers.items()}, b"")


def _run(*responses, max_tries=5, clock=None):
    sleeps = []
    stub = StubTransport(*responses)
    bt = with_backoff(stub, clock or FixedClock(T0), sleeps.append, max_tries=max_tries)
    return stub, sleeps, bt


def test_backoff_returns_a_success_without_sleeping():
    stub, sleeps, bt = _run(_resp(200))
    assert bt.request("GET", "https://x/y", headers={}, params=None, auth=None).status == 200
    assert (stub.calls, sleeps) == (1, [])


def test_backoff_returns_a_non_retryable_error_untouched():
    stub, sleeps, bt = _run(_resp(404))
    assert bt.request("GET", "https://x/y", headers={}, params=None, auth=None).status == 404
    assert (stub.calls, sleeps) == (1, [])


def test_backoff_honours_retry_after_seconds():
    stub, sleeps, bt = _run(_resp(429, retry_after="7"), _resp(200))
    assert bt.request("GET", "https://x/y", headers={}, params=None, auth=None).status == 200
    assert sleeps == [7.0]


def test_backoff_honours_retry_after_http_date_on_the_injected_clock():
    when = format_datetime(T0 + timedelta(seconds=42), usegmt=True)
    stub, sleeps, bt = _run(_resp(403, retry_after=when), _resp(200))
    assert bt.request("GET", "https://x/y", headers={}, params=None, auth=None).status == 200
    assert sleeps == [42.0]


def test_backoff_http_date_in_the_past_sleeps_zero():
    when = format_datetime(T0 - timedelta(seconds=30), usegmt=True)
    _, sleeps, bt = _run(_resp(429, retry_after=when), _resp(200))
    bt.request("GET", "https://x/y", headers={}, params=None, auth=None)
    assert sleeps == [0.0]


@pytest.mark.parametrize("junk", ["soon", "", "-5x", "Mon, 99 Foo 2026"])
def test_backoff_unparseable_retry_after_falls_back_to_the_exponential_schedule(junk):
    _, sleeps, bt = _run(_resp(429, retry_after=junk), _resp(429, retry_after=junk), _resp(200))
    bt.request("GET", "https://x/y", headers={}, params=None, auth=None)
    assert sleeps == [1.0, 2.0]


def test_backoff_5xx_is_exponential_and_capped_at_sixty_seconds():
    _, sleeps, bt = _run(*[_resp(503)] * 8, _resp(200), max_tries=9)
    bt.request("GET", "https://x/y", headers={}, params=None, auth=None)
    assert sleeps == [1.0, 2.0, 4.0, 8.0, 16.0, 32.0, 60.0, 60.0]


def test_backoff_rate_limit_without_retry_after_is_exponential():
    _, sleeps, bt = _run(_resp(429), _resp(403, x_ratelimit_remaining="0"), _resp(200))
    bt.request("GET", "https://x/y", headers={}, params=None, auth=None)
    assert sleeps == [1.0, 2.0]


def test_backoff_a_plain_403_is_not_retried():
    stub, sleeps, bt = _run(_resp(403))
    assert bt.request("GET", "https://x/y", headers={}, params=None, auth=None).status == 403
    assert (stub.calls, sleeps) == (1, [])


def test_backoff_gives_up_after_five_tries_with_an_id_only_error():
    stub, sleeps, bt = _run(*[_resp(500)] * 5)
    with pytest.raises(ConnectorError) as ei:
        bt.request("GET", "https://x/api/y?q=hunter2", headers={}, params=None, auth=None)
    assert stub.calls == 5
    assert sleeps == [1.0, 2.0, 4.0, 8.0]
    assert ei.value.status == 500
    assert "hunter2" not in str(ei.value) and "/api/y" in str(ei.value)


def test_backoff_works_in_zero_real_time():
    import time

    start = time.monotonic()
    _, sleeps, bt = _run(_resp(429, retry_after="300"), _resp(200))
    bt.request("GET", "https://x/y", headers={}, params=None, auth=None)
    assert sleeps == [300.0]
    assert time.monotonic() - start < 1.0


def test_backoff_passes_the_request_through_unchanged():
    seen = []

    class Spy:
        def request(self, method, url, *, headers=None, params=None, auth=None):
            seen.append((method, url, headers, params, auth))
            return _resp(200)

    secret = Secret(_planted())
    with_backoff(Spy(), FixedClock(T0), lambda s: None).request(
        "POST", "https://x/y", headers={"A": "b"}, params={"c": "d"}, auth=secret
    )
    assert seen == [("POST", "https://x/y", {"A": "b"}, {"c": "d"}, secret)]


# --- logging and the no-leak fixture --------------------------------------------------------------


def test_quiet_http_loggers_sets_warning_and_zero_debuglevel():
    for name in ("urllib3", "http.client", "slack_sdk"):
        logging.getLogger(name).setLevel(logging.DEBUG)
    http.client.HTTPConnection.debuglevel = 5
    try:
        quiet_http_loggers()
        for name in ("urllib3", "http.client", "slack_sdk"):
            assert logging.getLogger(name).level == logging.WARNING
        assert http.client.HTTPConnection.debuglevel == 0
    finally:
        http.client.HTTPConnection.debuglevel = 0


def test_the_transports_call_quiet_http_loggers_on_construction(tmp_path):
    http.client.HTTPConnection.debuglevel = 5
    try:
        UrllibTransport(opener=FakeOpener())
        assert http.client.HTTPConnection.debuglevel == 0
        http.client.HTTPConnection.debuglevel = 5
        FixtureTransport(tmp_path)
        assert http.client.HTTPConnection.debuglevel == 0
    finally:
        http.client.HTTPConnection.debuglevel = 0


def test_a_planted_env_token_reaches_no_log_exception_repr_or_record(
    tmp_path, monkeypatch, caplog, capsys, assert_no_leak
):
    token = _planted()
    monkeypatch.setenv("HAKF_TEST_TOKEN", token)
    caplog.set_level(logging.DEBUG)
    secret = read_token("HAKF_TEST_TOKEN")
    caught = []

    # urllib path: success, an HTTP error and a network error, all carrying the token as auth
    opener = FakeOpener(
        FakeResponse(200, {}, b"ok"),
        urllib.error.HTTPError("https://api.example/x", 500, "boom", {}, io.BytesIO(b"e")),
        urllib.error.URLError(f"connection to host failed ({token})"),
    )
    t = UrllibTransport(opener=opener)
    t.request("GET", "https://api.example/x", headers={}, params={"p": "1"}, auth=secret)
    resp = t.request("GET", "https://api.example/x", headers={}, params=None, auth=secret)
    caught.append(resp)
    try:
        t.request("GET", "https://api.example/x", headers={}, params=None, auth=secret)
    except ConnectorError as exc:
        caught.append(exc)
    try:
        t.request(
            "GET", "https://api.example/x", headers={"Authorization": "x"}, auth=secret, params=None
        )
    except ConnectorError as exc:
        caught.append(exc)

    # fixture path with the token as auth
    (tmp_path / "fx").mkdir()
    _write_fixture(tmp_path / "fx", "GET__ping.json", body="pong")
    ft = FixtureTransport(tmp_path / "fx")
    ft.request("GET", "/ping", headers={}, params=None, auth=secret)
    out = tmp_path / "out"
    out.mkdir()
    (out / "calls.json").write_text(json.dumps(ft.calls, default=repr))
    caught += [repr(secret), repr(ft.calls), repr(resp)]

    assert_no_leak(
        out, token, caplog, capsys, exceptions=[c for c in caught if isinstance(c, Exception)]
    )
    for text in (repr(c) for c in caught):
        assert token not in text


# --- round 2: U1 header-illegal secret, U2 hostile Retry-After, R339 cap ---------------------


@pytest.mark.parametrize("bad", ["PART1\nPART2", "PART1\rPART2", "PART1\r\nX-Evil: 1", "\xb2PART1"])
def test_a_header_illegal_secret_raises_an_id_only_error_with_no_leak(
    tmp_path, caplog, capsys, assert_no_leak, bad
):
    """U1: a multi-line or non-latin-1 token must not reach an exception or a traceback."""
    import traceback

    token = "FAKEQ" + bad
    caplog.set_level(logging.DEBUG)
    # The real default opener: http.client itself rejects the header, before any connect.
    t = UrllibTransport(connector_id="demo")
    with pytest.raises(ConnectorError) as ei:
        t.request("GET", "https://127.0.0.1:9/x?q=1", headers={}, params=None, auth=Secret(token))
    exc = ei.value
    assert str(exc) == "demo: /x"
    assert exc.__cause__ is None and exc.__suppress_context__
    rendered = "".join(traceback.format_exception(exc))
    for frag in ("PART1", "PART2", "X-Evil", "FAKEQ"):
        assert frag not in rendered and frag not in repr(exc)
    assert_no_leak(tmp_path, token, caplog, capsys, exceptions=[exc])


def test_a_value_error_from_the_opener_is_converted_without_its_text():
    token = _planted()
    opener = FakeOpener(ValueError(f"Invalid header value b'Bearer {token}'"))
    with pytest.raises(ConnectorError) as ei:
        UrllibTransport(opener=opener).request(
            "GET", "https://api.example/p", headers={}, params=None, auth=Secret(token)
        )
    assert token not in str(ei.value) and ei.value.__cause__ is None
    assert ei.value.__suppress_context__


@pytest.mark.parametrize("junk", ["\xb2", "\u0663", "\xb2\xb2", "1\xb2"])
def test_backoff_non_ascii_digit_retry_after_falls_back_to_exponential(junk):
    """U2: ``"²".isdigit()`` is True but ``float("²")`` raises; it must be unusable, not fatal."""
    _, sleeps, bt = _run(_resp(429, retry_after=junk), _resp(200))
    bt.request("GET", "https://x/y", headers={}, params=None, auth=None)
    assert sleeps == [1.0]


def test_backoff_non_finite_retry_after_falls_back_to_exponential():
    """U2: ``"9" * 400`` converts to inf; it is unusable, so the exponential schedule applies."""
    _, sleeps, bt = _run(_resp(429, retry_after="9" * 400), _resp(200))
    bt.request("GET", "https://x/y", headers={}, params=None, auth=None)
    assert sleeps == [1.0]


def test_backoff_retry_after_above_the_cap_raises_without_sleeping():
    stub, sleeps, bt = _run(_resp(429, retry_after="99999999"), _resp(200))
    with pytest.raises(ConnectorError) as ei:
        bt.request("GET", "https://x/y?secretq=1", headers={}, params=None, auth=None)
    assert sleeps == [] and stub.calls == 1
    assert ei.value.status == 429 and str(ei.value) == "http: /y (status 429)"


def test_backoff_retry_after_one_second_over_the_cap_raises():
    _, sleeps, bt = _run(_resp(429, retry_after="301"), _resp(200))
    with pytest.raises(ConnectorError):
        bt.request("GET", "https://x/y", headers={}, params=None, auth=None)
    assert sleeps == []


def test_backoff_retry_after_at_the_cap_sleeps_the_cap():
    assert http_mod.MAX_RETRY_AFTER_S == 300
    _, sleeps, bt = _run(_resp(429, retry_after="300"), _resp(200))
    bt.request("GET", "https://x/y", headers={}, params=None, auth=None)
    assert sleeps == [300.0]


def test_backoff_http_date_far_in_the_future_raises_without_sleeping():
    when = format_datetime(datetime(9999, 1, 1, tzinfo=timezone.utc), usegmt=True)
    _, sleeps, bt = _run(_resp(403, retry_after=when), _resp(200))
    with pytest.raises(ConnectorError) as ei:
        bt.request("GET", "https://x/y", headers={}, params=None, auth=None)
    assert sleeps == [] and ei.value.status == 403


def test_backoff_http_date_just_over_the_cap_raises_and_at_the_cap_sleeps():
    over = format_datetime(T0 + timedelta(seconds=301), usegmt=True)
    _, sleeps, bt = _run(_resp(429, retry_after=over))
    with pytest.raises(ConnectorError):
        bt.request("GET", "https://x/y", headers={}, params=None, auth=None)
    assert sleeps == []
    at = format_datetime(T0 + timedelta(seconds=300), usegmt=True)
    _, sleeps, bt = _run(_resp(429, retry_after=at), _resp(200))
    bt.request("GET", "https://x/y", headers={}, params=None, auth=None)
    assert sleeps == [300.0]


def test_backoff_negative_retry_after_sleeps_zero():
    """R339: a value of 0 or below sleeps 0 s (``-5`` is not digits-only, so check the contract)."""
    _, sleeps, bt = _run(_resp(429, retry_after="-5"), _resp(200))
    bt.request("GET", "https://x/y", headers={}, params=None, auth=None)
    assert sleeps == [0.0]


def test_backoff_retry_after_zero_sleeps_zero():
    _, sleeps, bt = _run(_resp(429, retry_after="0"), _resp(200))
    bt.request("GET", "https://x/y", headers={}, params=None, auth=None)
    assert sleeps == [0.0]
