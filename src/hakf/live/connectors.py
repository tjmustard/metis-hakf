"""Live connector harness pieces for TJ's L1-L3 (R325, R326, R340).

Everything here is offline logic the live tests share: the preconditions that fail (never skip),
the SDK signature checks that run before any call, the run directory and ``run.json``, the
post-run checks and the L3 record. No function here makes a request, reads a token's value or
returns one: a precondition names an environment variable, a check names a file.
"""

import importlib.util
import json
import re
import secrets
import shutil
import sqlite3
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from hakf import __version__
from hakf.connectors.base import STATE_RELPATH
from hakf.connectors.config import ConnectorsConfig, load_connectors_config
from hakf.connectors.keyed import KEY_RELPATH, MissingInstanceKey, instance_key
from hakf.core.clock import SystemClock
from hakf.live.outputs import inside_repo, scan_for_secrets, write_json
from hakf.live.preflight import _signature_missing

#: Where a live run writes, under the repository root (git-ignored; never promoted by a seat).
OUTPUT_VERSION = "v0.3.0"
BENCH_RECORD_NAME = "bench_packet_ingest.json"
_REPO = Path(__file__).resolve().parents[3]
_STATE_PARTS = ("queue", "state")
_ID_RE = re.compile(r"^[A-Za-z0-9._/-]{1,100}$")
#: The extras a connector needs: the module that proves each is installed.
_EXTRA_MODULES = {"slack": "slack_sdk", "github": "gidgethub"}


def candidate_dir(run_id: str, repo: Path | str | None = None) -> Path:
    """Return ``tests/candidate_outputs/v0.3.0/<run_id>/`` under the repository (not created)."""
    base = Path(repo) if repo is not None else _REPO
    return base / "tests" / "candidate_outputs" / OUTPUT_VERSION / run_id


def new_run_id(now: datetime | None = None) -> str:
    """Return a session run id: a UTC stamp and a short random suffix, directory-safe."""
    moment = now or SystemClock().now()
    return f"{moment:%Y%m%dT%H%M%SZ}-{secrets.token_hex(3)}"


def token_env_names(config: ConnectorsConfig) -> list[str]:
    """Return every configured token environment variable name, sorted and unique."""
    names: set[str] = set()
    if config.slack is not None:
        names.update((config.slack.token_env, config.slack.app_token_env))
    if config.github is not None:
        names.add(config.github.token_env)
    return sorted(names)


def live_preconditions(
    root: Path | str | None,
    config: ConnectorsConfig | None = None,
    *,
    needs: Sequence[str] = ("slack", "github"),
    env: Mapping[str, str] | None = None,
    repo: Path | str | None = None,
    find_spec: Callable[[str], object | None] = importlib.util.find_spec,
    which: Callable[[str], str | None] = shutil.which,
) -> list[str]:
    """Return the named reasons a live run cannot start; an empty list means it can.

    A reason names an environment variable, a section or a program, never a value (a token is
    checked for presence only). The live tests fail on a non-empty list; they never skip.

    Args:
        root: The instance root (``HAKF_ROOT``); ``None`` or blank is a reason.
        config: The parsed connectors config; loaded from ``root`` when ``None``.
        needs: The connectors the run uses: ``slack`` and/or ``github``.
        env: The environment to read (default: the process environment).
        repo: The repository root the instance must stay outside of (default: this one).
        find_spec: Injected module finder, to test a missing extra.
        which: Injected program finder, to test a missing ``git``.
    """
    import os

    environ = os.environ if env is None else env
    problems: list[str] = []
    if root is None or not str(root).strip():
        return ["HAKF_ROOT is not set"]
    if inside_repo(root, repo):
        problems.append("HAKF_ROOT is inside the repository (R325): use an instance outside it")
    if not Path(root).is_dir():
        problems.append("HAKF_ROOT is not a directory")
        return problems
    if config is None:
        try:
            config = load_connectors_config(root)
        except Exception as exc:  # noqa: BLE001 - name the type only; a message could echo config
            return [*problems, f"config/connectors.yaml is unreadable ({type(exc).__name__})"]
    for name in needs:
        section = getattr(config, name, None)
        if section is None:
            problems.append(f"config/connectors.yaml has no {name}: section")
            continue
        wanted = (
            (section.token_env, section.app_token_env) if name == "slack" else (section.token_env,)
        )
        problems.extend(
            f"{var} is not set ({name} token)" for var in wanted if not environ.get(var, "").strip()
        )
        if find_spec(_EXTRA_MODULES[name]) is None:
            problems.append(f"the [{name}] extra is not installed (run in .venv-extras)")
    if which("git") is None:
        problems.append("git is not on PATH")
    return problems


