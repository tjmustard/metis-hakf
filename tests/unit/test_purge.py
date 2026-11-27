"""``hakf purge``: plan, gate, the canary, filter exactness and the denylist (OPR.0.3.0.9).

``build_world`` is shared with ``test_purge_crash.py``. Every token-shaped string here is built from
pieces so that no real token can appear in the source.
"""

import errno
import hashlib
import io
import itertools
import json
import os
import socket
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml

from hakf.connectors.base import StateStore
from hakf.connectors.chunking import Chunk
from hakf.connectors.keyed import KEY_RELPATH, MissingInstanceKey, hmac_sha256_hex
from hakf.core.clock import FixedClock
from hakf.core.compiler import HypergraphCompiler, dumps_compiled
from hakf.core.models import FlagResolution, GapFlag, Hyperedge
from hakf.core.nodefile import load_node
from hakf.core.templates import TemplateRegistry
from hakf.curate.approve import ApprovalRefused, approve
from hakf.curate.discard import DISCARDED_RELPATH, discard
from hakf.curate.stage_a import StageA
from hakf.gates import trust
from hakf.instance import init_instance
from hakf.queue.flags import append_flag, flags_path, read_flags
from hakf.queue.resolutions import append_resolution, blocks, read_resolved_ids
from hakf.store.git_markdown import GitMarkdownStore
from hakf.store.purge import (
    LIMITS,
    PURGES_RELPATH,
    Purgeable,
    PurgeError,
    PurgeRefused,
)
from tests.contract.store_contract import make_edge, make_node

NOW = datetime(2026, 6, 1, tzinfo=timezone.utc)
CANARY = "zq9canary7xv"
SRC = "src:doc:purge-me"
KEEP = "src:doc:keep-me"
TEMPLATE = "tpl:kinetic_sop:v1"
TARGET_NODE = f"node:chem:{CANARY}-widget"
KEY = bytes(range(32))  # a fixed key, so two worlds compare byte for byte


def yes(summary: str, expected: str) -> bool:
    """A confirmer that types the sha back (ADR-0007: injected in tests)."""
    return True


def no(summary: str, expected: str) -> bool:
    return False


def _prov(source_id: str, section: str = "Intro") -> dict:
    return {
        "source_id": source_id,
        "source_type": "doc",
        "source_hash": "sha256:" + "0" * 64,
        "section_path": section,
        "quote_snippet": f"quote {CANARY}" if source_id == SRC else "quote",
        "snippet_hash": "sha256:" + "1" * 64,
    }


def node(id_: str, source: str, version: int = 1, **over):
    """A node citing ``source``; the canary rides in the title and a section of the target."""
    leaky = source == SRC
    title = f"{CANARY} widget" if leaky else "A kept node"
    summary = f"text about {CANARY}" if leaky else "text about nothing special"
    base = {
        "title": title,
        "provenance": [_prov(source)],
        "context_projection": {"summary": summary},
        "sections": {"Context Projection": summary},
    }
    return make_node(id_, version, **{**base, **over})


@dataclass
class World:
    root: Path
    store: GitMarkdownStore
    clock: FixedClock
    bundles: dict[str, str]  # label -> bundle id (b1..b3 promoted, b4 b5 staged)

    @property
    def state(self) -> StateStore:
        return StateStore(self.root, self.clock)


def _ledger_row(bundle_id: str, reason: str):
    def update(data: dict) -> dict:
        ledger = trust.ledger_from_dict(data)
        entry = ledger.get(TEMPLATE)
        entry.consecutive_passes += 1
        entry.total_runs += 1
        entry.history.append(
            trust.HistoryRow(
                ts=NOW.isoformat(),
                event="note",
                from_state="HITL",
                to_state="HITL",
                reason=reason,
                bundle_id=bundle_id,
            )
        )
        return trust.ledger_to_dict(ledger)

    return update


def build_world(tmp_path: Path, *, with_key: bool = True) -> World:
    """An instance with the canary over 3 revisions, a staged bundle, logs and SQLite rows."""
    root = tmp_path / "inst"
    root.mkdir(parents=True)
    clock = FixedClock(NOW)
    counter = itertools.count(1)
    init_instance(root, "human:test", lambda _s: True, clock)
    store = GitMarkdownStore.init(root, clock, suffix=lambda: f"{next(counter):06x}")
    if with_key:
        key = root / KEY_RELPATH
        key.parent.mkdir(parents=True, exist_ok=True)
        key.write_bytes(KEY)
        key.chmod(0o600)
    (root / "corpus").mkdir()
    (root / "corpus" / "source.md").write_text(f"# {CANARY} widget\n\nAbout {CANARY}.\n")

    def stage(nodes, edges=(), patches=()):
        manifest = {"base_revision": store.current().revision, "actor": "human:test", "route": "t"}
        return store.stage_bundle(manifest, list(nodes), list(edges), list(patches))

    target, keeper = node(TARGET_NODE, SRC), node("node:chem:keeper", KEEP)
    e1 = make_edge("edge:shared", TARGET_NODE, "node:chem:keeper")
    b1 = stage([target, keeper], [e1])
    store.promote(b1, ledger_update=_ledger_row(b1, f"approved {CANARY}"))
    v2 = node(
        TARGET_NODE,
        SRC,
        2,
        supersedes_version=1,
        supersedes_dimension="context",
        valid_from=datetime(2026, 3, 1, tzinfo=timezone.utc),
    )
    b2 = stage(
        [v2], patches=[{"ref": f"{TARGET_NODE}@v1", "valid_to": "2026-03-01T00:00:00+00:00"}]
    )
    store.promote(b2, ledger_update=_ledger_row(b2, "second"))
    k2 = node("node:chem:keeper-two", KEEP)
    e2 = make_edge("edge:kept", "node:chem:keeper", "node:chem:keeper-two")
    b3 = stage([k2], [e2])
    store.promote(b3, ledger_update=_ledger_row(b3, "third"))
    b4 = stage([node(f"node:chem:{CANARY}-other", SRC), node("node:chem:staged-unrelated", KEEP)])
    b5 = stage([node("node:chem:staged-keep", KEEP)])
    b6 = stage([])  # node-free: approvable by a human, so it reaches the lock

    now = clock.now()
    for fid, refs, intent in (
        ("flag:aaaaaaaaaaaaaaaa", [f"{TARGET_NODE}@v2"], f"patch {CANARY}"),
        ("flag:bbbbbbbbbbbbbbbb", ["node:chem:keeper@v1"], "unrelated"),
    ):
        append_flag(
            root,
            GapFlag(
                flag_id=fid,
                ts=now,
                kind="gap",
                effective_scopes=["instance"],
                intent=intent,
                node_refs=refs,
                detail="d",
                graph_revision="3",
            ),
            clock=clock,
        )
    for fid, bundle in (("flag:aaaaaaaaaaaaaaaa", b4), ("flag:bbbbbbbbbbbbbbbb", None)):
        append_resolution(
            root,
            FlagResolution(
                flag_id=fid, resolution="resolved", bundle_id=bundle, actor="human:t", ts=now
            ),
        )
    discard(root, b4, "human:tj", lambda _s: True, f"stale {CANARY}", clock=clock, store=store)
    state = StateStore(root, clock)
    for source, text in ((SRC, f"first {CANARY}"), (SRC, f"second {CANARY}"), (KEEP, "kept text")):
        digest = hashlib.sha256(f"{source}\0{text}".encode()).hexdigest()
        chunk = Chunk(source, "Intro", text, digest, {"source_type": "doc"})
        state.commit_chunks("stub", "scan", now.isoformat(), [chunk])
    state.close()
    return World(root, store, clock, {"b1": b1, "b2": b2, "b3": b3, "b4": b4, "b5": b5, "b6": b6})


