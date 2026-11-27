"""``hakf purge``: the human-only, journalled, resumable erasure verb (D-302, R301-R306, R338).

``Purgeable`` is a separate Protocol that ``GitMarkdownStore`` implements through concrete methods;
the ``HypergraphStore`` ABC and the protocols frozen at v0.1.0 do not change (H6).

The plan is content-free: every node id is shown as ``node:<domain>:redacted-<keyed sha8>`` (a node
id can be derived from the content being erased, RT-305), the target and every identity hash are
keyed under the instance key (R338), and nothing the plan or the journal holds is a node's text, a
match or the target in clear. ``apply`` then runs, under every lock a writer takes, one idempotent
step at a time, each marked in a journal that makes a crashed purge resumable (R301)::

    journal -> new revision -> older snapshots -> bundles -> logs -> SQLite tx -> scrub
            -> advisory flags -> tombstone -> journal removed

The journal carries keyed hashes only, so a resume matches files by keyed id and never needs the
target in clear.
"""

import fcntl
import hashlib
import hmac
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
from collections.abc import Callable, Iterable, Mapping
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

import yaml

from hakf.confirm import NOT_INTERACTIVE, NotInteractive
from hakf.connectors.base import STATE_RELPATH, StateStore
from hakf.connectors.keyed import (
    MissingInstanceKey,
    hmac_sha256_hex,
    instance_key,
    key_exists,
)
from hakf.connectors.scanner import scan
from hakf.core.clock import Clock
from hakf.core.compiler import dumps_compiled
from hakf.core.ids import domain_of, is_node_id, parse_version_ref, unslug
from hakf.core.models import GapFlag
from hakf.core.nodefile import load_node
from hakf.curate.discard import DISCARDED_RELPATH, curate_lock
from hakf.errors import HakfError
from hakf.queue.flags import FLAGS_RELPATH
from hakf.queue.purge_pending import PURGE_PENDING_RELPATH, pending_purges
from hakf.queue.resolutions import RESOLUTIONS_RELPATH

if TYPE_CHECKING:
    from hakf.store.git_markdown import GitMarkdownStore

__all__ = [
    "AGENT_ENV_VARS",
    "FAULT_POINTS",
    "LIMITS",
    "MAX_REASON_CHARS",
    "PURGES_RELPATH",
    "PurgeError",
    "PurgeFailed",
    "PurgePlan",
    "PurgeRefused",
    "PurgeResult",
    "Purgeable",
    "apply_purge",
    "compute_plan",
    "tty_confirm",
]

KINDS = ("source", "node")
PURGES_RELPATH = Path("queue") / "purges.jsonl"
MAX_REASON_CHARS = 200
#: Set by an agent harness: a purge never runs under one (R328).
AGENT_ENV_VARS = ("OPENRIG_SESSION_NAME", "CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")
#: The named crash points of §5.4, in the order they are reached.
FAULT_POINTS = (
    "after-journal",
    "after-new-revision",
    "mid-snapshot",
    "after-bundles",
    "after-jsonl",
    "after-sqlite-tx",
    "before-scrub",
    "before-tombstone",
    "before-journal-remove",
)
#: The reason text a scrubbed trust-ledger row carries, followed by the purge id (R306, R342).
_SCRUBBED = "purged:"
#: Printed after every apply (D-302 step 9, US-334, R328, R329).
LIMITS = (
    "A TTY confirmation is not proof that a human typed it; only the absence of an agent"
    " harness in the environment is checked.",
    "The hashes in the plan, journal, tombstone and denylist are pseudonymous keyed hashes: they"
    " hide the target from anyone without the instance key, not from the key's holder.",
    "A purge also scrubs the reason text of old trust-ledger approvals it cannot attribute to a"
    " retained revision (their bundle was pruned); counters and HITL/HOTL state are unchanged.",
    "HAKF cannot reach copies outside the instance root: backups, clones, exports, git history"
    " and anything an agent already read are not changed.",
)


class PurgeError(HakfError):
    """Base class for purge failures."""


class PurgeRefused(PurgeError):
    """A gate refused. Nothing was written. The message names no target and no content."""


class PurgeFailed(PurgeError):
    """A step's postcondition failed; the journal stays and a rerun retries."""


@dataclass(frozen=True)
class PurgePlan:
    """The content-free plan and its sha (``plan_sha256`` = sha256 of its canonical JSON)."""

    data: dict[str, Any]
    sha256: str

    @property
    def purge_id(self) -> str:
        """The first 16 hex of the plan sha: the journal's and the tombstone's id."""
        return self.sha256[:16]

    def render(self) -> str:
        """Return the plan as indented JSON, then its sha, for the terminal."""
        body = json.dumps(self.data, indent=2, sort_keys=True, ensure_ascii=False)
        return f"{body}\nplan_sha256: {self.sha256}"


@dataclass(frozen=True)
class PurgeResult:
    """What ``apply`` did."""

    purge_id: str
    revision_before: int
    revision_after: int
    resumed: bool
    counts: dict[str, int]
    git_tracked_paths: list[str]
    limits: tuple[str, ...] = LIMITS


#: ``confirm(summary, expected)``: show ``summary``; True only when the human types ``expected``.
PlanConfirmer = Callable[[str, str], bool]
FaultHook = Callable[[str], None]


@runtime_checkable
class Purgeable(Protocol):
    """A store that can erase content. Not part of ``HypergraphStore`` (H6)."""

    def plan(self, kind: str, target: str) -> PurgePlan:
        """Compute the content-free plan for ``kind`` (``source`` or ``node``) and ``target``."""
        ...

    def apply(
        self,
        kind: str,
        target: str,
        plan_sha: str,
        *,
        actor: str,
        reason: str = "",
        confirm: PlanConfirmer | None = None,
        env: Mapping[str, str] | None = None,
        fault: FaultHook | None = None,
    ) -> PurgeResult:
        """Run (or resume) the plan with this sha, behind the human gate."""
        ...


