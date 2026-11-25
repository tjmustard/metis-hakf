"""``hakf bootstrap``: a deterministic corpus census and one capped Day-0 seed bundle (R2, US-015).

The census only *selects* passages: it ranks them by term frequency x source spread, with no
model, embedding or network. The nodes are built by the curator's ``NodeSynthesizer`` and judged
by the same ensemble, so a seed node passes the same template validator and gates as any other.
The bundle is staged and never promoted: approval is ``hakf.curate.approve``.
"""

import json
import math
import re
from collections import Counter
from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field

from hakf.connectors.chunking import Chunk
from hakf.connectors.config import load_connectors_config
from hakf.connectors.local_fs import LocalFsConnector
from hakf.core.clock import Clock, SystemClock
from hakf.core.ids import version_ref
from hakf.core.models import Node, SourceEnvelope
from hakf.core.templates import TemplateRegistry
from hakf.curate.claims import Claim, decompose
from hakf.curate.curator import BundleReport
from hakf.curate.diff_builder import DiffEntry, build_manifest, render_diff, write_diff
from hakf.curate.discard import curate_lock
from hakf.curate.stage_a import StageA
from hakf.curate.synth import (
    _AUTH_RE,
    _OWNER_RE,
    NodeSynthesizer,
    SynthesisIncomplete,
    TemplateFillSynthesizer,
)
from hakf.curate.triage import Route, RouteLabel
from hakf.errors import HakfError
from hakf.gates.budget import load_prices
from hakf.gates.judge import EnsembleResult, JudgeContext, JudgeEnsemble
from hakf.gates.judge_config import build_ensemble, load_config
from hakf.gates.trust import ledger_from_dict
from hakf.queue.purge_pending import assert_no_purge_pending
from hakf.store.base import HypergraphStore
from hakf.store.git_markdown import GitMarkdownStore

__all__ = [
    "DEFAULT_CAP",
    "STOPWORDS",
    "AlreadySeeded",
    "BootstrapConfig",
    "BootstrapReport",
    "Candidate",
    "bootstrap",
    "census",
    "choose_template",
    "load_bootstrap_config",
    "tokenize_terms",
]

DEFAULT_CAP = 25
BOOTSTRAP_ACTOR = "bootstrap"
KINETIC = "tpl:kinetic_sop:v1"
DECISION = "tpl:decision_record:v1"
CONCEPT = "tpl:domain_concept:v1"

_TERM_RE = re.compile(r"[a-z0-9-]{3,}")
_STEP_RE = re.compile(r"^\s*\d+[.)]\s+\S", re.MULTILINE)

#: Built-in English stopwords (3+ letters, since shorter tokens are never terms).
STOPWORDS: frozenset[str] = frozenset(
    """
    about above after again all also and any are because been before being below between both but
    can could did does doing down during each few for from further had has have having her here him
    his how into its itself just more most nor not now off once only other our out over own same
    she should some such than that the their them then there these they this those through too
    under until very was were what when where which while who whom why will with would you your
    """.split()
)


class AlreadySeeded(HakfError):
    """Raised when the snapshot already holds a node: seeding happens once, into an empty graph."""


class BootstrapConfig(BaseModel):
    """``config/bootstrap.yaml``."""

    model_config = ConfigDict(extra="forbid")

    cap: int = Field(default=DEFAULT_CAP, ge=1)


def load_bootstrap_config(root: Path | str) -> BootstrapConfig:
    """Read ``<root>/config/bootstrap.yaml``; a missing file gives the default cap (25)."""
    path = Path(root) / "config" / "bootstrap.yaml"
    if not path.is_file():
        return BootstrapConfig()
    return BootstrapConfig.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")) or {})


@dataclass(frozen=True)
class Candidate:
    """One ranked passage and the template its node will use."""

    chunk: Chunk
    score: float
    template_id: str


@dataclass
class BootstrapReport(BundleReport):
    """A ``BundleReport`` plus what the census saw and what it passed over."""

    considered: int = 0
    skipped: list[dict[str, str]] = field(default_factory=list)


def tokenize_terms(text: str, stopwords: Collection[str] = STOPWORDS) -> list[str]:
    """Lowercase ``[a-z0-9-]{3,}`` tokens, minus ``stopwords``."""
    return [t for t in _TERM_RE.findall(text.lower()) if t not in stopwords]


