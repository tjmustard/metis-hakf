"""Crash safety of ``hakf purge``: a fault at every named point, then a resume (US-317, R301)."""

import json
import sqlite3
from pathlib import Path

import pytest

from hakf.connectors.base import StateStore
from hakf.connectors.chunking import Chunk
from hakf.core.models import FlagResolution, GapFlag
from hakf.curate.approve import approve, auto_promote
from hakf.curate.bootstrap import bootstrap
from hakf.curate.discard import discard
from hakf.curate.stage_a import StageA
from hakf.mcp_server import Surface
from hakf.queue.flags import append_flag
from hakf.queue.purge_pending import PURGE_PENDING_RELPATH, PurgeInProgress
from hakf.queue.resolutions import append_resolution
from hakf.store.purge import FAULT_POINTS, PurgeRefused
from tests.unit.test_purge import (
    CANARY,
    SRC,
    World,
    _ledgers,
    _promote_unrelated,
    build_world,
    run,
    tree,
    yes,
)


class Crash(Exception):
    """Raised by a fault hook to stand in for a killed process."""


def crash_at(point: str, nth: int = 1):
    """A fault hook that raises on the ``nth`` time ``point`` is reached."""
    seen = {"n": 0}

    def hook(name: str) -> None:
        if name == point:
            seen["n"] += 1
            if seen["n"] == nth:
                raise Crash(point)

    return hook


def journals(root: Path) -> list[Path]:
    return sorted((root / PURGE_PENDING_RELPATH).glob("*.json"))


def dump(world: World) -> dict:
    """Every file and every SQLite row of the instance, for a byte-for-byte comparison."""
    files = {
        k: v
        for k, v in tree(world.root).items()
        if not k.startswith("queue/state/connector_state.sqlite")
    }
    db = sqlite3.connect(world.root / "queue" / "state" / "connector_state.sqlite")
    tables = {}
    for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"):
        tables[name] = sorted(map(repr, db.execute(f"SELECT * FROM {name}")))  # noqa: S608
    db.close()
    return {"files": files, "tables": tables}


@pytest.fixture(scope="module")
def reference(tmp_path_factory):
    """The end state of an uninterrupted purge, and the sha of its plan."""
    world = build_world(tmp_path_factory.mktemp("reference"))
    plan, _ = run(world)
    return plan.sha256, dump(world)


@pytest.mark.parametrize("point", FAULT_POINTS)
def test_a_crash_at_each_named_point_resumes_to_the_uninterrupted_end_state(
    tmp_path, reference, point
):
    sha, expected = reference
    world = build_world(tmp_path)
    plan = world.store.plan("source", SRC)
    assert plan.sha256 == sha  # two worlds, one key: the same plan
    with pytest.raises(Crash):
        world.store.apply(
            "source",
            SRC,
            sha,
            actor="human:tj",
            confirm=yes,
            env={},
            clock=world.clock,
            fault=crash_at(point),
        )
    assert [p.stem for p in journals(world.root)] == [sha[:16]]
    result = world.store.apply(
        "source", SRC, sha, actor="human:tj", confirm=yes, env={}, clock=world.clock
    )
    assert result.resumed is True
    assert not journals(world.root)
    assert dump(world) == expected


@pytest.fixture(scope="module")
def pruned_reference(tmp_path_factory):
    """The end state of an uninterrupted purge once retention has pruned revision 1 (R342)."""
    world = build_world(tmp_path_factory.mktemp("pruned-reference"))
    _promote_unrelated(world)
    plan, _ = run(world)
    return plan.sha256, dump(world)


@pytest.mark.parametrize("point", FAULT_POINTS)
def test_a_crash_resumes_to_the_same_scrubbed_ledgers_when_a_bundle_was_pruned(
    tmp_path, pruned_reference, point
):
    sha, expected = pruned_reference
    world = build_world(tmp_path)
    _promote_unrelated(world)
    assert world.store.plan("source", SRC).sha256 == sha
    with pytest.raises(Crash):
        run(world, fault=crash_at(point))
    world.store.apply("source", SRC, sha, actor="human:tj", confirm=yes, env={}, clock=world.clock)
    assert dump(world) == expected
    assert CANARY not in json.dumps(_ledgers(world.root))


def test_a_crash_between_the_two_renames_of_each_snapshot_resumes(tmp_path, reference):
    sha, expected = reference
    for nth in (1, 2):  # the first and the second older snapshot
        world = build_world(tmp_path / f"n{nth}")
        with pytest.raises(Crash):
            run(world, fault=crash_at("mid-snapshot", nth))
        missing = [r for r in (2, 3) if not (world.store._snapshots / str(r)).is_dir()]
        assert len(missing) == 1  # one revision is between its renames: tmp holds the new copy
        assert list(world.store._snapshots.glob(".purge-tmp-*"))
        world.store.apply(
            "source", SRC, sha, actor="human:tj", confirm=yes, env={}, clock=world.clock
        )
        assert dump(world) == expected
        assert world.store._revisions() == [2, 3, 4]  # the retention count held


