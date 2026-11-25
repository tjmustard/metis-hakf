"""Stage A: scan, chunk, drop what is already processed, enqueue the rest exactly once."""

import hashlib
import json
from collections.abc import Callable
from pathlib import Path

from hakf.connectors.base import Quarantine, SourceConnector, StateStore, WorkItem
from hakf.connectors.chunking import Chunk, chunk_envelope
from hakf.connectors.keyed import (
    MissingInstanceKey,
    hmac_sha256_hex,
    instance_key,
    key_exists,
)
from hakf.connectors.scanner import SCANNER_VERSION, scan
from hakf.core.clock import Clock, SystemClock
from hakf.core.models import GapFlag
from hakf.queue.flags import append_flag, read_flag_ids

CURSOR_KEY = "scan"


def _strings(value: object) -> list[str]:
    """Return every string inside ``value`` (a str, or a list or dict of them)."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for v in value.values() for s in _strings(v)]
    if isinstance(value, (list, tuple)):
        return [s for v in value for s in _strings(v)]
    return []


def _hit_ids(*fields: str) -> list[str]:
    """Return the pattern id of every scanner hit across ``fields``; never any text."""
    return [h.pattern_id for field in fields for h in scan(field)]


_SCOPE_MARKER = "quarantined"


def _safe_scopes(scopes: list[str]) -> list[str]:
    """Return ``scopes`` with any scope the scanner flags replaced by a fixed marker.

    The marker is content-free: nothing derived from the scope's text is stored.
    """
    return [_SCOPE_MARKER if scan(s) else s for s in scopes]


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

    def _check_key(self) -> None:
        """Refuse to run when keyed rows exist but the key is gone or unusable (R338).

        A missing key would otherwise be recreated on the next hit, and every earlier keyed row
        (quarantined or purged content) would stop matching: a silent re-admission.
        """
        if key_exists(self.root):
            instance_key(self.root, create=False)  # validates; raises MissingInstanceKey
        elif self.store.keyed_rows_exist():
            raise MissingInstanceKey

    def ingest(self, connector: SourceConnector) -> list[WorkItem]:
        """Scan ``connector`` and enqueue every chunk not seen before; return the new items."""
        self._check_key()
        is_purged = self.store.purged_chunk_check()  # keyed denylist; empty needs no key (R316)
        envelopes = list(connector.scan())
        downgraded = dict(connector.unratified)  # path -> sha256
        fresh: list[Chunk] = []
        quarantined: list[Quarantine] = []
        secret_sources: dict[str, tuple[list[str], set[str], int]] = {}
        key: bytes | None = None  # created on the first hit, never before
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
            # the source-level fields: a hit here quarantines every chunk of the source
            source_hits = _hit_ids(env.source_id, env.path, *_strings(meta))
            for chunk in chunk_envelope(env):
                hits = source_hits + _hit_ids(chunk.text, chunk.section_path)
                if hits:  # before has_chunk and before anything is written
                    if key is None:
                        key = instance_key(self.root)
                    # Every stored identity hash is keyed, whichever field matched (R338).
                    quarantined.append(
                        Quarantine(
                            hmac_sha256_hex(key, chunk.chunk_hash),
                            hmac_sha256_hex(key, env.source_id),
                            hmac_sha256_hex(key, chunk.section_path),
                            hits[0],
                            SCANNER_VERSION,
                        )
                    )
                    flag_digest = hmac_sha256_hex(key, env.source_id + str(SCANNER_VERSION))[:16]
                    scopes, ids, count = secret_sources.get(
                        flag_digest, (_safe_scopes(env.acl_scopes), set(), 0)
                    )
                    secret_sources[flag_digest] = (scopes, ids | set(hits), count + 1)
                    continue
                if self.store.has_chunk(chunk.chunk_hash) or is_purged(chunk.chunk_hash):
                    continue
                fresh.append(
                    Chunk(chunk.source_id, chunk.section_path, chunk.text, chunk.chunk_hash, meta)
                )
                if env.path in downgraded:
                    flag_sources[env.path] = (env.sha256, env.acl_scopes)
        self._flag_unratified(flag_sources)
        self._flag_secrets(secret_sources)
        watermark = self.clock.now().isoformat()
        return self.store.commit_chunks(
            connector.connector_id,
            CURSOR_KEY,
            watermark,
            fresh,
            fault=self.fault,
            quarantined=quarantined,
            extra_cursors=dict(connector.cursor_updates),
            in_transaction=connector.in_transaction,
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

    def _flag_secrets(self, sources: dict[str, tuple[list[str], set[str], int]]) -> None:
        """Append one content-free ``secret_quarantined`` flag per source, once per scanner version.

        ``sources`` is keyed by the flag digest, ``keyed_sha256(source_id + scanner_version)[:16]``
        (R338). The flag carries the pattern ids and a count; the scopes are the source's own, so
        the flag is visible to whoever may see the source.
        """
        existing = read_flag_ids(self.root)
        for digest, (scopes, pattern_ids, count) in sorted(sources.items()):
            flag_id = f"flag:secret-quarantined:{digest}"
            if flag_id in existing:
                continue
            detail = json.dumps(
                {"count": count, "pattern_ids": sorted(pattern_ids)}, sort_keys=True
            )
            append_flag(
                self.root,
                GapFlag(
                    flag_id=flag_id,
                    ts=self.clock.now(),
                    kind="secret_quarantined",
                    effective_scopes=list(scopes),
                    intent="a chunk matched the secret scanner and was quarantined by hash",
                    detail=detail,
                    graph_revision="unversioned",
                ),
            )
