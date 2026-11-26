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
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any

import typer
import yaml

from hakf import __version__
from hakf.bench import (
    DEFAULT_BLOCKS,
    DEFAULT_ITERATIONS,
    DEFAULT_PER_BLOCK,
    DEFAULT_WARMUP,
    LOADS,
    V020_BASELINE_RELPATH,
    run_packet_bench,
    run_triage_bench,
    run_under_ingest_bench,
    write_baseline,
)
from hakf.confirm import NotInteractive, TTYConfirmer, human_actor
from hakf.core.canon import CanonDrift, verify_drift, write_canon
from hakf.core.clock import SystemClock
from hakf.core.models import FlagResolution
from hakf.core.paths import resolve_inside
from hakf.core.templates import TemplateRegistry
from hakf.curate.discard import DISCARDED_RELPATH
from hakf.errors import HakfError, MissingExtra
from hakf.queue.flags import FLAGS_RELPATH, load_flag_config, read_flags
from hakf.queue.resolutions import RESOLUTIONS_RELPATH, append_resolution, read_resolved_ids

app = typer.Typer(help="HAKF (Metis): a knowledge factory.", no_args_is_help=True)
bench_app = typer.Typer(help="Benchmarks.", no_args_is_help=True)
flag_app = typer.Typer(
    help="Raise a flag, or `flag dismiss <flag_id>` (a human verb).",
    invoke_without_command=True,
    no_args_is_help=False,
)
calibrate_app = typer.Typer(help="Calibration harnesses.", no_args_is_help=True)
watch_app = typer.Typer(help="Long-running watchers.", no_args_is_help=True)
quarantine_app = typer.Typer(help="Chunks the secret scanner withheld.", no_args_is_help=True)
purge_app = typer.Typer(
    help="Erase a source or a node everywhere (a human verb; plan first, then --apply).",
    no_args_is_help=True,
)
app.add_typer(bench_app, name="bench")
app.add_typer(calibrate_app, name="calibrate")
app.add_typer(flag_app, name="flag")
app.add_typer(watch_app, name="watch")
app.add_typer(quarantine_app, name="quarantine")
app.add_typer(purge_app, name="purge")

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
        from hakf.queue.purge_pending import assert_no_purge_pending

        store = _store(root)
        with (
            store._locked()
        ):  # a purge holds this lock; compile waits, then sees its journal (R343)
            assert_no_purge_pending(root)
            ref = store.current()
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


@dataclass(frozen=True)
class _Entry:
    """One configured connector: its id, why it is skipped (or ``None``), and how to run it.

    ``build(store)`` returns a no-argument runner that does the whole ingest for the connector.
    """

    id: str
    skip: str | None
    build: Callable[[Any], Callable[[], None]]


def _module_installed(name: str) -> bool:
    """Return True when the optional module ``name`` can be imported (a seam for tests)."""
    import importlib.util

    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def _make_transport(connector_id: str):
    """Return the real HTTPS transport for a live connector (a seam for tests)."""
    from hakf.connectors.http import UrllibTransport

    return UrllibTransport(connector_id=connector_id)


def _token_set(env_name: str) -> bool:
    from hakf.connectors.secrets import MissingCredential, read_token

    try:
        read_token(env_name)
    except MissingCredential:
        return False
    return True


