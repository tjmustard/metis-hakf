"""Reusable ``HypergraphStore`` contract suite (RT-M04).

Not collected on its own (the file name has no ``test_`` prefix). A store's test module imports
every test here and supplies a ``store_factory`` fixture returning a ``StoreFactory``::

    from tests.contract.store_contract import *  # noqa: F403

    @pytest.fixture
    def store_factory(tmp_path):
        return StoreFactory(tmp_path, "tests.unit.test_git_store:open_store")

``target`` names a module-level ``callable(root) -> store`` that opens the store at ``root`` and
creates it on first use. Subprocess tests import it by that name, so crash and concurrency
behaviour is exercised across real processes.
"""

import difflib
import importlib
import json
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import pytest

from hakf.core.models import Hyperedge, Node
from hakf.core.nodefile import load_node
from hakf.store.base import FAULT_POINTS, IllegalPatch, RevisionConflict, VersionExists

ROOT = Path(__file__).resolve().parents[2]
_FIXTURE_NODE = next((ROOT / "tests" / "fixtures" / "nodes").glob("*.md"))
T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)
T1 = datetime(2026, 6, 1, tzinfo=timezone.utc)
PUBLIC = frozenset({"public"})
LEADERSHIP = frozenset({"restricted:leadership"})

_RUNNER = """
import importlib, os, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
module, func = sys.argv[2].split(":")
store = getattr(importlib.import_module(module), func)(Path(sys.argv[3]))
point = sys.argv[5]
def fault(p):
    if p == point:
        os._exit(1)
try:
    store.promote(sys.argv[4], ledger_update=None, fault=fault)
    print("OK")
except Exception as exc:
    print(type(exc).__name__)
"""


@dataclass
class StoreFactory:
    """Where a store lives and how to open it (``target`` is ``"module:callable"``)."""

    root: Path
    target: str

    def open(self):
        """Open (creating on first use) the store at ``root``."""
        module, func = self.target.split(":")
        return getattr(importlib.import_module(module), func)(self.root)

    def spawn(self, bundle_id: str, point: str = "") -> subprocess.Popen:
        """Start a process that promotes ``bundle_id``, hard-exiting at fault ``point``."""
        args = [sys.executable, "-c", _RUNNER, str(ROOT), self.target, str(self.root)]
        return subprocess.Popen(
            [*args, bundle_id, point],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )


def make_node(id_="node:chem:a", version=1, acl=("public",), valid_from=T0, **over) -> Node:
    """Build a node from the shared fixture with the fields a store test varies."""
    data = load_node(_FIXTURE_NODE).model_dump(mode="json")
    data.update(id=id_, version=version, acl_scopes=list(acl), valid_from=valid_from.isoformat())
    data.update(self_cross_relations=[], supersedes_version=None, supersedes_dimension=None)
    data.update(valid_to=None, updated_at=valid_from.isoformat())
    data.update(over)
    return Node.model_validate(data)


def make_edge(id_="edge:e1", a="node:chem:a", b="node:chem:b", acl=("public",)) -> Hyperedge:
    """Build an authored inter-dimension edge from ``a`` to ``b``."""
    return Hyperedge.model_validate(
        {
            "id": id_,
            "relation": "uses",
            "projection_scope": "inter",
            "acl_scopes": list(acl),
            "endpoints": [
                {"node_id": a, "dimension": "context", "role": "r1"},
                {"node_id": b, "dimension": "kinetic", "role": "r2"},
            ],
        }
    )


def stage(store, nodes=(), edges=(), patches=(), base=None) -> str:
    """Stage a bundle based on ``base`` (default: the current revision)."""
    base = store.current().revision if base is None else base
    manifest = {"base_revision": str(base), "actor": "agent:test", "route": "test"}
    return store.stage_bundle(manifest, list(nodes), list(edges), list(patches))


def publish(store, nodes=(), edges=(), patches=()) -> int:
    """Stage and promote in one step."""
    return store.promote(stage(store, nodes, edges, patches), ledger_update=None)


def ids(view) -> set[str]:
    """The ``<id>@v<n>`` refs a view serves."""
    return {f"{n.id}@v{n.version}" for n in view.nodes}


def test_revision_zero_is_empty(store_factory):
    store = store_factory.open()
    ref = store.current()
    view = store.read(PUBLIC)
    assert ref.revision == 0
    assert view.nodes == () and view.edges == ()


def test_staging_is_invisible_then_promote_bumps_revision_and_etag_once(store_factory):
    store = store_factory.open()
    before = store.current()
    bundle = stage(store, [make_node()])
    assert bundle in store.list_bundles()
    during = store.current()
    assert (during.revision, during.etag) == (before.revision, before.etag)
    assert store.read(PUBLIC).nodes == ()
    assert store.promote(bundle, ledger_update=None) == before.revision + 1
    after = store.current()
    assert after.revision == before.revision + 1
    assert after.etag != before.etag
    assert ids(store.read(PUBLIC)) == {"node:chem:a@v1"}
    assert store.current().etag == after.etag
    assert bundle not in store.list_bundles()


def test_ledger_update_is_applied_to_the_new_snapshot_copy(store_factory):
    store = store_factory.open()
    bundle = stage(store, [make_node()])
    store.promote(bundle, ledger_update=lambda ledger: {**ledger, "tpl:x": {"passes": 1}})
    assert store.read(PUBLIC).trust_ledger == {"tpl:x": {"passes": 1}}