def choose_template(text: str, source_type: str | None) -> str:
    """Pick the template for a passage (mini-requirement 2).

    ``kinetic_sop`` needs an ``Owner:`` line, a ``Decision authority:`` line and a numbered step;
    ``decision_record`` is for a ratified ``decision_record`` source; the rest is a concept.
    """
    if _OWNER_RE.search(text) and _AUTH_RE.search(text) and _STEP_RE.search(text):
        return KINETIC
    if source_type == "decision_record":
        return DECISION
    return CONCEPT


def census(chunks: Iterable[Chunk], stopwords: Collection[str] = STOPWORDS) -> list[Candidate]:
    """Rank passages by ``sum(tf * spread) / sqrt(distinct terms)``, best first.

    ``tf`` is a term's total count over the corpus and ``spread`` the number of distinct
    ``source_id`` values containing it. Ties break on ``(source_id, section_path)`` ascending, then
    on the chunk hash, so the order is fully deterministic.
    """
    passages = list(chunks)
    terms = [set(tokenize_terms(c.text, stopwords)) for c in passages]
    tf: Counter[str] = Counter()
    sources: dict[str, set[str]] = {}
    for chunk in passages:
        tf.update(tokenize_terms(chunk.text, stopwords))
    for chunk, own in zip(passages, terms, strict=True):
        for term in own:
            sources.setdefault(term, set()).add(chunk.source_id)
    ranked = []
    for chunk, own in zip(passages, terms, strict=True):
        total = sum(tf[t] * len(sources[t]) for t in own)
        score = total / math.sqrt(len(own)) if own else 0.0
        template = choose_template(chunk.text, chunk.meta.get("source_type"))
        ranked.append(Candidate(chunk, score, template))
    ranked.sort(
        key=lambda c: (-c.score, c.chunk.source_id, c.chunk.section_path, c.chunk.chunk_hash)
    )
    return ranked


def _chunks(root: Path, clock: Clock) -> list[Chunk]:
    """Scan every configured root through Stage A and return all its pending passages."""
    stage = StageA(root, clock=clock)
    try:
        stage.ingest(LocalFsConnector(root, load_connectors_config(root), clock))
        items = stage.store.work_items("pending")
    finally:
        stage.store.close()
    return [
        Chunk(
            i.payload["source_id"],
            i.payload["section_path"],
            i.payload["text"],
            i.chunk_hash,
            dict(i.payload),
        )
        for i in items
    ]


def _envelope(chunk: Chunk, clock: Clock) -> SourceEnvelope:
    meta = chunk.meta
    return SourceEnvelope(
        source_id=chunk.source_id,
        source_type=meta["source_type"],
        acl_scopes=list(meta.get("acl_scopes") or ["instance"]),
        path=str(meta.get("path", chunk.source_id)),
        text=chunk.text,
        sha256=meta.get("source_sha256") or chunk.chunk_hash,
        fetched_at=clock.now(),
    )


