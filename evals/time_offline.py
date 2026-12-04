"""Time the offline test tiers and print the machine facts (US-320, R31-17).

``uv run python -m evals.time_offline`` runs Tier A (the default offline suite) and Tier A-fast
(``TIER_A_FAST_PATHS``) several times each. It measures and enforces nothing: the exit code is the
worst pytest exit. Standard library only, so ``python3 -I evals/time_offline.py --print-paths``
works without the project environment.
"""

import argparse
import os
import platform
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

# README "Test tiers" quotes this list; tests/unit/test_tier_map.py keeps the two equal.
# tests/integration/test_e2e_golden_8.py is left out: that file alone takes far more than the
# 15 s Tier A-fast target. It stays in Tier A.
TIER_A_FAST_PATHS = (
    "tests/unit/test_corpus_guard.py",
    "tests/unit/test_git_store.py",
    "tests/unit/test_canon.py",
    "tests/unit/test_context_packets.py",
    "tests/unit/test_surface.py",
    "tests/unit/test_triage.py",
    "tests/unit/test_trust.py",
    "tests/unit/test_stage_a.py",
)

PYTEST = ("uv", "run", "--frozen", "pytest", "-q", "-p", "no:cacheprovider")

# The closing line of ``pytest -q``, e.g. "3 passed, 1 skipped in 61.20s (0:01:01)".
_SUMMARY = re.compile(r"^=*\s*(?P<counts>\d+ [a-z]+.*?) in (?P<seconds>\d+(?:\.\d+)?)s\b")


def parse_summary(output: str) -> dict[str, float]:
    """Read pytest's closing summary line.

    Args:
        output: Everything pytest wrote to stdout.

    Returns:
        ``pytest_s`` plus one entry per outcome named on the line (``passed``, ``skipped``,
        ``failed`` and so on); empty when there is no summary line.
    """
    for line in reversed(output.splitlines()):
        match = _SUMMARY.match(line.strip())
        if match:
            counts = re.findall(r"(\d+) ([a-z]+)", match["counts"])
            result: dict[str, float] = {name: int(number) for number, name in counts}
            result["pytest_s"] = float(match["seconds"])
            return result
    return {}


def run_once(paths: tuple[str, ...]) -> tuple[float, int, dict[str, float]]:
    """Run pytest once, offline, in a subprocess.

    Args:
        paths: Test paths; empty runs the whole default suite.

    Returns:
        Wall seconds, the exit code and the parsed summary.
    """
    env = {**os.environ, "UV_OFFLINE": "1"}
    env.pop("HAKF_LIVE", None)  # the offline tiers never include the live tests
    start = time.perf_counter()
    done = subprocess.run(
        [*PYTEST, *paths], cwd=REPO, env=env, capture_output=True, text=True, check=False
    )
    wall = time.perf_counter() - start
    # A signal gives a negative return code; report it the way a shell does.
    code = done.returncode if done.returncode >= 0 else 128 - done.returncode
    if code:
        print(done.stdout[-4000:] + done.stderr[-2000:], file=sys.stderr)
    return wall, code, parse_summary(done.stdout)


def load1() -> float | None:
    """The 1-minute load average, or ``None`` where the platform has none."""
    return os.getloadavg()[0] if hasattr(os, "getloadavg") else None


def timed_run(paths: tuple[str, ...]) -> dict:
    """``run_once`` as a structured result with the host load on both sides of the run.

    Args:
        paths: Test paths; empty runs the whole default suite.

    Returns:
        ``wall_s``, ``exit``, ``summary``, ``load1_start`` and ``load1_end``.
    """
    start = load1()
    wall, code, summary = run_once(paths)
    return {
        "wall_s": wall,
        "exit": code,
        "summary": summary,
        "load1_start": start,
        "load1_end": load1(),
    }


def measure(label: str, paths: tuple[str, ...], runs: int) -> int:
    """Time one tier ``runs`` times and print its result line.

    Args:
        label: Result key, e.g. ``tier_a_full_s``.
        paths: Test paths; empty runs the whole default suite.
        runs: Number of runs.

    Returns:
        The worst pytest exit code.
    """
    results = []
    for number in range(1, runs + 1):
        wall, code, summary = run_once(paths)
        results.append((wall, code, summary))
        print(f"# {label} run {number}/{runs}: wall={wall:.2f} exit={code} {summary}", flush=True)
    walls = [wall for wall, _, _ in results]
    pytest_s = [s["pytest_s"] for _, _, s in results if "pytest_s" in s]
    # Counts come from the last run; the per-run lines above show any difference between runs.
    last = results[-1][2]
    figure = f"{statistics.median(pytest_s):.2f}" if pytest_s else "unknown"
    print(
        f"{label}_median={statistics.median(walls):.2f} min={min(walls):.2f} pytest_s={figure} "
        f"passed={last.get('passed', 0)} skipped={last.get('skipped', 0)}",
        flush=True,
    )
    return max(code for _, code, _ in results)


def _proc_field(path: str, key: str) -> str | None:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        return None
    match = re.search(rf"^{re.escape(key)}\s*:\s*(.+)$", text, flags=re.M)
    return match[1].strip() if match else None


def machine_facts() -> str:
    """One line naming the CPU, core count, Python, uv, 1-minute load and available memory."""
    cpu = _proc_field("/proc/cpuinfo", "model name") or platform.processor() or "unknown"
    try:
        uv = subprocess.run(["uv", "--version"], capture_output=True, text=True, check=True)
        uv_version = uv.stdout.split()[1]
    except (OSError, subprocess.CalledProcessError, IndexError):
        uv_version = "unknown"
    load1 = f"{os.getloadavg()[0]:.2f}" if hasattr(os, "getloadavg") else "unknown"
    kib = _proc_field("/proc/meminfo", "MemAvailable")
    memory = f"{int(kib.split()[0]) / 1024**2:.1f}" if kib else "unknown"
    return (
        f"cpu={cpu!r} nproc={os.cpu_count()} python={platform.python_version()} "
        f"uv={uv_version} load1={load1} mem_available_gib={memory}"
    )


def main(argv: list[str] | None = None) -> int:
    """Run the command line.

    Args:
        argv: Arguments without the program name; ``None`` reads ``sys.argv``.

    Returns:
        The worst pytest exit code, or 0 for ``--print-paths``.
    """
    parser = argparse.ArgumentParser(description="Time the offline test tiers; enforce nothing.")
    parser.add_argument("--fast-only", action="store_true", help="measure Tier A-fast only")
    parser.add_argument("--runs", type=int, default=3, help="runs per tier (default 3)")
    parser.add_argument("--print-paths", action="store_true", help="print Tier A-fast paths")
    args = parser.parse_args(argv)
    if args.print_paths:
        print("\n".join(TIER_A_FAST_PATHS))
        return 0
    if args.runs < 1:
        parser.error("--runs must be at least 1")

    # Read before the first run, so load1 shows the host and not this measurement.
    facts = machine_facts()
    print(facts, flush=True)
    codes = []
    if not args.fast_only:
        codes.append(measure("tier_a_full_s", (), args.runs))
    codes.append(measure("tier_a_fast_s", TIER_A_FAST_PATHS, args.runs))
    print(machine_facts(), flush=True)
    return max(codes)


if __name__ == "__main__":
    sys.exit(main())