def check_slack_sdk(client: Any = None, response: Any = None) -> list[str]:
    """Return what the installed ``slack_sdk`` lacks of what ``slack_socket`` relies on (R339).

    Looks at the signatures and attribute names only; it opens no connection.
    """
    try:
        if client is None:
            from slack_sdk.socket_mode.builtin import SocketModeClient as client
        if response is None:
            from slack_sdk.socket_mode.response import SocketModeResponse as response
    except Exception as exc:  # noqa: BLE001 - preflight reports, never raises
        return [f"slack_sdk unavailable: {type(exc).__name__}"]
    out = [
        f"SocketModeClient.__init__ lacks {n}"
        for n in _signature_missing(
            client.__init__,
            (
                "app_token",
                "logger",
                "trace_enabled",
                "all_message_trace_enabled",
                "ping_pong_trace_enabled",
            ),
        )
    ]
    out += [
        f"SocketModeClient lacks {n}()"
        for n in ("connect", "close", "send_socket_mode_response", "session_id")
        if not callable(getattr(client, n, None))
    ]
    out += [
        f"SocketModeResponse.__init__ lacks {n}"
        for n in _signature_missing(response.__init__, ("envelope_id",))
    ]
    return out


def check_gidgethub(sansio: Any = None) -> list[str]:
    """Return what the installed ``gidgethub.sansio`` lacks of what ``github_api`` relies on."""
    try:
        if sansio is None:
            from gidgethub import sansio
    except Exception as exc:  # noqa: BLE001 - preflight reports, never raises
        return [f"gidgethub unavailable: {type(exc).__name__}"]
    out = [
        f"sansio.create_headers lacks {n}"
        for n in _signature_missing(getattr(sansio, "create_headers", None), ("requester",))
    ]
    out += [
        f"sansio.decipher_response lacks {n}"
        for n in _signature_missing(
            getattr(sansio, "decipher_response", None), ("status_code", "headers", "body")
        )
    ]
    rate = getattr(sansio, "RateLimit", None)
    if "remaining" not in getattr(rate, "__annotations__", {}):
        out.append("sansio.RateLimit has no remaining")
    return out


def write_run_json(
    run_dir: Path | str,
    *,
    run_id: str,
    connector_ids: Iterable[str],
    channel_ids: Iterable[str] = (),
    repo_ids: Iterable[str] = (),
    counts: Mapping[str, int] | None = None,
    started: str | None = None,
) -> Path:
    """Write ``run.json``: ids, counts and the version, never a token or message text (§5.4).

    Every id must look like an identifier and every count must be an integer; anything else is a
    ``ValueError`` naming the field, so message text cannot be passed through by mistake.
    """
    fields = {
        "connector_ids": sorted(connector_ids),
        "channel_ids": sorted(channel_ids),
        "repo_ids": sorted(repo_ids),
    }
    for name, values in fields.items():
        if not all(isinstance(v, str) and _ID_RE.fullmatch(v) for v in values):
            raise ValueError(f"{name} holds a value that is not an identifier")
    tally = dict(counts or {})
    if not all(isinstance(v, int) and not isinstance(v, bool) for v in tally.values()):
        raise ValueError("counts must be integers")
    info = {
        "run_id": run_id,
        "started": started or SystemClock().now().isoformat(),
        "hakf_version": __version__,
        **fields,
        "counts": tally,
    }
    return write_json(run_dir, "run.json", info)


def _key_forms(root: Path | str) -> list[bytes]:
    """Return the instance key as raw bytes and as hex, or ``[]`` when there is no key."""
    try:
        key = instance_key(root, create=False)
    except MissingInstanceKey:
        return []
    return [key, key.hex().encode("ascii")]


