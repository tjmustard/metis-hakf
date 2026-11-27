"""The Slack connector: a worker for pushed intents and a polling backfill (R313, R314, D-305).

Two paths share one dedup table (``slack_messages``) and one commit path (Stage A):

* **push**: ``slack_socket`` stores a content-free intent in ``slack_inbox`` and acks; ``drain``
  fetches each affected thread through ``conversations.replies`` and commits it;
* **backfill**: ``conversations.history`` over ``cursor - lag_window`` (fully paginated), then
  ``conversations.replies`` for every thread whose parent is in the window or whose
  ``last_activity`` is.

One envelope is one thread (``slack:<team_id>/<channel>/<thread_ts>``); an edit changes a message's
chunk hash, so it becomes a new chunk, and the old chunk stays processed. A deletion is recorded
only from an explicit ``message_deleted`` or from a message missing in a complete, error-free read;
it writes a ``source_tombstones`` row (key ``<thread source id>#<ts>``) and a ``source_tombstoned``
flag, and never purges anything (D-306). More than ``max_inferred_deletions`` inferred in one run
records no tombstone and raises one ``suspicious_mass_deletion`` flag.

The bot token goes only as ``auth=`` to the transport. A message's text is scanned in the parse
step; one that matches is counted, kept out of ``slack_messages`` and quarantined by Stage A (R308).
No exception, log line or flag here carries a message, a token or a URL query.
"""

import hashlib
import json
import logging
import re
import sqlite3
import threading
import time
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, ValidationError

from hakf.connectors.base import (
    SourceConnector,
    StateStore,
    inbox_mark_processed,
    slack_drop_message,
    slack_put_message,
    slack_put_thread,
    tombstone_put,
)
from hakf.connectors.config import SlackChannelConfig, SlackConfig
from hakf.connectors.http import ConnectorError, HttpTransport, quiet_http_loggers, with_backoff
from hakf.connectors.scanner import scan
from hakf.connectors.secrets import Secret, read_token
from hakf.connectors.slack_socket import (
    DELETE,
    KEPT_SUBTYPES,
    TS_RE,
    SlackEventHandler,
    SocketClient,
    make_listener,
)
from hakf.core.clock import Clock, SystemClock
from hakf.core.models import GapFlag, SourceEnvelope
from hakf.curate.stage_a import StageA
from hakf.errors import HakfError
from hakf.queue.flags import append_flag, read_flag_ids

log = logging.getLogger(__name__)

CONNECTOR_ID = "slack"
API_BASE = "https://slack.com/api"
#: A hostile or broken cursor chain stops here instead of looping forever.
MAX_PAGES = 1000
_PAGE_LIMIT = "200"
_HISTORY_CURSOR = "history:{team}/{channel}"
_TOMBSTONE_ID = re.compile(r"^slack:([^/]+)/([^/]+)/([0-9.]+)#([0-9.]+)$")
_ERROR_CODE = re.compile(r"^[a-z_]{1,64}$")
#: Errors that say this thread can never be read: retrying only burns the rate limit.
PERMANENT_ERRORS = frozenset(
    {
        "thread_not_found",
        "message_not_found",
        "channel_not_found",
        "not_in_channel",
        "is_archived",
        "access_denied",
        "no_permission",
    }
)
#: Errors about the token or the app, not the thread: every read fails until the operator fixes
#: them, so the intents wait (a retry count would only throw acked work away).
AUTH_ERRORS = frozenset(
    {
        "invalid_auth",
        "not_authed",
        "token_revoked",
        "token_expired",
        "account_inactive",
        "missing_scope",
        "no_permission_for_app",
    }
)


def thread_source_id(team_id: str, channel: str, thread_ts: str) -> str:
    """Return the envelope's ``source_id`` and ``path`` for one thread."""
    return f"slack:{team_id}/{channel}/{thread_ts}"


def tombstone_key(team_id: str, channel: str, thread_ts: str, ts: str) -> str:
    """Return the ``source_tombstones.source_id`` of one deleted message."""
    return f"{thread_source_id(team_id, channel, thread_ts)}#{ts}"


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()