def _build_connectors(
    root: Path,
    only: str | None = None,
    transport: Any = None,
    clock: Any = None,
) -> list[_Entry]:
    """Return ``local_fs`` plus every configured GitHub and Slack connector, in a fixed order.

    A connector whose extra or token variable is missing is returned with ``skip`` set to one
    line naming what is missing (never a value). ``only`` keeps one connector id.

    Raises:
        typer.Exit: ``only`` names no known connector (exit 2).
    """
    from hakf.connectors.config import load_connectors_config
    from hakf.connectors.github import (
        API_CONNECTOR_ID,
        GIT_CONNECTOR_ID,
        GithubApiConnector,
        GithubGitConnector,
    )
    from hakf.connectors.local_fs import LocalFsConnector
    from hakf.connectors.secrets import read_token
    from hakf.connectors.slack import CONNECTOR_ID as SLACK_ID
    from hakf.connectors.slack import SlackWorker

    config = load_connectors_config(root)
    clk = clock or SystemClock()

    def net(connector_id: str):
        return transport if transport is not None else _make_transport(connector_id)

    def stage_runner(make: Callable[[Any], Any]):
        def build(store):
            from hakf.curate.stage_a import StageA

            connector = make(store)
            return lambda: StageA(root, store=store, clock=clk).ingest(connector)

        return build

    entries = [
        _Entry(
            "local_fs",
            None,
            stage_runner(lambda store: LocalFsConnector(root, config, clk)),
        )
    ]
    gh = config.github
    if gh is not None and any(r.path for r in gh.repos):
        entries.append(
            _Entry(
                GIT_CONNECTOR_ID,
                None,
                stage_runner(lambda store: GithubGitConnector(root, gh, store, clk)),
            )
        )
    if gh is not None and gh.repos:
        skip = None
        if not _module_installed("gidgethub"):
            skip = "skipped github_api: needs the optional extra: pip install 'hakf[github]'"
        elif not _token_set(gh.token_env):
            skip = f"skipped github_api: environment variable {gh.token_env} is not set"
        entries.append(
            _Entry(
                API_CONNECTOR_ID,
                skip,
                stage_runner(
                    lambda store: GithubApiConnector(root, gh, store, net(API_CONNECTOR_ID), clk)
                ),
            )
        )
    sl = config.slack
    if sl is not None and sl.channels:
        skip = (
            None
            if _token_set(sl.token_env)
            else f"skipped slack: environment variable {sl.token_env} is not set"
        )

        def slack_build(store):
            worker = SlackWorker(root, sl, store, net(SLACK_ID), read_token(sl.token_env), clk)

            def run() -> None:
                worker.backfill()
                worker.drain()

            return run

        entries.append(_Entry(SLACK_ID, skip, slack_build))
    if only is not None:
        entries = [e for e in entries if e.id == only]
        if not entries:
            raise _fail(f"unknown connector {only!r}: not configured", 2)
    return entries


def _table_counts(store) -> tuple[int, int, int]:
    """Return ``(work_items, quarantined_chunks, source_tombstones)`` row counts."""
    db = store._db  # noqa: SLF001 - the same package's store; counts only
    return tuple(  # type: ignore[return-value]
        db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]  # noqa: S608 - fixed names
        for table in ("work_items", "quarantined_chunks", "source_tombstones")
    )


def _run_connectors(root: Path, only: str | None = None):
    """Run each configured connector; return ``(counts, skips, pending work items)``.

    ``counts`` is ``[(connector_id, new, quarantined, tombstoned)]``, deltas of the state tables.
    """
    from hakf.connectors.base import StateStore
    from hakf.connectors.http import ConnectorError
    from hakf.connectors.secrets import MissingCredential

    clock = SystemClock()
    entries = _build_connectors(root, only, clock=clock)
    skips = [e.skip for e in entries if e.skip]
    if only is not None and skips:
        raise _fail(skips[0], 2)
    state = StateStore(root, clock)
    counts: list[tuple[str, int, int, int]] = []
    try:
        for entry in entries:
            if entry.skip:
                continue
            before = _table_counts(state)
            try:
                entry.build(state)()
            except ConnectorError as exc:
                raise _fail(str(exc), 1) from exc
            except MissingCredential as exc:
                raise _fail(str(exc), 2) from exc
            after = _table_counts(state)
            counts.append((entry.id, *(a - b for a, b in zip(after, before, strict=True))))
        return counts, skips, state.work_items("pending")
    finally:
        state.close()


def _ingest(root: Path):
    """Ingest every configured connector and return the pending work items."""
    _counts, skips, items = _run_connectors(root)
    for line in skips:
        typer.echo(line, err=True)
    return items


@app.command()
def ingest(
    root: RootOpt = Path("."),
    connector: Annotated[
        str | None, typer.Option("--connector", help="Run one connector by id.")
    ] = None,
) -> None:
    """Run every configured connector (or one) and print counts: never text."""
    counts, skips, _items = _run(lambda: _run_connectors(root, connector))
    for line in skips:
        typer.echo(line, err=True)
    for connector_id, new, quarantined, tombstoned in counts:
        typer.echo(f"{connector_id}: new={new} quarantined={quarantined} tombstoned={tombstoned}")


