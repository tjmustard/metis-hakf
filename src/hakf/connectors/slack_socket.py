"""Slack Socket Mode push: a pure event handler, the ack-after-store listener and the client seam.

``SlackEventHandler.handle`` is a pure function from a Socket Mode envelope to an ``Intent`` (ids
and a kind, never message text) or ``None`` (R314). The listener inserts each intent into the
durable ``slack_inbox`` and only then acks the envelope, so nothing acked is lost on a kill.

The one ``slack_sdk`` import is lazy and the one place the app token is unwrapped is
``build_socket_client`` (R308, R339). The SDK's stdlib built-in client is the only one used: no
``aiohttp`` and no ``websockets`` (R320).
"""

import logging
import re
import sqlite3
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Protocol

from hakf.connectors.base import StateStore
from hakf.connectors.http import quiet_http_loggers
from hakf.connectors.secrets import Secret
from hakf.core.clock import Clock
from hakf.errors import MissingExtra

log = logging.getLogger(__name__)

#: A Slack ``ts`` is ``<epoch seconds>.<sequence>``; it is also an API parameter and a section path.
TS_RE = re.compile(r"^[0-9]{1,12}\.[0-9]{1,9}$")
#: A Socket Mode ``envelope_id`` is a UUID. It is the one remote free-form string stored before the
#: scanner runs, so only this exact shape is stored (a token or a path cannot pass).
ENVELOPE_ID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)
#: Message subtypes that carry a human's own words. Anything else (``channel_join``,
#: ``bot_message``, ``tombstone``, ...) is skipped.
KEPT_SUBTYPES = frozenset({None, "thread_broadcast", "file_share", "me_message"})

NEW, EDIT, DELETE = "new", "edit", "delete"


@dataclass(frozen=True)
class Intent:
    """What the worker must do for one event. Ids only: it never holds message text."""

    envelope_id: str
    kind: str
    channel: str
    ts: str
    thread_ts: str


def _is_ts(value: object) -> bool:
    return isinstance(value, str) and TS_RE.fullmatch(value) is not None


def _is_human(message: Mapping[str, Any]) -> bool:
    return not message.get("bot_id") and message.get("subtype") in KEPT_SUBTYPES


class SlackEventHandler:
    """Event -> intent, for the configured channels only. Pure: no I/O, no clock, no state."""

    def __init__(self, channels: frozenset[str] | set[str] | list[str]) -> None:
        """Bind to the configured channel ids."""
        self._channels = frozenset(channels)

    def handle(self, envelope: Mapping[str, Any]) -> Intent | None:
        """Return the intent for an ``events_api`` envelope, or ``None`` when it is to be ignored.

        A malformed envelope is ignored, never raised and never echoed.
        """
        try:
            return self._handle(envelope)
        except (KeyError, TypeError, AttributeError, ValueError):
            return None

    def _handle(self, envelope: Mapping[str, Any]) -> Intent | None:
        envelope_id = envelope["envelope_id"]
        event = envelope["payload"]["event"]
        if not isinstance(envelope_id, str) or event.get("type") != "message":
            return None
        if ENVELOPE_ID_RE.fullmatch(envelope_id) is None:
            return None
        channel = event.get("channel")
        if channel not in self._channels:
            return None
        subtype = event.get("subtype")
        if subtype == "message_changed":
            message = event["message"]
            kind, ts = EDIT, message["ts"]
            if not _is_human(message):
                return None
            thread_ts = message.get("thread_ts") or ts
        elif subtype == "message_deleted":
            previous = event.get("previous_message") or {}
            kind, ts = DELETE, event["deleted_ts"]
            if previous.get("bot_id") or previous.get("subtype") not in KEPT_SUBTYPES:
                return None
            thread_ts = previous.get("thread_ts") or ts
        else:
            if not _is_human(event):
                return None
            kind, ts = NEW, event["ts"]
            thread_ts = event.get("thread_ts") or ts
        if not (_is_ts(ts) and _is_ts(thread_ts)):
            return None
        return Intent(envelope_id, kind, channel, ts, thread_ts)


#: ``callback(envelope, ack)``: ``envelope`` has ``envelope_id``, ``type`` and ``payload``.
EventCallback = Callable[[Mapping[str, Any], Callable[[], None]], None]


class SocketClient(Protocol):
    """The seam the watcher drives; tests supply a fake, ``build_socket_client`` the real one."""

    def listen(self, callback: EventCallback) -> None:
        """Register the one callback every incoming envelope is passed to."""
        ...

    def connect(self) -> None:
        """Open the connection."""
        ...

    def close(self) -> None:
        """Close the connection and stop the client's threads."""
        ...

    def session_id(self) -> str | None:
        """Return the id of the current connection; it changes on every reconnect."""
        ...


def make_listener(handler: SlackEventHandler, store: StateStore, clock: Clock) -> EventCallback:
    """Return the callback that stores an intent, then acks (R314).

    An ignored event is acked too. When the inbox write fails the envelope is **not** acked, so
    Slack redelivers it; the failure is logged with a fixed text.
    """

    def on_event(envelope: Mapping[str, Any], ack: Callable[[], None]) -> None:
        intent = handler.handle(envelope) if envelope.get("type") == "events_api" else None
        if intent is not None:
            try:
                store.inbox_insert(
                    intent.envelope_id,
                    intent.kind,
                    intent.channel,
                    intent.ts,
                    intent.thread_ts,
                    clock.now().isoformat(),
                )
            except sqlite3.Error:
                log.warning("slack inbox write failed; the envelope is not acked")
                return
        ack()

    return on_event


class _SdkClient:
    """Adapts ``slack_sdk``'s ``SocketModeClient`` to ``SocketClient``."""

    def __init__(self, sdk_client: Any, response_cls: Any) -> None:
        self._client = sdk_client
        self._response_cls = response_cls

    def listen(self, callback: EventCallback) -> None:
        response_cls = self._response_cls

        def listener(client: Any, request: Any) -> None:
            envelope = {
                "envelope_id": request.envelope_id,
                "type": request.type,
                "payload": request.payload,
            }

            def ack() -> None:
                client.send_socket_mode_response(response_cls(envelope_id=request.envelope_id))

            try:
                callback(envelope, ack)
            except Exception:  # noqa: BLE001 - a payload must not reach the SDK's error log
                log.warning("slack event listener failed; the envelope is not acked")

        self._client.socket_mode_request_listeners.append(listener)

    def connect(self) -> None:
        self._client.connect()

    def close(self) -> None:
        self._client.close()

    def session_id(self) -> str | None:
        return self._client.session_id()  # type: ignore[no-any-return]


def _load_sdk() -> tuple[Any, Any]:
    """Import the stdlib built-in Socket Mode client lazily."""
    try:
        from slack_sdk.socket_mode.builtin import SocketModeClient
        from slack_sdk.socket_mode.response import SocketModeResponse
    except ImportError:
        raise MissingExtra("slack") from None
    return SocketModeClient, SocketModeResponse


def build_socket_client(app_token: Secret) -> SocketClient:
    """Build the real Socket Mode client. The only place the app token is unwrapped (R339).

    Raises:
        MissingExtra: ``slack-sdk`` is not installed.
    """
    client_cls, response_cls = _load_sdk()
    quiet_http_loggers()  # before anything can connect: the wss:// URL carries a ticket
    client = client_cls(
        app_token=app_token.reveal(),
        logger=logging.getLogger("slack_sdk.socket_mode"),
        trace_enabled=False,
        all_message_trace_enabled=False,
        ping_pong_trace_enabled=False,
    )
    return _SdkClient(client, response_cls)
