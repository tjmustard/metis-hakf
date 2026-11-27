"""The ``hakf`` command line.

Human verbs (``approve``, ``discard``, ``ratify``, ``flag dismiss`` and ``init``'s ratification)
go through ``TTYConfirmer``: they refuse without an interactive terminal and have no bypass (R12).
Every command takes ``--root`` or ``HAKF_ROOT``.
"""

import hashlib
import json
import os
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any

import typer
import yaml

from hakf import __version__
from hakf.bench import (
    BASELINE_RELPATH,
    DEFAULT_ITERATIONS,
    run_packet_bench,
    run_triage_bench,
    write_baseline,
)
from hakf.confirm import NotInteractive, TTYConfirmer, human_actor
from hakf.core.canon import CanonDrift, verify_drift, write_canon
from hakf.core.clock import SystemClock
from hakf.core.models import FlagResolution
from hakf.core.paths import resolve_inside
from hakf.core.templates import TemplateRegistry
from hakf.errors import HakfError
from hakf.queue.flags import load_flag_config, read_flags
from hakf.queue.resolutions import append_resolution, read_resolved_ids

app = typer.Typer(help="HAKF (Metis): a knowledge factory.", no_args_is_help=True)
bench_app = typer.Typer(help="Benchmarks.", no_args_is_help=True)
flag_app = typer.Typer(
    help="Raise a flag, or `flag dismiss <flag_id>` (a human verb).",
    invoke_without_command=True,
    no_args_is_help=False,
)
calibrate_app = typer.Typer(help="Calibration harnesses.", no_args_is_help=True)
app.add_typer(bench_app, name="bench")
app.add_typer(calibrate_app, name="calibrate")
app.add_typer(flag_app, name="flag")

RootOpt = Annotated[
    Path,
    typer.Option("--root", envvar="HAKF_ROOT", help="The instance root (or set HAKF_ROOT)."),
]
ScopesOpt = Annotated[
    str,
    typer.Option(
        "--scopes", envvar="HAKF_SCOPES", help="Bound scopes, comma-separated (or HAKF_SCOPES)."
    ),
]
ScorerOpt = Annotated[
    str,
    typer.Option(
        "--scorer",
        help="NLI scorer: mock (default, offline) or cross-encoder. The cross-encoder is opt-in:"
        " it needs the \\[triage] extra and local model weights, and never downloads.",
    ),
]


def _fail(message: str, code: int = 1) -> typer.Exit:
    typer.echo(f"error: {message}", err=True)
    return typer.Exit(code)


def _run(fn: Callable[[], Any]) -> Any:
    """Run ``fn``; turn the errors a user can cause into a message and a non-zero exit."""
    try:
        return fn()
    except NotInteractive as exc:
        raise _fail(str(exc), 1) from exc
    except HakfError as exc:
        raise _fail(f"{type(exc).__name__}: {exc}") from exc


def _scopes(value: str) -> list[str]:
    scopes = [s.strip() for s in value.split(",") if s.strip()]
    if not scopes:
        raise _fail("scopes are required: --scopes a,b or HAKF_SCOPES")
    return scopes


def _store(root: Path):
    from hakf.store.git_markdown import GitMarkdownStore

    return GitMarkdownStore(root)


def _scorer(name: str, root: Path):
    from hakf.curate.nli import CrossEncoderNLIScorer, MockNLIScorer
    from hakf.curate.triage import load_triage_config

    if name == "mock":
        return MockNLIScorer()
    if name == "cross-encoder":
        path = root / "config" / "triage.yaml"
        return CrossEncoderNLIScorer(config=load_triage_config(path if path.is_file() else None))
    raise _fail(f"unknown scorer {name!r}: use cross-encoder or mock", 2)


def _triage_config(root: Path):
    """Load ``<root>/config/triage.yaml`` over the defaults (one loader for triage and curate)."""
    from hakf.curate.triage import load_triage_config

    path = root / "config" / "triage.yaml"
    return load_triage_config(path if path.is_file() else None)


