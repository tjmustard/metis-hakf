"""``hakf bench packet`` and ``hakf bench triage``: the latency baselines (R36, R225).

``packet`` times ``assemble_context_packet`` and Stage A per chunk against the current instance and
writes ``benchmarks/baseline-v0.1.0.json``. ``triage`` times Stage B per claim. Stage A runs against
a throwaway state directory, so the instance's own state, flags and work queue are untouched, and
a revision-0 instance is seeded in a throwaway copy, never in place. Time comes from
``hakf.core.clock``.
"""

import json
import math
import platform
import shutil
import tempfile
from collections.abc import Callable, Collection, Sequence
from pathlib import Path
from typing import Any

from hakf import __version__
from hakf.connectors.base import StateStore
from hakf.connectors.config import load_connectors_config
from hakf.connectors.local_fs import LocalFsConnector
from hakf.core.clock import Clock, SystemClock, perf_counter
from hakf.core.nodefile import load_node
from hakf.curate.claims import decompose
from hakf.curate.nli import NLIScorer
from hakf.curate.retrieval import HybridNodeIndex
from hakf.curate.stage_a import StageA
from hakf.curate.triage import StageBTriageEngine, TriageConfig
from hakf.mcp_server import Surface
from hakf.store.git_markdown import GitMarkdownStore

BASELINE_RELPATH = Path("benchmarks") / "baseline-v0.1.0.json"
DEFAULT_ITERATIONS = 200
BENCH_INTENT = "benchmark: summarise the rules, facts and steps of this instance"


def percentile(samples: Sequence[float], q: float) -> float:
    """Return the nearest-rank percentile ``q`` (0-100) of ``samples``."""
    if not samples:
        raise ValueError("no samples")
    ordered = sorted(samples)
    rank = max(1, math.ceil(q / 100 * len(ordered)))
    return ordered[min(rank, len(ordered)) - 1]


def _summary(samples_ms: Sequence[float]) -> dict[str, float | None]:
    if not samples_ms:
        return {"p50": None, "p95": None}
    return {
        "p50": round(percentile(samples_ms, 50), 4),
        "p95": round(percentile(samples_ms, 95), 4),
    }


def run_packet_bench(
    root: Path | str,
    iterations: int = DEFAULT_ITERATIONS,
    scopes: Collection[str] = ("public",),
    clock: Clock | None = None,
    timer: Callable[[], float] = perf_counter,
) -> dict[str, Any]:
    """Measure and return the baseline record (it is not written here).

    Raises:
        ValueError: for ``iterations`` below 1.
    """
    if iterations < 1:
        raise ValueError(f"iterations must be >= 1: {iterations}")
    base = Path(root)
    clock = clock or SystemClock()
    surface = Surface(base, scopes, clock)
    packet_ms: list[float] = []
    revision = surface.store.current().revision
    for _ in range(iterations):
        started = timer()
        surface.assemble_context_packet(BENCH_INTENT)
        packet_ms.append((timer() - started) * 1000.0)

    config = load_connectors_config(base)
    chunk_ms: list[float] = []
    if config.roots:
        for _ in range(iterations):
            with tempfile.TemporaryDirectory(prefix="hakf-bench-") as tmp:
                state = StateStore(tmp, clock)
                try:
                    stage = StageA(tmp, store=state, clock=clock)
                    started = timer()
                    items = stage.ingest(LocalFsConnector(base, config, clock))
                    elapsed = (timer() - started) * 1000.0
                finally:
                    state.close()
            if items:
                chunk_ms.append(elapsed / len(items))
    return {
        "hakf_version": __version__,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "iterations": iterations,
        "packet_ms": _summary(packet_ms),
        "stage_a_chunk_ms": _summary(chunk_ms),
        "revision": revision,
    }


def _snapshot_nodes(root: Path, clock: Clock) -> list[Any]:
    """Return the current snapshot's open node versions (latest per id), as the curator does."""
    ref = GitMarkdownStore(root, clock).current()
    latest: dict[str, Any] = {}
    for node in sorted(
        (load_node(p) for p in sorted((ref.path / "nodes").glob("*.md"))),
        key=lambda n: n.version,
    ):
        latest[node.id] = node
    return [n for n in latest.values() if n.valid_to is None]