#: The exclusive lock ``hakf watch slack`` holds while it runs; a purge refuses while it is held.
WATCH_LOCK_RELPATH = Path("queue") / "state" / ".watch.lock"
#: Seconds between the watcher's inbox and reconnect checks (tests set it to 0).
WATCH_POLL_S = 1.0


def _socket_client_factory():
    """Return the ``Secret -> SocketClient`` factory the watcher uses (a seam for tests)."""
    from hakf.connectors.slack_socket import build_socket_client

    return build_socket_client


@watch_app.command("slack")
def watch_slack(root: RootOpt = Path(".")) -> None:
    """Hold the Slack Socket Mode connection open until SIGINT/SIGTERM (needs the [slack] extra).

    Exits 2 without the extra, the ``slack:`` config or a token variable, 1 when another watcher
    holds the watch lock, and 0 after a signal. It prints ids and counts only.
    """
    import fcntl
    import signal
    import threading

    from hakf.connectors.base import StateStore
    from hakf.connectors.config import load_connectors_config
    from hakf.connectors.secrets import MissingCredential, read_token
    from hakf.connectors.slack import SlackWatcher

    # Nested so that it needs no module-level ``threading`` import.
    class _WatchStop(threading.Event):
        """A stop event that a signal handler can raise by setting a plain flag.

        ``Event.set`` takes the condition lock, which the interrupted ``wait`` may hold on the
        same thread, so the handler must not call it (D32-0402).
        """

        requested: bool = False

        def wait(self, timeout: float | None = None) -> bool:
            if not self.requested:
                super().wait(timeout)
            return self.requested or super().is_set()

        def is_set(self) -> bool:
            return self.requested or super().is_set()

    if not _module_installed("slack_sdk"):
        raise _fail(str(MissingExtra("slack")), 2)
    config = _run(lambda: load_connectors_config(root)).slack
    if config is None or not config.channels:
        raise _fail("config/connectors.yaml has no slack: section with channels", 2)
    for env_name in (config.app_token_env, config.token_env):
        try:
            read_token(env_name)
        except MissingCredential as exc:
            raise _fail(str(exc), 2) from exc
    factory = _socket_client_factory()
    lock_path = root / WATCH_LOCK_RELPATH
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise _fail("another watcher holds the watch lock", 1) from None
        stop = _WatchStop()
        clock = SystemClock()
        state = StateStore(root, clock)
        watcher = SlackWatcher(
            config,
            factory,
            clock,
            stop,
            instance_root=root,
            store=state,
            transport=_make_transport("slack"),
            poll_interval=WATCH_POLL_S,
        )
        signals = (signal.SIGINT, signal.SIGTERM)
        previous = {
            sig: signal.signal(sig, lambda _n, _f: setattr(stop, "requested", True))
            for sig in signals
        }
        try:
            _run(watcher.run)
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)
            state.close()
    finally:
        os.close(fd)  # closing the descriptor releases the lock


def _state_db(root: Path):
    """Open the connector state file read-only, or return ``None`` when there is none yet."""
    import sqlite3

    from hakf.connectors.base import STATE_RELPATH

    path = root / STATE_RELPATH
    if not path.is_file():
        return None
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def _quarantine_rows(root: Path) -> list[dict[str, Any]]:
    db = _state_db(root)
    if db is None:
        return []
    try:
        rows = db.execute(
            "SELECT connector_id, pattern_id, COUNT(*) FROM quarantined_chunks"
            " GROUP BY connector_id, pattern_id ORDER BY connector_id, pattern_id"
        ).fetchall()
    except Exception:  # noqa: BLE001 - an unreadable or older state file has nothing to list
        return []
    finally:
        db.close()
    return [{"connector_id": c, "pattern_id": p, "count": n} for c, p, n in rows]


@quarantine_app.command("list")
def quarantine_list(
    root: RootOpt = Path("."),
    as_json: Annotated[bool, typer.Option("--json", help="Print JSON.")] = False,
) -> None:
    """Count the withheld chunks by connector and pattern id (never text or hashes)."""
    rows = _quarantine_rows(root)
    if as_json:
        typer.echo(json.dumps(rows, sort_keys=True))
        return
    if not rows:
        typer.echo("no quarantined chunks")
        return
    for row in rows:
        typer.echo(f"{row['connector_id']} {row['pattern_id']} {row['count']}")


