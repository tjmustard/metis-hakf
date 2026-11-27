"""Socket Mode push: the pure handler, ack-after-store, the watcher and the SDK seam (OPR.0.3.0.6).

No test opens a socket. The watcher runs against a fake client; the ``extras`` tests construct the
real ``slack_sdk`` client without connecting it (``.venv-extras``).
"""

import copy
import json
import logging
import subprocess
import sys
import threading
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from hakf.connectors import slack_socket
from hakf.connectors.base import StateStore
from hakf.connectors.secrets import MissingCredential, Secret
from hakf.connectors.slack import SlackWatcher
from hakf.connectors.slack_socket import (
    Intent,
    SlackEventHandler,
    build_socket_client,
    make_listener,
)
from hakf.errors import MissingExtra
from tests.unit.test_slack import (
    CHAN,
    EPOCH,
    T0,
    Env,
    FakeSlack,
    make_env,
    msg,
    standard_thread,
    ts,
)

EVENTS = json.loads(
    (
        Path(__file__).resolve().parents[1] / "fixtures" / "connectors" / "slack" / "events.json"
    ).read_text(encoding="utf-8")
)
ROOT, R1 = ts(7200), ts(7100)


def handler() -> SlackEventHandler:
    return SlackEventHandler([CHAN])


# --- the pure handler ---------------------------------------------------------------------------


def test_events_become_intents_with_ids_only():
    h = handler()
    assert h.handle(EVENTS["new_root"]) == Intent(
        "1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4b01", "new", CHAN, ROOT, ROOT
    )
    assert h.handle(EVENTS["new_reply"]) == Intent(
        "1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4b02", "new", CHAN, R1, ROOT
    )
    assert h.handle(EVENTS["edit_reply"]) == Intent(
        "1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4b03", "edit", CHAN, R1, ROOT
    )
    assert h.handle(EVENTS["delete_reply"]) == Intent(
        "1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4b04", "delete", CHAN, R1, ROOT
    )


@pytest.mark.parametrize(
    "name", ["join", "bot", "other_channel", "reaction", "malformed", "bad_ts"]
)
def test_other_events_are_ignored(name):
    assert handler().handle(EVENTS[name]) is None


def test_an_intent_carries_no_message_text():
    for name in ("new_root", "new_reply", "edit_reply", "delete_reply"):
        intent = handler().handle(EVENTS[name])
        assert intent is not None
        dumped = repr(intent) + json.dumps(intent.__dict__ if hasattr(intent, "__dict__") else {})
        assert "supplier" not in dumped and "units" not in dumped
        assert set(vars(intent)) == {"envelope_id", "kind", "channel", "ts", "thread_ts"}


def test_the_handler_is_pure(monkeypatch):
    """Same input, same output, no mutation, no I/O: file, socket and clock are all blocked."""
    import builtins
    import socket
    import time

    def refuse(*_a, **_k):
        raise AssertionError("handle() did I/O")

    monkeypatch.setattr(builtins, "open", refuse)
    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(time, "time", refuse)
    monkeypatch.setattr(time, "sleep", refuse)
    for name, envelope in EVENTS.items():
        frozen = copy.deepcopy(envelope)
        first = handler().handle(envelope)
        assert envelope == frozen
        assert handler().handle(envelope) == first, name


@pytest.mark.parametrize(
    "envelope",
    [
        {},
        {"envelope_id": "e", "payload": None},
        {"envelope_id": "e", "payload": {"event": []}},
        {"envelope_id": "e", "payload": {"event": {"type": "message"}}},
        {"envelope_id": 5, "payload": {"event": {"type": "message", "channel": CHAN, "ts": ROOT}}},
        {
            "envelope_id": "e",
            "payload": {"event": {"type": "message", "channel": CHAN, "ts": ROOT, "thread_ts": 7}},
        },
        {
            "envelope_id": "e",
            "payload": {
                "event": {"type": "message", "subtype": "message_changed", "channel": CHAN}
            },
        },
    ],
)
def test_malformed_envelopes_never_raise(envelope):
    assert handler().handle(envelope) is None