def tree(root: Path) -> dict[str, bytes]:
    """Every file under ``root``, except SQLite's own shared-memory and empty WAL artifacts."""
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file()
        and not p.name.endswith("-shm")
        and not (p.name.endswith("-wal") and p.stat().st_size == 0)
    }


def run(world: World, kind: str = "source", target: str = SRC, **kw):
    """Plan then apply with a confirmer that types the sha back."""
    plan = world.store.plan(kind, target)
    opts = {"actor": "human:tj", "confirm": yes, "env": {}, "clock": world.clock, **kw}
    return plan, world.store.apply(kind, target, plan.sha256, **opts)


@pytest.fixture
def world(tmp_path):
    return build_world(tmp_path)


# -- the plan (US-312, R305, R306, R327) -------------------------------------------------------


def test_the_store_is_purgeable_and_the_abc_is_untouched(world):
    from hakf.store.base import HypergraphStore

    assert isinstance(world.store, Purgeable)
    assert "plan" not in vars(HypergraphStore) and "apply" not in vars(HypergraphStore)


def test_the_plan_is_content_free_and_stable(world):
    plan = world.store.plan("source", SRC)
    text = plan.render()
    for secret in (CANARY, SRC, TARGET_NODE, "keeper"):
        assert secret not in text
    assert plan.data["nodes"] == sorted(plan.data["nodes"])
    assert all(n.startswith("node:chem:redacted-") for n in plan.data["nodes"])
    assert len(plan.data["nodes"]) == 2  # both versions of one id, plus the staged id: ids
    assert plan.data["counts"]["snapshots"] == 3 and plan.data["counts"]["staged_bundles"] == 1
    assert plan.data["counts"]["discard_lines"] == 1 and plan.data["counts"]["flag_lines"] == 1
    assert plan.data["counts"]["resolution_lines"] == 1
    assert plan.data["counts"]["processed_chunks"] == 2 and plan.data["counts"]["work_items"] == 2
    assert plan.data["counts"]["ledger_history_rows"] >= 2
    assert plan.data["edge_unrelated_nodes"] and plan.data["bundle_unrelated_nodes"]
    assert world.bundles["b4"] in plan.data["bundle_ids"]
    assert world.bundles["b5"] not in plan.data["bundle_ids"]
    assert plan.data["target_sha256"] == hmac_sha256_hex(KEY, f"source:{SRC}")
    again = world.store.plan("source", SRC)
    assert again.sha256 == plan.sha256 and plan.purge_id == plan.sha256[:16]
    assert (
        plan.sha256
        == hashlib.sha256(
            json.dumps(
                plan.data, sort_keys=True, separators=(",", ":"), ensure_ascii=False
            ).encode()
        ).hexdigest()
    )


def test_a_plan_writes_nothing(world):
    world.store.plan("source", SRC)  # the key already exists in this world
    before = tree(world.root)
    world.store.plan("source", SRC)
    world.store.plan("node", TARGET_NODE)
    assert tree(world.root) == before


def test_a_plan_creates_the_instance_key_on_first_use_and_nothing_else(tmp_path):
    w = build_world(tmp_path, with_key=False)
    before = tree(w.root)
    w.store.plan("source", SRC)
    after = tree(w.root)
    assert set(after) - set(before) == {KEY_RELPATH.as_posix()}
    assert {k: v for k, v in after.items() if k != KEY_RELPATH.as_posix()} == before
    assert (w.root / KEY_RELPATH).stat().st_mode & 0o777 == 0o600


def test_a_node_plan_names_the_node_and_its_sources(world):
    plan = world.store.plan("node", TARGET_NODE)
    assert len(plan.data["nodes"]) == 1 and plan.data["counts"]["node_files"] == 2 * 3 - 1
    assert plan.data["counts"]["processed_chunks"] == 2  # the chunks of the source it cites


def test_a_plan_with_no_match_is_an_error_that_names_nothing(world):
    with pytest.raises(PurgeError) as caught:
        world.store.plan("node", "node:chem:absent-thing")
    assert "absent-thing" not in str(caught.value)
    with pytest.raises(PurgeError):
        world.store.plan("source", "src:doc:never-seen")
    with pytest.raises(PurgeError):
        world.store.plan("planet", "x")
    with pytest.raises(PurgeError):
        world.store.plan("node", "not an id")


def test_a_missing_key_with_keyed_rows_makes_plan_and_apply_refuse(world):
    run(world)  # a purge leaves purged_* rows behind
    (world.root / KEY_RELPATH).unlink()
    with pytest.raises(MissingInstanceKey):
        world.store.plan("source", KEEP)
    assert not (world.root / KEY_RELPATH).exists()  # never recreated silently


def test_git_tracked_paths_are_listed_with_node_names_redacted(world):
    import subprocess

    env = {"GIT_CONFIG_GLOBAL": os.devnull, "HOME": str(world.root), "PATH": os.environ["PATH"]}

    def git(*args):
        subprocess.run(["git", *args], cwd=world.root, env=env, check=True, capture_output=True)

    git("init", "-q")
    git("add", "graph/.snapshots", "queue/flags")
    plan = world.store.plan("source", SRC)
    paths = plan.data["git_tracked_paths"]
    assert any(p.endswith("manifest.json") for p in paths)
    assert not any(CANARY in p or "keeper" in p for p in paths)
    assert any("/nodes/redacted-" in p for p in paths)


# -- the gate (US-313, R328) -------------------------------------------------------------------


def _fake_slack_token() -> str:
    return "xox" + "b-" + "1234567890" + "abcdef"


@pytest.mark.parametrize(
    ("override", "fragment"),
    [
        ({"actor": "agent:curator"}, "human"),
        ({"actor": "tj"}, "human"),
        ({"actor": "human:"}, "human"),
        ({"env": {"OPENRIG_SESSION_NAME": "x"}}, "agent harness"),
        ({"env": {"CLAUDECODE": "1"}}, "agent harness"),
        ({"env": {"CLAUDE_CODE_ENTRYPOINT": "cli"}}, "agent harness"),
        ({"reason": "x" * 201}, "over 200"),
        ({"reason": _fake_slack_token()}, "scanner"),
        ({"confirm": no}, "confirmation"),
    ],
)
def test_each_gate_refusal_writes_nothing(world, override, fragment):
    plan = world.store.plan("source", SRC)
    before = tree(world.root)
    opts = {"actor": "human:tj", "confirm": yes, "env": {}, "clock": world.clock, **override}
    with pytest.raises(PurgeRefused) as caught:
        world.store.apply("source", SRC, plan.sha256, **opts)
    assert fragment in str(caught.value)
    for leak in (CANARY, SRC, TARGET_NODE, _fake_slack_token()):
        assert leak not in str(caught.value)
    assert tree(world.root) == before


