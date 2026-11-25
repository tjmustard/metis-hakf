"""``hakf discard``: a human-only record that can never launder a trust demotion (US-214)."""

import json
import multiprocessing
from datetime import datetime, timezone

import pytest

from hakf.core.canon import CanonViolation
from hakf.core.clock import FixedClock
from hakf.curate.approve import NeedsHuman, approve, auto_promote
from hakf.curate.discard import (
    DISCARDED_RELPATH,
    DiscardRefused,
    curate_lock,
    discard,
    is_discarded,
)
from hakf.instance import init_instance
from hakf.store.base import BundleNotFound
from hakf.store.git_markdown import GitMarkdownStore

NOW = datetime(2026, 6, 1, tzinfo=timezone.utc)
ESC = {"template_id": "tpl:x", "ref": "node:a:b@v1", "reason": "judge_escalate", "detail": "d"}
EVENT = {"trigger": "escalate", "template_id": "tpl:x", "ref": "node:a:b@v1", "reason": "r"}


@pytest.fixture
def world(tmp_path):
    clock = FixedClock(NOW)
    init_instance(tmp_path, "human:test", lambda _s: True, clock)
    return tmp_path, GitMarkdownStore.init(tmp_path, clock), clock


def stage(store, escalations=(), events=(), route="human_edit"):
    verdicts = {"nodes": {}, "escalations": list(escalations), "events": list(events)}
    manifest = {
        "base_revision": store.current().revision,
        "actor": "human:test",
        "route": route,
        "verdicts": verdicts,
    }
    return store.stage_bundle(manifest, [], [], [])


def lines(root):
    path = root / DISCARDED_RELPATH
    return [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []


def yes(_summary):
    return True


def test_discard_records_a_line_and_keeps_the_bundle_on_disk(world):
    root, store, clock = world
    bid = stage(store, escalations=[ESC])
    assert discard(root, bid, "human:tj", yes, "stale", clock=clock, store=store) is True
    (rec,) = lines(root)
    assert rec == {"bundle_id": bid, "actor": "human:tj", "ts": NOW.isoformat(), "reason": "stale"}
    assert is_discarded(root, bid) and bid in store.list_bundles()  # a record, not a deletion
    assert (root / "graph" / ".staging" / bid / "bundle.json").is_file()


def test_discard_is_idempotent(world):
    root, store, clock = world
    bid = stage(store, escalations=[ESC])
    assert discard(root, bid, "human:tj", yes, "stale", clock=clock, store=store) is True
    assert discard(root, bid, "human:tj", yes, "again", clock=clock, store=store) is False
    assert len(lines(root)) == 1


@pytest.mark.parametrize(
    ("actor", "confirmer"),
    [
        ("agent:curator", yes),
        ("human:tj", None),
        ("human:tj", lambda _s: False),
        ("curator", yes),
    ],
)
def test_discard_refuses_agents_a_missing_and_a_declining_confirmer(world, actor, confirmer):
    root, store, clock = world
    bid = stage(store, escalations=[ESC])
    with pytest.raises(CanonViolation):
        discard(root, bid, actor, confirmer, "r", clock=clock, store=store)
    assert not is_discarded(root, bid) and lines(root) == []


def test_discard_of_an_unstaged_bundle_is_not_found(world):
    root, store, clock = world
    with pytest.raises(BundleNotFound):
        discard(root, "b-20260101T000000Z-aaaaaa", "human:tj", yes, "r", clock=clock, store=store)


@pytest.mark.parametrize("route", ["human_edit", "carried_forward"])
def test_a_bundle_with_demotion_events_cannot_be_discarded(world, route):
    root, store, clock = world
    bid = stage(store, escalations=[ESC], events=[EVENT], route=route)
    with pytest.raises(DiscardRefused, match="demotion cannot be discarded"):
        discard(root, bid, "human:tj", yes, "any reason at all", clock=clock, store=store)
    assert lines(root) == []


@pytest.mark.parametrize("reason", ["", "   "])
def test_escalations_need_a_reason(world, reason):
    root, store, clock = world
    bid = stage(store, escalations=[ESC])
    with pytest.raises(DiscardRefused, match="reason"):
        discard(root, bid, "human:tj", yes, reason, clock=clock, store=store)
    assert lines(root) == []


def test_an_empty_bundle_may_be_discarded_without_a_reason(world):
    root, store, clock = world
    bid = stage(store)
    assert discard(root, bid, "human:tj", yes, "", clock=clock, store=store) is True


def test_a_discarded_bundle_cannot_be_approved_or_auto_promoted(world):
    root, store, clock = world
    bid = stage(store, escalations=[ESC])
    discard(root, bid, "human:tj", yes, "stale", clock=clock, store=store)
    with pytest.raises(BundleNotFound):
        approve(root, bid, "human:tj", yes, clock=clock, store=store)
    with pytest.raises(BundleNotFound):
        auto_promote(root, bid, clock, store=store)
    assert store.current().revision == 0


def test_discard_does_not_hold_the_lock_after_it_returns(world):
    root, store, clock = world
    bid = stage(store, escalations=[ESC])
    discard(root, bid, "human:tj", yes, "stale", clock=clock, store=store)
    with curate_lock(root):  # would deadlock here if discard leaked its hold
        pass


def _hold(root, ready, release):
    with curate_lock(root):
        ready.set()
        release.wait(10)


def test_the_curate_lock_excludes_another_process(tmp_path):
    ctx = multiprocessing.get_context("fork")
    ready, release = ctx.Event(), ctx.Event()
    proc = ctx.Process(target=_hold, args=(tmp_path, ready, release))
    proc.start()
    try:
        assert ready.wait(10)
        import fcntl
        import os

        fd = os.open(tmp_path / "graph" / ".staging" / ".curate.lock", os.O_WRONLY)
        try:
            with pytest.raises(BlockingIOError):
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        finally:
            os.close(fd)
    finally:
        release.set()
        proc.join(10)
    assert proc.exitcode == 0


def test_an_escalation_bundle_that_blocks_hotl_stops_blocking_once_discarded(world):
    from tests.unit.test_curator import DC, item, make_curator, seed, set_hotl

    root, store, clock = world
    seed(store)
    set_hotl(store, DC, clock)
    esc = {**ESC, "template_id": DC}
    blocker = stage(store, escalations=[esc])
    report = make_curator((root, store, clock)).run(
        [item("Catalyst loading is fixed for screening.", chunk="c9")]
    )
    assert report.nodes
    with pytest.raises(NeedsHuman, match=blocker):
        auto_promote(root, report.bundle_id, clock, store=store)
    discard(root, blocker, "human:tj", yes, "stale", clock=clock, store=store)
    assert auto_promote(root, report.bundle_id, clock, store=store) == store.current().revision
