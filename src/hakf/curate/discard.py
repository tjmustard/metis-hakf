"""A human-only discard record, and the curate lock that serialises the approval path (R206, R207).

Discarding a staged bundle is a *record*, never a deletion (D-207):
``queue/bundles/discarded.jsonl`` gets one line per bundle, and every reader of staged bundles
asks ``is_discarded``. A bundle that carries R4 demotion events can never be discarded, so a
discard cannot launder a trust demotion.

``curate_lock`` is a separate sidecar file under ``graph/.staging``, held with ``flock``. It is
curate's own: the store's private lock is not on the ``HypergraphStore`` ABC and is never touched
here. ``flock`` locks per open file description, so a public entry point takes the lock once and
nothing it calls may take it again.
"""

import fcntl
import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from hakf.connectors.base import is_bundle_purged
from hakf.core.canon import Confirmer, require_human
from hakf.core.clock import Clock, SystemClock
from hakf.core.paths import resolve_inside
from hakf.errors import HakfError
from hakf.queue.purge_pending import assert_no_purge_pending, open_append_locked
from hakf.store.base import BundleNotFound, HypergraphStore
from hakf.store.git_markdown import GitMarkdownStore

__all__ = [
    "DISCARDED_RELPATH",
    "DiscardRefused",
    "curate_lock",
    "discard",
    "is_discarded",
]

DISCARDED_RELPATH = Path("queue") / "bundles" / "discarded.jsonl"
_LOCK_NAME = ".curate.lock"


class DiscardRefused(HakfError):
    """Raised when a bundle may not be discarded."""


@contextmanager
def curate_lock(root: Path | str) -> Iterator[None]:
    """Hold ``graph/.staging/.curate.lock`` exclusively for the ``with`` body."""
    staging = Path(root) / "graph" / ".staging"
    staging.mkdir(parents=True, exist_ok=True)
    fd = os.open(staging / _LOCK_NAME, os.O_WRONLY | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)  # closing releases the lock


def _records(root: Path | str) -> list[dict[str, Any]]:
    path = Path(root) / DISCARDED_RELPATH
    if not path.is_file():
        return []
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def is_discarded(root: Path | str, bundle_id: str) -> bool:
    """Return True when a discard record names ``bundle_id``; a missing log is empty."""
    return any(r.get("bundle_id") == bundle_id for r in _records(root))


def _append(root: Path | str, record: dict[str, Any]) -> None:
    """Append one record as a single line, written with one ``write()`` and fsynced."""
    path = Path(root) / DISCARDED_RELPATH
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    fd = open_append_locked(Path(root), path)  # flock held, inode re-checked, no purge journal
    try:
        os.write(fd, (line + "\n").encode("utf-8"))  # one write per line
        os.fsync(fd)
    finally:
        os.close(fd)


def discard(
    root: Path | str,
    bundle_id: str,
    actor: str,
    confirmer: Confirmer | None,
    reason: str,
    *,
    clock: Clock | None = None,
    store: HypergraphStore | None = None,
) -> bool:
    """Record ``bundle_id`` as discarded on a human's say-so.

    Returns True when a record was written and False when the bundle was already discarded
    (idempotent: no second line).

    Raises:
        CanonViolation: for an ``agent:*`` or non-human actor, a missing or declining confirmer.
        BundleNotFound: when the bundle is not staged.
        DiscardRefused: for a bundle carrying demotion events, or escalations with no reason.
    """
    clock = clock or SystemClock()
    store = store or GitMarkdownStore(root, clock)
    require_human(
        actor, confirmer, f"{actor} discards bundle {bundle_id}: {reason or '(no reason)'}"
    )
    with curate_lock(root):
        assert_no_purge_pending(root)
        if is_bundle_purged(root, bundle_id):
            raise BundleNotFound(bundle_id)  # a purged bundle is, to every reader, not staged
        if bundle_id not in store.list_bundles():
            raise BundleNotFound(bundle_id)
        path = resolve_inside(Path(root) / "graph" / ".staging", bundle_id) / "bundle.json"
        verdicts = json.loads(path.read_text(encoding="utf-8")).get("verdicts", {})
        if verdicts.get("events"):
            raise DiscardRefused(
                f"bundle {bundle_id} carries a demotion: approve it; a demotion cannot be discarded"
            )
        if verdicts.get("escalations") and not reason.strip():
            raise DiscardRefused(f"bundle {bundle_id} carries escalations: a reason is required")
        if is_discarded(root, bundle_id):
            return False
        _append(
            root,
            {
                "bundle_id": bundle_id,
                "actor": actor,
                "ts": clock.now().isoformat(),
                "reason": reason,
            },
        )
        return True