def test_acl_filters_nodes_and_edges(store_factory):
    store = store_factory.open()
    secret = make_node("node:chem:b", acl=("restricted:leadership",))
    publish(store, [make_node(), secret], [make_edge()])
    public_view = store.read(PUBLIC)
    assert ids(public_view) == {"node:chem:a@v1"}
    assert not any(e["id"] == "edge:e1" for e in public_view.edges)
    lead_view = store.read(LEADERSHIP)
    assert ids(lead_view) == {"node:chem:a@v1", "node:chem:b@v1"}
    assert any(e["id"] == "edge:e1" for e in lead_view.edges)


def test_a_restricted_edge_between_public_nodes_is_hidden(store_factory):
    store = store_factory.open()
    nodes = [make_node(), make_node("node:chem:b")]
    publish(store, nodes, [make_edge(acl=("restricted:leadership",))])
    assert ids(store.read(PUBLIC)) == {"node:chem:a@v1", "node:chem:b@v1"}
    assert not any(e["id"] == "edge:e1" for e in store.read(PUBLIC).edges)
    assert any(e["id"] == "edge:e1" for e in store.read(LEADERSHIP).edges)


def test_as_of_hides_versions_outside_their_validity(store_factory):
    store = store_factory.open()
    publish(store, [make_node(valid_from=T1)])
    assert store.read(PUBLIC, as_of=T0).nodes == ()
    assert ids(store.read(PUBLIC, as_of=T1)) == {"node:chem:a@v1"}


def test_supersession_patch_changes_exactly_one_field(store_factory):
    store = store_factory.open()
    publish(store, [make_node()])
    old_ref = store.current()
    old_file = old_ref.path / "nodes" / "node__chem__a@v1.md"
    old_bytes = old_file.read_bytes()
    v2 = make_node(version=2, valid_from=T1, supersedes_version=1, supersedes_dimension="kinetic")
    patch = {"ref": "node:chem:a@v1", "valid_to": T1.isoformat()}
    publish(store, [v2], patches=[patch])
    new_path = store.current().path
    assert old_file.read_bytes() == old_bytes
    new_text = (new_path / "nodes" / "node__chem__a@v1.md").read_text()
    changed = [
        line
        for line in difflib.unified_diff(
            old_bytes.decode().splitlines(), new_text.splitlines(), lineterm="", n=0
        )
        if line[:1] in "+-" and line[:3] not in ("+++", "---")
    ]
    assert len(changed) == 2 and all("valid_to" in line for line in changed)
    assert load_node(new_path / "nodes" / "node__chem__a@v1.md").valid_to == T1
    assert ids(store.read(PUBLIC, as_of=T0)) == {"node:chem:a@v1"}
    assert ids(store.read(PUBLIC, as_of=T1)) == {"node:chem:a@v2"}


@pytest.mark.parametrize(
    "patch",
    [
        {"ref": "node:chem:a@v1", "valid_to": T1.isoformat(), "title": "x"},
        {"ref": "node:chem:a@v1"},
        {"valid_to": T1.isoformat()},
        {"ref": "node:chem:nope@v1", "valid_to": T1.isoformat()},
        {"ref": "node:chem:a@v1", "valid_to": "2025-01-01T00:00:00+00:00"},
    ],
)
def test_illegal_patches_are_refused_and_publish_nothing(store_factory, patch):
    store = store_factory.open()
    publish(store, [make_node()])
    before = store.current()
    with pytest.raises(IllegalPatch):
        publish(store, patches=[patch])
    assert store.current().revision == before.revision


def test_an_existing_version_cannot_be_restaged_over(store_factory):
    store = store_factory.open()
    publish(store, [make_node()])
    with pytest.raises(VersionExists):
        publish(store, [make_node(title="changed")])
    assert store.current().revision == 1


def test_a_stale_base_raises_revision_conflict(store_factory):
    store = store_factory.open()
    stale = stage(store, [make_node("node:chem:a")])
    publish(store, [make_node("node:chem:b")])
    with pytest.raises(RevisionConflict):
        store.promote(stale, ledger_update=None)
    assert store.current().revision == 1


@pytest.mark.parametrize("point", FAULT_POINTS)
def test_a_crash_at_each_fault_point_leaves_a_readable_store(store_factory, point):
    store = store_factory.open()
    publish(store, [make_node("node:chem:a")])
    bundle = stage(store, [make_node("node:chem:b")])
    proc = store_factory.spawn(bundle, point)
    out, err = proc.communicate(timeout=60)
    assert (proc.returncode, out, err) == (1, "", "")
    reopened = store_factory.open()
    expected = 2 if point == "after_swap" else 1
    ref = reopened.current()
    assert ref.revision == expected
    view = reopened.read(PUBLIC)
    assert "node:chem:a@v1" in ids(view)
    assert ("node:chem:b@v1" in ids(view)) == (expected == 2)
    assert json.loads((ref.path / "manifest.json").read_text())["revision"] == expected
    nxt = reopened.promote(stage(reopened, [make_node("node:chem:c")]), ledger_update=None)
    assert nxt == expected + 1
    assert "node:chem:c@v1" in ids(reopened.read(PUBLIC))


def test_two_concurrent_promotes_on_one_base_have_exactly_one_winner(store_factory):
    store = store_factory.open()
    first = stage(store, [make_node("node:chem:a")])
    second = stage(store, [make_node("node:chem:b")])
    procs = [store_factory.spawn(first), store_factory.spawn(second)]
    outputs = [p.communicate(timeout=60) for p in procs]
    assert [err for _, err in outputs] == ["", ""]
    results = sorted(out.strip() for out, _ in outputs)
    assert results == ["OK", "RevisionConflict"]
    assert store_factory.open().current().revision == 1
    assert len(ids(store_factory.open().read(PUBLIC))) == 1