def tty_confirm(summary: str, expected: str) -> bool:
    """Show ``summary`` on ``/dev/tty`` and return True when the person types ``expected`` back.

    Raises:
        NotInteractive: when ``/dev/tty`` cannot be opened (a headless or detached caller).
        OSError: when the opened terminal fails to write or read (a hangup).
        UnicodeDecodeError: when the answer is not UTF-8.
    """
    try:
        fd = os.open("/dev/tty", os.O_RDWR | os.O_NOCTTY)
    except OSError:
        raise NotInteractive(NOT_INTERACTIVE) from None
    # getpass's layout: a tty is not seekable, so text-mode "r+" cannot open it (D30-0001).
    try:
        raw = io.FileIO(fd, "w+")  # owns fd from here on
    except BaseException:
        os.close(fd)
        raise
    try:
        stream = io.TextIOWrapper(raw, encoding="utf-8", errors="strict")
    except BaseException:
        raw.close()
        raise
    try:
        print(summary, file=stream)
        stream.write("Type the first 12 characters of the plan sha to apply it: ")
        stream.flush()  # the prompt has no newline: show it before reading
        answer = stream.readline().strip().lower()
    except BaseException:
        try:
            stream.close()
        except OSError:
            pass  # a flush error on close must not replace the error in flight
        raw.close()
        raise
    try:
        stream.close()
    finally:
        raw.close()
    return hmac.compare_digest(answer.encode(), expected.encode())


# -- keyed matching -------------------------------------------------------------------------


class _Matcher:
    """Answers "is this node id a purge target?" from keyed hashes, never from the id."""

    def __init__(self, key: bytes, node_keys: Iterable[str]) -> None:
        self._key = key
        self._keys = set(node_keys)
        self._memo: dict[str, bool] = {}

    def __call__(self, node_id: str) -> bool:
        hit = self._memo.get(node_id)
        if hit is None:
            hit = self._memo[node_id] = hmac_sha256_hex(self._key, node_id) in self._keys
        return hit


def _node_id_of(path: Path) -> str:
    """Return the logical id of a node file named ``<slug>@v<n>.md``."""
    return unslug(path.name.removesuffix(".md").rsplit("@v", 1)[0])


def _ref_id(ref: str) -> str:
    """Return the node id of ``<id>@v<n>`` or a bare id; a malformed ref is returned as it is."""
    try:
        return parse_version_ref(ref)[0]
    except ValueError:
        return ref


def _endpoint_id(endpoint: Mapping[str, Any]) -> str:
    return str(endpoint["node_id"]) if "node_id" in endpoint else _ref_id(endpoint["node_ref"])


def _redact(key: bytes, node_id: str) -> str:
    """Return ``node:<domain>:redacted-<sha8>`` (keyed): the only form a node id is shown in."""
    try:
        domain = domain_of(node_id)
    except ValueError:
        domain = "invalid"
    return f"node:{domain}:redacted-{hmac_sha256_hex(key, node_id)[:8]}"


def _canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _mentions(text: str, needles: Iterable[str]) -> bool:
    """Return True when ``text`` names one of ``needles`` as a whole token (not as a substring)."""
    parts = [re.escape(n) for n in needles if n]
    if not parts:
        return False
    return (
        re.search(r"(?<![A-Za-z0-9:_-])(?:" + "|".join(parts) + r")(?![A-Za-z0-9:_-])", text)
        is not None
    )


def _lines(path: Path) -> list[str]:
    if not path.is_file():
        return []
    return [x for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


# -- the state store, read-only (a plan writes nothing) ----------------------------------------


def _ro(root: Path) -> sqlite3.Connection | None:
    path = root / STATE_RELPATH
    if not path.is_file():
        return None
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=30.0)


def _keyed_rows_exist_ro(root: Path) -> bool:
    db = _ro(root)
    if db is None:
        return False
    try:
        names = [
            n
            for (n,) in db.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
                " AND (name = 'quarantined_chunks' OR name LIKE 'purged\\_%' ESCAPE '\\')"
            )
        ]
        return any(db.execute(f"SELECT 1 FROM {n} LIMIT 1").fetchone() for n in names)  # noqa: S608
    finally:
        db.close()


def _key(root: Path) -> bytes:
    """Return the instance key, creating it on first use unless keyed rows would be orphaned."""
    if key_exists(root):
        return instance_key(root, create=False)
    if _keyed_rows_exist_ro(root):
        raise MissingInstanceKey
    return instance_key(root)


def _chunk_rows(root: Path, source_ids: set[str]) -> dict[str, dict[str, Any] | None]:
    """Map each chunk hash processed for ``source_ids`` to its work-item payload (None: no item)."""
    db = _ro(root)
    if db is None or not source_ids:
        return {}
    try:
        rows: dict[str, dict[str, Any] | None] = {}
        for sid in sorted(source_ids):
            for (digest,) in db.execute(
                "SELECT chunk_hash FROM processed_chunks WHERE source_id = ?", (sid,)
            ):
                rows[digest] = None
        hashes = sorted(rows)
        for i in range(0, len(hashes), 500):
            part = hashes[i : i + 500]
            marks = ",".join("?" * len(part))
            for digest, payload in db.execute(
                f"SELECT chunk_hash, payload FROM work_items WHERE chunk_hash IN ({marks})",  # noqa: S608
                part,
            ):
                rows[digest] = json.loads(payload)
        return rows
    except sqlite3.OperationalError:
        return {}
    finally:
        db.close()


def _chunk_scope(root: Path, scope: "_Scope", provenance: list[Any]) -> None:
    """Decide which chunk rows go (R341): a source purge all of them, a node purge its own only."""
    rows = _chunk_rows(root, scope.source_ids)
    if scope.kind == "source":
        scope.chunk_hashes = sorted(rows)
        scope.work_items = sum(1 for payload in rows.values() if payload is not None)
        return
    matched: set[str] = set()
    for entry in provenance:
        pair = [
            h
            for h, p in rows.items()
            if p is not None
            and p.get("source_id") == entry.source_id
            and p.get("section_path") == entry.section_path
        ]
        if len(pair) > 1:  # narrow by the quote; keep the wider set when nothing contains it
            narrow = [
                h for h in pair if entry.quote_snippet in str((rows[h] or {}).get("text", ""))
            ]
            pair = narrow or pair
        matched.update(pair)
    scope.chunk_hashes = sorted(matched)
    scope.work_items = sum(1 for h in matched if rows[h] is not None)
    kept = [h for h in rows if h not in matched]
    scope.chunk_unrelated = len(kept)
    scope.work_items_unrelated = sum(1 for h in kept if rows[h] is not None)