def _bundle_detail(root: Path, bundle_id: str) -> str:
    """Return the bundle's escalations and demotion events as lines a human reads (Audit 10)."""
    try:
        path = resolve_inside(root / "graph" / ".staging", bundle_id, "bundle.json")
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, HakfError):
        return ""
    verdicts = manifest.get("verdicts", {})
    lines = [
        f"route: {manifest.get('route')}  nodes: {', '.join(manifest.get('nodes', [])) or '-'}"
    ]
    for item in verdicts.get("escalations", []):
        lines.append(
            f"ESCALATION {item.get('ref')} [{item.get('template_id')}] "
            f"{item.get('reason')}: {item.get('detail')}"
        )
    for event in verdicts.get("events", []):
        lines.append(
            f"DEMOTION EVENT {event.get('trigger')} on {event.get('ref')} "
            f"[{event.get('template_id')}]: {event.get('reason')}"
        )
    return "\n".join(lines)


@app.callback()
def main() -> None:
    """HAKF (Metis): a knowledge factory."""


@app.command()
def version() -> None:
    """Print the installed HAKF version."""
    typer.echo(__version__)


@app.command()
def init(root: Annotated[Path, typer.Argument(help="Where to create the instance.")]) -> None:
    """Create an instance with the starter Canon (a human verb: ratifies the Canon)."""
    from hakf.instance import init_instance
    from hakf.store.git_markdown import GitMarkdownStore

    def go() -> None:
        init_instance(root, human_actor(), TTYConfirmer())
        GitMarkdownStore.init(root)

    _run(go)
    typer.echo(f"initialised {root}")


@app.command()
def bootstrap(
    root: RootOpt = Path("."),
    cap: Annotated[int | None, typer.Option("--cap", help="Most nodes to seed.")] = None,
) -> None:
    """Stage the Day-0 seed bundle from the configured sources."""
    from hakf.curate.bootstrap import bootstrap as run_bootstrap

    report = _run(lambda: run_bootstrap(root, cap))
    typer.echo(f"considered {report.considered} passage(s); staged {len(report.nodes)} node(s)")
    typer.echo(f"skipped {len(report.skipped)}; escalations {len(report.escalations)}")
    if report.bundle_id:
        typer.echo(f"bundle: {report.bundle_id}")
        typer.echo(f"review it with: hakf judge {report.bundle_id}; then hakf approve it")
    else:
        typer.echo("nothing was staged")


def _check_prices(root: Path) -> None:
    """Validate ``prices.yaml``; with the dspy backend every resolved judge model needs a price.

    Raises:
        ValueError: naming the judge models that have no price.
    """
    import os

    from hakf.gates.budget import load_prices
    from hakf.gates.judge_config import load_config, resolve_model

    table = load_prices(root)
    cfg = load_config(root)
    if cfg.backend != "dspy":
        return
    models = sorted({resolve_model(spec, os.environ) for spec in cfg.judges})
    missing = [m for m in models if table.price(m) is None]
    if missing:
        raise ValueError(f"judge model(s) with no price: {', '.join(missing)}")
    nonpositive = [m for m in models if (p := table.price(m)) and (p.input <= 0 or p.output <= 0)]
    if nonpositive:
        raise ValueError(
            f"judge model(s) with no price (non-positive input or output): {', '.join(nonpositive)}"
        )
    unverified = [m for m in models if (table.price(m) and table.price(m).unverified)]  # type: ignore[union-attr]
    if unverified:
        typer.echo(f"WARN config/prices.yaml: unverified price(s): {', '.join(unverified)}")


@app.command()
def validate(root: RootOpt = Path(".")) -> None:
    """Check the Canon, its drift, every config file and the snapshot manifest hashes."""
    from hakf.connectors.config import load_connectors_config
    from hakf.core.context import load_packet_config
    from hakf.curate.bootstrap import load_bootstrap_config
    from hakf.curate.triage import load_triage_config
    from hakf.gates.judge_config import load_config

    failures: list[str] = []

    def check(name: str, fn: Callable[[], Any]) -> None:
        try:
            fn()
        except Exception as exc:  # noqa: BLE001 - every failure is a finding to report
            failures.append(name)
            typer.echo(f"FAIL {name}: {type(exc).__name__}: {exc}")
        else:
            typer.echo(f"ok   {name}")

    check("canon schema", lambda: TemplateRegistry.load(root / "canon"))
    check("canon drift", lambda: verify_drift(root))
    check("config/judges.yaml", lambda: load_config(root))
    check("config/prices.yaml", lambda: _check_prices(root))
    check("config/connectors.yaml", lambda: load_connectors_config(root))
    check("config/store.yaml", lambda: _store(root))
    check("config/packet.yaml", lambda: load_packet_config(root / "config" / "packet.yaml"))
    check("config/flags.yaml", lambda: load_flag_config(root))
    check("config/bootstrap.yaml", lambda: load_bootstrap_config(root))
    triage = root / "config" / "triage.yaml"
    if triage.is_file():
        check("config/triage.yaml", lambda: load_triage_config(triage))
        _warn_stale_revisions(triage)
    check("snapshot manifest hashes", lambda: _verify_manifests(root))
    if failures:
        raise _fail(f"{len(failures)} check(s) failed: {', '.join(failures)}")
    typer.echo("valid")