def test_repeated_crashes_still_end_in_the_same_state(tmp_path, reference):
    sha, expected = reference
    world = build_world(tmp_path)
    for point in ("after-journal", "after-new-revision", "after-jsonl", "before-tombstone"):
        with pytest.raises(Crash):
            run(world, fault=crash_at(point)) if point == "after-journal" else (
                world.store.apply(
                    "source",
                    SRC,
                    sha,
                    actor="human:tj",
                    confirm=yes,
                    env={},
                    clock=world.clock,
                    fault=crash_at(point),
                )
            )
    world.store.apply("source", SRC, sha, actor="human:tj", confirm=yes, env={}, clock=world.clock)
    assert dump(world) == expected


def test_the_journal_is_written_before_any_destructive_step(tmp_path):
    world = build_world(tmp_path)
    before = tree(world.root)
    with pytest.raises(Crash):
        run(world, fault=crash_at("after-journal"))
    after = tree(world.root)
    changed = {k for k in after if after.get(k) != before.get(k)}
    changed -= {k for k in changed if k.startswith("queue/state/") or k.endswith(".lock")}
    assert changed == {f"{PURGE_PENDING_RELPATH.as_posix()}/{journals(world.root)[0].name}"}


def test_the_journal_holds_hashes_and_ids_only(tmp_path):
    from tests.unit.test_purge import CANARY, TARGET_NODE
    from tests.unit.test_purge import SRC as source

    world = build_world(tmp_path)
    with pytest.raises(Crash):
        run(world, reason="a request", fault=crash_at("before-tombstone"))
    (path,) = journals(world.root)
    text = path.read_text()
    for leak in (CANARY, source, TARGET_NODE, "keeper"):
        assert leak not in text
    data = json.loads(text)
    assert set(data["steps"]) >= {"new_revision", "snapshots", "bundles", "logs", "sqlite_tx"}
    assert data["revision_before"] == 3 and data["revision_after"] == 4
    assert all(len(k) == 64 for k in data["node_keys"] + data["chunk_keys"])


# -- while a journal exists every writer refuses (US-331) --------------------------------------


@pytest.fixture
def pending(tmp_path):
    world = build_world(tmp_path)
    with pytest.raises(Crash):
        run(world, fault=crash_at("after-new-revision"))
    return world


def _flag(world: World) -> GapFlag:
    return GapFlag(
        flag_id="flag:eeeeeeeeeeeeeeee",
        ts=world.clock.now(),
        kind="gap",
        effective_scopes=["instance"],
        intent="late",
        detail="d",
        graph_revision="4",
    )


def test_flag_and_resolution_appenders_refuse(pending):
    with pytest.raises(PurgeInProgress):
        append_flag(pending.root, _flag(pending), clock=pending.clock)
    with pytest.raises(PurgeInProgress):  # `flag dismiss` appends this
        append_resolution(
            pending.root,
            FlagResolution(
                flag_id="flag:bbbbbbbbbbbbbbbb",
                resolution="dismissed",
                bundle_id=None,
                actor="human:t",
                ts=pending.clock.now(),
            ),
        )


def test_the_mcp_flag_tool_refuses(pending):
    result = Surface(pending.root, ["instance"], clock=pending.clock).flag_knowledge_gap(
        "late", [], "d"
    )
    assert result.accepted is False and result.reason == "purge_in_progress"
    assert "flag:" not in (result.reason or "")


def test_the_curator_writers_refuse(pending):
    bid = pending.bundles["b6"]
    with pytest.raises(PurgeInProgress):
        approve(pending.root, bid, "human:tj", lambda _s: True, store=pending.store)
    with pytest.raises(PurgeInProgress):
        auto_promote(pending.root, bid, pending.clock, store=pending.store)
    with pytest.raises(PurgeInProgress):
        discard(pending.root, bid, "human:tj", lambda _s: True, "r", store=pending.store)
    with pytest.raises(PurgeInProgress):
        bootstrap(pending.root, store=pending.store, clock=pending.clock)


def test_the_store_writers_refuse(pending):
    manifest = {"base_revision": "4", "actor": "human:test", "route": "t"}
    with pytest.raises(PurgeInProgress):
        pending.store.stage_bundle(manifest, [], [], [])
    with pytest.raises(PurgeInProgress):
        pending.store.promote(pending.bundles["b5"], ledger_update=None)