# -- gathering the scope --------------------------------------------------------------------


@dataclass
class _Scope:
    """Everything a purge will touch, in clear. Built at plan time; never stored."""

    kind: str
    node_ids: set[str] = field(default_factory=set)
    source_ids: set[str] = field(default_factory=set)
    node_files: int = 0
    edge_files: int = 0
    edge_unrelated: set[str] = field(default_factory=set)
    bundle_unrelated: set[str] = field(default_factory=set)
    staged: list[str] = field(default_factory=list)
    promoted: list[str] = field(default_factory=list)
    chunk_hashes: list[str] = field(default_factory=list)
    work_items: int = 0
    chunk_unrelated: int = 0  # processed_chunks rows of the cited sources that stay (node purge)
    work_items_unrelated: int = 0
    flag_ids: set[str] = field(default_factory=set)
    flag_lines: int = 0
    resolution_lines: int = 0
    discard_lines: int = 0
    ledger_rows: int = 0
    ledger_unattributable: int = 0
    retained_bundles: list[str] = field(default_factory=list)
    templates: dict[str, int] = field(default_factory=dict)

    @property
    def bundle_ids(self) -> list[str]:
        """Every removed bundle id, staged or promoted, sorted."""
        return sorted(set(self.staged) | set(self.promoted))


def _snapshot_dirs(store: "GitMarkdownStore") -> dict[int, Path]:
    return {rev: store._snapshots / str(rev) for rev in store._revisions()}