# --- ack only after the intent is stored --------------------------------------------------------


class _Store:
    def __init__(self, log: list[str], fail: bool = False) -> None:
        self.log, self.fail = log, fail

    def inbox_insert(self, *args: Any) -> None:
        if self.fail:
            import sqlite3

            raise sqlite3.OperationalError("database is locked")
        self.log.append("store:" + args[0])


def test_an_intent_is_stored_before_the_envelope_is_acked():
    log: list[str] = []
    listener = make_listener(handler(), _Store(log), SimpleNamespace(now=lambda: T0))  # type: ignore[arg-type]
    listener(EVENTS["new_reply"], lambda: log.append("ack"))
    assert log == ["store:1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4b02", "ack"]


@pytest.mark.parametrize("name", ["join", "bot", "other_channel", "reaction", "malformed"])
def test_ignored_events_are_acked_without_a_write(name):
    log: list[str] = []
    listener = make_listener(handler(), _Store(log), SimpleNamespace(now=lambda: T0))  # type: ignore[arg-type]
    listener(EVENTS[name], lambda: log.append("ack"))
    assert log == ["ack"]


@pytest.mark.parametrize(
    "envelope_id",
    [
        "",
        "e",
        "env-new-reply",
        "xoxb-0000000000-FAKEFAKEFAKEFAKE-bot",
        "1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4b02\nextra",
        "1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4b02" + "0" * 40,
        "../../etc/passwd",
    ],
)
def test_an_envelope_id_that_is_not_slacks_id_shape_is_ignored(envelope_id):
    envelope = copy.deepcopy(EVENTS["new_reply"])
    envelope["envelope_id"] = envelope_id
    assert handler().handle(envelope) is None


def test_a_malformed_envelope_id_is_acked_and_never_stored(tmp_path):
    store = StateStore(tmp_path)
    acks: list[int] = []
    listener = make_listener(handler(), store, SimpleNamespace(now=lambda: T0))  # type: ignore[arg-type]
    envelope = copy.deepcopy(EVENTS["new_reply"])
    envelope["envelope_id"] = "env-not-a-uuid"
    listener(envelope, lambda: acks.append(1))
    assert acks == [1] and store.inbox_pending() == []


def test_other_envelope_types_are_acked():
    log: list[str] = []
    listener = make_listener(handler(), _Store(log), SimpleNamespace(now=lambda: T0))  # type: ignore[arg-type]
    listener(
        {"envelope_id": "e", "type": "slash_commands", "payload": {}}, lambda: log.append("ack")
    )
    assert log == ["ack"]


def test_a_failed_write_is_not_acked_so_slack_redelivers(caplog):
    log: list[str] = []
    listener = make_listener(
        handler(),
        _Store(log, fail=True),
        SimpleNamespace(now=lambda: T0),  # type: ignore[arg-type]
    )
    with caplog.at_level(logging.DEBUG):
        listener(EVENTS["new_reply"], lambda: log.append("ack"))
    assert log == []
    assert "agreed" not in caplog.text and "1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4b02" not in caplog.text


def test_a_redelivered_envelope_is_stored_once(tmp_path):
    store = StateStore(tmp_path)
    acks: list[int] = []
    listener = make_listener(handler(), store, SimpleNamespace(now=lambda: T0))  # type: ignore[arg-type]
    for _ in range(3):
        listener(EVENTS["new_reply"], lambda: acks.append(1))
    assert len(acks) == 3 and len(store.inbox_pending()) == 1


# --- the watcher --------------------------------------------------------------------------------