def _warn_stale_revisions(path: Path) -> None:
    """WARN (never fail) when a model's calibration was fitted on other weights (US-225)."""
    from hakf.curate.triage import load_nli_models

    try:
        models = load_nli_models(path)
    except HakfError:
        return  # the config check above already reported it
    for model_id, entry in models.items():
        fitted = (entry.get("calibrated") or {}).get("model_revision")
        pinned = entry.get("revision")
        if fitted and pinned and fitted != pinned:
            typer.echo(
                f"WARN config/triage.yaml: {model_id} was calibrated on revision {fitted} "
                f"but revision {pinned} is pinned; recalibrate (hakf calibrate nli)"
            )


def _verify_manifests(root: Path) -> None:
    snaps = root / "graph" / ".snapshots"
    pointer = root / "graph" / ".compiled" / "revision.json"
    if not pointer.is_file():
        raise HakfError(f"{pointer} is missing: the store is not initialised")
    bad: list[str] = []
    for snap in sorted(p for p in snaps.iterdir() if p.is_dir() and not p.name.startswith(".")):
        manifest = json.loads((snap / "manifest.json").read_text(encoding="utf-8"))
        for rel, sha in manifest["files"].items():
            target = snap / rel
            if not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != sha:
                bad.append(f"{snap.name}/{rel}")
    if bad:
        raise HakfError(f"snapshot files do not match their manifest: {', '.join(bad)}")


@app.command()
def compile(  # noqa: A001 - the command is named compile
    root: RootOpt = Path("."),
    out: Annotated[Path | None, typer.Option("--out", help="Where to write the graph.")] = None,
) -> None:
    """Write the current snapshot's compiled hypergraph (default: graph/.compiled)."""

    def go() -> Path:
        ref = _store(root).current()
        target = out or root / "graph" / ".compiled" / "hypergraph.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        data = (ref.path / "hypergraph.json").read_bytes()
        fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=".hypergraph-")
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.replace(tmp, target)
        return target

    target = _run(go)
    typer.echo(f"wrote {target}")


@flag_app.callback()
def flag(
    ctx: typer.Context,
    root: RootOpt = Path("."),
    intent: Annotated[str | None, typer.Option("--intent", help="What was missing.")] = None,
    node_ref: Annotated[list[str] | None, typer.Option("--node-ref", help="Repeatable.")] = None,
    detail: Annotated[str, typer.Option("--detail")] = "",
    scopes: Annotated[str, typer.Option("--scopes", envvar="HAKF_SCOPES")] = "",
) -> None:
    """Raise a knowledge-gap flag (`--intent ...`), or run `flag dismiss`."""
    if ctx.invoked_subcommand is not None:
        ctx.obj = root
        return
    if not intent:
        raise _fail("give --intent, or use a subcommand: flag dismiss <flag_id>", 2)
    from hakf.mcp_server import Surface

    result = _run(
        lambda: Surface(root, _scopes(scopes)).flag_knowledge_gap(intent, node_ref or [], detail)
    )
    if not result.accepted:
        raise _fail(f"flag refused: {result.reason}")
    typer.echo(result.flag_id)