def _ts_value(ts: str) -> Decimal:
    return Decimal(ts)


def _fmt(value: Decimal) -> str:
    return f"{max(value, Decimal(0)):.6f}"


def _epoch(moment: datetime) -> Decimal:
    return Decimal(int(moment.timestamp() * 1_000_000)) / Decimal(1_000_000)


# -- remote data --------------------------------------------------------------------------------


class _Msg(BaseModel):
    """One message of a page. ``hide_input_in_errors`` keeps its text out of any error."""

    model_config = ConfigDict(extra="ignore", frozen=True, hide_input_in_errors=True)

    ts: str
    user: str | None = None
    text: str | None = None
    subtype: str | None = None
    bot_id: str | None = None
    thread_ts: str | None = None
    reply_count: int = 0
    latest_reply: str | None = None

    @property
    def kept(self) -> bool:
        """A human's own message: no bot, and a subtype that carries their words."""
        return not self.bot_id and self.subtype in KEPT_SUBTYPES


@dataclass
class _Read:
    """What one paginated read returned. ``complete`` is the only licence to infer a deletion."""

    messages: list[_Msg] = field(default_factory=list)
    complete: bool = True
    #: Slack's ``error`` code when it answered ``ok: false`` (a fixed-shape token, never content).
    error: str | None = None


class _SlackApi:
    """``conversations.history`` and ``conversations.replies`` over the HAKF transport."""

    def __init__(self, transport: HttpTransport, token: Secret) -> None:
        self._transport = transport
        self._token = token

    def history(self, channel: str, oldest: str) -> _Read:
        """Read every top-level message since ``oldest`` (inclusive)."""
        params = {"channel": channel, "oldest": oldest, "inclusive": "true", "limit": _PAGE_LIMIT}
        return self._read("conversations.history", params)

    def replies(self, channel: str, thread_ts: str) -> _Read:
        """Read a whole thread: its parent and every reply."""
        read = self._read(
            "conversations.replies", {"channel": channel, "ts": thread_ts, "limit": _PAGE_LIMIT}
        )
        if (
            not read.messages
        ):  # Slack always returns the parent; none means the read told us nothing
            read.complete = False
        return read

    def _read(self, method: str, params: Mapping[str, str]) -> _Read:
        out = _Read()
        cursor: str | None = None
        for _ in range(MAX_PAGES):
            query = dict(params)
            if cursor:
                query["cursor"] = cursor
            try:
                resp = self._transport.request(
                    "GET",
                    f"{API_BASE}/{method}",
                    headers={"accept": "application/json"},
                    params=query,
                    auth=self._token,
                )
            except ConnectorError:  # retry exhaustion or a network failure: ids only
                out.complete = False
                return out
            body = self._json(resp.status, resp.body)
            if body is None or not isinstance(body.get("messages"), list):
                out.complete = False  # an error, ``not_in_channel`` included, or a malformed page
                out.error = self._error_code(resp.status, resp.body)
                return out
            for raw in body["messages"]:
                try:
                    msg = _Msg.model_validate(raw)
                except ValidationError:
                    out.complete = False
                    continue
                if TS_RE.fullmatch(msg.ts) is None:
                    out.complete = False
                    continue
                out.messages.append(msg)
            meta = body.get("response_metadata")
            nxt = meta.get("next_cursor") if isinstance(meta, dict) else None
            if isinstance(nxt, str) and nxt:
                cursor = nxt
                continue
            if body.get("has_more"):
                out.complete = False  # more pages were promised but no cursor was given
            return out
        out.complete = False
        return out

    @staticmethod
    def _error_code(status: int, raw: bytes) -> str | None:
        """Return Slack's ``error`` code from an ``ok: false`` answer, or ``None``."""
        if status != 200:
            return None
        try:
            body = json.loads(raw)
        except ValueError:
            return None
        code = body.get("error") if isinstance(body, dict) and body.get("ok") is False else None
        return code if isinstance(code, str) and _ERROR_CODE.fullmatch(code) else None

    @staticmethod
    def _json(status: int, raw: bytes) -> dict[str, Any] | None:
        if status != 200:
            return None
        try:
            body = json.loads(raw)
        except ValueError:
            return None
        if not isinstance(body, dict) or body.get("ok") is not True:
            return None
        return body