def post_run_checks(
    run_dir: Path | str,
    root: Path | str,
    env: Mapping[str, str] | None = None,
    extra_env_names: Iterable[str] = (),
) -> list[str]:
    """Return the problems with a finished run directory; an empty list means it is clean.

    Checks (R325, R340), all in memory with nothing of a value printed or returned:
    a configured token value in any file; a ``queue/state`` directory, the key file or a state
    database inside the run directory; the instance HMAC key's bytes (raw or hex) in any file.
    """
    base = Path(run_dir)
    problems = [
        f"secret scan: a configured secret value is in {name}"
        for name in scan_for_secrets(base, env, extra_env_names)
    ]
    if not base.is_dir():
        return problems
    key_name = Path(KEY_RELPATH).name
    forms = _key_forms(root)
    for path in sorted(p for p in base.rglob("*") if p.exists()):
        rel = path.relative_to(base)
        parts = rel.parts
        if any(parts[i : i + 2] == _STATE_PARTS for i in range(len(parts) - 1)):
            problems.append(f"R340: {rel.as_posix()} is inside a queue/state copy")
        if path.name == key_name or path.name.startswith("connector_state.sqlite"):
            problems.append(f"R340: {rel.as_posix()} is instance state")
        if path.is_file() and forms:
            data = path.read_bytes()
            if any(form in data for form in forms):
                problems.append(f"R340: {rel.as_posix()} holds the instance key's bytes")
    return problems


