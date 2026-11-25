"""The ``SourceConnector`` ABC and the SQLite state store (R17).

The state store holds cursors, processed chunks, work items and quarantined chunks.
``commit_chunks`` writes them in one ``BEGIN IMMEDIATE`` transaction, so a crash leaves nothing
half-enqueued.
"""

import json
import sqlite3
import threading
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from hakf.connectors.chunking import Chunk
from hakf.connectors.keyed import hmac_sha256_hex, instance_key
from hakf.core.clock import Clock, SystemClock
from hakf.core.models import SourceEnvelope
from hakf.queue.purge_pending import assert_no_purge_pending

STATE_RELPATH = Path("queue") / "state" / "connector_state.sqlite"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS cursors (
    connector_id TEXT NOT NULL,
    key TEXT NOT NULL,
    watermark TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (connector_id, key)
);
CREATE TABLE IF NOT EXISTS processed_chunks (
    chunk_hash TEXT PRIMARY KEY,
    connector_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    first_seen TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS work_items (
    id TEXT PRIMARY KEY,
    chunk_hash TEXT NOT NULL UNIQUE,
    payload TEXT NOT NULL,
    state TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS quarantined_chunks (
    chunk_hash TEXT PRIMARY KEY,
    connector_id TEXT NOT NULL,
    source_id_sha256 TEXT NOT NULL,
    section_path_sha256 TEXT NOT NULL,
    pattern_id TEXT NOT NULL,
    scanner_version INTEGER NOT NULL,
    ts TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS state_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS source_tombstones (
    source_id TEXT PRIMARY KEY,
    connector_id TEXT NOT NULL,
    ts TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS slack_messages (
    channel TEXT NOT NULL,
    ts TEXT NOT NULL,
    thread_ts TEXT NOT NULL,
    content_sha256 TEXT NOT NULL,
    last_seen TEXT NOT NULL,
    PRIMARY KEY (channel, ts)
);
CREATE TABLE IF NOT EXISTS slack_threads (
    channel TEXT NOT NULL,
    thread_ts TEXT NOT NULL,
    latest_reply TEXT,
    reply_count INTEGER NOT NULL DEFAULT 0,
    last_activity TEXT NOT NULL,
    last_fetched TEXT,
    PRIMARY KEY (channel, thread_ts)
);
CREATE TABLE IF NOT EXISTS purged_sources (
    source_id_sha256 TEXT PRIMARY KEY,
    purge_id TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS purged_chunks (
    chunk_hash TEXT PRIMARY KEY,
    purge_id TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS purged_bundles (
    bundle_id TEXT PRIMARY KEY,
    purge_id TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS slack_inbox (
    envelope_id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    channel TEXT NOT NULL,
    ts TEXT NOT NULL,
    thread_ts TEXT NOT NULL,
    received_at TEXT NOT NULL,
    processed_at TEXT
);
"""

#: Run inside ``commit_chunks``' transaction, after its writes and before ``COMMIT``.
InTransaction = Callable[[sqlite3.Connection], None]
_BUSY_TIMEOUT_S = 30.0  # busy_timeout = 30000 ms: a purge may hold the write lock (R303)


@dataclass(frozen=True)
class WorkItem:
    """One Stage A work item: a chunk waiting for Stage B."""

    id: str
    chunk_hash: str
    payload: dict[str, Any]
    state: str
    created_at: str


@dataclass(frozen=True)
class InboxRow:
    """One content-free Slack intent waiting for the worker (R314): ids and a kind, never text."""

    envelope_id: str
    kind: str
    channel: str
    ts: str
    thread_ts: str
    received_at: str


@dataclass(frozen=True)
class Quarantine:
    """One chunk withheld by the secret scanner: keyed hashes and a pattern id, never content.

    ``chunk_hash``, ``source_id_sha256`` and ``section_path_sha256`` are HMAC-SHA256 values under
    the instance key (R338; the column names are kept), never a plain hash.
    """

    chunk_hash: str
    source_id_sha256: str
    section_path_sha256: str
    pattern_id: str
    scanner_version: int


class SourceConnector(ABC):
    """A source of ``SourceEnvelope`` documents."""

    #: Hands Stage A the ``(path, sha256)`` of sources the connector downgraded for want of a
    #: ratification (R14); empty unless a connector does so.
    unratified: list[tuple[str, str]]
    #: Cursors the connector wants moved with this scan (key -> watermark). Stage A commits them in
    #: the same transaction as the chunks, so a failed ingest moves none of them.
    cursor_updates: dict[str, str]
    #: Extra writes Stage A runs inside the commit's transaction (a Slack connector records its
    #: message, thread and tombstone rows and marks inbox rows processed there), or ``None``.
    in_transaction: InTransaction | None

    def __init__(self) -> None:
        """Start with no downgrades, no cursor moves and no extra transaction work recorded."""
        self.unratified = []
        self.cursor_updates = {}
        self.in_transaction = None

    @property
    @abstractmethod
    def connector_id(self) -> str:
        """Stable id that keys this connector's cursors and processed chunks."""

    @abstractmethod
    def scan(self) -> Iterator[SourceEnvelope]:
        """Yield every source document currently visible."""

    def watch(self, stop_event: threading.Event) -> Iterator[SourceEnvelope]:
        """Yield documents as they change until ``stop_event`` is set. Optional."""
        raise NotImplementedError(f"{type(self).__name__} does not support watch mode")


class StateStore:
    """SQLite state at ``<root>/queue/state/connector_state.sqlite`` in WAL mode."""

    def __init__(self, root: Path | str, clock: Clock | None = None) -> None:
        """Open (creating if absent) the database and its tables."""
        self.root = Path(root)
        self.path = self.root / STATE_RELPATH
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._clock = clock or SystemClock()
        # autocommit mode: transactions are explicit BEGIN IMMEDIATE ... COMMIT
        self._db = sqlite3.connect(self.path, timeout=_BUSY_TIMEOUT_S, isolation_level=None)
        self._db.execute(f"PRAGMA busy_timeout={int(_BUSY_TIMEOUT_S * 1000)}")
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.executescript(_SCHEMA)
        self._migrate_keyed_hashes()

    def _migrate_keyed_hashes(self) -> None:
        """Drop pre-R338 quarantine rows once; each ingest re-derives them keyed (R322)."""
        self._db.execute("BEGIN IMMEDIATE")
        try:
            marked = self._db.execute(
                "SELECT 1 FROM state_meta WHERE key = 'keyed_hash'"
            ).fetchone()
            if marked is None:
                self._db.execute("DELETE FROM quarantined_chunks")
                self._db.execute("INSERT INTO state_meta (key, value) VALUES ('keyed_hash', '1')")
            self._db.execute("COMMIT")
        except BaseException:
            if self._db.in_transaction:
                self._db.execute("ROLLBACK")
            raise

    def keyed_rows_exist(self) -> bool:
        """Return True when any row that depends on the instance key exists (R338).

        ``quarantined_chunks``, and any ``purged_*`` table a later slice adds.
        """
        tables = [
            name
            for (name,) in self._db.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
                " AND (name = 'quarantined_chunks' OR name LIKE 'purged\\_%' ESCAPE '\\')"
            )
        ]
        return any(
            self._db.execute(f"SELECT 1 FROM {name} LIMIT 1").fetchone()  # noqa: S608 - own names
            for name in tables
        )

    def close(self) -> None:
        """Close the connection."""
        self._db.close()

    def purged_chunk_check(self) -> Callable[[str], bool]:
        """Return ``is_purged(chunk_hash)`` for the denylist as it stands now (R316, R338).

        The denylist holds keyed hashes, so each lookup keys the chunk hash first. When the
        denylist is empty no key is needed (and none is created). A missing key with rows present
        raises ``MissingInstanceKey`` (a lost key would silently re-admit purged content).
        """
        return _purged_chunk_check(self._db, self.root)

    def has_chunk(self, chunk_hash: str) -> bool:
        """Return True when ``chunk_hash`` is already in ``processed_chunks``."""
        row = self._db.execute(
            "SELECT 1 FROM processed_chunks WHERE chunk_hash = ?", (chunk_hash,)
        ).fetchone()
        return row is not None

    def get_cursor(self, connector_id: str, key: str) -> str | None:
        """Return the stored watermark, or None."""
        row = self._db.execute(
            "SELECT watermark FROM cursors WHERE connector_id = ? AND key = ?",
            (connector_id, key),
        ).fetchone()
        return row[0] if row else None

    def work_items(self, state: str | None = None) -> list[WorkItem]:
        """Return work items, oldest first, optionally filtered by state."""
        sql = "SELECT id, chunk_hash, payload, state, created_at FROM work_items"
        args: tuple[str, ...] = ()
        if state is not None:
            sql += " WHERE state = ?"
            args = (state,)
        rows = self._db.execute(sql + " ORDER BY created_at, id", args).fetchall()
        return [WorkItem(r[0], r[1], json.loads(r[2]), r[3], r[4]) for r in rows]

    def commit_chunks(
        self,
        connector_id: str,
        cursor_key: str,
        watermark: str,
        chunks: Iterable[Chunk],
        fault: Callable[[], None] | None = None,
        quarantined: Iterable[Quarantine] = (),
        extra_cursors: Mapping[str, str] | None = None,
        in_transaction: InTransaction | None = None,
    ) -> list[WorkItem]:
        """Record new chunks, enqueue one work item each and move the cursor, atomically.

        Chunks whose hash is already processed, or whose keyed hash is in ``purged_chunks``, are
        ignored (checked inside the transaction, so concurrent writers cannot both enqueue one).
        Raises ``PurgeInProgress`` while a purge journal exists. ``quarantined`` rows land in the
        same transaction (a rescan of a still-quarantined chunk keeps its first row). ``fault`` is a
        test hook called after every write and before ``COMMIT``. ``extra_cursors`` moves further
        cursors of the same connector in the same transaction; ``in_transaction`` is called with the
        connection after every other write, so its rows commit or roll back with the chunks.

        Returns:
            The work items created by this call.
        """
        now = self._clock.now().isoformat()
        created: list[WorkItem] = []
        self._db.execute("BEGIN IMMEDIATE")
        try:
            assert_no_purge_pending(self.root)  # inside the transaction: a purge cannot slip in
            is_purged = self.purged_chunk_check()
            seen: set[str] = set()
            for chunk in chunks:
                if chunk.chunk_hash in seen or self.has_chunk(chunk.chunk_hash):
                    continue
                if is_purged(chunk.chunk_hash):  # purged content does not come back (R316)
                    continue
                seen.add(chunk.chunk_hash)
                payload = {
                    **chunk.meta,
                    "chunk_hash": chunk.chunk_hash,
                    "source_id": chunk.source_id,
                    "section_path": chunk.section_path,
                    "text": chunk.text,
                }
                item = WorkItem(f"wi:{chunk.chunk_hash}", chunk.chunk_hash, payload, "pending", now)
                self._db.execute(
                    "INSERT INTO processed_chunks (chunk_hash, connector_id, source_id, first_seen)"
                    " VALUES (?, ?, ?, ?)",
                    (chunk.chunk_hash, connector_id, chunk.source_id, now),
                )
                self._db.execute(
                    "INSERT INTO work_items (id, chunk_hash, payload, state, created_at)"
                    " VALUES (?, ?, ?, ?, ?)",
                    (item.id, item.chunk_hash, json.dumps(payload, sort_keys=True), "pending", now),
                )
                created.append(item)
            for q in quarantined:
                self._db.execute(
                    "INSERT OR IGNORE INTO quarantined_chunks (chunk_hash, connector_id,"
                    " source_id_sha256, section_path_sha256, pattern_id, scanner_version, ts)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        q.chunk_hash,
                        connector_id,
                        q.source_id_sha256,
                        q.section_path_sha256,
                        q.pattern_id,
                        q.scanner_version,
                        now,
                    ),
                )
            for key, mark in {cursor_key: watermark, **(extra_cursors or {})}.items():
                self._db.execute(
                    "INSERT INTO cursors (connector_id, key, watermark, updated_at)"
                    " VALUES (?, ?, ?, ?)"
                    " ON CONFLICT (connector_id, key)"
                    " DO UPDATE SET watermark = excluded.watermark,"
                    " updated_at = excluded.updated_at",
                    (connector_id, key, mark, now),
                )
            if in_transaction is not None:
                in_transaction(self._db)
            if fault is not None:
                fault()
            self._db.execute("COMMIT")
        except BaseException:
            if self._db.in_transaction:
                self._db.execute("ROLLBACK")
            raise
        return created

    # -- Slack state (R313, R314) ---------------------------------------------------------------

    def inbox_insert(
        self, envelope_id: str, kind: str, channel: str, ts: str, thread_ts: str, received_at: str
    ) -> None:
        """Durably record one intent before its envelope is acked (R314).

        Opens its own short connection, so the Socket Mode callback thread never shares this
        store's connection. A repeated ``envelope_id`` (Slack redelivery) changes nothing.
        """
        db = sqlite3.connect(self.path, timeout=_BUSY_TIMEOUT_S, isolation_level=None)
        try:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "INSERT INTO slack_inbox (envelope_id, kind, channel, ts, thread_ts, received_at)"
                " VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (envelope_id) DO NOTHING",
                (envelope_id, kind, channel, ts, thread_ts, received_at),
            )
            db.execute("COMMIT")
        finally:
            db.close()

    def inbox_pending(self) -> list[InboxRow]:
        """Return the intents not yet processed, oldest first."""
        rows = self._db.execute(
            "SELECT envelope_id, kind, channel, ts, thread_ts, received_at FROM slack_inbox"
            " WHERE processed_at IS NULL ORDER BY received_at, rowid"
        ).fetchall()
        return [InboxRow(*row) for row in rows]

    def slack_thread_messages(self, channel: str, thread_ts: str) -> dict[str, str]:
        """Return ``ts -> content_sha256`` of the messages recorded for one thread."""
        rows = self._db.execute(
            "SELECT ts, content_sha256 FROM slack_messages WHERE channel = ? AND thread_ts = ?",
            (channel, thread_ts),
        ).fetchall()
        return dict(rows)

    def slack_has_message(self, channel: str, ts: str) -> bool:
        """Return True when ``(channel, ts)`` is a recorded message."""
        return (
            self._db.execute(
                "SELECT 1 FROM slack_messages WHERE channel = ? AND ts = ?", (channel, ts)
            ).fetchone()
            is not None
        )

    def slack_thread_row(self, channel: str, thread_ts: str) -> tuple[str | None, int, str] | None:
        """Return ``(latest_reply, reply_count, last_activity)`` of a tracked thread, or None."""
        return self._db.execute(  # type: ignore[no-any-return]
            "SELECT latest_reply, reply_count, last_activity FROM slack_threads"
            " WHERE channel = ? AND thread_ts = ?",
            (channel, thread_ts),
        ).fetchone()

    def slack_active_threads(self, channel: str, since_ts: str) -> list[str]:
        """Return the tracked threads whose ``last_activity`` is at or after ``since_ts``."""
        rows = self._db.execute(
            "SELECT thread_ts FROM slack_threads WHERE channel = ?"
            " AND CAST(last_activity AS REAL) >= CAST(? AS REAL) ORDER BY thread_ts",
            (channel, since_ts),
        ).fetchall()
        return [r[0] for r in rows]

    def slack_roots_since(self, channel: str, since_ts: str) -> dict[str, str]:
        """Return ``ts -> content_sha256`` of recorded thread roots at or after ``since_ts``."""
        rows = self._db.execute(
            "SELECT ts, content_sha256 FROM slack_messages WHERE channel = ? AND ts = thread_ts"
            " AND CAST(ts AS REAL) >= CAST(? AS REAL)",
            (channel, since_ts),
        ).fetchall()
        return dict(rows)

    def tombstones(self) -> list[tuple[str, str, str]]:
        """Return ``(source_id, connector_id, ts)`` of every tombstone, oldest first."""
        return [
            tuple(r)  # type: ignore[misc]
            for r in self._db.execute(
                "SELECT source_id, connector_id, ts FROM source_tombstones ORDER BY ts, source_id"
            )
        ]


def slack_put_message(
    db: sqlite3.Connection, channel: str, ts: str, thread_ts: str, sha: str, now: str
) -> None:
    """Record (or refresh) one message that passed the scanner. Call inside a transaction."""
    db.execute(
        "INSERT INTO slack_messages (channel, ts, thread_ts, content_sha256, last_seen)"
        " VALUES (?, ?, ?, ?, ?) ON CONFLICT (channel, ts) DO UPDATE SET"
        " thread_ts = excluded.thread_ts, content_sha256 = excluded.content_sha256,"
        " last_seen = excluded.last_seen",
        (channel, ts, thread_ts, sha, now),
    )


def slack_drop_message(db: sqlite3.Connection, channel: str, ts: str) -> None:
    """Forget one message once its tombstone is recorded. Call inside a transaction."""
    db.execute("DELETE FROM slack_messages WHERE channel = ? AND ts = ?", (channel, ts))


def slack_put_thread(
    db: sqlite3.Connection,
    channel: str,
    thread_ts: str,
    latest_reply: str | None,
    reply_count: int,
    last_activity: str,
    fetched: str | None,
) -> None:
    """Track a thread; call inside a transaction.

    ``last_activity`` and ``reply_count`` only grow, and ``fetched`` keeps the previous value when
    None.
    """
    db.execute(
        "INSERT INTO slack_threads (channel, thread_ts, latest_reply, reply_count, last_activity,"
        " last_fetched) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (channel, thread_ts) DO UPDATE SET"
        " latest_reply = CASE WHEN excluded.latest_reply IS NOT NULL AND (latest_reply IS NULL"
        "   OR CAST(excluded.latest_reply AS REAL) >= CAST(latest_reply AS REAL))"
        "   THEN excluded.latest_reply ELSE latest_reply END,"
        " reply_count = MAX(reply_count, excluded.reply_count),"
        " last_activity = CASE WHEN CAST(excluded.last_activity AS REAL)"
        "   >= CAST(last_activity AS REAL) THEN excluded.last_activity ELSE last_activity END,"
        " last_fetched = COALESCE(excluded.last_fetched, last_fetched)",
        (channel, thread_ts, latest_reply, reply_count, last_activity, fetched),
    )


def tombstone_put(db: sqlite3.Connection, source_id: str, connector_id: str, now: str) -> None:
    """Record one tombstone, once. A tombstone never purges anything (D-306)."""
    db.execute(
        "INSERT OR IGNORE INTO source_tombstones (source_id, connector_id, ts) VALUES (?, ?, ?)",
        (source_id, connector_id, now),
    )


def inbox_mark_processed(db: sqlite3.Connection, envelope_ids: Iterable[str], now: str) -> None:
    """Mark intents processed. Call in the transaction that commits their effect."""
    for envelope_id in envelope_ids:
        db.execute(
            "UPDATE slack_inbox SET processed_at = ?"
            " WHERE envelope_id = ? AND processed_at IS NULL",
            (now, envelope_id),
        )


def _purged_chunk_check(db: sqlite3.Connection, root: Path) -> Callable[[str], bool]:
    """Build the keyed ``purged_chunks`` lookup over an open connection."""
    hashes = {r[0] for r in db.execute("SELECT chunk_hash FROM purged_chunks")}
    if not hashes:
        return lambda _chunk_hash: False
    key = instance_key(root, create=False)
    return lambda chunk_hash: hmac_sha256_hex(key, chunk_hash) in hashes


def _read_only(root: Path | str) -> sqlite3.Connection | None:
    path = Path(root) / STATE_RELPATH
    if not path.is_file():
        return None
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=_BUSY_TIMEOUT_S)


def is_bundle_purged(root: Path | str, bundle_id: str) -> bool:
    """Return True when ``purged_bundles`` names ``bundle_id``; no state file means False."""
    db = _read_only(root)
    if db is None:
        return False
    try:
        return (
            db.execute("SELECT 1 FROM purged_bundles WHERE bundle_id = ?", (bundle_id,)).fetchone()
            is not None
        )
    except sqlite3.OperationalError:  # a state file from before the table existed
        return False
    finally:
        db.close()


def purged_chunk_filter(root: Path | str) -> Callable[[str], bool]:
    """Return ``is_purged(chunk_hash)`` read from the state file, or a filter that admits all."""
    db = _read_only(root)
    if db is None:
        return lambda _chunk_hash: False
    try:
        return _purged_chunk_check(db, Path(root))
    except sqlite3.OperationalError:
        return lambda _chunk_hash: False
    finally:
        db.close()
