"""The ``SourceConnector`` ABC and the SQLite state store (R17).

The state store holds cursors, processed chunks, work items and quarantined chunks.
``commit_chunks`` writes them in one ``BEGIN IMMEDIATE`` transaction, so a crash leaves nothing
half-enqueued.
"""

import json
import sqlite3
import threading
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from hakf.connectors.chunking import Chunk
from hakf.core.clock import Clock, SystemClock
from hakf.core.models import SourceEnvelope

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
"""


@dataclass(frozen=True)
class WorkItem:
    """One Stage A work item: a chunk waiting for Stage B."""

    id: str
    chunk_hash: str
    payload: dict[str, Any]
    state: str
    created_at: str


@dataclass(frozen=True)
class Quarantine:
    """One chunk withheld by the secret scanner: hashes and a pattern id, never content."""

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

    def __init__(self) -> None:
        """Start with no downgrades recorded."""
        self.unratified = []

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
        self.path = Path(root) / STATE_RELPATH
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._clock = clock or SystemClock()
        # autocommit mode: transactions are explicit BEGIN IMMEDIATE ... COMMIT
        self._db = sqlite3.connect(self.path, isolation_level=None)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.executescript(_SCHEMA)

    def close(self) -> None:
        """Close the connection."""
        self._db.close()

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
    ) -> list[WorkItem]:
        """Record new chunks, enqueue one work item each and move the cursor, atomically.

        Chunks whose hash is already processed are ignored (checked inside the transaction, so
        concurrent writers cannot both enqueue one). ``quarantined`` rows land in the same
        transaction (a rescan of a still-quarantined chunk keeps its first row). ``fault`` is a
        test hook called after every write and before ``COMMIT``.

        Returns:
            The work items created by this call.
        """
        now = self._clock.now().isoformat()
        created: list[WorkItem] = []
        self._db.execute("BEGIN IMMEDIATE")
        try:
            seen: set[str] = set()
            for chunk in chunks:
                if chunk.chunk_hash in seen or self.has_chunk(chunk.chunk_hash):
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
            self._db.execute(
                "INSERT INTO cursors (connector_id, key, watermark, updated_at) VALUES (?, ?, ?, ?)"
                " ON CONFLICT (connector_id, key)"
                " DO UPDATE SET watermark = excluded.watermark, updated_at = excluded.updated_at",
                (connector_id, cursor_key, watermark, now),
            )
            if fault is not None:
                fault()
            self._db.execute("COMMIT")
        except BaseException:
            if self._db.in_transaction:
                self._db.execute("ROLLBACK")
            raise
        return created
