"""``hakf bench packet`` and ``hakf bench triage``: the latency baselines (R36, R225, R333).

``packet`` times ``assemble_context_packet`` and Stage A per chunk against the current instance and
writes ``benchmarks/baseline-v0.1.0.json``. ``triage`` times Stage B per claim. Stage A runs against
a throwaway state directory, so the instance's own state, flags and work queue are untouched, and
a revision-0 instance is seeded in a throwaway copy, never in place. ``packet --under-ingest`` times
packet assembly in alternating idle and load blocks while a second process ingests (R333). Every
copy of an instance goes through ``copy_instance``, which never takes ``queue/state/`` (R340).
Time comes from ``hakf.core.clock``.
"""

import json
import math
import multiprocessing
import platform
import shutil
import tempfile
from collections.abc import Callable, Collection, Sequence
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal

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
#: The v0.2.0 baseline, read (never written) for the ``reference_baseline`` of an ingest run.
V020_BASELINE_RELPATH = Path("benchmarks") / "baseline-v0.2.0.json"
#: R333's defaults: four idle and four load blocks, each with 20 warm-up and 200 timed packets.
DEFAULT_BLOCKS = 4
DEFAULT_WARMUP = 20
DEFAULT_PER_BLOCK = 200
GATE = "p95_ingest <= 1.10 * p95_idle"
GATE_RATIO = 1.10
#: The fixture load promotes on its own temp instance every this many loops.
PROMOTE_EVERY = 5
LoadKind = Literal["fixture", "instance"]
LOADS: tuple[str, ...] = ("fixture", "instance")
#: Seconds the bench waits for the load process to start, pause or resume.
_LOAD_WAIT_S = 120.0
_STATE_DIR = Path("queue") / "state"


def copy_instance(src: Path | str, dst: Path | str) -> Path:
    """Copy an instance root to ``dst``, leaving out the whole of ``queue/state/`` (R340).

    That directory holds the instance HMAC key, ``connector_state.sqlite`` and its ``-wal`` and
    ``-shm`` files. A copy never needs connector state, and one that kept quarantine rows without
    the key would refuse with ``MissingInstanceKey`` (R338). Every instance copy in ``src/`` goes
    through here; a test pins that. Symlinks are kept as links.
    """
    source = Path(src)
    skip = source / _STATE_DIR

    def ignore(directory: str, names: list[str]) -> set[str]:
        return {skip.name} if Path(directory) == skip.parent else set()

    shutil.copytree(source, dst, symlinks=True, ignore=ignore)
    return Path(dst)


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
        copy_instance(root, copy)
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


# -- packet latency under ingestion load (R333) ------------------------------------------------


def _synthetic_text(loop: int) -> str:
    """Return a fresh source for ``loop``: the counter makes every passage novel."""
    return (
        f"# Bench note {loop}\n\n"
        f"Reaction batch {loop} used catalyst lot {loop * 7 + 3} at {40 + loop % 30} C. "
        f"The screening team recorded conversion {50 + loop % 40} percent for batch {loop}.\n"
    )


#: The fixture load's Slack leg: a fixed clock, so every request's file name is computable.
_SLACK_T0 = datetime(2026, 11, 25, 12, 0, 0, tzinfo=timezone.utc)
_SLACK_TEAM = "T0BENCH"
_SLACK_CHANNEL = "C0BENCH"