def _read_edge(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _gather(store: "GitMarkdownStore", kind: str, target: str, key: bytes) -> _Scope:
    root = store.root
    scope = _Scope(kind)
    snaps = _snapshot_dirs(store)
    staged_dirs = {b: store._staging / b for b in store.list_bundles()}

    # 1. which nodes: parse every node file once, in every retained snapshot and staged bundle
    files: list[tuple[Path, str, Any]] = []
    for base in [*snaps.values(), *staged_dirs.values()]:
        for path in sorted((base / "nodes").glob("*.md")):
            files.append((base, _node_id_of(path), path))
    provenance: list[Any] = []
    if kind == "node":
        if not is_node_id(target):
            raise PurgeError("the target is not a node id")
        if any(nid == target for _b, nid, _p in files):
            scope.node_ids = {target}
        for _b, nid, path in files:
            if nid == target:
                provenance += load_node(path).provenance
        scope.source_ids = {p.source_id for p in provenance}
    else:
        scope.source_ids = {target}
        for _b, nid, path in files:
            if any(p.source_id == target for p in load_node(path).provenance):
                scope.node_ids.add(nid)
    match = _Matcher(key, {hmac_sha256_hex(key, n) for n in scope.node_ids})

    # 2. snapshot files that go
    for base in snaps.values():
        for path in sorted((base / "nodes").glob("*.md")):
            scope.node_files += match(_node_id_of(path))
        for path in sorted((base / "edges").glob("*.yaml")):
            ids = {_endpoint_id(ep) for ep in _read_edge(path).get("endpoints", [])}
            if any(match(i) for i in ids):
                scope.edge_files += 1
                scope.edge_unrelated |= {i for i in ids if not match(i)}

    # 3. staged bundles holding a target (deleted whole; the unrelated nodes are named)
    for bid, bdir in staged_dirs.items():
        ids = {_node_id_of(p) for p in (bdir / "nodes").glob("*.md")}
        if any(match(i) for i in ids):
            scope.staged.append(bid)
            scope.bundle_unrelated |= {i for i in ids if not match(i)}
            scope.node_files += sum(
                1 for p in (bdir / "nodes").glob("*.md") if match(_node_id_of(p))
            )
    scope.staged.sort()

    # 4. promoted bundles: a revision's bundle held a target when it added one to its base
    scope.promoted = _promoted_removed(snaps, match)

    # 5. ledger rows, affected templates
    removed = set(scope.bundle_ids)
    retained = _retained_bundles(snaps, removed)
    scope.retained_bundles = sorted(retained)
    for base in snaps.values():
        ledger = json.loads((base / "trust_ledger.json").read_text(encoding="utf-8"))
        for entry in (ledger.get("templates") or {}).values():
            for row in entry.get("history", []):
                if row.get("bundle_id") in removed:
                    scope.ledger_rows += 1
                elif _unattributable(row, retained):
                    scope.ledger_unattributable += 1
    current = json.loads((snaps[max(snaps)] / "trust_ledger.json").read_text(encoding="utf-8"))
    for tid, entry in (current.get("templates") or {}).items():
        held = {r["bundle_id"] for r in entry.get("history", []) if r.get("bundle_id") in removed}
        if held:
            scope.templates[tid] = len(held)

    # 6. sqlite rows
    _chunk_scope(root, scope, provenance)

    # 7. log lines
    # A node purge does not name the source: other nodes' lines may (R341).
    needles = {*scope.node_ids, *removed, *(scope.source_ids if kind == "source" else ())}
    for line in _lines(root / FLAGS_RELPATH):
        rec = json.loads(line)
        refs = rec.get("node_refs") or []
        text = f"{rec.get('intent', '')}\n{rec.get('detail', '')}"
        if any(match(_ref_id(r)) for r in refs) or _mentions(text, needles):
            scope.flag_ids.add(rec["flag_id"])
            scope.flag_lines += 1
    for line in _lines(root / RESOLUTIONS_RELPATH):
        rec = json.loads(line)
        if rec.get("flag_id") in scope.flag_ids or rec.get("bundle_id") in removed:
            scope.resolution_lines += 1
    for line in _lines(root / DISCARDED_RELPATH):
        if json.loads(line).get("bundle_id") in removed:
            scope.discard_lines += 1
    return scope


def _retained_bundles(snaps: dict[int, Path], removed: set[str]) -> set[str]:
    """Return the bundle ids a retained manifest lists that the purge keeps (R342)."""
    kept: set[str] = set()
    for base in snaps.values():
        manifest = json.loads((base / "manifest.json").read_text(encoding="utf-8"))
        kept |= set(manifest.get("bundle_ids", []))
    return kept - removed


def _unattributable(row: dict[str, Any], retained: set[str]) -> bool:
    """A history row of a bundle no retained manifest lists, not yet scrubbed (R342)."""
    bundle = row.get("bundle_id")
    return (
        bundle is not None
        and bundle not in retained
        and not str(row.get("reason", "")).startswith(_SCRUBBED)
    )


def _promoted_removed(snaps: dict[int, Path], match: _Matcher) -> list[str]:
    """Return the promoted bundle ids whose revision added a target node version."""

    def targets(base: Path) -> set[str]:
        return {p.name for p in (base / "nodes").glob("*.md") if match(_node_id_of(p))}

    removed: set[str] = set()
    for base in snaps.values():
        manifest = json.loads((base / "manifest.json").read_text(encoding="utf-8"))
        held = targets(base)
        parent = manifest.get("base_revision")
        if parent is not None and int(parent) in snaps:
            held -= targets(snaps[int(parent)])
        if held:
            removed |= set(manifest.get("bundle_ids", []))
    return sorted(removed)


def _git_tracked(root: Path, key: bytes) -> list[str]:
    """Return every tracked path under the instance root, node and edge names redacted (U2)."""
    from hakf.connectors.github import _NEUTRAL_CONFIG, _child_env

    cmd = ["git"]
    for item in _NEUTRAL_CONFIG:
        cmd += ["-c", item]
    cmd += ["ls-files", "-z"]  # cwd is the instance root: every tracked path under it
    try:
        proc = subprocess.run(  # noqa: S603 - a fixed argv, read-only, env allowlist (R317)
            cmd, cwd=root, env=_child_env(), capture_output=True, timeout=60, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    if proc.returncode != 0:
        return []
    out: list[str] = []
    for raw in proc.stdout.decode("utf-8", "replace").split("\0"):
        if not raw:
            continue
        parts = raw.split("/")
        if "nodes" in parts[:-1] or "edges" in parts[:-1] or scan(raw):
            parts[-1] = f"redacted-{hmac_sha256_hex(key, parts[-1])[:8]}"
        out.append("/".join(parts))
    return sorted(out)


# -- the plan -------------------------------------------------------------------------------


def compute_plan(store: "GitMarkdownStore", kind: str, target: str) -> PurgePlan:
    """Compute the content-free plan for ``kind`` and ``target`` (R305, R306, R327).

    Reads only, except that the instance key is created on first use (R338), because the plan's
    ``target_sha256`` is keyed and the apply must recompute the same sha.

    Raises:
        PurgeError: for an unknown kind, a target that is not a node id, or one matching nothing.
        MissingInstanceKey: when keyed rows exist and the key is gone.
    """
    return _plan_and_scope(store, kind, target)[0]


def _plan_and_scope(
    store: "GitMarkdownStore", kind: str, target: str
) -> tuple[PurgePlan, _Scope, bytes]:
    if kind not in KINDS:
        raise PurgeError(f"kind must be one of {KINDS}")
    key = _key(store.root)
    scope = _gather(store, kind, target, key)
    if not (scope.node_ids or scope.staged or scope.chunk_hashes):
        raise PurgeError("the target matches no node, no staged bundle and no processed chunk")
    snaps = store._revisions()
    data = {
        "kind": kind,
        "target_sha256": hmac_sha256_hex(key, f"{kind}:{target}"),
        "revision": store.current().revision,
        "nodes": sorted(_redact(key, n) for n in scope.node_ids),
        "counts": {
            "node_files": scope.node_files,
            "edge_files": scope.edge_files,
            "snapshots": len(snaps),
            "staged_bundles": len(scope.staged),
            "flag_lines": scope.flag_lines,
            "resolution_lines": scope.resolution_lines,
            "discard_lines": scope.discard_lines,
            "work_items": scope.work_items,
            "processed_chunks": len(scope.chunk_hashes),
            "chunk_unrelated": scope.chunk_unrelated,
            "work_items_unrelated": scope.work_items_unrelated,
            "ledger_history_rows": scope.ledger_rows,
            "ledger_rows_unattributable": scope.ledger_unattributable,
            "manifests": len(snaps),
        },
        "edge_unrelated_nodes": sorted(_redact(key, n) for n in scope.edge_unrelated),
        "bundle_unrelated_nodes": sorted(_redact(key, n) for n in scope.bundle_unrelated),
        "bundle_ids": scope.bundle_ids,
        "git_tracked_paths": _git_tracked(store.root, key),
    }
    plan = PurgePlan(data, hashlib.sha256(_canonical(data).encode("utf-8")).hexdigest())
    return plan, scope, key


# -- the journal ----------------------------------------------------------------------------


class _Journal:
    """``queue/purge-pending/<purge_id>.json``, replaced atomically on every change (R301)."""

    def __init__(self, root: Path, purge_id: str, data: dict[str, Any]) -> None:
        self.dir = root / PURGE_PENDING_RELPATH
        self.path = self.dir / f"{purge_id}.json"
        self.data = data

    @classmethod
    def load(cls, root: Path, purge_id: str) -> "_Journal":
        path = root / PURGE_PENDING_RELPATH / f"{purge_id}.json"
        return cls(root, purge_id, json.loads(path.read_text(encoding="utf-8")))

    def save(self) -> None:
        """Write tmp, fsync, rename, fsync the directory."""
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = self.dir / f".{self.path.stem}.json.tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            os.write(fd, dumps_compiled(self.data).encode("utf-8"))
            os.fsync(fd)
        finally:
            os.close(fd)
        os.replace(tmp, self.path)
        _fsync_dir(self.dir)

    def done(self, step: str) -> bool:
        return bool(self.data["steps"].get(step))

    def mark(self, step: str) -> None:
        self.data["steps"][step] = "done"
        self.save()

    def snapshot_state(self, rev: int) -> str | None:
        return self.data["snapshots"].get(str(rev))

    def mark_snapshot(self, rev: int, state: str) -> None:
        self.data["snapshots"][str(rev)] = state
        self.save()

    def remove(self) -> None:
        self.path.unlink(missing_ok=True)
        _fsync_dir(self.dir)


def _fsync_dir(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


# -- a log held under its flock for the whole run ---------------------------------------------


class _HeldLog:
    """One append-only log, flocked for the whole purge, rewritable by rename (R302)."""

    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self.fd = self._lock()

    def _lock(self) -> int:
        fd = os.open(self.path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        fcntl.flock(fd, fcntl.LOCK_EX)
        return fd

    def close(self) -> None:
        os.close(self.fd)

    def rewrite(self, drop: Callable[[dict[str, Any]], bool]) -> int:
        """Rewrite the log without the lines ``drop`` selects; return how many went."""
        kept: list[str] = []
        dropped = 0
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                kept.append(line)  # not ours to judge
                continue
            if drop(rec):
                dropped += 1
            else:
                kept.append(line)
        if not dropped:
            return 0
        tmp = self.path.with_name(f".{self.path.name}.purge.tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
        try:
            os.write(fd, ("".join(x + "\n" for x in kept)).encode("utf-8"))
            os.fsync(fd)
        finally:
            os.close(fd)
        os.replace(tmp, self.path)
        _fsync_dir(self.path.parent)
        # The old descriptor now names an unlinked inode: lock the new file before letting go, so
        # an appender that opens the new inode waits for us and then sees the journal (R302).
        new_fd = self._lock()
        os.close(self.fd)
        self.fd = new_fd
        return dropped

    def append(self, line: str) -> None:
        data = (line + "\n").encode("utf-8")
        if os.write(self.fd, data) != len(data):  # pragma: no cover - short write
            raise PurgeFailed("short write to a log")
        os.fsync(self.fd)


# -- the apply ------------------------------------------------------------------------------


@dataclass
class _Run:
    store: "GitMarkdownStore"
    root: Path
    key: bytes
    journal: _Journal
    match: _Matcher
    fault: FaultHook
    clock: Clock
    state: StateStore
    logs: dict[str, _HeldLog]

    @property
    def purge_id(self) -> str:
        return self.journal.data["purge_id"]

    @property
    def removed(self) -> set[str]:
        return set(self.journal.data["bundle_ids_removed"])

    @property
    def retained(self) -> set[str]:
        """The bundles a retained manifest lists, fixed at plan time so a resume agrees (R342)."""
        return set(self.journal.data.get("bundle_ids_retained", []))


def _gate(actor: str, reason: str, plan_sha: str, env: Mapping[str, str]) -> None:
    """Refuse (writing nothing) unless the caller is a human outside an agent harness."""
    if not actor.startswith("human:") or len(actor) <= len("human:"):
        raise PurgeRefused("purge needs a human:<name> actor")
    if any(name in env for name in AGENT_ENV_VARS):
        raise PurgeRefused("purge refuses to run inside an agent harness")
    if len(plan_sha) != 64 or any(c not in "0123456789abcdef" for c in plan_sha):
        raise PurgeRefused("--plan-sha must be the 64 hex characters the plan printed")
    if len(reason) > MAX_REASON_CHARS:
        raise PurgeRefused(f"--reason is over {MAX_REASON_CHARS} characters")
    if reason and scan(reason):
        raise PurgeRefused("--reason matches the secret scanner; do not restate content")


def _watch_lock_path(root: Path) -> Path:
    from hakf.cli import WATCH_LOCK_RELPATH  # the one definition (the slice 08 audit)

    return root / WATCH_LOCK_RELPATH


def _refuse_if_watching(root: Path) -> None:
    """Refuse when ``hakf watch slack`` holds the watch lock (R303). Creates nothing."""
    path = _watch_lock_path(root)
    if not path.exists():
        return
    fd = os.open(path, os.O_RDWR)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise PurgeRefused("hakf watch slack holds the watch lock; stop it first") from None
    finally:
        os.close(fd)


@contextmanager
def _hold_watch_lock(root: Path):
    """Hold the watch lock for the whole purge, so a watcher cannot start in the middle."""
    path = _watch_lock_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise PurgeRefused("hakf watch slack holds the watch lock; stop it first") from None
        yield
    finally:
        os.close(fd)


def apply_purge(
    store: "GitMarkdownStore",
    kind: str,
    target: str,
    plan_sha: str,
    *,
    actor: str,
    reason: str = "",
    confirm: PlanConfirmer | None = None,
    env: Mapping[str, str] | None = None,
    fault: FaultHook | None = None,
    clock: Clock | None = None,
) -> PurgeResult:
    """Run the plan with ``plan_sha``, or resume the journal that carries it (R301).

    Raises:
        PurgeRefused: a gate refused; nothing was written.
        PurgeError: the plan changed, or the target matches nothing.
        NotInteractive: ``/dev/tty`` cannot be opened by the default confirmer.
        PurgeFailed: a step's postcondition failed (the journal stays; rerun to retry).
        MissingInstanceKey: keyed rows exist and the key is gone.
    """
    root = store.root
    clock = clock or store.clock
    environ = os.environ if env is None else env
    _gate(actor, reason, plan_sha, environ)
    purge_id = plan_sha[:16]
    journals = pending_purges(root)
    if journals and journals != [purge_id]:
        raise PurgeRefused("a different purge is pending; finish it first")
    resumed = bool(journals)
    _refuse_if_watching(root)
    key = _key(root)
    if resumed:
        journal = _Journal.load(root, purge_id)
        _check_resumable(journal, plan_sha, key, kind, target)
        counts = dict(journal.data["plan"]["counts"])
    else:
        # An early look, before a person is asked to type: the authority is the recompute under the
        # locks below (U1), but there is no point asking about a plan that already went stale.
        plan = _plan_and_scope(store, kind, target)[0]
        if plan.sha256 != plan_sha:
            raise PurgeRefused("the plan changed since it was printed; run the dry run again")
        counts = dict(plan.data["counts"])
    summary = (
        f"purge ({kind}): {counts['node_files']} node files, "
        f"{counts['staged_bundles']} staged bundles, {counts['snapshots']} snapshots"
        + (" [resuming an interrupted purge]" if resumed else "")
    )
    # The confirmer runs BEFORE the locks: a person typing must not hold every writer up.
    ask = confirm or tty_confirm
    if ask(summary, plan_sha[:12]) is not True:
        raise PurgeRefused("the confirmation was not given")

    hit: FaultHook = fault or (lambda _point: None)
    with ExitStack() as stack:
        stack.enter_context(_hold_watch_lock(root))
        stack.enter_context(curate_lock(root))
        stack.enter_context(store._locked())
        logs = {
            name: _HeldLog(root / rel)
            for name, rel in (
                ("flags", FLAGS_RELPATH),
                ("resolutions", RESOLUTIONS_RELPATH),
                ("discarded", DISCARDED_RELPATH),
            )
        }
        for held in logs.values():
            stack.callback(held.close)
        state = StateStore(root, clock)
        stack.callback(state.close)
        if resumed:
            journal = _Journal.load(root, purge_id)  # the file under the locks is the authority
            _check_resumable(journal, plan_sha, key, kind, target)
        else:
            journal = _publish_planned(state, store, kind, target, plan_sha, actor, reason, clock)
        run = _Run(
            store,
            root,
            key,
            journal,
            _Matcher(key, journal.data["node_keys"]),
            hit,
            clock,
            state,
            logs,
        )
        if not resumed:
            hit("after-journal")
        _run_steps(run)
    return PurgeResult(
        purge_id,
        journal.data["revision_before"],
        journal.data["revision_after"],
        resumed,
        dict(journal.data["plan"]["counts"]),
        list(journal.data["plan"]["git_tracked_paths"]),
    )


def _check_resumable(
    journal: "_Journal", plan_sha: str, key: bytes, kind: str, target: str
) -> None:
    if journal.data["plan_sha256"] != plan_sha:
        raise PurgeRefused("the journal does not carry this plan sha")
    if hmac_sha256_hex(key, f"{kind}:{target}") != journal.data["plan"]["target_sha256"]:
        raise PurgeRefused("the target is not the one this purge was planned for")


def _publish_planned(
    state: StateStore,
    store: "GitMarkdownStore",
    kind: str,
    target: str,
    plan_sha: str,
    actor: str,
    reason: str,
    clock: Clock,
) -> "_Journal":
    """Recompute the plan WHILE every lock is held and publish the journal from that scope (R301).

    The recompute runs inside the state store's ``BEGIN IMMEDIATE``: a Stage A commit either landed
    before it (the recompute sees it and the sha differs) or waits and then finds the journal. If
    the sha differs, nothing is written and the locks are released by the caller (U1).
    """
    root = store.root
    db = state._db
    db.execute("BEGIN IMMEDIATE")
    try:
        if pending_purges(root):
            raise PurgeRefused("a purge started while this one waited; rerun to resume it")
        plan, scope, key = _plan_and_scope(store, kind, target)
        if plan.sha256 != plan_sha:
            raise PurgeRefused("the plan changed since it was printed; run the dry run again")
        journal = _Journal(
            root,
            plan.purge_id,
            _new_journal(store, plan, scope, key, actor, reason, clock),
        )
        journal.save()
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise
    return journal


def _new_journal(
    store: "GitMarkdownStore",
    plan: PurgePlan,
    scope: _Scope,
    key: bytes,
    actor: str,
    reason: str,
    clock: Clock,
) -> dict[str, Any]:
    before = store.current().revision
    return {
        "purge_id": plan.purge_id,
        "plan": plan.data,
        "plan_sha256": plan.sha256,
        "actor": actor,
        "reason": reason,
        "started_at": clock.now().isoformat(),
        "revision_before": before,
        "revision_after": before + 1,
        "bundle_ids_removed": scope.bundle_ids,
        "bundle_ids_retained": scope.retained_bundles,
        "bundle_ids_staged": scope.staged,
        "node_keys": sorted(hmac_sha256_hex(key, n) for n in scope.node_ids),
        "source_keys": sorted(
            hmac_sha256_hex(key, s) for s in scope.source_ids if scope.kind == "source"
        ),
        "chunk_keys": sorted(hmac_sha256_hex(key, h) for h in scope.chunk_hashes),
        "flag_ids_removed": sorted(scope.flag_ids),
        "affected_templates": dict(sorted(scope.templates.items())),
        "snapshots": {},
        "steps": {},
    }


def _run_steps(run: _Run) -> None:
    j = run.journal
    if not j.done("new_revision"):
        _step_new_revision(run)
    run.fault("after-new-revision")
    if not j.done("snapshots"):
        _step_snapshots(run)
    if not j.done("bundles"):
        _step_bundles(run)
    run.fault("after-bundles")
    if not j.done("logs"):
        _step_logs(run)
    run.fault("after-jsonl")
    if not j.done("sqlite_tx"):
        _step_sqlite_tx(run)
    run.fault("before-scrub")
    if not j.done("scrub"):
        _step_scrub(run)
    if not j.done("advisories"):
        _step_advisories(run)
    run.fault("before-tombstone")
    if not j.done("tombstone"):
        _step_tombstone(run)
    run.fault("before-journal-remove")
    j.remove()


# -- file filtering (shared by the new revision and the older snapshots) -----------------------


def _filter_files(snap: Path, match: _Matcher) -> None:
    for path in sorted((snap / "nodes").glob("*.md")):
        if match(_node_id_of(path)):
            path.unlink()
    for path in sorted((snap / "edges").glob("*.yaml")):
        ids = (_endpoint_id(ep) for ep in _read_edge(path).get("endpoints", []))
        if any(match(i) for i in ids):
            path.unlink()


def _filter_hypergraph(path: Path, match: _Matcher) -> None:
    """Filter a compiled hypergraph exactly: what a compile of the filtered files would give (R332).

    The compiler derives everything from node files and authored edges, so dropping the target's
    node entries and every edge with a target endpoint, then rebuilding the incidence from the
    surviving edges, is the compile of the filtered inputs.
    """
    graph = json.loads(path.read_text(encoding="utf-8"))
    nodes = {ref: e for ref, e in graph["nodes"].items() if not match(e["id"])}
    edges = [e for e in graph["edges"] if not any(match(_endpoint_id(ep)) for ep in e["endpoints"])]
    incidence: dict[str, set[str]] = {}
    for edge in edges:
        for ep in edge["endpoints"]:
            incidence.setdefault(_endpoint_id(ep), set()).add(edge["id"])
    graph = {
        **graph,
        "nodes": nodes,
        "edges": edges,
        "incidence": {k: sorted(v) for k, v in sorted(incidence.items())},
    }
    path.write_text(dumps_compiled(graph), encoding="utf-8")


def _scrub_ledger(path: Path, run: "_Run") -> None:
    """Rewrite ``HistoryRow.reason`` of every removed-bundle row and unattributable row (R342).

    An unattributable row is one whose bundle no retained manifest lists. Counters and state stay.
    """
    removed, retained = run.removed, run.retained
    ledger = json.loads(path.read_text(encoding="utf-8"))
    for entry in (ledger.get("templates") or {}).values():
        for row in entry.get("history", []):
            if row.get("bundle_id") in removed or _unattributable(row, retained):
                row["reason"] = f"{_SCRUBBED}{run.purge_id}"
    path.write_text(dumps_compiled(ledger), encoding="utf-8")


def _files_map(snap: Path) -> dict[str, str]:
    return {
        p.relative_to(snap).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(snap.rglob("*"))
        if p.is_file() and p.name != "manifest.json"
    }


# -- step 1: the new revision ------------------------------------------------------------------


def _step_new_revision(run: _Run) -> None:
    from hakf.store.git_markdown import _fsync_dir as fsync_dir
    from hakf.store.git_markdown import _fsync_tree

    store, j = run.store, run.journal
    before, after = j.data["revision_before"], j.data["revision_after"]
    current, cur_path = store._resolve()
    final = store._snapshots / str(after)
    if current == before:
        tmp = store._snapshots / f".tmp-{after}"
        built = bool(j.data["steps"].get("revision_built"))
        if (
            built and tmp.is_dir() and not final.is_dir()
        ):  # crashed between the marker and the rename
            tmp.rename(final)
            fsync_dir(store._snapshots)
        elif not (built and final.is_dir()):  # an unmarked final is crash debris of someone else
            shutil.rmtree(final, ignore_errors=True)
            shutil.rmtree(tmp, ignore_errors=True)
            shutil.copytree(cur_path, tmp, copy_function=shutil.copyfile)
            _filter_files(tmp, run.match)
            store._compile(tmp)  # the normal promote path: today's canon
            _scrub_ledger(tmp / "trust_ledger.json", run)
            store._write_manifest(tmp, after, before, [])
            _fsync_tree(tmp)
            fsync_dir(store._snapshots)
            j.mark("revision_built")  # the rename below is the commit point of the build
            tmp.rename(final)
            fsync_dir(store._snapshots)
        store._swap_pointer(after)
    elif current != after or not j.data["steps"].get("revision_built"):
        # Under the locks nothing else can promote, so a revision that is not ours is never adopted.
        raise PurgeFailed("the store's revision moved during the purge")
    _assert_purged(final, run.match)
    store._apply_retention(after)
    compiled = store._compiled / "hypergraph.json"
    if compiled.is_file():  # `hakf compile` leaves a copy of the pre-purge graph
        shutil.copyfile(final / "hypergraph.json", compiled)
    j.mark("new_revision")


def _assert_purged(snap: Path, match: _Matcher) -> None:
    """Step 1's postcondition: no target node, edge or compiled entry is left in revision N+1."""
    left = any(match(_node_id_of(p)) for p in (snap / "nodes").glob("*.md"))
    left = left or any(
        match(_endpoint_id(ep))
        for p in (snap / "edges").glob("*.yaml")
        for ep in _read_edge(p).get("endpoints", [])
    )
    graph = json.loads((snap / "hypergraph.json").read_text(encoding="utf-8"))
    left = left or any(match(e["id"]) for e in graph["nodes"].values())
    if left:
        raise PurgeFailed("the new revision still holds a purge target; nothing was adopted")


# -- step 2: every other retained snapshot ------------------------------------------------------


def _step_snapshots(run: _Run) -> None:
    from hakf.store.git_markdown import _fsync_tree

    store, j = run.store, run.journal
    after = j.data["revision_after"]
    # A crash between a snapshot's two renames leaves its number out of the directory listing, so
    # the journal's own list of revisions is part of the work (the retention count must hold).
    revs = {*store._revisions(), *(int(r) for r in j.data["snapshots"])} - {after}
    for rev in sorted(revs):
        snap = store._snapshots / str(rev)
        tmp = store._snapshots / f".purge-tmp-{run.purge_id}-{rev}"
        trash = store._snapshots / f".purge-trash-{run.purge_id}-{rev}"
        state = j.snapshot_state(rev)
        if state is None:
            shutil.rmtree(tmp, ignore_errors=True)
            shutil.copytree(snap, tmp, copy_function=shutil.copyfile)
            _filter_files(tmp, run.match)
            _filter_hypergraph(tmp / "hypergraph.json", run.match)  # never recompiled (R332)
            _scrub_ledger(tmp / "trust_ledger.json", run)
            _rewrite_manifest(tmp, run.purge_id, run.removed)
            _fsync_tree(tmp)
            j.mark_snapshot(rev, "built")
            state = "built"
        if state == "built":
            if tmp.exists():
                if snap.exists():
                    shutil.rmtree(trash, ignore_errors=True)
                    snap.rename(trash)
                run.fault("mid-snapshot")  # between the two renames
                tmp.rename(snap)
                _fsync_dir(store._snapshots)
            j.mark_snapshot(rev, "swapped")
            state = "swapped"
        if state == "swapped":
            shutil.rmtree(trash, ignore_errors=True)
            j.mark_snapshot(rev, "done")
    j.mark("snapshots")


def _rewrite_manifest(snap: Path, purge_id: str, removed: set[str]) -> None:
    """Keep revision, base, canon and created_at; drop removed bundles; recompute files (R306)."""
    path = snap / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["bundle_ids"] = [b for b in manifest.get("bundle_ids", []) if b not in removed]
    manifest["files"] = _files_map(snap)
    manifest["purge_ids"] = sorted({*manifest.get("purge_ids", []), purge_id})
    path.write_text(dumps_compiled(manifest), encoding="utf-8")


# -- step 3: staged bundles --------------------------------------------------------------------


def _step_bundles(run: _Run) -> None:
    staging = run.store._staging
    for bundle_id in run.journal.data["bundle_ids_staged"]:
        shutil.rmtree(staging / bundle_id, ignore_errors=True)
    if staging.is_dir():
        _fsync_dir(staging)
    run.journal.mark("bundles")


# -- step 4: the append-only logs ---------------------------------------------------------------


def _step_logs(run: _Run) -> None:
    data = run.journal.data
    flag_ids = set(data["flag_ids_removed"])
    removed = run.removed

    def drop_flag(rec: dict[str, Any]) -> bool:
        refs = rec.get("node_refs") or []
        return rec.get("flag_id") in flag_ids or any(run.match(_ref_id(r)) for r in refs)

    def drop_resolution(rec: dict[str, Any]) -> bool:
        return rec.get("flag_id") in flag_ids or rec.get("bundle_id") in removed

    def drop_discard(rec: dict[str, Any]) -> bool:
        return rec.get("bundle_id") in removed

    run.logs["flags"].rewrite(drop_flag)
    run.logs["resolutions"].rewrite(drop_resolution)
    run.logs["discarded"].rewrite(drop_discard)
    run.journal.mark("logs")


# -- step 5 and 6: SQLite ------------------------------------------------------------------------


def _step_sqlite_tx(run: _Run) -> None:
    data = run.journal.data
    chunk_keys = set(data["chunk_keys"])
    db = run.state._db
    db.execute("PRAGMA secure_delete=ON")
    db.execute("BEGIN IMMEDIATE")
    try:
        hashes = [
            h
            for (h,) in db.execute("SELECT chunk_hash FROM processed_chunks").fetchall()
            if hmac_sha256_hex(run.key, h) in chunk_keys
        ]
        for i in range(0, len(hashes), 500):
            part = hashes[i : i + 500]
            marks = ",".join("?" * len(part))
            db.execute(f"DELETE FROM work_items WHERE chunk_hash IN ({marks})", part)  # noqa: S608
            db.execute(f"DELETE FROM processed_chunks WHERE chunk_hash IN ({marks})", part)  # noqa: S608
        pid = run.purge_id
        db.executemany(
            "INSERT OR IGNORE INTO purged_sources (source_id_sha256, purge_id) VALUES (?, ?)",
            [(k, pid) for k in data["source_keys"]],
        )
        db.executemany(
            "INSERT OR IGNORE INTO purged_chunks (chunk_hash, purge_id) VALUES (?, ?)",
            [(k, pid) for k in data["chunk_keys"]],
        )
        db.executemany(
            "INSERT OR IGNORE INTO purged_bundles (bundle_id, purge_id) VALUES (?, ?)",
            [(b, pid) for b in data["bundle_ids_removed"]],
        )
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise
    run.fault("after-sqlite-tx")
    run.journal.mark("sqlite_tx")


def _step_scrub(run: _Run) -> None:
    """VACUUM and truncate the WAL outside any transaction; fail loudly, unmarked, otherwise."""
    db = run.state._db
    db.execute("PRAGMA secure_delete=ON")
    db.execute("VACUUM")
    busy, _log, _done = db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
    wal = Path(f"{run.state.path}-wal")
    if busy != 0 or (wal.exists() and wal.stat().st_size != 0):
        raise PurgeFailed("the SQLite scrub did not finish (busy or a non-empty WAL); rerun it")
    run.journal.mark("scrub")


# -- step 7: advisory flags (RT-306 A) ----------------------------------------------------------


def _step_advisories(run: _Run) -> None:
    """One ``purge_affected_template`` flag per affected template; trust itself is not touched."""
    data = run.journal.data
    held = run.logs["flags"]
    have = {json.loads(x)["flag_id"] for x in _lines(held.path)}
    for template_id, count in data["affected_templates"].items():
        digest = hashlib.sha256((run.purge_id + template_id).encode("utf-8")).hexdigest()[:16]
        flag_id = f"flag:purge-affected:{digest}"
        if flag_id in have:
            continue
        flag = GapFlag(
            flag_id=flag_id,
            ts=run.clock.now(),
            kind="purge_affected_template",
            effective_scopes=["instance"],
            intent="a purge removed bundles from this template's history; review its trust",
            node_refs=[],  # none: the advisory never blocks HOTL promotion (F1)
            detail=_canonical({"removed_bundles": count, "template_id": template_id}),
            graph_revision=str(data["revision_after"]),
        )
        held.append(flag.to_json_line())
    run.journal.mark("advisories")


# -- step 8: the tombstone ---------------------------------------------------------------------


def _step_tombstone(run: _Run) -> None:
    data = run.journal.data
    path = run.root / PURGES_RELPATH
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_RDWR | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        if not any(
            json.loads(x).get("purge_id") == run.purge_id for x in _lines(path)
        ):  # a resume does not write a second line
            record = {
                "purge_id": run.purge_id,
                "kind": data["plan"]["kind"],
                "target_sha256": data["plan"]["target_sha256"],
                "actor": data["actor"],
                "ts": run.clock.now().isoformat(),
                "reason": data["reason"],
                "plan_sha256": data["plan_sha256"],
                "counts": data["plan"]["counts"],
                "revision_before": data["revision_before"],
                "revision_after": data["revision_after"],
                "bundle_ids_removed": data["bundle_ids_removed"],
            }
            line = (_canonical(record) + "\n").encode("utf-8")
            if os.write(fd, line) != len(line):  # pragma: no cover - short write
                raise PurgeFailed("short write to the tombstone log")
            os.fsync(fd)
    finally:
        os.close(fd)
    run.journal.mark("tombstone")