@flag_app.command("dismiss")
def flag_dismiss(
    ctx: typer.Context, flag_id: Annotated[str, typer.Argument()], root: RootOpt = Path(".")
) -> None:
    """Dismiss a flag without a bundle (a human verb)."""
    root = ctx.obj if isinstance(ctx.obj, Path) and root == Path(".") else root

    def go() -> None:
        from hakf.core.canon import require_human

        known = {f["flag_id"] for f in read_flags(root)}
        if flag_id not in known:
            raise HakfError(f"unknown flag {flag_id}")
        if flag_id in read_resolved_ids(root):
            raise HakfError(f"flag {flag_id} is already resolved")
        actor = human_actor()
        require_human(actor, TTYConfirmer(), f"{actor} dismisses flag {flag_id}")
        append_resolution(
            root,
            FlagResolution(
                flag_id=flag_id,
                resolution="dismissed",
                bundle_id=None,
                actor=actor,
                ts=SystemClock().now(),
            ),
        )

    _run(go)
    typer.echo(f"dismissed {flag_id}")


def _ingest(root: Path):
    from hakf.connectors.base import StateStore
    from hakf.connectors.config import load_connectors_config
    from hakf.connectors.local_fs import LocalFsConnector
    from hakf.curate.stage_a import StageA

    clock = SystemClock()
    state = StateStore(root, clock)
    try:
        stage = StageA(root, store=state, clock=clock)
        stage.ingest(LocalFsConnector(root, load_connectors_config(root), clock))
        return state.work_items("pending")
    finally:
        state.close()


@app.command()
def triage(root: RootOpt = Path("."), scorer: ScorerOpt = "mock") -> None:
    """Scan the sources and report how Stage B would route each pending passage (stages nothing)."""
    from hakf.curate.retrieval import HybridNodeIndex
    from hakf.curate.triage import StageBTriageEngine

    def go() -> dict[str, int]:
        items = _ingest(root)
        view = _store(root).read(frozenset({"public"}))
        latest: dict[str, Any] = {}
        for node in sorted(view.nodes, key=lambda n: n.version):
            latest[node.id] = node
        engine = StageBTriageEngine(
            HybridNodeIndex(list(latest.values())), _scorer(scorer, root), _triage_config(root)
        )
        counts: dict[str, int] = {}
        for item in items:
            for _claim, route in engine.triage(item.payload["text"]):
                counts[route.label.value] = counts.get(route.label.value, 0) + 1
        return counts

    counts = _run(go)
    for label, n in sorted(counts.items()):
        typer.echo(f"{label}: {n}")
    typer.echo("nothing was staged; run `hakf curate` to build a bundle")


@app.command()
def curate(
    root: RootOpt = Path("."),
    resolves: Annotated[
        list[str] | None, typer.Option("--resolves", help="A flag id the bundle resolves.")
    ] = None,
    scorer: ScorerOpt = "mock",
) -> None:
    """Triage the pending passages, judge them and stage one bundle."""
    from hakf.curate.approve import NeedsHuman, auto_promote
    from hakf.curate.curator import Curator
    from hakf.gates.budget import load_prices
    from hakf.gates.judge_config import build_ensemble, load_config

    def go():
        items = _ingest(root)
        store = _store(root)
        ensemble = build_ensemble(load_config(root), prices=load_prices(root))
        curator = Curator(
            root, store, _scorer(scorer, root), ensemble, triage_config=_triage_config(root)
        )
        report = curator.run(items, resolves or [])
        promoted = None
        if report.bundle_id and report.route == "hotl_auto":
            try:
                promoted = auto_promote(root, report.bundle_id)
            except NeedsHuman:
                promoted = None
        return report, promoted

    report, promoted = _run(go)
    if not report.bundle_id:
        typer.echo("nothing to stage")
        return
    typer.echo(f"bundle: {report.bundle_id} (route {report.route})")
    if promoted is not None:
        typer.echo(f"auto-promoted to revision {promoted}")
    else:
        typer.echo(f"review it with: hakf judge {report.bundle_id}; then hakf approve it")


@app.command()
def judge(bundle: Annotated[str, typer.Argument()], root: RootOpt = Path(".")) -> None:
    """Show a staged bundle's recorded verdicts, escalations and demotion events."""
    path = root / "graph" / ".staging" / bundle / "bundle.json"

    def go() -> dict[str, Any]:
        try:
            resolve_inside(root / "graph" / ".staging", bundle)
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise HakfError(f"no staged bundle {bundle}: {exc}") from exc

    manifest = _run(go)
    from hakf.curate.discard import is_discarded

    if is_discarded(root, bundle):
        typer.echo(f"DISCARDED: bundle {bundle} was discarded and can no longer be approved")
    typer.echo(_bundle_detail(root, bundle))
    for ref, info in sorted(manifest.get("verdicts", {}).get("nodes", {}).items()):
        typer.echo(
            f"{ref}: {info.get('verdict')} unanimous={info.get('unanimous')} "
            f"template={info.get('template_id')}"
        )