@pytest.mark.parametrize("sha", ["", "abc", "g" * 64, "A" * 64])
def test_a_malformed_plan_sha_is_refused(world, sha):
    before = tree(world.root)
    with pytest.raises(PurgeRefused):
        world.store.apply("source", SRC, sha, actor="human:tj", confirm=yes, env={})
    assert tree(world.root) == before


def test_a_changed_plan_is_refused(world):
    plan = world.store.plan("source", SRC)
    append_flag(
        world.root,
        GapFlag(
            flag_id="flag:cccccccccccccccc",
            ts=world.clock.now(),
            kind="gap",
            effective_scopes=["instance"],
            intent=f"about {SRC}",
            detail="d",
            graph_revision="3",
        ),
        clock=world.clock,
    )
    before = tree(world.root)
    with pytest.raises(PurgeRefused, match="plan changed"):
        world.store.apply("source", SRC, plan.sha256, actor="human:tj", confirm=yes, env={})
    assert tree(world.root) == before


def test_a_wrong_sha_is_refused(world):
    world.store.plan("source", SRC)
    before = tree(world.root)
    with pytest.raises(PurgeRefused):
        world.store.apply("source", SRC, "0" * 64, actor="human:tj", confirm=yes, env={})
    assert tree(world.root) == before


def test_apply_refuses_while_the_watcher_holds_its_lock(world):
    import fcntl

    from hakf.cli import WATCH_LOCK_RELPATH

    lock = world.root / WATCH_LOCK_RELPATH
    lock.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(lock, os.O_RDWR | os.O_CREAT, 0o600)
    fcntl.flock(fd, fcntl.LOCK_EX)
    try:
        plan = world.store.plan("source", SRC)
        before = tree(world.root)
        with pytest.raises(PurgeRefused, match="watch lock"):
            world.store.apply("source", SRC, plan.sha256, actor="human:tj", confirm=yes, env={})
        assert tree(world.root) == before
    finally:
        os.close(fd)


def test_the_default_confirmer_needs_a_dev_tty(world, monkeypatch):
    from hakf.confirm import NotInteractive

    real = os.open

    def no_tty(path, *a, **k):
        if path == "/dev/tty":
            raise OSError(errno.ENXIO, "No such device or address")
        return real(path, *a, **k)

    monkeypatch.setattr("hakf.store.purge.os.open", no_tty)
    plan = world.store.plan("source", SRC)
    before = tree(world.root)
    with pytest.raises(NotInteractive):
        world.store.apply("source", SRC, plan.sha256, actor="human:tj", env={})
    assert tree(world.root) == before


def test_the_suite_guard_stops_a_test_reaching_the_real_dev_tty():
    from hakf.store import purge

    with pytest.raises(AssertionError, match="a test reached the real /dev/tty"):
        purge.tty_confirm("s", "x")


def test_the_confirmer_is_told_the_first_12_hex_and_not_the_target(world):
    seen = []

    def spy(summary: str, expected: str) -> bool:
        seen.append((summary, expected))
        return True

    plan = world.store.plan("source", SRC)
    world.store.apply(
        "source", SRC, plan.sha256, actor="human:tj", confirm=spy, env={}, clock=world.clock
    )
    ((summary, expected),) = seen
    assert expected == plan.sha256[:12] and expected not in summary
    assert CANARY not in summary and SRC not in summary


PROMPT = b"Type the first 12 characters of the plan sha to apply it: "


@pytest.fixture
def socket_tty(monkeypatch):
    """Make ``/dev/tty`` one end of a socket pair and return the other end (no terminal)."""
    near, far = socket.socketpair()
    real = os.open

    def fake(path, *a, **k):
        return os.dup(near.fileno()) if path == "/dev/tty" else real(path, *a, **k)

    monkeypatch.setattr("hakf.store.purge.os.open", fake)
    with near, far:
        yield far


@pytest.mark.parametrize(
    ("typed", "ok"),
    [(b"abcdef012345\n", True), (b"ABCDEF012345\n", True), (b"nope\n", False)],
)
def test_tty_confirm_compares_what_was_typed(socket_tty, monkeypatch, typed, ok):
    from hakf.store import purge

    shown: list[bytes] = []

    class Spy(io.TextIOWrapper):
        def readline(self, *a):
            # Non-blocking: the summary and prompt must already be out before the read.
            shown.append(socket_tty.recv(4096, socket.MSG_DONTWAIT))
            return super().readline(*a)

    monkeypatch.setattr("hakf.store.purge.io.TextIOWrapper", Spy)
    socket_tty.sendall(typed)
    assert purge.tty_confirm("summary", "abcdef012345") is ok
    assert shown == [b"summary\n" + PROMPT]


def test_a_close_time_flush_error_never_masks_the_read_error(socket_tty, monkeypatch):
    from hakf.store import purge

    streams: list[io.TextIOWrapper] = []

    class Broken(io.TextIOWrapper):
        failed = False

        def readline(self, *a):
            streams.append(self)
            self.failed = True
            raise OSError(errno.EIO, "hangup")

        def flush(self):
            if self.failed:
                raise OSError(errno.EPIPE, "broken pipe")
            super().flush()

    monkeypatch.setattr("hakf.store.purge.io.TextIOWrapper", Broken)
    with pytest.raises(OSError) as caught:
        purge.tty_confirm("summary", "abcdef012345")
    assert caught.value.errno == errno.EIO
    (stream,) = streams
    assert stream.closed and stream.buffer.closed


# -- the canary (US-314) -----------------------------------------------------------------------


def _all_bytes(root: Path) -> dict[str, bytes]:
    return tree(root)


def test_the_canary_is_gone_from_the_whole_instance_root(world):
    plan, result = run(world, reason="a request")
    assert result.revision_before == 3 and result.revision_after == 4 and not result.resumed
    for text in (str(result), json.dumps(result.counts)):
        assert CANARY not in text
    plain = {
        "canary": hashlib.sha256(CANARY.encode()).hexdigest(),
        "target": hashlib.sha256(TARGET_NODE.encode()).hexdigest(),
        "source": hashlib.sha256(SRC.encode()).hexdigest(),
    }
    hits = []
    for rel, data in _all_bytes(world.root).items():
        if CANARY.encode() in data or any(h.encode() in data for h in plain.values()):
            hits.append(rel)
    assert hits == ["corpus/source.md"]
    assert not list((world.root / "queue" / "purge-pending").glob("*.json"))


def test_the_instance_still_validates_and_reads(world):
    from typer.testing import CliRunner

    from hakf.cli import app

    run(world)
    out = CliRunner().invoke(app, ["validate", "--root", str(world.root)])
    assert out.exit_code == 0, out.output
    view = world.store.read(frozenset({"public"}))
    assert {n.id for n in view.nodes} == {"node:chem:keeper", "node:chem:keeper-two"}
    assert view.revision == 4


