"""Stage A: scan, chunk, drop what is already processed, enqueue the rest exactly once."""

import hashlib
from collections.abc import Callable
from pathlib import Path

from hakf.connectors.base import SourceConnector, StateStore, WorkItem
from hakf.connectors.chunking import Chunk, chunk_source
from hakf.core.clock import Clock, SystemClock
from hakf.core.models import GapFlag
from hakf.queue.flags import append_flag, read_flag_ids

CURSOR_KEY = "scan"


class StageA:
    """Turns a connector's documents into pending work items."""

    def __init__(
        self,
        root: Path | str,
        store: StateStore | None = None,
        clock: Clock | None = None,
        fault: Callable[[], None] | None = None,
    ) -> None:
        """Bind to an instance root.

        Args:
            root: The instance root (flags and state live under it).
            store: The state store; opened under ``root`` when omitted.
            clock: Time source for the watermark and flags.
            fault: Test hook run after the writes and before ``COMMIT``.
        """
        self.root = Path(root)
        self.clock = clock or SystemClock()
        self.store = store or StateStore(self.root, self.clock)
        self.fault = fault

    def ingest(self, connector: SourceConnector) -> list[WorkItem]:
        """Scan ``connector`` and enqueue every chunk not seen before; return the new items."""
        envelopes = list(connector.scan())
        downgraded = dict(connector.unratified)  # path -> sha256
        fresh: list[Chunk] = []
        flag_sources: dict[str, tuple[str, list[str]]] = {}
        for env in envelopes:
            meta = {
                "source_type": env.source_type,
                "acl_scopes": env.acl_scopes,
                "path": env.path,
                "source_sha256": env.sha256,
            }
            if env.domain is not None:  # an unset domain leaves the meta, and every hash, as is
                meta["domain"] = env.domain
            for chunk in chunk_source(env.source_id, env.path, env.text):
                if self.store.has_chunk(chunk.chunk_hash):
                    continue
                fresh.append(
                    Chunk(chunk.source_id, chunk.section_path, chunk.text, chunk.chunk_hash, meta)
                )
                if env.path in downgraded:
                    flag_sources[env.path] = (env.sha256, env.acl_scopes)
        self._flag_unratified(flag_sources)
        watermark = self.clock.now().isoformat()
        return self.store.commit_chunks(
            connector.connector_id, CURSOR_KEY, watermark, fresh, fault=self.fault
        )

    def _flag_unratified(self, sources: dict[str, tuple[str, list[str]]]) -> None:
        """Append one ``ratification_missing`` flag per downgraded source, once per sha256."""
        existing = read_flag_ids(self.root)
        for path, (sha, scopes) in sorted(sources.items()):
            flag_id = "flag:ratification-missing:" + hashlib.sha256(sha.encode()).hexdigest()[:16]
            if flag_id in existing:
                continue
            append_flag(
                self.root,
                GapFlag(
                    flag_id=flag_id,
                    ts=self.clock.now(),
                    kind="ratification_missing",
                    effective_scopes=scopes,
                    intent="ratify this decision_record source or leave it as doc",
                    detail=f"{path} (sha256 {sha}) ingested as doc: no source ratification",
                    graph_revision="unversioned",
                ),
            )