def test_stage_a_and_the_state_store_refuse(pending):
    state = StateStore(pending.root, pending.clock)
    chunk = Chunk("src:x", "s", "text", "ab" * 32, {})
    with pytest.raises(PurgeInProgress):
        state.commit_chunks("stub", "scan", "w", [chunk])
    assert state.work_items() == state.work_items()  # the failed transaction was rolled back
    assert not state._db.in_transaction
    state.close()

    class Stub:
        unratified: list = []
        cursor_updates: dict = {}
        in_transaction = None
        connector_id = "stub"

        def scan(self):
            return iter(())

    with pytest.raises(PurgeInProgress):
        StageA(pending.root, clock=pending.clock).ingest(Stub())


def test_the_curator_run_refuses_under_its_own_lock(tmp_path):
    from hakf.core.clock import FixedClock
    from hakf.instance import init_instance
    from hakf.store.git_markdown import GitMarkdownStore
    from tests.unit.test_curator import NOW, item, make_curator, seed

    clock = FixedClock(NOW)
    init_instance(tmp_path, "human:test", lambda _s: True, clock)
    store = GitMarkdownStore.init(tmp_path, clock)
    seed(store)
    (tmp_path / PURGE_PENDING_RELPATH).mkdir(parents=True)
    (tmp_path / PURGE_PENDING_RELPATH / f"{'ab' * 8}.json").write_text("{}")
    curator = make_curator((tmp_path, store, clock))
    with pytest.raises(PurgeInProgress):
        curator.run([item("The reactor runs at 80 °C.", source_type="doc")])


def test_a_rerun_with_another_sha_is_refused_while_a_journal_exists(pending):
    before = tree(pending.root)
    with pytest.raises(PurgeRefused, match="different purge"):
        pending.store.apply(
            "source", SRC, "f" * 64, actor="human:tj", confirm=yes, env={}, clock=pending.clock
        )
    assert tree(pending.root) == before


def test_a_resume_still_needs_the_human_gate_and_the_right_target(pending):
    sha = journals(pending.root)[0].stem
    full = json.loads(journals(pending.root)[0].read_text())["plan_sha256"]
    assert full.startswith(sha)
    before = tree(pending.root)
    with pytest.raises(PurgeRefused, match="human"):
        pending.store.apply("source", SRC, full, actor="agent:x", confirm=yes, env={})
    with pytest.raises(PurgeRefused, match="agent harness"):
        pending.store.apply(
            "source", SRC, full, actor="human:tj", confirm=yes, env={"CLAUDECODE": "1"}
        )
    with pytest.raises(PurgeRefused, match="target"):
        pending.store.apply("source", "src:doc:other", full, actor="human:tj", confirm=yes, env={})
    assert tree(pending.root) == before


def test_leftover_purge_dirs_are_kept_while_a_journal_exists(tmp_path):
    world = build_world(tmp_path)
    snaps = world.store._snapshots
    (snaps / ".purge-tmp-x-1").mkdir()
    (snaps / ".purge-trash-x-1").mkdir()
    world.store._cleanup_leftovers(3)
    assert not (snaps / ".purge-tmp-x-1").exists()  # no journal: debris
    (snaps / ".purge-tmp-x-1").mkdir()
    (world.root / PURGE_PENDING_RELPATH).mkdir(parents=True)
    (world.root / PURGE_PENDING_RELPATH / f"{'cd' * 8}.json").write_text("{}")
    world.store._cleanup_leftovers(3)
    assert (snaps / ".purge-tmp-x-1").exists()  # a journal: the resume finishes them


# -- a real kill, not an exception --------------------------------------------------------------


_KILLER = """
import os, sys
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from hakf.core.clock import FixedClock
from hakf.store.git_markdown import GitMarkdownStore
clock = FixedClock(datetime(2026, 6, 1, tzinfo=timezone.utc))
store = GitMarkdownStore(Path(sys.argv[2]), clock)
point = sys.argv[4]
def fault(p):
    if p == point:
        os._exit(7)  # no cleanup, no finally: the OS drops the locks
store.apply("source", sys.argv[5], sys.argv[3], actor="human:tj", env={},
            confirm=lambda s, e: True, fault=fault, clock=clock)
"""


@pytest.mark.parametrize("point", ["mid-snapshot", "after-sqlite-tx", "before-journal-remove"])
def test_a_killed_process_leaves_a_journal_that_resumes(tmp_path, reference, point):
    import subprocess
    import sys

    sha, expected = reference
    world = build_world(tmp_path)
    repo = Path(__file__).resolve().parents[2]
    done = subprocess.run(
        [sys.executable, "-c", _KILLER, str(repo), str(world.root), sha, point, SRC],
        capture_output=True,
        text=True,
        cwd=repo,
        env={"PATH": __import__("os").environ["PATH"], "HOME": str(tmp_path)},
    )
    assert done.returncode == 7, done.stderr[-800:]
    assert [p.stem for p in journals(world.root)] == [sha[:16]]
    world.store.apply("source", SRC, sha, actor="human:tj", confirm=yes, env={}, clock=world.clock)
    assert dump(world) == expected