@app.command()
def approve(bundle: Annotated[str, typer.Argument()], root: RootOpt = Path(".")) -> None:
    """Promote a staged bundle (a human verb)."""
    from hakf.curate.approve import approve as run_approve

    def go() -> int:
        return run_approve(root, bundle, human_actor(), TTYConfirmer(_bundle_detail(root, bundle)))

    revision = _run(go)
    typer.echo(f"approved {bundle}: revision {revision}")


@app.command()
def discard(
    bundle: Annotated[str, typer.Argument()],
    reason: Annotated[str, typer.Option("--reason", help="Why it is discarded.")],
    root: RootOpt = Path("."),
) -> None:
    """Record a staged bundle as discarded (a human verb; a bundle with demotions is refused)."""
    from hakf.curate.discard import discard as run_discard

    def go() -> bool:
        confirmer = TTYConfirmer(_bundle_detail(root, bundle))
        return run_discard(root, bundle, human_actor(), confirmer, reason)

    recorded = _run(go)
    typer.echo(f"discarded {bundle}" if recorded else f"{bundle} was already discarded")


@app.command()
def status(root: RootOpt = Path(".")) -> None:
    """Show the revision, the ETag and each template's trust state."""

    def go():
        ref = _store(root).current()
        ledger = json.loads((ref.path / "trust_ledger.json").read_text(encoding="utf-8"))
        registry = TemplateRegistry.load(root / "canon")
        return ref, ledger, sorted(registry.templates)

    ref, ledger, templates = _run(go)
    entries = ledger.get("templates", {})
    typer.echo(f"revision: {ref.revision}")
    typer.echo(f"etag: {ref.etag}")
    for tid in sorted({*templates, *entries}):
        entry = entries.get(tid, {})
        typer.echo(
            f"template {tid}: {entry.get('state', 'HITL')} "
            f"passes={entry.get('consecutive_passes', 0)} runs={entry.get('total_runs', 0)}"
        )


@app.command()
def serve(root: RootOpt = Path("."), scopes: ScopesOpt = "") -> None:
    """Serve the seven tools over MCP stdio (needs the [mcp] extra)."""
    from hakf.mcp_stdio import main as serve_main

    _run(lambda: serve_main(root, _scopes(scopes)))


@bench_app.command("packet")
def bench_packet(
    root: RootOpt = Path("."),
    iterations: Annotated[int, typer.Option("--iterations")] = DEFAULT_ITERATIONS,
    scopes: Annotated[str, typer.Option("--scopes", envvar="HAKF_SCOPES")] = "public",
    out: Annotated[
        Path, typer.Option("--out", help="Baseline path under the root (default: v0.1.0 file).")
    ] = BASELINE_RELPATH,
) -> None:
    """Time packet assembly and Stage A; write benchmarks/baseline-v0.1.0.json (or --out)."""

    def go() -> Path:
        record = run_packet_bench(root, iterations, _scopes(scopes))
        if out != BASELINE_RELPATH:
            record = {**record, "baseline_for": "v0.2.0"}
            return write_baseline(root, record, out, merge_key=None)
        return write_baseline(root, record)

    try:
        path = _run(go)
    except ValueError as exc:
        raise _fail(str(exc), 2) from exc
    typer.echo(f"wrote {path}")


@bench_app.command("triage")
def bench_triage(
    root: RootOpt = Path("."),
    scorer: ScorerOpt = "mock",
    iterations: Annotated[int, typer.Option("--iterations")] = DEFAULT_ITERATIONS,
    out: Annotated[
        Path, typer.Option("--out", help="Baseline path under the root; merged under `triage`.")
    ] = Path("benchmarks") / "baseline-v0.2.0.json",
) -> None:
    """Time Stage B per claim; merge the result into benchmarks/baseline-v0.2.0.json."""
    if iterations < 1:
        raise _fail(f"iterations must be >= 1: {iterations}", 2)

    def go() -> Path:
        record = run_triage_bench(
            root,
            _scorer(scorer, root),
            iterations,
            triage_config=_triage_config(root),
            scorer_name=scorer,
        )
        return write_baseline(root, record, out, merge_key="triage")

    typer.echo(f"wrote {_run(go)}")