# -- work units ---------------------------------------------------------------------------------


@dataclass
class _Thread:
    """One thread's state for this run: what was read and what the run must record."""

    channel: SlackChannelConfig
    thread_ts: str
    messages: list[_Msg]  # the human messages read, any order
    complete: bool
    fetched: bool = True
    intents: list[str] = field(default_factory=list)
    explicit_deletes: list[str] = field(default_factory=list)
    latest_reply: str | None = None
    reply_count: int = 0

    def activity(self) -> str:
        """Return the newest ts this run knows of in the thread (a Slack ts string)."""
        stamps = [self.thread_ts, *(m.ts for m in self.messages)]
        if self.latest_reply:
            stamps.append(self.latest_reply)
        return max(stamps, key=_ts_value)


class _BatchConnector(SourceConnector):
    """One thread batch handed to Stage A, with the rows to commit beside its chunks."""

    def __init__(
        self,
        envelope: SourceEnvelope | None,
        cursor_updates: dict[str, str],
        in_transaction: Callable[[sqlite3.Connection], None],
    ) -> None:
        super().__init__()
        self._envelope = envelope
        self._initial_cursors = dict(cursor_updates)
        self.in_transaction = in_transaction
        self.cursor_updates = dict(cursor_updates)

    @property
    def connector_id(self) -> str:
        return CONNECTOR_ID

    def scan(self) -> Iterator[SourceEnvelope]:
        self.cursor_updates = dict(self._initial_cursors)
        if self._envelope is not None:
            yield self._envelope


@dataclass
class RunReport:
    """Counts of one run; ids and numbers only."""

    threads: int = 0
    deferred: int = 0
    tombstones: int = 0
    mass_deletion: bool = False
    complete: bool = True
    secret_hits: int = 0
    #: Intents closed without a read: a permanent error, or attempts used up (a count only).
    abandoned: int = 0