def record_bench(
    run_dir: Path | str, bench_json_path: Path | str, v020_p95_ms: float | None = None
) -> Path:
    """Copy a ``bench packet --under-ingest`` record into ``bench_packet_ingest.json`` (L3).

    The v0.2.0 packet p95 is written beside it: ``v020_p95_ms`` when given, else the record's own
    ``under_ingest.reference_baseline``. The numbers are recorded, never gated, and the file sits
    in the git-ignored run directory.

    Raises:
        ValueError: the file is not a JSON object or holds no ``under_ingest`` record.
    """
    try:
        record = json.loads(Path(bench_json_path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"bench record unreadable ({type(exc).__name__})") from None
    under = record.get("under_ingest") if isinstance(record, dict) else None
    if not isinstance(under, dict):
        raise ValueError("bench record has no under_ingest section (run with --under-ingest)")
    reference = v020_p95_ms if v020_p95_ms is not None else under.get("reference_baseline")
    return write_json(
        run_dir,
        BENCH_RECORD_NAME,
        {
            "under_ingest": under,
            "packet_ms": record.get("packet_ms"),
            "v020_packet_p95_ms": reference,
        },
    )


# ---- shared by the two live test files ------------------------------------------------------


class LiveInputError(RuntimeError):
    """A live precondition failed. The message lists named reasons, never a value."""


@dataclass
class LiveRun:
    """One live session: the instance, its config and the run directory the outputs go to."""

    root: Path
    config: ConnectorsConfig
    run_id: str
    run_dir: Path
    needs: tuple[str, ...]
    started: str
    counts: dict[str, int] = field(default_factory=dict)

    def write(self, name: str, obj: Any) -> Path:
        """Write one sorted-key JSON output into the run directory."""
        return write_json(self.run_dir, name, obj)

    def finish(self, env: Mapping[str, str] | None = None) -> list[str]:
        """Write ``run.json`` and return the post-run problems (empty means clean)."""
        import os

        environ = os.environ if env is None else env
        channels = [c.id for c in self.config.slack.channels] if self.config.slack else []
        repos = (
            [f"{r.owner}/{r.repo}" for r in self.config.github.repos] if self.config.github else []
        )
        write_run_json(
            self.run_dir,
            run_id=self.run_id,
            connector_ids=self._connector_ids(),
            channel_ids=channels if "slack" in self.needs else [],
            repo_ids=repos if "github" in self.needs else [],
            counts=self.counts,
            started=self.started,
        )
        return post_run_checks(self.run_dir, self.root, environ, token_env_names(self.config))

    def _connector_ids(self) -> list[str]:
        ids: list[str] = []
        if "slack" in self.needs:
            ids.append("slack")
        if "github" in self.needs:
            ids.extend(("github_git", "github_api"))
        return ids


def open_live_run(
    needs: Sequence[str],
    env: Mapping[str, str] | None = None,
    repo: Path | str | None = None,
) -> LiveRun:
    """Check every precondition, then create the run directory.

    Nothing is written and no request is made before every check has passed.

    Raises:
        LiveInputError: with all the named reasons joined, when any check fails.
    """
    import os

    environ = os.environ if env is None else env
    root = environ.get("HAKF_ROOT")
    problems = live_preconditions(root, None, needs=needs, env=environ, repo=repo)
    config: ConnectorsConfig | None = None
    if not problems:
        config = load_connectors_config(str(root))
        if "slack" in needs:
            problems += check_slack_sdk()
        if "github" in needs:
            problems += check_gidgethub()
    if problems or config is None:
        raise LiveInputError("live inputs: " + "; ".join(problems))
    run_id = new_run_id()
    run_dir = candidate_dir(run_id, repo)
    run_dir.mkdir(parents=True, exist_ok=True)
    return LiveRun(
        Path(str(root)),
        config,
        run_id,
        run_dir,
        tuple(needs),
        SystemClock().now().isoformat(),
    )


def state_counts(root: Path | str, channels: Sequence[str] = ()) -> dict[str, int]:
    """Return row counts of the connector state (read-only): numbers only, never content.

    ``inbox_*`` count the Slack push intents for ``channels`` (all channels when empty).
    """
    path = Path(root) / STATE_RELPATH
    if not path.is_file():
        return dict.fromkeys(_COUNT_KEYS, 0)
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        out = {
            "work_items": db.execute("SELECT COUNT(*) FROM work_items").fetchone()[0],
            "quarantined": db.execute("SELECT COUNT(*) FROM quarantined_chunks").fetchone()[0],
            "tombstones": db.execute("SELECT COUNT(*) FROM source_tombstones").fetchone()[0],
        }
        where, args = "", tuple(channels)
        if channels:
            where = " WHERE channel IN (" + ",".join("?" * len(channels)) + ")"
        out["inbox_total"] = db.execute(
            "SELECT COUNT(*) FROM slack_inbox" + where,
            args,  # noqa: S608 - placeholders only
        ).fetchone()[0]
        out["inbox_processed"] = db.execute(
            "SELECT COUNT(*) FROM slack_inbox"  # noqa: S608 - placeholders only
            + (where + " AND" if where else " WHERE")
            + " processed_at IS NOT NULL",
            args,
        ).fetchone()[0]
        return out
    finally:
        db.close()


_COUNT_KEYS = ("work_items", "quarantined", "tombstones", "inbox_total", "inbox_processed")


def tombstone_ids(root: Path | str) -> list[str]:
    """Return every tombstoned source id (ids only: ``slack:<team>/<channel>/<thread>#<ts>``)."""
    path = Path(root) / STATE_RELPATH
    if not path.is_file():
        return []
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        return [r[0] for r in db.execute("SELECT source_id FROM source_tombstones ORDER BY 1")]
    finally:
        db.close()


def quarantine_counts(root: Path | str) -> list[dict[str, Any]]:
    """Return quarantined chunks grouped by connector and pattern id: counts, no content."""
    path = Path(root) / STATE_RELPATH
    if not path.is_file():
        return []
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        rows = db.execute(
            "SELECT connector_id, pattern_id, COUNT(*) FROM quarantined_chunks"
            " GROUP BY connector_id, pattern_id ORDER BY connector_id, pattern_id"
        ).fetchall()
    finally:
        db.close()
    return [{"connector_id": c, "pattern_id": p, "count": n} for c, p, n in rows]


def flag_ids(root: Path | str, kind: str) -> list[str]:
    """Return the ids of the flags of one ``kind`` in the instance's flag log."""
    from hakf.queue.flags import read_flags

    return sorted(f["flag_id"] for f in read_flags(root) if f.get("kind") == kind)


def curate_pending(root: Path | str) -> dict[str, Any] | None:
    """Curate the pending work items with the mock scorer and the mock judges; stage a bundle.

    The panel is the built-in mock one whatever ``judges.yaml`` says, so a live run spends no
    judge tokens and loads no model. Nothing is approved or promoted. Returns the staged
    ``bundle.json`` (a candidate output, so it may hold text) or ``None`` when nothing was staged.
    """
    from hakf.connectors.base import StateStore
    from hakf.curate.curator import Curator
    from hakf.curate.nli import MockNLIScorer
    from hakf.curate.triage import load_triage_config
    from hakf.gates.judge_config import build_ensemble, default_config
    from hakf.store.git_markdown import GitMarkdownStore

    base = Path(root)
    state = StateStore(base)
    try:
        items = state.work_items("pending")
    finally:
        state.close()
    triage = base / "config" / "triage.yaml"
    curator = Curator(
        base,
        GitMarkdownStore(base),
        MockNLIScorer(),
        build_ensemble(default_config()),
        triage_config=load_triage_config(triage if triage.is_file() else None),
    )
    report = curator.run(items, [])
    if not report.bundle_id:
        return None
    path = base / "graph" / ".staging" / report.bundle_id / "bundle.json"
    return json.loads(path.read_text(encoding="utf-8"))  # type: ignore[no-any-return]