def _scan_targets(root: Path):
    """Yield ``(location, text)`` for every place a secret could sit in an instance."""
    graph = root / "graph"
    files: list[Path] = []
    snapshots = graph / ".snapshots"
    if snapshots.is_dir():
        for snap in sorted(p for p in snapshots.iterdir() if p.name.isdigit()):
            files += sorted(p for p in (snap / "nodes").rglob("*") if p.is_file())
    staging = graph / ".staging"
    if staging.is_dir():
        files += sorted(p for p in staging.rglob("*") if p.is_file())
    for rel in (FLAGS_RELPATH, RESOLUTIONS_RELPATH, DISCARDED_RELPATH):
        if (root / rel).is_file():
            files.append(root / rel)
    for path in files:
        text = path.read_bytes().decode("utf-8", "replace")
        location = path.relative_to(root).as_posix()
        if path.suffix == ".jsonl":  # a log: one field per line, so one line is never oversize
            yield location, text.splitlines()
        else:
            yield location, [text]
    db = _state_db(root)
    if db is None:
        return
    try:
        for rowid, payload in db.execute("SELECT rowid, payload FROM work_items ORDER BY rowid"):
            yield f"work_items:{rowid}", [payload]
    except Exception:  # noqa: BLE001 - a state file without the table holds no work items
        return
    finally:
        db.close()


@app.command("scan-secrets")
def scan_secrets(root: RootOpt = Path(".")) -> None:
    """Scan an instance for secrets: print each location's pattern ids and counts, never a match.

    Exit 0 when clean, 3 when anything matched.
    """
    from collections import Counter

    from hakf.connectors.scanner import scan

    found: list[tuple[str, Counter[str]]] = []
    scanned = 0
    for location, fields in _scan_targets(root):
        scanned += 1
        counts: Counter[str] = Counter()
        for field in fields:
            counts.update(hit.pattern_id for hit in scan(field))
        if counts:
            found.append((location, counts))
    for location, counts in found:
        typer.echo(f"{location}: " + ", ".join(f"{p}={n}" for p, n in sorted(counts.items())))
    if found:
        typer.echo(f"matched in {len(found)} of {scanned} location(s)")
        raise typer.Exit(3)
    typer.echo(f"clean: {scanned} location(s) scanned")


_PURGE_HELP = (
    "Without --apply this prints the plan and its sha and writes nothing. --apply needs the plan"
    " sha, a human at a real terminal (the confirmation is read from /dev/tty, never from stdin)"
    " and the first 12 characters of the sha typed back; there is no bypass flag. A TTY is not"
    " proof of a human: the command only refuses inside an agent harness. The hashes are"
    " pseudonymous."
    " HAKF cannot change copies outside the instance root (backups, clones, git history)."
    " A purge also scrubs the reason text of old approvals it cannot attribute to a retained"
    " revision (counters and HITL/HOTL state are unchanged)."
    " --reason is kept in the tombstone: describe the request, never restate the content."
)
TargetArg = Annotated[str | None, typer.Argument(help="The id (or use --target-file).")]
TargetFileOpt = Annotated[
    Path | None,
    typer.Option("--target-file", help="Read the target from a file (keeps it out of history)."),
]
ApplyOpt = Annotated[bool, typer.Option("--apply", help="Run the plan with --plan-sha.")]
PlanShaOpt = Annotated[str | None, typer.Option("--plan-sha", help="The plan's 64-hex sha.")]
ReasonOpt = Annotated[str, typer.Option("--reason", help="Up to 200 characters; scanned.")]


def _purge_confirmer():
    """Return the confirmer ``--apply`` uses; tests replace this seam (ADR-0007)."""
    from hakf.store.purge import tty_confirm

    return tty_confirm


def _purge_target(target: str | None, target_file: Path | None) -> str:
    if (target is None) == (target_file is None):
        raise _fail("give exactly one of the target argument and --target-file", 2)
    if target_file is not None:
        try:
            return target_file.read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise _fail(f"cannot read the target file: {type(exc).__name__}", 2) from exc
    return str(target)