class SlackWorker:
    """Reads Slack through the transport and commits through Stage A: ``drain`` and ``backfill``."""

    def __init__(
        self,
        instance_root: Path | str,
        config: SlackConfig,
        store: StateStore,
        transport: HttpTransport,
        token: Secret,
        clock: Clock | None = None,
        *,
        sleeper: Callable[[float], None] = time.sleep,
        max_tries: int = 5,
        max_read_attempts: int = 5,
    ) -> None:
        """Bind to the instance, the config, the state store and a transport.

        Args:
            instance_root: The instance root (flags, state and the graph live under it).
            config: The validated ``slack:`` section.
            store: The state store holding the inbox, the tables and the cursors.
            transport: The HAKF transport; it is wrapped here with ``with_backoff``.
            token: The bot token as a ``Secret``; only the transport unwraps it.
            clock: Time source.
            sleeper: Injected so tests spend no real time.
            max_tries: Attempts per request before the read is incomplete.
            max_read_attempts: Failed drains of a thread read, per intent, before a transient
                error closes the intent unread (this process's life; a permanent error closes it
                at once).
        """
        quiet_http_loggers()
        self.root = Path(instance_root)
        self.config = config
        self.store = store
        self.clock = clock or SystemClock()
        self._api = _SlackApi(
            with_backoff(transport, self.clock, sleeper, max_tries, connector_id=CONNECTOR_ID),
            token,
        )
        self._channels = {c.id: c for c in config.channels}
        #: Messages whose text matched the scanner, over this worker's life: a count only.
        self.secret_hits = 0
        #: Test hook passed to Stage A: runs after the writes and before ``COMMIT``.
        self.fault: Callable[[], None] | None = None
        self._max_read_attempts = max(1, max_read_attempts)
        #: Failed thread reads per pending envelope id, over this worker's life.
        self._read_failures: dict[str, int] = {}

    # -- push: the inbox ------------------------------------------------------------------------

    def drain(self) -> RunReport:
        """Process every pending inbox intent: fetch and commit threads, tombstone deletions.

        An explicit ``delete`` never waits on its thread's read: it is tombstoned on the drain that
        sees it. A ``new``/``edit`` whose read fails closes unread when the error is permanent, and
        after ``max_read_attempts`` failed drains when it is transient; a token or app error leaves
        it pending (see ``AUTH_ERRORS``). A closed intent infers nothing and is counted in
        ``RunReport.abandoned``.
        """
        report = RunReport()
        groups: dict[tuple[str, str], list[Any]] = {}
        for row in self.store.inbox_pending():
            groups.setdefault((row.channel, row.thread_ts), []).append(row)
        works: list[_Thread] = []
        closed: list[str] = []  # intents that need no commit: nothing to read or record
        for (channel_id, thread_ts), rows in groups.items():
            channel = self._channels.get(channel_id)
            if channel is None:  # the channel left the config: nothing to ingest
                closed.extend(r.envelope_id for r in rows)
                continue
            deletes = [r for r in rows if r.kind == DELETE]
            fetch = [r for r in rows if r.kind != DELETE]  # a new or edited message
            work = _Thread(channel, thread_ts, [], complete=False, fetched=False)
            work.intents = [r.envelope_id for r in deletes]
            if fetch:
                read = self._api.replies(channel_id, thread_ts)
                if not read.messages and not read.complete:  # the thread was not read
                    closed.extend(self._unread(fetch, read.error, report))
                else:
                    self._take(work, read)
                    work.fetched = True
                    work.intents.extend(r.envelope_id for r in fetch)
                    for r in fetch:
                        self._read_failures.pop(r.envelope_id, None)
            present = {m.ts for m in work.messages}
            work.explicit_deletes = [
                r.ts
                for r in deletes
                if r.ts not in present and self.store.slack_has_message(channel_id, r.ts)
            ]
            if deletes or work.fetched:
                works.append(work)
        if closed:
            self._mark_processed(closed)
        return self._commit(works, {}, report)

    def _unread(self, rows: list[Any], error: str | None, report: RunReport) -> list[str]:
        """Return the ids of the intents whose thread read failed that must close now.

        The rest stay pending and are counted in ``report.deferred``.
        """
        if error in AUTH_ERRORS:
            report.deferred += 1
            return []
        ids = [r.envelope_id for r in rows]
        if error in PERMANENT_ERRORS:
            gone = ids
        else:
            for envelope_id in ids:
                self._read_failures[envelope_id] = self._read_failures.get(envelope_id, 0) + 1
            gone = [i for i in ids if self._read_failures[i] >= self._max_read_attempts]
        for envelope_id in gone:
            self._read_failures.pop(envelope_id, None)
        report.abandoned += len(gone)
        if len(gone) < len(ids):
            report.deferred += 1
        return gone

    def _mark_processed(self, envelope_ids: list[str]) -> None:
        db = self.store._db  # noqa: SLF001 - the same package's store
        now = self.clock.now().isoformat()
        db.execute("BEGIN IMMEDIATE")
        try:
            inbox_mark_processed(db, envelope_ids, now)
            db.execute("COMMIT")
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise

    # -- backfill -------------------------------------------------------------------------------

    def backfill(self) -> RunReport:
        """Re-read the lag window of every channel and commit what changed (R313)."""
        report = RunReport()
        works: list[_Thread] = []
        cursors: dict[str, str] = {}
        now = _epoch(self.clock.now())
        lag = Decimal(self.config.lag_window_hours * 3600)
        for channel in self.config.channels:
            key = _HISTORY_CURSOR.format(team=self.config.team_id, channel=channel.id)
            stored = self.store.get_cursor(CONNECTOR_ID, key)
            base = _ts_value(stored) if stored and TS_RE.fullmatch(stored) else now
            oldest = _fmt(base - lag)
            history = self._api.history(channel.id, oldest)
            if not history.complete:
                report.complete = False
            works.extend(self._channel_threads(channel, oldest, history, report))
            roots = [m.ts for m in history.messages if m.thread_ts in (None, m.ts)]
            if history.complete and roots:
                cursors[key] = max([*roots, stored or "0"], key=_ts_value)
        return self._commit(works, cursors, report)

    def _channel_threads(
        self, channel: SlackChannelConfig, oldest: str, history: _Read, report: RunReport
    ) -> list[_Thread]:
        in_window: dict[str, _Msg] = {}  # root ts -> the root as history showed it
        to_fetch: dict[str, _Msg | None] = {}
        for msg in history.messages:
            if msg.thread_ts not in (None, msg.ts):  # a broadcast reply: refresh its thread
                to_fetch.setdefault(msg.thread_ts or msg.ts, None)
                continue
            in_window[msg.ts] = msg
            if msg.reply_count > 0 or msg.latest_reply:
                to_fetch[msg.ts] = msg
        for thread_ts in self.store.slack_active_threads(channel.id, oldest):
            if (
                history.complete
                and _ts_value(thread_ts) >= _ts_value(oldest)
                and (thread_ts not in in_window)
            ):
                continue  # a root the window read no longer shows: history is its complete read
            to_fetch.setdefault(thread_ts, None)
        works: list[_Thread] = []
        for thread_ts, root in sorted(to_fetch.items(), key=lambda kv: _ts_value(kv[0])):
            read = self._api.replies(channel.id, thread_ts)
            if not read.complete:
                report.complete = False
            if not read.messages and not read.complete:
                report.deferred += 1
                continue
            work = _Thread(channel, thread_ts, [], read.complete)
            self._take(work, read, root)
            works.append(work)
        for ts, msg in in_window.items():
            if ts in to_fetch:
                continue
            # a root with no replies: history is its complete read
            work = _Thread(channel, ts, [m for m in [msg] if m.kept], history.complete)
            works.append(work)
        if history.complete:
            present = set(in_window)
            for ts in self.store.slack_roots_since(channel.id, oldest):
                if ts not in present and ts not in to_fetch:  # a root that left the window read
                    works.append(_Thread(channel, ts, [], True))
        return works

    def _take(self, work: _Thread, read: _Read, root: _Msg | None = None) -> None:
        work.messages = [m for m in read.messages if m.kept]
        work.complete = read.complete
        parent = next((m for m in read.messages if m.ts == work.thread_ts), root)
        if parent is not None:
            work.latest_reply = parent.latest_reply
            work.reply_count = parent.reply_count
        work.reply_count = max(work.reply_count, max(len(read.messages) - 1, 0))

    # -- commit ---------------------------------------------------------------------------------

    def _inferred(self, work: _Thread) -> list[str]:
        """Return the recorded messages of the thread that a complete read no longer shows."""
        if not (work.fetched and work.complete):
            return []
        known = self.store.slack_thread_messages(work.channel.id, work.thread_ts)
        present = {m.ts for m in work.messages}
        return sorted((ts for ts in known if ts not in present), key=_ts_value)

    def _envelope(self, work: _Thread) -> SourceEnvelope | None:
        messages = sorted(work.messages, key=lambda m: _ts_value(m.ts))
        if not messages:
            return None
        lines = [
            json.dumps(
                {"ts": m.ts, "user": m.user or "", "text": m.text or ""},
                sort_keys=True,
                ensure_ascii=False,
                separators=(",", ":"),
            )
            for m in messages
        ]
        text = "\n".join(lines)
        source_id = thread_source_id(self.config.team_id, work.channel.id, work.thread_ts)
        return SourceEnvelope(
            source_id=source_id,
            source_type="slack",
            acl_scopes=list(work.channel.acl_scopes),
            path=source_id,
            text=text,
            sha256=_sha256(text),
            fetched_at=self.clock.now(),
            domain=work.channel.domain,
        )

    def _commit(
        self, works: list[_Thread], cursors: dict[str, str], report: RunReport
    ) -> RunReport:
        inferred = {id(w): self._inferred(w) for w in works}
        total = sum(len(v) for v in inferred.values())
        report.mass_deletion = total > self.config.max_inferred_deletions
        suspicious: list[tuple[_Thread, str]] = []
        if report.mass_deletion:
            suspicious = [(w, ts) for w in works for ts in inferred[id(w)]]
            inferred = {key: [] for key in inferred}
        batches: list[tuple[_Thread | None, list[str]]] = [(w, inferred[id(w)]) for w in works]
        if not batches:
            batches = [(None, [])]  # one empty ingest still moves the cursors
        for index, (work, gone) in enumerate(batches):
            last = index == len(batches) - 1
            now = self.clock.now().isoformat()
            envelope = self._envelope(work) if work is not None else None
            hits = 0
            if work is not None:
                hits = sum(1 for m in work.messages if scan(m.text or ""))
                self.secret_hits += hits
                report.secret_hits += hits
                report.threads += 1
            connector = _BatchConnector(
                envelope,
                cursors if last else {},
                lambda db, w=work, g=gone, n=now: self._write(db, w, g, n),
            )
            StageA(self.root, self.store, self.clock, self.fault).ingest(connector)
            if work is not None:
                report.tombstones += len(gone) + len(work.explicit_deletes)
        self._raise_flags(suspicious)
        return report

    def _write(
        self, db: sqlite3.Connection, work: _Thread | None, gone: list[str], now: str
    ) -> None:
        """The rows committed in the same transaction as the thread's chunks."""
        if work is None:
            return
        channel = work.channel.id
        for msg in work.messages:
            if not scan(msg.text or ""):  # a matching message is never hashed or recorded
                slack_put_message(db, channel, msg.ts, work.thread_ts, _sha256(msg.text or ""), now)
        if work.fetched:
            slack_put_thread(
                db,
                channel,
                work.thread_ts,
                work.latest_reply,
                work.reply_count,
                work.activity(),
                now,
            )
        for ts in [*work.explicit_deletes, *gone]:
            tombstone_put(
                db,
                tombstone_key(self.config.team_id, channel, work.thread_ts, ts),
                CONNECTOR_ID,
                now,
            )
            slack_drop_message(db, channel, ts)
        inbox_mark_processed(db, work.intents, now)

    # -- flags ----------------------------------------------------------------------------------

    def _raise_flags(self, suspicious: list[tuple[_Thread, str]]) -> None:
        """Flag each tombstone that lacks a ``source_tombstoned`` flag, then raise the cap flag.

        Derived from ``source_tombstones``, so a kill between the commit and the flag is repaired
        by the next run.
        """
        existing = read_flag_ids(self.root)
        nodes = _NodeIndex(self.root, self.clock)
        for source_id, connector_id, _ts in self.store.tombstones():
            if connector_id != CONNECTOR_ID:
                continue
            flag_id = "flag:source-tombstoned:" + _sha256(source_id)[:16]
            parsed = _TOMBSTONE_ID.fullmatch(source_id)
            if flag_id in existing or parsed is None:
                continue
            team, channel_id, thread_ts, ts = parsed.groups()
            channel = self._channels.get(channel_id)
            if team != self.config.team_id or channel is None:
                continue
            thread_id = thread_source_id(team, channel_id, thread_ts)
            append_flag(
                self.root,
                GapFlag(
                    flag_id=flag_id,
                    ts=self.clock.now(),
                    kind="source_tombstoned",
                    effective_scopes=list(channel.acl_scopes),
                    intent="a Slack message was deleted at its source; review the nodes citing it",
                    node_refs=nodes.citing(thread_id, f"msg {ts}"),
                    detail=json.dumps({"source_id": thread_id, "ts": ts}, sort_keys=True),
                    graph_revision=nodes.revision,
                ),
            )
        if suspicious:
            self._raise_mass_deletion(suspicious)

    def _raise_mass_deletion(self, suspicious: list[tuple[_Thread, str]]) -> None:
        gone = sorted(f"{w.channel.id}/{ts}" for w, ts in suspicious)
        digest = _sha256("\n".join(gone))[:16]
        flag_id = f"flag:suspicious-mass-deletion:{digest}"
        if flag_id in read_flag_ids(self.root):
            return
        scopes = sorted({s for w, _ in suspicious for s in w.channel.acl_scopes})
        append_flag(
            self.root,
            GapFlag(
                flag_id=flag_id,
                ts=self.clock.now(),
                kind="suspicious_mass_deletion",
                effective_scopes=scopes or ["instance"],
                intent="many Slack messages look deleted in one run; no tombstone was recorded",
                detail=json.dumps(
                    {
                        "inferred": len(gone),
                        "max_inferred_deletions": self.config.max_inferred_deletions,
                    },
                    sort_keys=True,
                ),
                graph_revision="unversioned",
            ),
        )