def _slack_leg(inst: Path, fixtures: Path, loop: int) -> int:
    """Backfill one fresh Slack thread through ``FixtureTransport``; return the requests served.

    No socket, no ``slack_sdk`` and no environment token: the worker takes a fake ``Secret`` and a
    transport that reads files. GitHub stays out of the fixture load, because its connector needs
    the ``[github]`` extra (``MissingExtra`` without it).
    """
    from hakf.connectors import slack as slack_mod
    from hakf.connectors.config import SlackChannelConfig, SlackConfig
    from hakf.connectors.http import FixtureTransport, _fixture_name
    from hakf.connectors.secrets import Secret
    from hakf.core.clock import FixedClock

    clock = FixedClock(_SLACK_T0)
    config = SlackConfig(
        team_id=_SLACK_TEAM,
        token_env="HAKF_BENCH_SLACK_UNUSED",
        app_token_env="HAKF_BENCH_SLACK_APP_UNUSED",
        channels=[SlackChannelConfig(id=_SLACK_CHANNEL, acl_scopes=["public"])],
    )
    state = StateStore(inst, clock)
    try:
        key = slack_mod._HISTORY_CURSOR.format(  # noqa: SLF001 - the same package
            team=_SLACK_TEAM, channel=_SLACK_CHANNEL
        )
        stored = state.get_cursor(slack_mod.CONNECTOR_ID, key)
        epoch = slack_mod._epoch(clock.now())  # noqa: SLF001
        base = slack_mod._ts_value(stored) if stored else epoch  # noqa: SLF001
        oldest = slack_mod._fmt(base - Decimal(config.lag_window_hours * 3600))  # noqa: SLF001
        root_ts = f"{int(epoch) - 86400 + loop}.000001"
        reply_ts = f"{int(epoch) - 86400 + loop}.000002"
        text = _synthetic_text(loop)
        page = slack_mod._PAGE_LIMIT  # noqa: SLF001
        base_url = f"{slack_mod.API_BASE}"
        history = {
            "ok": True,
            "messages": [
                {
                    "type": "message",
                    "user": "U0BENCH",
                    "text": text,
                    "ts": root_ts,
                    "thread_ts": root_ts,
                    "reply_count": 1,
                    "latest_reply": reply_ts,
                }
            ],
        }
        replies = {
            "ok": True,
            "messages": [
                history["messages"][0],
                {
                    "type": "message",
                    "user": "U0BENCH2",
                    "text": f"Follow-up on batch {loop}: confirmed.",
                    "ts": reply_ts,
                    "thread_ts": root_ts,
                },
            ],
        }
        fixtures.mkdir(parents=True, exist_ok=True)
        for method, params, body in (
            (
                "conversations.history",
                {
                    "channel": _SLACK_CHANNEL,
                    "oldest": oldest,
                    "inclusive": "true",
                    "limit": page,
                },
                history,
            ),
            (
                "conversations.replies",
                {"channel": _SLACK_CHANNEL, "ts": root_ts, "limit": page},
                replies,
            ),
        ):
            name = _fixture_name("GET", f"{base_url}/{method}", params)
            (fixtures / name).write_text(json.dumps({"body": body}), encoding="utf-8")
        transport = FixtureTransport(fixtures, connector_id=slack_mod.CONNECTOR_ID)
        worker = slack_mod.SlackWorker(
            inst,
            config,
            state,
            transport,
            Secret("fake-bench-token-not-a-credential"),
            clock,
            sleeper=lambda _s: None,
        )
        report = worker.backfill()
        if not report.complete:  # a missing fixture file: count it as a load error
            raise RuntimeError("the fixture Slack backfill was incomplete")
        return len(transport.calls)
    finally:
        state.close()


def _fixture_loop(inst: Path, sources: Path, loop: int, clock: Clock) -> int:
    """Write fresh sources, ingest them, curate with mocks, stage a bundle; promote every 5th.

    Ingestion runs through ``local_fs`` and through ``FixtureTransport`` (a Slack backfill over
    fresh fixture files). Returns the number of requests the transport served.
    """
    from hakf.curate.approve import approve
    from hakf.curate.curator import Curator
    from hakf.curate.nli import MockNLIScorer
    from hakf.curate.stage_a import StageA
    from hakf.curate.triage import load_triage_config
    from hakf.gates.judge import JudgeEnsemble, MockJudge

    (sources / f"loop-{loop}.md").write_text(_synthetic_text(loop), encoding="utf-8")
    state = StateStore(inst, clock)
    try:
        config = load_connectors_config(inst)
        items = StageA(inst, store=state, clock=clock).ingest(LocalFsConnector(inst, config, clock))
    finally:
        state.close()
    served = _slack_leg(inst, sources.parent / "slack-fixtures", loop)
    store = GitMarkdownStore(inst, clock)
    ensemble = JudgeEnsemble([MockJudge("judge:a", "m"), MockJudge("judge:b", "m")])
    triage_path = inst / "config" / "triage.yaml"
    triage = load_triage_config(triage_path if triage_path.is_file() else None)
    report = Curator(inst, store, MockNLIScorer(), ensemble, triage_config=triage, clock=clock).run(
        items
    )
    if report.bundle_id and loop % PROMOTE_EVERY == 0:
        # The throwaway instance only: the bench confirmer stands in for the human here.
        approve(inst, report.bundle_id, "human:bench", lambda _summary: True, clock=clock)
    return served