def test_every_retained_snapshot_is_rewritten_and_keeps_its_number(world):
    before_etags = {
        r: json.loads((world.store._snapshots / str(r) / "manifest.json").read_text())
        for r in world.store._revisions()
    }
    run(world)
    assert world.store._revisions() == [2, 3, 4]  # the retention count of 3 holds (Q5 A)
    for rev in (2, 3):
        snap = world.store._snapshots / str(rev)
        manifest = json.loads((snap / "manifest.json").read_text())
        assert manifest["revision"] == rev
        assert manifest["canon_sha256"] == before_etags[rev]["canon_sha256"]
        assert manifest["base_revision"] == before_etags[rev]["base_revision"]
        assert manifest["created_at"] == before_etags[rev]["created_at"]
        assert len(manifest["purge_ids"]) == 1
        assert not [p for p in (snap / "nodes").glob("*") if CANARY in p.name]
    assert not list(world.store._snapshots.glob(".purge-*"))
    assert not list(world.store._snapshots.glob(".tmp-*"))


def test_etags_change_only_for_rewritten_snapshots(world):
    from hakf.store.git_markdown import _etag

    assert _etag(3, "c") == _etag(3, "c", ()) != _etag(3, "c", ("p",))
    assert _etag(3, "c", ("b", "a")) == _etag(3, "c", ("a", "b"))
    before = world.store.current().etag
    run(world)
    assert world.store.current().etag != before


def test_staged_bundles_logs_and_sqlite_rows_are_scrubbed(world):
    run(world)
    assert world.store.list_bundles() == [world.bundles["b5"], world.bundles["b6"]]
    assert [f["flag_id"] for f in read_flags(world.root) if f["kind"] == "gap"] == [
        "flag:bbbbbbbbbbbbbbbb"
    ]
    assert read_resolved_ids(world.root) == {"flag:bbbbbbbbbbbbbbbb"}
    assert not (world.root / DISCARDED_RELPATH).read_text()
    import sqlite3

    db = sqlite3.connect(world.root / "queue" / "state" / "connector_state.sqlite")
    assert db.execute("SELECT COUNT(*) FROM processed_chunks").fetchone() == (1,)
    assert db.execute("SELECT COUNT(*) FROM work_items").fetchone() == (1,)
    assert db.execute("SELECT COUNT(*) FROM purged_chunks").fetchone() == (2,)
    assert db.execute("SELECT COUNT(*) FROM purged_sources").fetchone() == (1,)
    purged = {r[0] for r in db.execute("SELECT bundle_id FROM purged_bundles")}
    assert world.bundles["b4"] in purged and world.bundles["b1"] in purged
    assert world.bundles["b3"] not in purged
    assert db.execute("PRAGMA wal_checkpoint(PASSIVE)").fetchone()[0] == 0
    wal = world.root / "queue" / "state" / "connector_state.sqlite-wal"
    assert not wal.exists() or wal.stat().st_size == 0
    db.close()


def test_the_tombstone_is_one_hashes_only_line(world):
    plan, result = run(world, reason="requested by the owner")
    (line,) = (world.root / PURGES_RELPATH).read_text().splitlines()
    record = json.loads(line)
    assert set(record) == {
        "purge_id",
        "kind",
        "target_sha256",
        "actor",
        "ts",
        "reason",
        "plan_sha256",
        "counts",
        "revision_before",
        "revision_after",
        "bundle_ids_removed",
    }
    assert record["purge_id"] == plan.purge_id and record["actor"] == "human:tj"
    assert record["target_sha256"] == hmac_sha256_hex(KEY, f"source:{SRC}")
    assert record["bundle_ids_removed"] == plan.data["bundle_ids"]
    assert CANARY not in line and SRC not in line and TARGET_NODE not in line
    assert result.limits == LIMITS and any("outside the instance root" in x for x in LIMITS)


# -- trust (RT-306 A) --------------------------------------------------------------------------


def test_trust_counters_and_state_are_left_alone_and_one_advisory_flag_is_raised(world):
    def ledger(rev):
        path = world.store._snapshots / str(rev) / "trust_ledger.json"
        return json.loads(path.read_text())

    before = ledger(3)

    def strip(data):
        out = json.loads(json.dumps(data))
        for entry in out["templates"].values():
            for row in entry["history"]:
                row.pop("reason")
        return out

    run(world)
    after = ledger(4)
    assert strip(after) == strip(before)  # counters, states, rows: identical but for the reasons
    reasons = [r["reason"] for r in after["templates"][TEMPLATE]["history"]]
    assert reasons[0].startswith("purged:") and reasons[1].startswith("purged:")
    assert reasons[2] == "third"
    assert CANARY not in json.dumps(after)
    (flag,) = [f for f in read_flags(world.root) if f["kind"] == "purge_affected_template"]
    assert flag["node_refs"] == []
    assert json.loads(flag["detail"]) == {"removed_bundles": 2, "template_id": TEMPLATE}
    assert flag["flag_id"].startswith("flag:purge-affected:") and len(flag["flag_id"]) == 36
    assert not blocks(flag, set())  # advisory: it never blocks HOTL promotion (F1)


def test_the_advisory_flag_does_not_block_auto_promotion(world):
    from hakf.queue.resolutions import unresolved_flags

    run(world)
    snapshot = {n.id: n for n in world.store.read(frozenset({"public"})).nodes}
    assert unresolved_flags(world.root, TEMPLATE, snapshot) == 0


# -- filter exactness (US-333, R332) -----------------------------------------------------------


def _compile_files(store: GitMarkdownStore, snap: Path) -> bytes:
    nodes = [load_node(p) for p in sorted((snap / "nodes").glob("*.md"))]
    edges = [
        Hyperedge.model_validate(yaml.safe_load(p.read_text()))
        for p in sorted((snap / "edges").glob("*.yaml"))
    ]
    graph = HypergraphCompiler(TemplateRegistry.load(store.root / "canon")).compile(nodes, edges)
    return dumps_compiled(graph).encode()


def test_the_filtered_graph_equals_a_compile_of_the_filtered_files(world):
    run(world)
    for rev in (2, 3):
        snap = world.store._snapshots / str(rev)
        assert (snap / "hypergraph.json").read_bytes() == _compile_files(world.store, snap)
    snap = world.store._snapshots / "4"
    assert (snap / "hypergraph.json").read_bytes() == _compile_files(world.store, snap)


def test_a_shared_edge_is_removed_whole_and_an_unrelated_one_stays(world):
    run(world)
    snap = world.store._snapshots / "3"
    names = sorted(p.stem for p in (snap / "edges").glob("*.yaml"))
    assert names == ["edge__kept"]
    graph = json.loads((snap / "hypergraph.json").read_text())
    assert [e["id"] for e in graph["edges"]] == ["edge:kept"]
    assert sorted(graph["incidence"]) == ["node:chem:keeper", "node:chem:keeper-two"]