class _NodeIndex:
    """The current nodes of the published snapshot, looked up by what they cite."""

    def __init__(self, root: Path, clock: Clock) -> None:
        self.revision = "unversioned"
        self._nodes: list[Any] = []
        try:
            from hakf.core.nodefile import load_node
            from hakf.store.git_markdown import GitMarkdownStore

            ref = GitMarkdownStore(root, clock).current()
            now = clock.now()
            self.revision = str(ref.revision)
            for path in sorted((ref.path / "nodes").glob("*.md")):
                node = load_node(path)
                if node.valid_to is None or now < node.valid_to:
                    self._nodes.append(node)
        except (HakfError, OSError, ValueError, KeyError):
            self._nodes = []  # no published graph yet: nothing cites anything

    def citing(self, source_id: str, section_path: str) -> list[str]:
        """Return the ids of the current nodes whose provenance cites this source and section."""
        return sorted(
            {
                node.id
                for node in self._nodes
                if any(
                    p.source_id == source_id and p.section_path == section_path
                    for p in node.provenance
                )
            }
        )


# =================================================================================================
# the watcher
# =================================================================================================

ClientFactory = Callable[[Secret], SocketClient]


class SlackWatcher:
    """Connects, backfills on connect and on every reconnect, and drains the inbox until stopped."""

    def __init__(
        self,
        config: SlackConfig,
        client_factory: ClientFactory,
        clock: Clock,
        stop_event: threading.Event,
        *,
        instance_root: Path | str,
        store: StateStore,
        transport: HttpTransport,
        poll_interval: float = 1.0,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        """Bind the watcher; nothing is read or opened until ``run``.

        Args:
            config: The validated ``slack:`` section.
            client_factory: ``Secret -> SocketClient`` (``build_socket_client`` in production).
            clock: Time source.
            stop_event: Set to stop ``run``; the client is closed on the way out.
            instance_root: The instance root.
            store: The state store.
            transport: The HAKF transport for the Web API reads.
            poll_interval: Seconds between inbox and reconnect checks.
            sleeper: Passed to the worker's backoff.
        """
        self.config = config
        self._factory = client_factory
        self.clock = clock
        self.stop_event = stop_event
        self.instance_root = instance_root
        self.store = store
        self._transport = transport
        self._poll = poll_interval
        self._sleeper = sleeper
        self.backfills = 0
        self.worker: SlackWorker | None = None

    def run(self) -> None:
        """Run until ``stop_event`` is set.

        Raises:
            MissingCredential: a token variable is unset (its name only).
            MissingExtra: ``slack-sdk`` is not installed and the default factory is used.
        """
        quiet_http_loggers()
        bot = read_token(self.config.token_env)
        app = read_token(self.config.app_token_env)
        client = self._factory(app)
        try:
            handler = SlackEventHandler([c.id for c in self.config.channels])
            client.listen(make_listener(handler, self.store, self.clock))
            self.worker = SlackWorker(
                self.instance_root,
                self.config,
                self.store,
                self._transport,
                bot,
                self.clock,
                sleeper=self._sleeper,
            )
            client.connect()
            session = client.session_id()
            self._cycle()
            while not self.stop_event.wait(self._poll):
                current = client.session_id()
                if current != session:  # a reconnect: whatever was missed is in the window
                    session = current
                    self._cycle()
                else:
                    self.worker.drain()
        finally:
            client.close()

    def _cycle(self) -> None:
        assert self.worker is not None
        self.worker.backfill()
        self.backfills += 1
        self.worker.drain()


__all__ = [
    "CONNECTOR_ID",
    "RunReport",
    "SlackWatcher",
    "SlackWorker",
    "thread_source_id",
    "tombstone_key",
]
