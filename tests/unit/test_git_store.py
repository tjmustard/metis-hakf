"""``GitMarkdownStore`` against the store contract, plus its own layout, ETag and retention."""

import hashlib
import json
import sys

import pytest

from hakf.core.canon import canon_sha256
from hakf.instance import init_instance
from hakf.store.base import InvalidStoreConfig, UnsupportedPlatform
from hakf.store.git_markdown import GitMarkdownStore, StoreAlreadyInitialised
from tests.contract.store_contract import *  # noqa: F403
from tests.contract.store_contract import PUBLIC, StoreFactory, ids, make_node, publish, stage


def open_store(root):
    """Open the store at ``root``, creating the instance and revision 0 on first use."""
    if not (root / "canon").exists():
        init_instance(root, "human:test", lambda _summary: True)
    if (root / "graph" / ".compiled" / "revision.json").exists():
        return GitMarkdownStore(root)
    return GitMarkdownStore.init(root)


@pytest.fixture
def store_factory(tmp_path):
    return StoreFactory(tmp_path, "tests.unit.test_git_store:open_store")


def test_init_lays_out_revision_zero(tmp_path):
    store = open_store(tmp_path)
    snap = tmp_path / "graph" / ".snapshots" / "0"
    for name in ("nodes", "edges", "hypergraph.json", "trust_ledger.json", "manifest.json"):
        assert (snap / name).exists()
    pointer = json.loads((tmp_path / "graph" / ".compiled" / "revision.json").read_text())
    assert pointer == {"revision": 0, "snapshot": ".snapshots/0"}
    manifest = json.loads((snap / "manifest.json").read_text())
    assert manifest["canon_sha256"] == canon_sha256(tmp_path)
    assert manifest["base_revision"] is None
    with pytest.raises(StoreAlreadyInitialised):
        GitMarkdownStore.init(tmp_path)
    assert store.current().revision == 0


def test_etag_is_revision_and_canon_hash(tmp_path):
    store = open_store(tmp_path)
    expected = hashlib.sha256(f"0:{canon_sha256(tmp_path)}".encode()).hexdigest()[:16]
    assert store.current().etag == expected


def test_manifest_records_files_and_bundle(tmp_path):
    store = open_store(tmp_path)
    bundle = stage(store, [make_node()])
    store.promote(bundle, ledger_update=None)
    manifest = json.loads((store.current().path / "manifest.json").read_text())
    assert manifest["revision"] == 1 and manifest["base_revision"] == 0
    assert manifest["bundle_ids"] == [bundle]
    rel = "nodes/node__chem__a@v1.md"
    body = (store.current().path / rel).read_bytes()
    assert manifest["files"][rel] == hashlib.sha256(body).hexdigest()


def test_readers_ignore_staging_and_tmp_dirs(tmp_path):
    store = open_store(tmp_path)
    stage(store, [make_node("node:chem:staged")])
    junk = tmp_path / "graph" / ".snapshots" / ".tmp-9"
    junk.mkdir()
    (junk / "nodes").mkdir()
    assert ids(store.read(PUBLIC)) == set()


def test_leftover_tmp_dirs_and_unpublished_snapshots_are_removed_on_promote(tmp_path):
    store = open_store(tmp_path)
    snaps = tmp_path / "graph" / ".snapshots"
    (snaps / ".tmp-1").mkdir()
    (snaps / "5").mkdir()
    publish(store, [make_node()])
    assert not (snaps / ".tmp-1").exists() and not (snaps / "5").exists()
    assert store.current().revision == 1


def test_retention_keeps_three_snapshots(tmp_path):
    store = open_store(tmp_path)
    for n in range(5):
        publish(store, [make_node(f"node:chem:n{n}")])
    kept = sorted(int(p.name) for p in (tmp_path / "graph" / ".snapshots").iterdir())
    assert kept == [3, 4, 5]
    assert store.current().revision == 5


def test_retention_is_configurable_and_never_below_two(tmp_path):
    open_store(tmp_path)
    cfg = tmp_path / "config" / "store.yaml"
    cfg.write_text("retain_snapshots: 1\n")
    with pytest.raises(InvalidStoreConfig):
        GitMarkdownStore(tmp_path)
    cfg.write_text("retain_snapshots: 2\n")
    store = GitMarkdownStore(tmp_path)
    for n in range(4):
        publish(store, [make_node(f"node:chem:n{n}")])
    kept = sorted(int(p.name) for p in (tmp_path / "graph" / ".snapshots").iterdir())
    assert kept == [3, 4]


def test_windows_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    with pytest.raises(UnsupportedPlatform):
        GitMarkdownStore(tmp_path)


def test_etag_folds_purge_ids_only_when_present(tmp_path):
    from hakf.store.git_markdown import _etag

    assert _etag(2, "c") == _etag(2, "c", ())  # existing ETags do not churn (R304)
    assert _etag(2, "c", ("p1",)) != _etag(2, "c")
    assert _etag(2, "c", ("p2", "p1")) == _etag(2, "c", ("p1", "p2"))
    store = open_store(tmp_path)
    manifest = store._snapshots / "0" / "manifest.json"
    data = json.loads(manifest.read_text())
    before = store.current().etag
    data["purge_ids"] = ["abcdef0123456789"]
    manifest.write_text(json.dumps(data))
    assert store.current().etag != before  # a rewritten snapshot changes ETag


def test_a_purge_journal_stops_promote_and_keeps_purge_debris(tmp_path):
    from hakf.queue.purge_pending import PURGE_PENDING_RELPATH, PurgeInProgress

    store = open_store(tmp_path)
    (store._snapshots / ".purge-tmp-x-0").mkdir()
    store._cleanup_leftovers(0)
    assert not (store._snapshots / ".purge-tmp-x-0").exists()  # no journal: crash debris
    (store._snapshots / ".purge-tmp-x-0").mkdir()
    journal = tmp_path / PURGE_PENDING_RELPATH
    journal.mkdir(parents=True)
    (journal / f"{'ab' * 8}.json").write_text("{}")
    store._cleanup_leftovers(0)
    assert (store._snapshots / ".purge-tmp-x-0").exists()  # a journal: the resume owns it
    with pytest.raises(PurgeInProgress):
        store.promote("b-20260101T000000Z-aaaaaa", ledger_update=None)