def _instance_loop(root: Path, clock: Clock) -> None:
    """The code of ``hakf ingest`` over the configured connectors, then curate and stage.

    It never promotes. The curator uses the mock scorer and mock judges, so a bench spends no money.
    """
    from hakf.cli import _run_connectors
    from hakf.curate.curator import Curator
    from hakf.curate.nli import MockNLIScorer
    from hakf.curate.triage import load_triage_config
    from hakf.gates.judge import JudgeEnsemble, MockJudge

    _counts, _skips, items = _run_connectors(root)
    triage_path = root / "config" / "triage.yaml"
    triage = load_triage_config(triage_path if triage_path.is_file() else None)
    ensemble = JudgeEnsemble([MockJudge("judge:a", "m"), MockJudge("judge:b", "m")])
    Curator(
        root, GitMarkdownStore(root, clock), MockNLIScorer(), ensemble, triage_config=triage
    ).run(items)


def _fixture_instance(seed: Path, workdir: Path) -> tuple[Path, Path]:
    """Copy ``seed`` to a temp instance and point it at one synthetic source directory."""
    import yaml

    inst = workdir / "instance"
    copy_instance(seed, inst)
    sources = workdir / "sources"
    sources.mkdir()
    config = {"roots": [{"path": str(sources), "source_type": "doc", "acl_scopes": ["public"]}]}
    (inst / "config" / "connectors.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
    return inst, sources


def _load_worker(  # pragma: no cover - runs in the spawned process
    kind: str,
    root: str,
    workdir: str,
    run: Any,
    paused: Any,
    stop: Any,
    ready: Any,
    loops: Any,
    errors: Any,
) -> None:
    """The load process: loop while ``run`` is set, idle (``paused`` set) while it is clear.

    A loop that raises is counted, never printed: an exception message can quote content.
    """
    clock = SystemClock()
    try:
        if kind == "fixture":
            inst, sources = _fixture_instance(Path(root), Path(workdir))
        else:
            inst, sources = Path(root), Path(workdir)
    except Exception:  # noqa: BLE001 - reported as ``load_errors`` and a dead load
        errors.value += 1
        ready.set()
        return
    ready.set()
    n = 0
    while not stop.is_set():
        if not run.is_set():
            paused.set()
            run.wait(0.05)
            continue
        paused.clear()
        n += 1
        try:
            if kind == "fixture":
                _fixture_loop(inst, sources, n, clock)
            else:
                _instance_loop(inst, clock)
        except Exception:  # noqa: BLE001 - counted, not printed (it can quote content)
            errors.value += 1
        loops.value += 1


def _wait(event: Any, want: bool, process: Any, what: str) -> None:
    """Wait for ``event`` to be ``want``; fail when the load process dies or time runs out."""
    waited = 0.0
    while event.is_set() != want:
        if not process.is_alive():
            raise RuntimeError(f"the load process exited while waiting for it to {what}")
        if waited >= _LOAD_WAIT_S:
            raise RuntimeError(f"the load process did not {what} in {_LOAD_WAIT_S:.0f} s")
        if want:
            event.wait(0.02)
        else:
            process.join(0.02)  # a short sleep that also notices a dead process
        waited += 0.02


def _reference_p95(root: Path, reference: Path | None) -> float | None:
    """The v0.2.0 packet p95 (ms) from ``reference`` or ``<root>/benchmarks``, else ``None``."""
    path = reference if reference is not None else root / V020_BASELINE_RELPATH
    try:
        value = json.loads(path.read_text(encoding="utf-8"))["packet_ms"]["p95"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return float(value) if isinstance(value, int | float) else None


def run_under_ingest_bench(
    root: Path | str,
    *,
    blocks: int = DEFAULT_BLOCKS,
    warmup: int = DEFAULT_WARMUP,
    per_block: int = DEFAULT_PER_BLOCK,
    load: str = "fixture",
    scopes: Collection[str] = ("public",),
    clock: Clock | None = None,
    timer: Callable[[], float] = perf_counter,
    reference: Path | None = None,
) -> dict[str, Any]:
    """Time packet assembly in ABAB idle and load blocks against a second-process load (R333).

    The load process is spawned, owns its own clock and is paused (an event) during idle blocks.
    ``fixture`` ingests fresh synthetic sources into a temp copy of ``root``; ``instance`` runs
    ``hakf ingest`` plus curate and stage against ``root`` itself and never promotes. The bench
    records the gate and never fails on it. The load process is stopped, joined and its temp
    directory removed on every path.

    Raises:
        ValueError: for ``blocks`` or ``per_block`` below 1, ``warmup`` below 0 or an unknown load.
        RuntimeError: the load process died or did not pause or resume.
    """
    if blocks < 1 or per_block < 1 or warmup < 0:
        raise ValueError(
            f"blocks and per_block must be >= 1 and warmup >= 0: {blocks=} {per_block=} {warmup=}"
        )
    if load not in LOADS:
        raise ValueError(f"unknown load {load!r}: use fixture or instance")
    base = Path(root)
    clock = clock or SystemClock()
    surface = Surface(base, scopes, clock)
    ctx = multiprocessing.get_context("spawn")
    run, paused, stop, ready = ctx.Event(), ctx.Event(), ctx.Event(), ctx.Event()
    loops, errors = ctx.Value("i", 0), ctx.Value("i", 0)
    idle_ms: list[float] = []
    load_ms: list[float] = []
    with tempfile.TemporaryDirectory(prefix="hakf-bench-load-") as workdir:
        process = ctx.Process(
            target=_load_worker,
            args=(load, str(base), workdir, run, paused, stop, ready, loops, errors),
            daemon=True,
        )
        process.start()
        try:
            _wait(ready, True, process, "start")
            if errors.value:
                raise RuntimeError("the load process could not set up its instance")

            def block(into: list[float]) -> None:
                for _ in range(warmup):
                    surface.assemble_context_packet(BENCH_INTENT)
                for _ in range(per_block):
                    started = timer()
                    surface.assemble_context_packet(BENCH_INTENT)
                    into.append((timer() - started) * 1000.0)

            for _ in range(blocks):  # A (idle) then B (load), blocks times
                run.clear()
                _wait(paused, True, process, "pause")
                block(idle_ms)
                run.set()
                _wait(paused, False, process, "resume")
                block(load_ms)
        finally:
            stop.set()
            run.set()
            process.join(timeout=30)
            if process.is_alive():
                process.terminate()
                process.join(timeout=10)
    idle, ingest = _summary(idle_ms), _summary(load_ms)
    ratio = round(ingest["p95"] / idle["p95"], 4) if idle["p95"] else None  # type: ignore[operator]
    return {
        "idle": {**idle, "samples_ms": [round(v, 4) for v in idle_ms]},
        "ingest": {**ingest, "samples_ms": [round(v, 4) for v in load_ms]},
        "ratio_p95": ratio,
        "blocks": blocks,
        "warmup": warmup,
        "per_block": per_block,
        "load": load,
        "gate": GATE,
        "gate_met": ratio is not None and ratio <= GATE_RATIO,
        "reference_baseline": _reference_p95(base, reference),
        "load_loops": int(loops.value),
        "load_errors": int(errors.value),
    }