def _calibration_scorer(model_id: str, cfg, revision: str | None = None):
    """Build the native-column cross-encoder for ``model_id`` (identity ``label_order``).

    ``revision`` is that model's own ``nli.models.<id>.revision`` pin, never the selected
    model's (R219).
    """
    import dataclasses

    from hakf.curate.nli import LABELS, CrossEncoderNLIScorer

    return CrossEncoderNLIScorer(
        config=dataclasses.replace(cfg, model=model_id, label_order=LABELS, revision=revision)
    )


@calibrate_app.command("nli")
def calibrate_nli(
    dev: Annotated[list[Path], typer.Option("--dev", help="An NYU JSONL dev file; repeatable.")],
    model: Annotated[str, typer.Option("--model", help="A model id in nli.models.")],
    out: Annotated[Path, typer.Option("--out", help="Where report.json and report.md go.")],
    root: RootOpt = Path("."),
) -> None:
    """Fit a temperature per NLI model and propose a config patch; never writes config.

    Exit 0 ok, 2 bad input (unknown model, unreadable dev file, no usable rows), 3 when the
    configured label_order looks wrong (no patch is proposed).
    """
    from hakf.calibrate import CalibrationError, report_markdown, run_calibration
    from hakf.curate.triage import load_nli_models, load_triage_config

    cfg_path = root / "config" / "triage.yaml"
    path = cfg_path if cfg_path.is_file() else None

    def go() -> dict:
        models = load_nli_models(path)
        if model not in models:
            raise _fail(f"unknown model {model!r}: not in nli.models", 2)
        entry = models[model]
        try:
            scorer = _calibration_scorer(model, load_triage_config(path), entry.get("revision"))
            record = run_calibration(
                dev,
                scorer,
                model,
                entry["label_order"],
                clock=SystemClock(),
                # The commit the scorer actually loaded, not the configured pin (US-225).
                model_revision=getattr(scorer, "model_revision", None),
            )
        except CalibrationError as exc:
            raise _fail(str(exc), 2) from exc
        out.mkdir(parents=True, exist_ok=True)
        (out / "report.json").write_text(
            json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        (out / "report.md").write_text(report_markdown(record), encoding="utf-8")
        return record

    record = _run(go)
    typer.echo(
        f"T*={record['t_star']:.4f} ece {record['ece_before']:.4f} -> {record['ece_after']:.4f}"
        f" (report: {out})"
    )
    if record["label_order_suspect"]:
        raise _fail("label_order looks wrong: see permutations in report.json; no patch", 3)


@app.command()
def ratify(
    path: Annotated[Path, typer.Argument(help="The file to ratify.")],
    kind: Annotated[str, typer.Option("--kind", help="canon or source.")],
    reason: Annotated[str, typer.Option("--reason")],
    root: RootOpt = Path("."),
) -> None:
    """Ratify a Canon file or a source with a human's say-so (a human verb)."""
    from hakf.core.canon import ratify_source

    if kind not in ("canon", "source"):
        raise _fail("--kind must be canon or source", 2)

    def go() -> None:
        actor, confirmer = human_actor(), TTYConfirmer()
        if kind == "source":
            ratify_source(root, path, actor, confirmer, reason)
            return
        target = resolve_inside(
            root / "canon", path.resolve().relative_to((root / "canon").resolve())
        )
        write_canon(
            root,
            target.relative_to((root / "canon").resolve()).as_posix(),
            target.read_bytes(),
            actor,
            confirmer,
            reason,
        )

    try:
        _run(go)
    except ValueError as exc:
        raise _fail(f"a canon path must be inside {root / 'canon'}: {exc}", 2) from exc
    typer.echo(f"ratified {kind}: {path}")


def _yaml_dump(data: dict) -> str:  # kept for tests that build configs
    return yaml.safe_dump(data, sort_keys=False)


__all__ = ["CanonDrift", "app"]