def test_a_node_purge_leaves_the_other_nodes_of_the_source(world):
    _, result = run(world, "node", TARGET_NODE)
    view = world.store.read(frozenset({"public"}))
    assert TARGET_NODE not in {n.id for n in view.nodes}
    # the staged bundle held another node of the source: it goes only when it holds the target
    assert world.bundles["b4"] in world.store.list_bundles()
    assert result.revision_after == 4


# -- the denylist (US-316, R316, R327) ---------------------------------------------------------


class _Stub:
    unratified: list = []
    cursor_updates: dict = {}
    in_transaction = None
    connector_id = "stub"

    def __init__(self, text: str) -> None:
        from hakf.core.models import SourceEnvelope

        self.envelope = SourceEnvelope(
            source_id=SRC,
            source_type="doc",
            acl_scopes=["instance"],
            path="corpus/source.md",
            text=text,
            sha256=hashlib.sha256(text.encode()).hexdigest(),
            fetched_at=NOW,
        )

    def scan(self):
        yield self.envelope


def test_an_unchanged_source_enqueues_nothing_and_a_changed_one_only_new_chunks(world):
    from hakf.connectors.chunking import chunk_envelope

    original = _Stub("# Intro\n\nfirst " + CANARY + "\n\nsecond " + CANARY + "\n")
    chunks = list(chunk_envelope(original.envelope))
    state = world.state
    for c in chunks:  # make the two chunks the processed rows a purge would erase
        state.commit_chunks("stub", "scan", "w", [c])
    state.close()
    plan = world.store.plan("source", SRC)
    world.store.apply(
        "source", SRC, plan.sha256, actor="human:tj", confirm=yes, env={}, clock=world.clock
    )
    stage = StageA(world.root, clock=world.clock)
    assert stage.ingest(original) == []
    changed = _Stub("# Intro\n\nfirst " + CANARY + "\n\nsecond " + CANARY + "\n\nthird, new\n")
    fresh = stage.ingest(changed)
    assert [i.payload["text"] for i in fresh] == ["third, new"]


def test_approve_refuses_a_purged_bundle_id(world):
    run(world)
    with pytest.raises(ApprovalRefused, match="purge"):
        approve(world.root, world.bundles["b4"], "human:tj", lambda _s: True, store=world.store)


def test_stage_a_refuses_to_run_without_the_key_once_rows_are_purged(world):
    run(world)
    (world.root / KEY_RELPATH).unlink()
    with pytest.raises(MissingInstanceKey):
        StageA(world.root, clock=world.clock).ingest(_Stub("# T\n\nsomething\n"))


# -- appenders and readers ---------------------------------------------------------------------


def test_an_appender_racing_a_log_rewrite_loses_no_line(world):
    from hakf.store.purge import _HeldLog

    held = _HeldLog(flags_path(world.root))
    started = threading.Event()
    errors: list[BaseException] = []

    def appender():
        started.set()
        try:
            append_flag(
                world.root,
                GapFlag(
                    flag_id="flag:dddddddddddddddd",
                    ts=world.clock.now(),
                    kind="gap",
                    effective_scopes=["instance"],
                    intent="raced",
                    detail="d",
                    graph_revision="3",
                ),
                clock=world.clock,
            )
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    thread = threading.Thread(target=appender)
    thread.start()
    started.wait(5)
    import time

    time.sleep(0.3)  # the appender is now blocked on the old inode's flock
    assert thread.is_alive()
    held.rewrite(lambda rec: rec["flag_id"] == "flag:aaaaaaaaaaaaaaaa")
    held.close()
    thread.join(10)
    assert not errors
    ids = [f["flag_id"] for f in read_flags(world.root)]
    assert "flag:dddddddddddddddd" in ids and "flag:aaaaaaaaaaaaaaaa" not in ids


def test_a_reader_during_the_older_snapshot_swap_sees_one_revision(world):
    seen: list[tuple[int, set[str]]] = []

    def fault(point: str) -> None:
        if point == "mid-snapshot":
            view = world.store.read(frozenset({"public"}))
            seen.append((view.revision, {n.id for n in view.nodes}))

    run(world, fault=fault)
    assert seen and all(rev == 4 for rev, _ in seen)
    assert all(ids == {"node:chem:keeper", "node:chem:keeper-two"} for _, ids in seen)


def test_read_starts_over_when_the_manifest_changes_under_it(world, monkeypatch):
    calls = {"n": 0}
    real = GitMarkdownStore._read_snapshot

    def flaky(self, ref, scopes, when):
        calls["n"] += 1
        view = real(self, ref, scopes, when)
        if calls["n"] == 1:
            path = ref.path / "manifest.json"
            path.write_bytes(path.read_bytes() + b" ")  # a purge rewrote it mid-read
        return view

    monkeypatch.setattr(GitMarkdownStore, "_read_snapshot", flaky)
    view = world.store.read(frozenset({"public"}))
    assert calls["n"] == 2 and view.revision == 3


def test_mcp_exposes_no_purge():
    import hakf.mcp_server as mcp
    import hakf.mcp_stdio as stdio

    for module in (mcp, stdio):
        names = [n for n in dir(module) if "purge" in n.lower()]
        assert names == [n for n in names if n in {"PurgeInProgress"}]
    assert not [n for n in dir(mcp.Surface) if "purge" in n.lower()]
    assert "purge" not in Path(stdio.__file__).read_text().replace("PurgeInProgress", "").lower()


def test_apply_purge_is_not_reachable_from_auto_promote_or_curate():
    root = Path(__file__).resolve().parents[2] / "src" / "hakf"
    for rel in ("curate/approve.py", "curate/curator.py", "curate/bootstrap.py", "mcp_server.py"):
        assert "apply_purge" not in (root / rel).read_text()
        assert "store.purge" not in (root / rel).read_text()


def test_purge_does_not_change_a_frozen_protocol():
    import subprocess
    import sys

    out = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "tests/unit/test_protocols_frozen.py"],
        cwd=Path(__file__).resolve().parents[2],
        capture_output=True,
        text=True,
    )
    assert out.returncode == 0, out.stdout[-500:]


# -- the CLI -----------------------------------------------------------------------------------


