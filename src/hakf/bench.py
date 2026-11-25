"""``hakf bench packet``: the latency baseline (R36).

Times ``assemble_context_packet`` and Stage A per chunk against the current instance and writes
``benchmarks/baseline-v0.1.0.json``. Stage A runs against a throwaway state directory, so the
instance's own state, flags and work queue are untouched. Time comes from ``hakf.core.clock``.
"""

import json
import math
import platform
import tempfile
from collections.abc import Callable, Collection, Sequence
from pathlib import Path
from typing import Any

from hakf import __version__
from hakf.connectors.base import StateStore
from hakf.connectors.config import load_connectors_config
from hakf.connectors.local_fs import LocalFsConnector
from hakf.core.clock import Clock, SystemClock, perf_counter
from hakf.curate.stage_a import StageA
from hakf.mcp_server import Surface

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


def write_baseline(root: Path | str, record: dict[str, Any]) -> Path:
    """Write ``record`` to ``<root>/benchmarks/baseline-v0.1.0.json`` and return the path."""
    path = Path(root) / BASELINE_RELPATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path