class FakeClient:
    """A ``SocketClient`` whose events and reconnects the test drives."""

    def __init__(self) -> None:
        self.callback: Callable[..., None] | None = None
        self.connected = self.closed = False
        self.session = "s1"
        self.acks: list[str] = []
        self.on_tick: Callable[[], None] = lambda: None
        self.ticks = 0

    def listen(self, callback: Callable[..., None]) -> None:
        self.callback = callback

    def connect(self) -> None:
        self.connected = True

    def close(self) -> None:
        self.closed = True

    def session_id(self) -> str | None:
        self.ticks += 1
        self.on_tick()
        return self.session

    def deliver(self, name: str) -> None:
        assert self.callback is not None
        self.callback(EVENTS[name], lambda: self.acks.append(EVENTS[name]["envelope_id"]))


def run_watcher(
    env: Env, client: FakeClient, until: Callable[[], bool], monkeypatch
) -> SlackWatcher:
    monkeypatch.setenv("HAKF_TEST_SLACK_BOT", "bot-value-not-a-token")
    monkeypatch.setenv("HAKF_TEST_SLACK_APP", "app-value-not-a-token")
    stop = threading.Event()
    seen: list[Secret] = []

    def factory(app: Secret) -> FakeClient:
        seen.append(app)
        return client

    watcher = SlackWatcher(
        env.config,
        factory,
        env.clock,
        stop,
        instance_root=env.root,
        store=env.store,
        transport=env.api,
        poll_interval=0,
        sleeper=lambda _s: None,
    )
    original = client.on_tick

    def tick() -> None:
        original()
        if until() or client.ticks > 50:
            stop.set()

    client.on_tick = tick
    watcher.run()
    assert len(seen) == 1 and repr(seen[0]) == "***"
    return watcher


def history_calls(env: Env) -> int:
    return len([c for c in env.api.calls if c[0] == "conversations.history"])


def test_the_watcher_backfills_on_connect_and_closes_on_stop(tmp_path, monkeypatch):
    env = make_env(tmp_path)
    standard_thread(env)
    client = FakeClient()
    watcher = run_watcher(env, client, lambda: True, monkeypatch)
    assert client.connected and client.closed and watcher.backfills == 1
    assert history_calls(env) == 1 and len(env.work_items()) == 4


def test_a_reconnect_triggers_exactly_one_more_backfill(tmp_path, monkeypatch):
    env = make_env(tmp_path)
    standard_thread(env)
    client = FakeClient()

    def reconnect_once() -> None:
        if client.ticks == 2:
            client.session = "s2"

    client.on_tick = reconnect_once
    watcher = run_watcher(env, client, lambda: client.ticks >= 6, monkeypatch)
    assert watcher.backfills == 2 and history_calls(env) == 2


def test_a_pushed_event_is_stored_acked_then_drained_by_the_running_watcher(tmp_path, monkeypatch):
    env = make_env(tmp_path)
    root, r1, *_ = standard_thread(env)
    client = FakeClient()

    def push_then_stop() -> None:
        if client.ticks == 2:
            env.api.put_thread(
                CHAN,
                [msg(root, "decision: use the blue supplier"), msg(r1, "agreed, order 40 units")],
            )
            client.deliver("new_reply")

    client.on_tick = push_then_stop
    run_watcher(env, client, lambda: client.ticks >= 5 and env.pending() == 0, monkeypatch)
    assert client.acks == ["1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4b02"]
    assert env.pending() == 0
    [row] = env.sql("SELECT kind, channel, ts, thread_ts, processed_at FROM slack_inbox")
    assert row[:4] == ("new", CHAN, R1, ROOT) and row[4] is not None


def test_one_message_by_push_and_by_backfill_is_enqueued_once(tmp_path, monkeypatch):
    env = make_env(tmp_path)
    root, r1, *_ = standard_thread(env)
    client = FakeClient()
    client.on_tick = lambda: client.deliver("new_reply") if client.ticks == 2 else None
    run_watcher(env, client, lambda: client.ticks >= 6, monkeypatch)
    assert len(env.work_items()) == 4 and len(env.sql("SELECT 1 FROM processed_chunks")) == 4