def test_the_cli_prints_a_plan_and_applies_it_through_the_confirmer(world, monkeypatch):
    from typer.testing import CliRunner

    import hakf.cli as cli

    for name in ("OPENRIG_SESSION_NAME", "CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(cli, "_purge_confirmer", lambda: yes)
    runner = CliRunner()
    shown = runner.invoke(cli.app, ["purge", "source", SRC, "--root", str(world.root)])
    assert shown.exit_code == 0 and CANARY not in shown.output and SRC not in shown.output
    sha = next(x for x in shown.output.splitlines() if x.startswith("plan_sha256: ")).split()[1]
    bare = runner.invoke(cli.app, ["purge", "source", SRC, "--root", str(world.root), "--apply"])
    assert bare.exit_code == 2 and "--plan-sha" in bare.output
    both = runner.invoke(cli.app, ["purge", "source", "--root", str(world.root)])
    assert both.exit_code == 2
    out = runner.invoke(
        cli.app,
        ["purge", "source", SRC, "--root", str(world.root), "--apply", "--plan-sha", sha],
    )
    assert out.exit_code == 0, out.output
    assert "revision 3 -> 4" in out.output and "limit:" in out.output
    assert CANARY not in out.output and SRC not in out.output


def test_the_cli_reads_the_target_from_a_file(world, monkeypatch, tmp_path):
    from typer.testing import CliRunner

    import hakf.cli as cli

    target = tmp_path / "target.txt"
    target.write_text(SRC + "\n")
    out = CliRunner().invoke(
        cli.app, ["purge", "source", "--target-file", str(target), "--root", str(world.root)]
    )
    assert out.exit_code == 0 and "plan_sha256" in out.output and SRC not in out.output


def test_the_cli_refuses_inside_an_agent_harness(world, monkeypatch):
    from typer.testing import CliRunner

    import hakf.cli as cli

    monkeypatch.setenv("CLAUDECODE", "1")
    monkeypatch.setattr(cli, "_purge_confirmer", lambda: yes)
    plan = world.store.plan("source", SRC)
    before = tree(world.root)
    out = CliRunner().invoke(
        cli.app,
        ["purge", "source", SRC, "--root", str(world.root), "--apply", "--plan-sha", plan.sha256],
    )
    assert out.exit_code == 1 and "agent harness" in out.output
    assert tree(world.root) == before


# -- the canary through the real pipeline (US-314) -----------------------------------------------


def test_the_canary_planted_through_local_fs_is_gone_after_a_purge(tmp_path):
    """local_fs -> Stage A -> bootstrap -> human approve -> 3 revisions -> purge by source."""
    from hakf.curate.approve import record_human_edit
    from hakf.curate.bootstrap import bootstrap

    root = tmp_path / "inst"
    root.mkdir()
    clock = FixedClock(NOW)
    init_instance(root, "human:test", lambda _s: True, clock)
    store = GitMarkdownStore.init(root, clock)
    corpus = root / "corpus"
    corpus.mkdir()
    source = corpus / "canary.md"
    source.write_text(
        f"# {CANARY.capitalize()} widget\n\n"
        f"The {CANARY} widget is calibrated every quarter by the maintenance team.\n\n"
        f"A {CANARY} widget must be logged when it is replaced.\n"
    )
    (root / "config" / "connectors.yaml").write_text(
        yaml.safe_dump(
            {"roots": [{"path": "corpus", "source_type": "doc", "acl_scopes": ["public"]}]}
        )
    )
    report = bootstrap(root, clock=clock, store=store)
    assert report.bundle_id, report.skipped
    assert approve(root, report.bundle_id, "human:tj", lambda _s: True, clock=clock, store=store)
    for distance in (0.1, 0.2):  # two more revisions, each carrying the node
        record_human_edit(root, TEMPLATE, distance, "human:tj", lambda _s: True, clock=clock)
    view = store.read(frozenset({"public"}))
    assert view.revision == 3 and any(CANARY in n.id for n in view.nodes)
    source_id = f"local_fs:{source.resolve()}"
    node_id = next(n.id for n in view.nodes if CANARY in n.id)
    append_flag(
        root,
        GapFlag(
            flag_id="flag:0123456789abcdef",
            ts=clock.now(),
            kind="gap",
            effective_scopes=["public"],
            intent=f"gap about {CANARY}",
            node_refs=[f"{node_id}@v1"],
            detail="d",
            graph_revision="3",
        ),
        clock=clock,
    )
    plan = store.plan("source", source_id)
    assert CANARY not in plan.render() and plan.data["nodes"]
    result = store.apply(
        "source", source_id, plan.sha256, actor="human:tj", confirm=yes, env={}, clock=clock
    )
    assert result.revision_after == 4
    plain = [hashlib.sha256(x.encode()).hexdigest() for x in (CANARY, node_id, source_id)]
    hits = [
        rel
        for rel, data in tree(root).items()
        if CANARY.encode() in data or any(h.encode() in data for h in plain)
    ]
    assert hits == ["corpus/canary.md"]
    assert not any(CANARY in n.id for n in store.read(frozenset({"public"})).nodes)
    from typer.testing import CliRunner

    from hakf.cli import app

    assert CliRunner().invoke(app, ["validate", "--root", str(root)]).exit_code == 0


# -- U1: the plan is recomputed under every lock (audit round 1, probes P1/P1b/P1c/P1d) ---------


def _state_rows(root: Path, sql: str) -> list[tuple]:
    import sqlite3

    db = sqlite3.connect(root / "queue" / "state" / "connector_state.sqlite")
    try:
        return db.execute(sql).fetchall()
    finally:
        db.close()


def _pending(root: Path) -> list[Path]:
    return list((root / "queue" / "purge-pending").glob("*.json"))


def _stable(root: Path) -> dict[str, bytes]:
    """The tree without lock files (a lock file's creation is the lock, not a write)."""
    return {k: v for k, v in tree(root).items() if not k.endswith(".lock")}


def _promote_target_v3(w: World) -> int:
    manifest = {"base_revision": w.store.current().revision, "actor": "human:x", "route": "t"}
    v3 = node(TARGET_NODE, SRC, 3, supersedes_version=2, supersedes_dimension="context")
    return w.store.promote(w.store.stage_bundle(manifest, [v3], [], []), ledger_update=lambda d: d)


def _late_chunk(w: World) -> None:
    text = f"third {CANARY}"
    digest = hashlib.sha256(f"{SRC}\0{text}".encode()).hexdigest()
    state = StateStore(w.root, w.clock)
    state.commit_chunks("stub", "scan", "x", [Chunk(SRC, "Intro", text, digest, {})])
    state.close()


def _stage_late_bundle(w: World) -> None:
    manifest = {"base_revision": w.store.current().revision, "actor": "human:x", "route": "t"}
    w.store.stage_bundle(manifest, [node(f"node:chem:{CANARY}-late", SRC)], [], [])


def _race_then_refuse_then_purge(w: World, race) -> None:
    """A writer lands in the confirm window: apply refuses with no journal; a re-plan then works."""
    plan = w.store.plan("source", SRC)

    def confirm_then_race(_summary: str, _expected: str) -> bool:
        race(w)
        return True

    with pytest.raises(PurgeRefused, match="plan changed"):
        w.store.apply(
            "source", SRC, plan.sha256, actor="human:tj", confirm=confirm_then_race, env={},
            clock=w.clock,
        )  # fmt: skip
    assert _pending(w.root) == []  # nothing published, so no writer is locked out
    again = w.store.plan("source", SRC)
    assert again.sha256 != plan.sha256
    w.store.apply("source", SRC, again.sha256, actor="human:tj", confirm=yes, env={}, clock=w.clock)
    _only_source_and_pruned_ledger_rows(w)


def _only_source_and_pruned_ledger_rows(w: World) -> None:
    """The canary is only in the source file: a purge scrubs the rows of pruned bundles too (R342).

    A late promote prunes revision 1 (retention 3), and with it the only record that bundle b1
    carried the target; the row's ``reason`` is scrubbed because no retained manifest lists b1.
    """
    for rel, data in tree(w.root).items():
        assert CANARY.encode() not in data or rel == "corpus/source.md", rel


def test_a_promote_in_the_confirm_window_refuses_cleanly(world):
    _race_then_refuse_then_purge(world, _promote_target_v3)


def test_two_promotes_in_the_confirm_window_do_not_wedge_the_instance(world):
    def two(w: World) -> None:
        _promote_target_v3(w)
        manifest = {"base_revision": w.store.current().revision, "actor": "human:x", "route": "t"}
        v4 = node(TARGET_NODE, SRC, 4, supersedes_version=3, supersedes_dimension="context")
        w.store.promote(w.store.stage_bundle(manifest, [v4], [], []), ledger_update=lambda d: d)

    _race_then_refuse_then_purge(world, two)


def test_a_staged_bundle_in_the_confirm_window_refuses_cleanly(world):
    _race_then_refuse_then_purge(world, _stage_late_bundle)


def test_a_stage_a_commit_in_the_confirm_window_refuses_cleanly(world):
    _race_then_refuse_then_purge(world, _late_chunk)


def test_a_stage_a_commit_after_the_locks_and_before_the_journal_refuses_cleanly(
    world, monkeypatch
):
    """Stage A takes only the SQLite lock, so it can land once purge holds the file locks."""
    from hakf.store import purge as purge_mod

    real = purge_mod.curate_lock
    hit = []

    def lock_then_ingest(root):
        cm = real(root)

        class Wrapped:
            def __enter__(self):
                out = cm.__enter__()
                hit.append(1)
                _late_chunk(world)
                return out

            def __exit__(self, *exc):
                return cm.__exit__(*exc)

        return Wrapped()

    monkeypatch.setattr(purge_mod, "curate_lock", lock_then_ingest)
    plan = world.store.plan("source", SRC)
    before = _stable(world.root)
    with pytest.raises(PurgeRefused, match="plan changed"):
        world.store.apply(
            "source", SRC, plan.sha256, actor="human:tj", confirm=yes, env={}, clock=world.clock
        )
    assert hit and _pending(world.root) == []
    after = _stable(world.root)
    changed = {k for k in after if after[k] != before.get(k)}
    assert changed <= {
        "queue/state/connector_state.sqlite",
        "queue/state/connector_state.sqlite-wal",
    }


def test_an_unrelated_writer_in_the_confirm_window_does_not_stop_the_purge(world):
    """A node-free bundle does not change the plan, so the locked recompute still matches."""
    plan = world.store.plan("source", SRC)

    def confirm_then_stage(_summary: str, _expected: str) -> bool:
        manifest = {
            "base_revision": world.store.current().revision,
            "actor": "human:x",
            "route": "t",
        }
        world.store.stage_bundle(manifest, [], [], [])
        return True

    result = world.store.apply(
        "source", SRC, plan.sha256, actor="human:tj", confirm=confirm_then_stage, env={},
        clock=world.clock,
    )  # fmt: skip
    assert result.revision_after == 4
    assert [r for r, d in tree(world.root).items() if CANARY.encode() in d] == ["corpus/source.md"]


def test_a_refusal_under_the_locks_releases_them(world):
    plan = world.store.plan("source", SRC)
    _late_chunk(world)
    with pytest.raises(PurgeRefused):
        world.store.apply(
            "source", SRC, plan.sha256, actor="human:tj", confirm=yes, env={}, clock=world.clock
        )
    _promote_target_v3(world)  # the store lock, and every other, is free again


def test_step_one_never_adopts_a_revision_it_did_not_build(world):
    from hakf.store import purge as purge_mod

    plan = world.store.plan("source", SRC)

    def fault(point: str) -> None:
        if point == "after-journal":  # a rogue promote slips in even though writers refuse
            raise RuntimeError("stop here")

    with pytest.raises(RuntimeError):
        world.store.apply(
            "source", SRC, plan.sha256, actor="human:tj", confirm=yes, env={}, clock=world.clock,
            fault=fault,
        )  # fmt: skip
    # the journal is out and revision 4 appears from somewhere else: a resume must refuse it
    store = world.store
    (store._snapshots / "4").mkdir()
    for part in ("nodes", "edges"):
        (store._snapshots / "4" / part).mkdir()
    store._swap_pointer(4)
    with pytest.raises(purge_mod.PurgeFailed):
        world.store.apply(
            "source", SRC, plan.sha256, actor="human:tj", confirm=yes, env={}, clock=world.clock
        )


def test_step_one_fails_when_a_target_is_left_in_the_new_revision(world, monkeypatch):
    from hakf.store import purge as purge_mod

    monkeypatch.setattr(purge_mod, "_filter_files", lambda *_a: None)
    plan = world.store.plan("source", SRC)
    with pytest.raises(purge_mod.PurgeFailed, match="still holds"):
        world.store.apply(
            "source", SRC, plan.sha256, actor="human:tj", confirm=yes, env={}, clock=world.clock
        )


# -- U2: every tracked path under the instance root ---------------------------------------------


def test_git_tracked_paths_list_every_tracked_path_under_the_root(world):
    import subprocess

    env = {"GIT_CONFIG_GLOBAL": os.devnull, "HOME": str(world.root), "PATH": os.environ["PATH"]}
    subprocess.run(["git", "init", "-q"], cwd=world.root, env=env, check=True)
    subprocess.run(
        ["git", "add", "corpus/source.md", "config", "graph/.snapshots"],
        cwd=world.root, env=env, check=True,
    )  # fmt: skip
    paths = world.store.plan("source", SRC).data["git_tracked_paths"]
    assert "corpus/source.md" in paths
    assert any(p.startswith("config/") for p in paths)
    assert not any(CANARY in p for p in paths)


# -- R341: a node purge removes only its own chunk rows (audit probe P2) -----------------------


def _p2_world(tmp_path: Path):
    """The world plus an unrelated node U of the same source and an unrelated pending item."""
    w = build_world(tmp_path)
    other = {**_prov(SRC, "Other"), "quote_snippet": "unrelated"}
    u = make_node("node:chem:unrelated-fact", 1, title="Unrelated fact", provenance=[other])
    manifest = {"base_revision": w.store.current().revision, "actor": "human:x", "route": "t"}
    w.store.promote(w.store.stage_bundle(manifest, [u], [], []), ledger_update=lambda d: d)
    text = "unrelated pending fact"
    digest = hashlib.sha256(f"{SRC}\0{text}".encode()).hexdigest()
    state = StateStore(w.root, w.clock)
    state.commit_chunks("stub", "scan", "y", [Chunk(SRC, "Other", text, digest, {})])
    state.close()
    append_flag(
        w.root,
        GapFlag(
            flag_id="flag:dddddddddddddddd",
            ts=w.clock.now(),
            kind="gap",
            effective_scopes=["instance"],
            intent=f"unrelated gap about {SRC}",
            detail="d",
            graph_revision="3",
        ),
        clock=w.clock,
    )
    return w, text, digest


def test_a_node_purge_removes_only_its_own_chunk_rows(tmp_path):
    w, text, digest = _p2_world(tmp_path)
    plan = w.store.plan("node", TARGET_NODE)
    counts = plan.data["counts"]
    assert counts["work_items"] == 2 and counts["processed_chunks"] == 2
    assert counts["chunk_unrelated"] == 1 and counts["work_items_unrelated"] == 1
    assert CANARY not in plan.render()
    w.store.apply("node", TARGET_NODE, plan.sha256, actor="human:tj", confirm=yes, env={},
                  clock=w.clock)  # fmt: skip
    served = {n.id for n in w.store.read(frozenset({"public"})).nodes}
    assert "node:chem:unrelated-fact" in served and TARGET_NODE not in served
    left = _state_rows(w.root, f"SELECT chunk_hash FROM processed_chunks WHERE source_id = '{SRC}'")
    assert left == [(digest,)]
    assert _state_rows(w.root, "SELECT chunk_hash FROM work_items WHERE state = 'pending'")
    assert _state_rows(w.root, f"SELECT 1 FROM work_items WHERE chunk_hash = '{digest}'")
    assert _state_rows(w.root, "SELECT * FROM purged_sources") == []
    assert len(_state_rows(w.root, "SELECT * FROM purged_chunks")) == 2
    # the unrelated flag line that names the source is kept (step 4 drops only the node's own)
    assert "flag:dddddddddddddddd" in {f["flag_id"] for f in read_flags(w.root)}
    # re-ingest: the kept chunk enqueues nothing, T's chunks stay refused, a new chunk is admitted
    state = StateStore(w.root, w.clock)
    kept = Chunk(SRC, "Other", text, digest, {})
    assert state.commit_chunks("stub", "scan", "z", [kept]) == []
    first = hashlib.sha256(f"{SRC}\0first {CANARY}".encode()).hexdigest()
    assert (
        state.commit_chunks(
            "stub", "scan", "z", [Chunk(SRC, "Intro", "first " + CANARY, first, {})]
        )
        == []
    )
    fresh = Chunk(SRC, "Intro", "brand new", hashlib.sha256(b"new").hexdigest(), {})
    assert len(state.commit_chunks("stub", "scan", "z", [fresh])) == 1
    state.close()


def test_a_source_purge_still_removes_every_chunk_row_and_writes_purged_sources(tmp_path):
    w, _text, _digest = _p2_world(tmp_path)
    plan = w.store.plan("source", SRC)
    assert plan.data["counts"]["chunk_unrelated"] == 0
    w.store.apply("source", SRC, plan.sha256, actor="human:tj", confirm=yes, env={}, clock=w.clock)
    assert _state_rows(w.root, f"SELECT 1 FROM processed_chunks WHERE source_id = '{SRC}'") == []
    assert len(_state_rows(w.root, "SELECT * FROM purged_sources")) == 1
    assert "flag:dddddddddddddddd" not in {f["flag_id"] for f in read_flags(w.root)}


# -- slice 13: the unattributable-reason scrub (R342) ------------------------------------------


def _promote_unrelated(w: World) -> int:
    """One promote past the retention count: it prunes revision 1, and b1 with it (probe P6)."""
    manifest = {"base_revision": w.store.current().revision, "actor": "human:x", "route": "t"}
    extra = node("node:chem:keeper-three", KEEP)
    bundle = w.store.stage_bundle(manifest, [extra], [], [])
    return w.store.promote(bundle, ledger_update=_ledger_row(bundle, "unrelated approval"))


def _ledgers(root: Path) -> dict[str, dict]:
    return {
        rel: json.loads(data)
        for rel, data in tree(root).items()
        if rel.endswith("trust_ledger.json")
    }


def _counters(ledger: dict) -> dict:
    """Everything but the history rows: the counters and the HITL/HOTL state (RT-306 A)."""
    return {
        tid: {k: v for k, v in entry.items() if k != "history"}
        for tid, entry in (ledger.get("templates") or {}).items()
    }


def _reasons(ledger: dict) -> dict[str, str]:
    return {
        row["bundle_id"]: row["reason"]
        for entry in (ledger.get("templates") or {}).values()
        for row in entry["history"]
    }


@pytest.mark.parametrize(
    ("kind", "target"), [("source", SRC), ("node", TARGET_NODE)], ids=["source", "node"]
)
def test_p6_a_pruned_bundles_reason_is_scrubbed_in_every_ledger(world, kind, target):
    _promote_unrelated(world)
    b1, b3 = world.bundles["b1"], world.bundles["b3"]
    pre = _ledgers(world.root)
    before = {rel: _counters(ledger) for rel, ledger in pre.items()}
    newest = _counters(pre[max(pre, key=lambda r: int(r.split("/")[2]))])
    assert CANARY in json.dumps(pre)  # the leak exists before the purge
    plan, result = run(world, kind, target)
    ledgers = _ledgers(world.root)
    assert ledgers and CANARY not in json.dumps(ledgers)
    if kind == "source":  # a node purge leaves the source's other nodes, which are named for it
        outside = [
            rel
            for rel, data in tree(world.root).items()
            if CANARY.encode() in data and rel != "corpus/source.md"
        ]
        assert outside == []
    for rel, ledger in ledgers.items():
        assert _counters(ledger) == before.get(rel, newest)  # counters and states are unchanged
        reasons = _reasons(ledger)
        if b1 in reasons:
            assert reasons[b1] == f"purged:{plan.purge_id}"
        if b3 in reasons:  # an attributable, unrelated row keeps its reason
            assert reasons[b3] == "third"
    assert str(result)  # the run completed


def test_p6_the_plan_counts_the_unattributable_rows_and_the_sha_covers_them(world):
    before = world.store.plan("source", SRC)
    assert before.data["counts"]["ledger_rows_unattributable"] == 0
    _promote_unrelated(world)
    after = world.store.plan("source", SRC)
    count = after.data["counts"]["ledger_rows_unattributable"]
    assert count >= 1  # b1's row, in every retained snapshot's ledger that still carries it
    assert after.sha256 != before.sha256
    tampered = json.loads(json.dumps(after.data))
    tampered["counts"]["ledger_rows_unattributable"] = count + 1
    from hakf.store.purge import _canonical

    assert hashlib.sha256(_canonical(tampered).encode()).hexdigest() != after.sha256
    assert CANARY not in json.dumps(after.data)


def test_the_limits_and_help_say_that_old_approvals_are_scrubbed():
    from typer.testing import CliRunner

    from hakf.cli import app

    assert any("cannot attribute" in line for line in LIMITS)
    out = CliRunner().invoke(app, ["purge", "source", "--help"], terminal_width=200).output
    assert "cannot attribute" in " ".join(out.split())


def test_a_second_purge_leaves_an_already_scrubbed_row_as_it_is(world):
    _promote_unrelated(world)
    plan, _ = run(world)
    first = _ledgers(world.root)
    plan2 = world.store.plan("node", "node:chem:keeper-three")
    world.store.apply(
        "node", "node:chem:keeper-three", plan2.sha256,
        actor="human:tj", confirm=yes, env={}, clock=world.clock,
    )  # fmt: skip
    for ledger in _ledgers(world.root).values():
        assert _reasons(ledger).get(world.bundles["b1"], f"purged:{plan.purge_id}") == (
            f"purged:{plan.purge_id}"
        )
    assert first