def _purge(
    kind: str,
    target: str | None,
    target_file: Path | None,
    apply: bool,
    plan_sha: str | None,
    reason: str,
    root: Path,
) -> None:
    value = _purge_target(target, target_file)
    store = _store(root)
    if not apply:
        typer.echo(_run(lambda: store.plan(kind, value)).render())
        typer.echo("nothing was written; rerun with --apply --plan-sha <sha> to run it")
        return
    if not plan_sha:
        raise _fail("--apply needs --plan-sha", 2)
    result = _run(
        lambda: store.apply(
            kind,
            value,
            plan_sha,
            actor=human_actor(),
            reason=reason,
            confirm=_purge_confirmer(),
        )
    )
    typer.echo(
        f"purge {result.purge_id} {'resumed and ' if result.resumed else ''}done: revision "
        f"{result.revision_before} -> {result.revision_after}; "
        + ", ".join(f"{k}={v}" for k, v in sorted(result.counts.items()))
    )
    for path in result.git_tracked_paths:
        typer.echo(f"tracked by git (history is not rewritten): {path}")
    for limit in result.limits:
        typer.echo(f"limit: {limit}")


@purge_app.command("source", help="Purge every node citing a source. " + _PURGE_HELP)
def purge_source(
    target: TargetArg = None,
    root: RootOpt = Path("."),
    target_file: TargetFileOpt = None,
    apply: ApplyOpt = False,
    plan_sha: PlanShaOpt = None,
    reason: ReasonOpt = "",
) -> None:
    """Purge a source."""
    _purge("source", target, target_file, apply, plan_sha, reason, root)


@purge_app.command("node", help="Purge one node, all its versions. " + _PURGE_HELP)
def purge_node(
    target: TargetArg = None,
    root: RootOpt = Path("."),
    target_file: TargetFileOpt = None,
    apply: ApplyOpt = False,
    plan_sha: PlanShaOpt = None,
    reason: ReasonOpt = "",
) -> None:
    """Purge a node."""
    _purge("node", target, target_file, apply, plan_sha, reason, root)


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
        Path | None,
        typer.Option(
            "--out",
            help="Baseline file. A relative path is resolved against the working directory, "
            "an absolute one is used as is (default: benchmarks/baseline-v0.1.0.json under "
            "the root).",
        ),
    ] = None,
    baseline_for: Annotated[
        str | None,
        typer.Option(
            "--baseline-for",
            help="The version stamp written with --out (default: v + the package version).",
        ),
    ] = None,
    under_ingest: Annotated[
        bool,
        typer.Option(
            "--under-ingest", help="Also time packets in ABAB idle and ingest-load blocks."
        ),
    ] = False,
    load: Annotated[
        str,
        typer.Option(
            "--load",
            help="fixture: a second process ingests synthetic sources into a temp copy. "
            "instance: it runs ingest, curate and stage against --root (never promotes).",
        ),
    ] = "fixture",
    blocks: Annotated[int, typer.Option("--blocks", help="Idle and load blocks each.")] = (
        DEFAULT_BLOCKS
    ),
    warmup: Annotated[int, typer.Option("--warmup", help="Untimed packets per block.")] = (
        DEFAULT_WARMUP
    ),
    per_block: Annotated[int, typer.Option("--per-block", help="Timed packets per block.")] = (
        DEFAULT_PER_BLOCK
    ),
) -> None:
    """Time packet assembly and Stage A; write benchmarks/baseline-v0.1.0.json (or --out)."""
    if under_ingest and (blocks < 1 or per_block < 1 or warmup < 0):
        raise _fail("--blocks and --per-block must be >= 1 and --warmup >= 0", 2)
    if under_ingest and load not in LOADS:
        raise _fail(f"unknown --load {load!r}: use fixture or instance", 2)

    def go() -> Path:
        record = run_packet_bench(root, iterations, _scopes(scopes))
        if under_ingest:
            # The v0.2.0 reference: the instance's own benchmarks, else the working directory's.
            reference = root / V020_BASELINE_RELPATH
            if not reference.is_file():
                reference = Path.cwd() / V020_BASELINE_RELPATH
            record["under_ingest"] = run_under_ingest_bench(
                root,
                reference=reference,
                blocks=blocks,
                warmup=warmup,
                per_block=per_block,
                load=load,
                scopes=_scopes(scopes),
            )
        if out is None:
            return write_baseline(root, record)
        record = {**record, "baseline_for": baseline_for or "v" + __version__}
        # An absolute path replaces the root in the join, so this writes against the cwd.
        return write_baseline(root, record, Path.cwd() / out, merge_key=None)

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