@pytest.mark.parametrize("missing", ["HAKF_TEST_SLACK_APP", "HAKF_TEST_SLACK_BOT"])
def test_a_missing_token_names_the_variable_only(tmp_path, monkeypatch, missing):
    env = make_env(tmp_path)
    monkeypatch.setenv("HAKF_TEST_SLACK_BOT", "bot-value")
    monkeypatch.setenv("HAKF_TEST_SLACK_APP", "app-value")
    monkeypatch.delenv(missing)
    client = FakeClient()
    watcher = SlackWatcher(
        env.config,
        lambda _app: client,
        env.clock,
        threading.Event(),
        instance_root=env.root,
        store=env.store,
        transport=env.api,
    )
    with pytest.raises(MissingCredential) as ei:
        watcher.run()
    assert ei.value.env_name == missing and missing in str(ei.value)
    assert not client.connected and env.api.calls == []


def test_the_default_factory_needs_the_slack_extra(monkeypatch):
    monkeypatch.setitem(sys.modules, "slack_sdk", None)  # an import now fails, extra or not
    monkeypatch.setitem(sys.modules, "slack_sdk.socket_mode", None)
    monkeypatch.setitem(sys.modules, "slack_sdk.socket_mode.builtin", None)
    with pytest.raises(MissingExtra) as ei:
        build_socket_client(Secret("app-value"))
    assert ei.value.extra == "slack"


def test_the_wss_url_and_payloads_never_reach_a_log(tmp_path, monkeypatch, caplog):
    """The watcher silences ``slack_sdk``: a DEBUG line from the SDK is dropped at the logger."""
    env = make_env(tmp_path)
    standard_thread(env)
    client = FakeClient()
    sdk_log = logging.getLogger("slack_sdk.socket_mode.builtin.client")
    wss = "wss://wss-primary.example.invalid/link/?ticket=PLANTED-TICKET&app_id=A0"

    def chatter() -> None:
        sdk_log.debug("Connecting to %s", wss)
        sdk_log.info("payload %s", json.dumps(EVENTS["new_root"]))
        logging.getLogger("urllib3").debug("Authorization: Bearer PLANTED-BEARER")
        logging.getLogger("http.client").debug("header: PLANTED-BEARER")

    client.on_tick = chatter
    with caplog.at_level(logging.DEBUG):
        run_watcher(env, client, lambda: client.ticks >= 3, monkeypatch)
    assert "wss://" not in caplog.text and "PLANTED" not in caplog.text
    assert "blue supplier" not in caplog.text
    assert logging.getLogger("slack_sdk").getEffectiveLevel() >= logging.WARNING


def test_a_planted_token_in_an_event_never_leaks(
    tmp_path, monkeypatch, fake_tokens, caplog, capsys, assert_no_leak
):
    token = fake_tokens["slack_app_token"]
    env = make_env(tmp_path)
    client = FakeClient()
    poisoned = copy.deepcopy(EVENTS["new_reply"])
    poisoned["payload"]["event"]["text"] = f"here {token}"
    malformed = {"envelope_id": "env-bad", "type": "events_api", "payload": {"event": token}}
    # a valid event whose envelope id is a token (the only remote free-form string stored early)
    hostile = copy.deepcopy(EVENTS["new_reply"])
    hostile["envelope_id"] = "x" + token
    bare = copy.deepcopy(EVENTS["new_reply"])
    bare["envelope_id"] = token
    env.api.put_thread(CHAN, [msg(ROOT, "root"), msg(R1, f"here {token}")])

    def deliver() -> None:
        if client.ticks == 2 and client.callback is not None:
            client.callback(poisoned, lambda: None)
            client.callback(malformed, lambda: None)
            client.callback(hostile, lambda: None)
            client.callback(bare, lambda: None)

    client.on_tick = deliver
    with caplog.at_level(logging.DEBUG):
        run_watcher(env, client, lambda: client.ticks >= 5, monkeypatch)
    assert_no_leak(env.root, token, caplog, capsys)