def bootstrap(
    root: Path | str,
    cap: int | None = None,
    *,
    store: HypergraphStore | None = None,
    ensemble: JudgeEnsemble | None = None,
    synthesizer: NodeSynthesizer | None = None,
    clock: Clock | None = None,
    stopwords: Collection[str] = STOPWORDS,
) -> BootstrapReport:
    """Stage one capped seed bundle from the corpus under the configured roots.

    Seeding happens once, into an empty graph: a zero-node revision above 0 (an approved node-free
    seed, or a node-free human edit) does not lock bootstrap out; any node does.

    Args:
        root: The instance root.
        cap: Most nodes to stage; overrides ``config/bootstrap.yaml`` (default 25).
        store: The store; opened under ``root`` when omitted.
        ensemble: The judge ensemble; built from ``config/judges.yaml`` when omitted.
        synthesizer: The node synthesizer; the curator's ``TemplateFillSynthesizer`` when omitted.
        clock: Time source.
        stopwords: Terms the census ignores.

    Returns:
        The report. ``bundle_id`` is ``None`` when no passage produced an accepted node.

    Raises:
        AlreadySeeded: when the current snapshot already holds a node.
        ValueError: for a ``cap`` below 1.
    """
    root = Path(root)
    assert_no_purge_pending(root)
    clock = clock or SystemClock()
    store = store or GitMarkdownStore(root, clock)
    ref = store.current()
    held = len(list((ref.path / "nodes").glob("*.md")))
    if held:
        raise AlreadySeeded(
            f"revision {ref.revision} holds {held} node(s): the graph is already seeded"
        )
    limit = load_bootstrap_config(root).cap if cap is None else cap
    if limit < 1:
        raise ValueError(f"cap must be >= 1: {limit}")
    registry = TemplateRegistry.load(root / "canon")
    synthesizer = synthesizer or TemplateFillSynthesizer(registry)
    ensemble = ensemble or build_ensemble(load_config(root), prices=load_prices(root))
    ledger = ledger_from_dict(
        json.loads((ref.path / "trust_ledger.json").read_text(encoding="utf-8"))
    )

    ranked = census(_chunks(root, clock), stopwords)
    report = BootstrapReport(base_revision=ref.revision, considered=len(ranked))
    entries: list[DiffEntry] = []
    nodes: list[Node] = []
    taken: set[str] = set()
    for cand in ranked:
        if len(nodes) >= limit:
            break
        node = _seed(cand, registry, synthesizer, ensemble, ledger, clock, taken, report)
        if node is None:
            continue
        nodes.append(node)
        entries.append(DiffEntry(node, None, report.verdicts[version_ref(node.id, 1)]["verdict"]))

    report.nodes = [version_ref(n.id, n.version) for n in nodes]
    if not nodes and not report.escalations:
        return report
    manifest = build_manifest(
        base_revision=ref.revision,
        actor=BOOTSTRAP_ACTOR,
        resolves_flags=[],
        verdicts={
            "nodes": {k: v for k, v in report.verdicts.items() if k in report.nodes},
            "escalations": report.escalations,
            "events": report.events,
        },
        route="human",  # never auto-promoted: a person approves the seed
    )
    with curate_lock(root):  # the journal is checked again under the curate lock (R302)
        assert_no_purge_pending(root)
        report.bundle_id = store.stage_bundle(manifest, nodes, [], [])
    write_diff(root, report.bundle_id, render_diff(report.bundle_id, entries, report.escalations))
    return report


def _seed(
    cand: Candidate,
    registry: TemplateRegistry,
    synthesizer: NodeSynthesizer,
    ensemble: JudgeEnsemble,
    ledger: Any,
    clock: Clock,
    taken: set[str],
    report: BootstrapReport,
) -> Node | None:
    """Synthesize and judge one passage; return the node, or ``None`` after counting a skip."""
    chunk = cand.chunk
    where = f"{chunk.source_id}#{chunk.section_path}"

    def skip(reason: str, detail: str) -> None:
        report.skipped.append({"passage": where, "reason": reason, "detail": detail})

    template = registry.templates[cand.template_id]
    source = _envelope(chunk, clock)
    route = Route(RouteLabel.NOVEL_EXTENSION, None, "bootstrap")
    pairs: Sequence[tuple[Claim, Route]] = [(c, route) for c in decompose(chunk.text)]
    try:
        node = synthesizer.synthesize(pairs, None, template, source, dict(chunk.meta), clock)
    except SynthesisIncomplete as exc:
        skip("synthesis_incomplete", str(exc))
        return None
    if node.id in taken:
        skip("duplicate_target", f"{node.id} is already seeded by a higher-ranked passage")
        return None
    state = ledger.templates.get(template.template_id)
    node = node.model_copy(update={"trust_state": state.state if state else "HITL"})
    ctx = JudgeContext(
        canon=registry, triage_routes=[route for _ in pairs], sources={source.source_id: source}
    )
    result: EnsembleResult = ensemble.run(node, None, ctx)
    if result.verdict != "CONFIDENT_ACCEPT":
        # Same record as the curator (R3, R4): a human sees it in the diff, approval applies the
        # demotion trigger. Walking past the passage to fill the cap is still allowed.
        ref = version_ref(node.id, node.version)
        reject = result.verdict == "REJECT"
        reason = "judge_reject" if reject else "judge_escalate"
        report.escalations.append(
            {
                "template_id": template.template_id,
                "ref": ref,
                "reason": reason,
                "detail": f"ensemble verdict {result.verdict}",
            }
        )
        report.events.append(
            {
                "trigger": "reject" if reject else "escalate",
                "template_id": template.template_id,
                "ref": ref,
                "reason": reason,
            }
        )
        skip(reason, f"ensemble verdict {result.verdict}")
        return None
    taken.add(node.id)
    report.verdicts[version_ref(node.id, node.version)] = {
        "template_id": template.template_id,
        "verdict": result.verdict,
        "unanimous": result.unanimous,
        "tier": node.tier,
        "cost_usd": result.cost_usd,
    }
    return node