def _staged_seed_nodes(root: Path, clock: Clock) -> list[Any]:
    """Seed a throwaway copy of ``root`` with mock judges and return the staged nodes.

    Nothing is approved or promoted, and ``root`` itself is never written.
    """
    from hakf.curate.bootstrap import bootstrap
    from hakf.gates.judge import JudgeEnsemble, MockJudge

    with tempfile.TemporaryDirectory(prefix="hakf-bench-seed-") as tmp:
        copy = Path(tmp) / "instance"
        shutil.copytree(root, copy, symlinks=True)
        store = GitMarkdownStore(copy, clock)
        ensemble = JudgeEnsemble([MockJudge("judge:a", "m"), MockJudge("judge:b", "m")])
        report = bootstrap(copy, store=store, ensemble=ensemble, clock=clock)
        if not report.bundle_id:
            return []
        staged = copy / "graph" / ".staging" / report.bundle_id / "nodes"
        return [load_node(p) for p in sorted(staged.glob("*.md"))]


def _claims(base: Path, clock: Clock) -> list[Any]:
    """Decompose the configured sources into claims, with Stage A in a throwaway state dir."""
    config = load_connectors_config(base)
    if not config.roots:
        return []
    with tempfile.TemporaryDirectory(prefix="hakf-bench-") as tmp:
        state = StateStore(tmp, clock)
        try:
            items = StageA(tmp, store=state, clock=clock).ingest(
                LocalFsConnector(base, config, clock)
            )
        finally:
            state.close()
    return [c for item in items for c in decompose(item.payload["text"])]


def run_triage_bench(
    root: Path | str,
    scorer: NLIScorer,
    iterations: int = DEFAULT_ITERATIONS,
    *,
    clock: Clock | None = None,
    timer: Callable[[], float] = perf_counter,
    triage_config: TriageConfig | None = None,
    scorer_name: str = "mock",
) -> dict[str, Any]:
    """Time Stage B routing per claim and return the record (it is not written here).

    Nodes come from the current snapshot. A snapshot with none (revision 0) is seeded in a
    throwaway copy of the instance and the staged seed's nodes are indexed instead, so the timing
    is not all ``no_retrieval``.

    Raises:
        ValueError: for ``iterations`` below 1.
    """
    if iterations < 1:
        raise ValueError(f"iterations must be >= 1: {iterations}")
    base = Path(root)
    clock = clock or SystemClock()
    claims = _claims(base, clock)
    nodes = _snapshot_nodes(base, clock)
    source = "snapshot"
    if not nodes:
        nodes, source = _staged_seed_nodes(base, clock), "staged_seed"
    engine = StageBTriageEngine(HybridNodeIndex(nodes), scorer, triage_config)
    claim_ms: list[float] = []
    routes: dict[str, int] = {"SKIP": 0, "NOVEL_EXTENSION": 0, "CONTRADICTION": 0}
    for i in range(iterations):
        for claim in claims:
            started = timer()
            route = engine.route(claim)
            claim_ms.append((timer() - started) * 1000.0)
            if i == 0:
                routes[route.label.value] = routes.get(route.label.value, 0) + 1
    return {
        "scorer": scorer_name,
        "claims": len(claims),
        "nodes": len(nodes),
        "node_source": source,
        "iterations": iterations,
        "claim_ms": _summary(claim_ms),
        "routes": routes,
    }


def write_baseline(
    root: Path | str,
    record: dict[str, Any],
    relpath: Path | str = BASELINE_RELPATH,
    *,
    merge_key: str | None = None,
) -> Path:
    """Write ``record`` to ``<root>/<relpath>`` and return the path.

    With ``merge_key``, an existing JSON object at ``relpath`` is kept and ``record`` is stored
    under that key; without it the file is replaced.
    """
    path = Path(root) / relpath
    path.parent.mkdir(parents=True, exist_ok=True)
    data: Any = record
    if merge_key is not None:
        data = {}
        if path.is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
        data[merge_key] = record
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path