# --- the SDK seam (extras) ----------------------------------------------------------------------

_PROBE = """
import json, sys
import hakf.connectors.slack_socket as m
m._load_sdk()
bad = sorted(x for x in sys.modules if x.split(".")[0] in {forbidden!r})
print(json.dumps(bad))
"""
FORBIDDEN = [
    "aiohttp",
    "httpx",
    "tornado",
    "websockets",
    "websocket",
    "gidgethub.aiohttp",
    "gidgethub.httpx",
    "gidgethub.tornado",
]


@pytest.mark.extras
def test_importing_slack_socket_loads_no_async_or_websocket_library():
    """R320: neither the module nor the SDK client it loads pulls a forbidden library."""
    code = _PROBE.format(forbidden=[f.split(".")[0] for f in FORBIDDEN])
    out = subprocess.run(
        [sys.executable, "-I", "-c", code], check=True, capture_output=True, text=True
    ).stdout
    assert out.strip() == "[]", f"forbidden modules were imported: {out.strip()}"


def test_importing_slack_socket_alone_needs_no_extra():
    out = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            "import sys, hakf.connectors.slack_socket; print('slack_sdk' in sys.modules)",
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert out.strip() == "False"


@pytest.mark.extras
def test_the_real_client_is_built_without_a_socket_and_acks_through_the_sdk(
    monkeypatch, fake_tokens
):
    token = fake_tokens["slack_app_token"]
    client = build_socket_client(Secret(token))
    try:
        sdk = client._client  # type: ignore[attr-defined]
        assert sdk.app_token == token and sdk.is_connected() is False
        assert sdk.trace_enabled is False and sdk.all_message_trace_enabled is False
        assert sdk.logger.name == "slack_sdk.socket_mode"
        sent: list[Any] = []
        monkeypatch.setattr(sdk, "send_socket_mode_response", lambda r: sent.append(r))
        got: list[Any] = []
        client.listen(lambda envelope, ack: (got.append(dict(envelope)), ack()))
        from slack_sdk.socket_mode.request import SocketModeRequest

        request = SocketModeRequest(
            type="events_api", envelope_id="env-1", payload=EVENTS["new_reply"]["payload"]
        )
        [listener] = sdk.socket_mode_request_listeners
        listener(sdk, request)
        assert got[0]["envelope_id"] == "env-1" and got[0]["type"] == "events_api"
        assert got[0]["payload"] == EVENTS["new_reply"]["payload"]
        assert [r.envelope_id for r in sent] == ["env-1"]
        assert client.session_id() is None
    finally:
        client.close()


@pytest.mark.extras
def test_a_listener_failure_is_not_acked_and_logs_no_payload(monkeypatch, fake_tokens, caplog):
    client = build_socket_client(Secret(fake_tokens["slack_app_token"]))
    try:
        sdk = client._client  # type: ignore[attr-defined]
        sent: list[Any] = []
        monkeypatch.setattr(sdk, "send_socket_mode_response", lambda r: sent.append(r))

        def boom(_envelope: Any, _ack: Any) -> None:
            raise RuntimeError("blue supplier")

        client.listen(boom)
        from slack_sdk.socket_mode.request import SocketModeRequest

        request = SocketModeRequest("events_api", "env-2", EVENTS["new_reply"]["payload"])
        with caplog.at_level(logging.DEBUG):
            sdk.socket_mode_request_listeners[0](sdk, request)
        assert sent == [] and "supplier" not in caplog.text and "units" not in caplog.text
    finally:
        client.close()


def test_the_module_refers_to_no_forbidden_library():
    source = Path(slack_socket.__file__).read_text(encoding="utf-8")
    for banned in ("aiohttp", "import websockets", "import websocket", "asyncio"):
        assert banned not in source.replace("``aiohttp``", "").replace("``websockets``", "")
    assert EPOCH > 0 and FakeSlack is not None
