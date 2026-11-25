"""Shared harness for the end-to-end tests: an instance copied from the checked-in example.

Everything runs in process and offline. Human steps use an injected confirmer and the actor
``human:test-steward``; there is no TTY and no bypass of ``require_human``.
"""

import json
import shutil
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from hakf.connectors.base import StateStore, WorkItem
from hakf.connectors.config import load_connectors_config
from hakf.connectors.local_fs import LocalFsConnector
from hakf.core.canon import ratify_source
from hakf.core.clock import FixedClock
from hakf.curate.approve import approve
from hakf.curate.curator import BundleReport, Curator
from hakf.curate.nli import MockNLIScorer
from hakf.curate.stage_a import StageA
from hakf.gates.judge import JudgeEnsemble
from hakf.gates.judge_config import build_ensemble, load_config
from hakf.mcp_server import Surface
from hakf.queue.flags import reset_rate_limiter
from hakf.store.git_markdown import GitMarkdownStore

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "reaction-screening"
ACTOR = "human:test-steward"
START = datetime(2026, 11, 25, 9, 0, tzinfo=timezone.utc)
SOP_ID = "node:general:reaction-screening-protocol"
SOP_TEMPLATE = "tpl:kinetic_sop:v1"
CONCEPT_TEMPLATE = "tpl:domain_concept:v1"
DECISION_TEMPLATE = "tpl:decision_record:v1"
RESTRICTED = "restricted:leadership"

#: Sources that arrive after the seed (§5.9 steps 5 and 7). The instance copy starts without them.
LATER_SOURCES = (
    "sources/transcripts/2026-11-10-rd-sync.vtt",
    "sources/decisions/tighten-window.md",
)


def confirm_yes(_summary: str) -> bool:
    """The injected confirmer: stands in for the person's typed ``yes``."""
    return True


@dataclass
class World:
    """One instance root with a shared clock and store, and the verbs the tests use."""

    root: Path
    clock: FixedClock
    store: GitMarkdownStore
    scorer: MockNLIScorer = field(default_factory=MockNLIScorer)
    #: Injected by the live shadow replay (slice 09); ``None`` builds the configured mock panel.
    ensemble: JudgeEnsemble | None = None
    #: The example directory ``add_source`` copies from (R31-16); the default keeps old callers.
    example: Path = EXAMPLE

    def add_source(self, relpath: str, ratify: bool = False) -> Path:
        """Copy one example source in; ``ratify`` also records its source ratification."""
        target = self.root / relpath
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self.example / relpath, target)
        if ratify:
            self.ratify(target)
        return target

    def ratify(self, path: Path) -> None:
        """Ratify a source file as the steward (a human verb, with the injected confirmer)."""
        ratify_source(self.root, path, ACTOR, confirm_yes, "synthetic fixture", self.clock)

    def ingest(self) -> list[WorkItem]:
        """Run Stage A over the configured roots and return only the chunks not seen before."""
        state = StateStore(self.root, self.clock)
        try:
            stage = StageA(self.root, store=state, clock=self.clock)
            connector = LocalFsConnector(self.root, load_connectors_config(self.root), self.clock)
            return stage.ingest(connector)
        finally:
            state.close()

    def curator(self, **kw) -> Curator:
        """A curator over the mock scorer and the instance's configured (mock) judge panel."""
        ensemble = self.ensemble or build_ensemble(load_config(self.root))
        return Curator(self.root, self.store, self.scorer, ensemble, clock=self.clock, **kw)

    def curate(self, items, resolves=(), **kw) -> BundleReport:
        """Triage, synthesize and judge ``items`` and stage one bundle."""
        return self.curator(**kw).run(items, list(resolves))

    def approve(self, bundle_id: str) -> int:
        """Approve a staged bundle as the steward and return the new revision."""
        return approve(self.root, bundle_id, ACTOR, confirm_yes, clock=self.clock, store=self.store)

    def surface(self, *bound: str) -> Surface:
        """The tool surface bound to ``bound`` scopes (default ``public``)."""
        return Surface(self.root, set(bound or ("public",)), self.clock, store=self.store)

    def ledger(self) -> dict:
        """The trust ledger of the current snapshot."""
        path = self.store.current().path / "trust_ledger.json"
        return json.loads(path.read_text(encoding="utf-8"))

    def nodes(self):
        """Every node version of the current snapshot, unfiltered by scope."""
        from hakf.core.nodefile import load_node

        return [load_node(p) for p in sorted((self.store.current().path / "nodes").glob("*.md"))]


def make_world(
    root: Path,
    hold_back: bool = True,
    *,
    example: Path = EXAMPLE,
    later_sources: tuple[str, ...] = LATER_SOURCES,
) -> World:
    """Copy ``example`` to ``root``; with ``hold_back`` the ``later_sources`` are left out."""
    shutil.copytree(example, root)
    if hold_back:
        for rel in later_sources:
            (root / rel).unlink()
    for sub in ("graph/.staging", "queue/flags", "queue/state"):  # empty dirs are not in git
        (root / sub).mkdir(parents=True, exist_ok=True)
    clock = FixedClock(START, timedelta(minutes=1))
    return World(root, clock, GitMarkdownStore(root, clock), example=example)


@pytest.fixture(autouse=True)
def _fresh_flag_limiter():
    reset_rate_limiter()


@pytest.fixture(scope="module")
def golden(tmp_path_factory) -> World:
    """The golden-slice instance, shared by the ordered step tests of one module."""
    reset_rate_limiter()
    return make_world(tmp_path_factory.mktemp("golden") / "reaction-screening")
