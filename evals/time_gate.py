"""Enforce the offline test-tier times (US-324, US-325, R32-20..R32-22, TJ Q3 A).

``uv run python -m evals.time_gate [--fast-only] [--runs N]`` times each tier with
``evals.time_offline`` and compares the median wall time with ``config/evals.yaml`` ``offline``.
The exit codes cannot collide with pytest's: a failing suite passes pytest's own code through, and a
breach on a busy host is ``unknown``, never a fail and never a pass.
"""

import argparse
import os
import statistics
import sys
from pathlib import Path

import yaml

from evals import time_offline
from evals.thresholds import Leaf, ThresholdError, load_thresholds

EXIT_PASS = 0
EXIT_BREACH = 10
EXIT_UNKNOWN = 11
EXIT_CONFIG = 12

MIN_RUNS = 3  # the median of fewer runs hides nothing
CONFIG = time_offline.REPO / "config" / "evals.yaml"
LOAD_LEAF = "busy_load1_per_cpu"
FAST_LEAF = "tier_a_fast_s"
# Leaf name -> test paths; empty paths run the whole default suite.
TIERS = {"tier_a_full_s": (), FAST_LEAF: time_offline.TIER_A_FAST_PATHS}


def load_gate(path: Path) -> dict[str, Leaf]:
    """Return the ``offline`` leaves, refusing any that would leave the gate unarmed.

    Raises:
        ThresholdError: the file is invalid, an ``enforce`` leaf has a null bound, or the load
            leaf is not an enforcing leaf with a bound.
    """
    offline = load_thresholds(path).offline
    for name, leaf in offline.items():
        if leaf.status == "enforce" and leaf.max is None:
            raise ThresholdError(f"offline.{name} enforces but has no max")
    # Non-finite bounds were already refused by the loader.
    if offline[LOAD_LEAF].status != "enforce":
        raise ThresholdError(f"offline.{LOAD_LEAF} must be enforce with a finite max")
    return offline


def measure_tier(name: str, paths: tuple[str, ...], runs: int) -> list[dict]:
    """Run one tier ``runs`` times, printing each run as it finishes."""
    results = []
    for number in range(1, runs + 1):
        result = time_offline.timed_run(paths)
        results.append(result)
        print(
            f"# {name} run {number}/{runs}: wall={result['wall_s']:.2f} exit={result['exit']} "
            f"load1_start={_figure(result['load1_start'])} "
            f"load1_end={_figure(result['load1_end'])} {result['summary']}",
            flush=True,
        )
    return results


def _figure(value: float | None) -> str:
    return "unknown" if value is None else f"{value:.2f}"


def load_per_cpu(results: list[dict]) -> float | None:
    """The worst sampled ``load1 / nproc``; ``None`` if a sample or the CPU count is missing."""
    samples = [r[key] for r in results for key in ("load1_start", "load1_end")]
    cpus = os.cpu_count()
    if cpus is None or None in samples:
        return None
    return max(samples) / cpus


def judge(offline: dict[str, Leaf], measured: dict[str, list[dict]]) -> int:
    """Print the verdict for the measured tiers and return the exit code.

    Args:
        offline: The ``offline`` threshold leaves.
        measured: Leaf name to that tier's run results, for the tiers that ran.

    Returns:
        A pytest exit code if any run failed, else ``EXIT_UNKNOWN``, ``EXIT_BREACH`` or
        ``EXIT_PASS``.
    """
    pytest_exit = max(r["exit"] for results in measured.values() for r in results)
    if pytest_exit:
        print(f"result: pytest_exit={pytest_exit} (timing not judged)")
        return pytest_exit

    busy_max = offline[LOAD_LEAF].max
    breaches, busy = [], []
    for name, results in measured.items():
        leaf = offline[name]
        median = statistics.median(r["wall_s"] for r in results)
        load = load_per_cpu(results)
        line = (
            f"{name}: median={median:.2f} max={leaf.max} status={leaf.status} "
            f"worst_load1_per_cpu={_figure(load)}"
        )
        if leaf.status == "enforce":
            over = median > leaf.max
            line += " over" if over else " within"
            if over:
                breach = f"{name} median={median:.2f} max={leaf.max}"
                breaches.append(breach)
                # A load nobody could read cannot prove the host was quiet.
                if load is None or load > busy_max:
                    busy.append(f"{breach} worst_load1_per_cpu={_figure(load)} > {busy_max}")
        print(line)

    if busy:
        print(f"result: unknown (host load): {'; '.join(busy)}")
        return EXIT_UNKNOWN
    if breaches:
        print(f"result: breach: {'; '.join(breaches)}")
        return EXIT_BREACH
    unmeasured = [n for n in TIERS if offline[n].status == "enforce" and n not in measured]
    if unmeasured:
        print(f"result: unknown (not measured: {', '.join(unmeasured)})")
        return EXIT_UNKNOWN
    print("result: pass")
    return EXIT_PASS


def main(argv: list[str] | None = None) -> int:
    """Run the command line.

    Args:
        argv: Arguments without the program name; ``None`` reads ``sys.argv``.

    Returns:
        0, 10, 11, 12 or a failing run's pytest exit; argparse exits 2 on a usage error.
    """
    parser = argparse.ArgumentParser(description="Enforce the offline test-tier times.")
    parser.add_argument("--fast-only", action="store_true", help="measure Tier A-fast only")
    parser.add_argument("--runs", type=int, default=MIN_RUNS, help="runs per tier (default 3)")
    args = parser.parse_args(argv)
    if args.runs < MIN_RUNS:
        parser.error(f"--runs must be at least {MIN_RUNS}")

    # Before any run: a bad file must not cost a suite run, nor read as a pytest failure.
    try:
        offline = load_gate(CONFIG)
    except (ThresholdError, OSError, UnicodeError, yaml.YAMLError) as exc:
        print(f"result: bad thresholds: {exc}", file=sys.stderr)
        return EXIT_CONFIG

    print(time_offline.machine_facts(), flush=True)
    measured = {
        name: measure_tier(name, paths, args.runs)
        for name, paths in TIERS.items()
        if name == FAST_LEAF or not args.fast_only
    }
    print(time_offline.machine_facts(), flush=True)
    return judge(offline, measured)


if __name__ == "__main__":
    sys.exit(main())
