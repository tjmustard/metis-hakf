"""The seven tool functions: scope binding, schema version, snapshot reads and workflows."""

import json
from datetime import datetime, timezone

import pytest

from hakf.core.clock import FixedClock
from hakf.mcp_server import SCHEMA_VERSION, Surface
from hakf.queue.flags import read_flags, reset_rate_limiter
from tests.contract.store_contract import make_edge, make_node, publish, stage
from tests.unit.test_git_store import open_store

NOW = datetime(2026, 6, 1, tzinfo=timezone.utc)
RESTRICTED = "restricted:leadership"
SECRET_TITLE = "Confidential leadership succession plan"
INTENT = "reaction screening scaffold review"


@pytest.fixture(autouse=True)
def _fresh_limiter():
    reset_rate_limiter()


@pytest.fixture
def store(tmp_path):
    return open_store(tmp_path)


def surface(store, bound=("public",), **kw):
    return Surface(store.root, set(bound), FixedClock(NOW), store=store, **kw)


def seeded(store):
    public = make_node("node:chem:open", title="Open screening protocol")
    secret = make_node("node:chem:secret", title=SECRET_TITLE, acl=(RESTRICTED,))
    publish(store, [public, secret])
    return public, secret


def read_results(s, caller):
    """Every read tool's result for the same ask, as JSON text."""
    return {
        "manifest": s.session_manifest(caller),
        "packet": s.assemble_context_packet(INTENT, caller_scopes=caller),
        "browse": s.browse_semantics("screening", caller_scopes=caller),
        "resolve": s.resolve_semantics(["node:chem:open", "node:chem:secret"], caller),
        "workflow": s.resolve_workflow("node:chem:secret", caller),
        "trigger": s.resolve_workflow("new_target_scaffold_registered", caller),
    }


def dump(result) -> str:
    return json.dumps(result.model_dump(mode="json"))


def test_bound_public_caller_widening_does_not_reveal_the_restricted_node(store):
    seeded(store)
    results = read_results(surface(store), ["public", RESTRICTED])
    for name in ("packet", "browse", "resolve", "workflow", "trigger"):
        text = dump(results[name])
        assert "node:chem:secret" not in text, name
        assert SECRET_TITLE not in text, name
    assert [n.node_id for n in results["resolve"].nodes] == ["node:chem:open"]
    assert results["workflow"].workflows == []


def test_control_the_restricted_node_is_visible_when_the_launch_scopes_allow_it(store):
    seeded(store)
    results = read_results(surface(store, ("public", RESTRICTED)), ["public", RESTRICTED])
    assert "node:chem:secret" in dump(results["resolve"])
    assert "node:chem:secret" in dump(results["browse"])
    assert "node:chem:secret" in dump(results["packet"])
    assert [w.node_id for w in results["workflow"].workflows] == ["node:chem:secret"]


def test_a_caller_can_narrow_the_bound_scopes(store):
    seeded(store)
    s = surface(store, ("public", RESTRICTED))
    assert "node:chem:secret" not in dump(s.resolve_semantics(["node:chem:secret"], ["public"]))
    assert s.effective_scopes(["public"]) == frozenset({"public"})
    assert s.effective_scopes(None) == frozenset({"public", RESTRICTED})


def test_an_empty_intersection_returns_empty_results_not_errors(store):
    seeded(store)
    s = surface(store, (RESTRICTED,))
    results = read_results(s, ["public"])
    assert results["resolve"].nodes == []
    assert results["browse"].items == []
    assert results["workflow"].workflows == [] and results["trigger"].workflows == []
    assert results["packet"].packet is None and results["packet"].error is None
    assert results["manifest"].invariants == [] and results["manifest"].closed_enums == {}
    flag = s.flag_knowledge_gap("anything", caller_scopes=["public"])
    assert flag.accepted is False and flag.reason == "no_effective_scope"
    assert read_flags(store.root) == []


def test_a_caller_cannot_widen_beyond_the_bound_scopes(store):
    seeded(store)
    s = surface(store, ("public",))
    assert s.effective_scopes([RESTRICTED]) == frozenset()
    assert s.resolve_semantics(["node:chem:secret"], [RESTRICTED]).nodes == []


def test_bound_scopes_are_required(store):
    with pytest.raises(ValueError):
        Surface(store.root, set(), store=store)
    with pytest.raises(TypeError):
        Surface(store.root)  # type: ignore[call-arg]


def test_every_tool_response_carries_the_schema_version(store):
    seeded(store)
    s = surface(store)
    results = [
        *read_results(s, None).values(),
        s.flag_knowledge_gap("a gap"),
        s.propose_patch("node:chem:open@v1", "fix the title"),
    ]
    assert len(results) == 8
    for result in results:
        assert result.schema_version == SCHEMA_VERSION == "0.1"
        assert json.loads(result.model_dump_json())["schema_version"] == "0.1"
        assert isinstance(result.revision, int) and result.etag


def test_reads_see_revision_n_while_staging_and_n_plus_one_after_one_etag_change(store):
    s = surface(store)
    before = s.session_manifest()
    bundle = stage(store, [make_node("node:chem:open", title="Open screening protocol")])
    during = s.session_manifest()
    assert (during.revision, during.etag) == (before.revision, before.etag)
    assert s.browse_semantics("screening").items == []
    store.promote(bundle, ledger_update=None)
    after = s.session_manifest()
    assert after.revision == before.revision + 1
    assert after.etag != before.etag
    assert [i.node_id for i in s.browse_semantics("screening").items] == ["node:chem:open"]
    assert s.session_manifest().etag == after.etag  # changed once, then stable


def test_every_read_tool_reports_the_revision_it_read(store):
    seeded(store)
    s = surface(store)
    revisions = {r.revision for r in read_results(s, None).values()}
    assert revisions == {store.current().revision}


def test_session_manifest_summarises_the_canon(store):
    manifest = surface(store).session_manifest()
    assert manifest.constitution_version == "1.0.0"
    assert "context" in manifest.closed_enums["dimensions"]
    assert len(manifest.invariants) >= 1


def test_assemble_packet_wraps_the_compiler_and_its_budget_error(store):
    seeded(store)
    s = surface(store)
    ok = s.assemble_context_packet(INTENT, token_budget=2048)
    assert ok.packet is not None and ok.packet.items
    assert {i.node_id for i in ok.packet.items if i.kind != "canon_rule"} == {"node:chem:open"}
    small = s.assemble_context_packet(INTENT, token_budget=10)
    assert small.packet is None and small.error.error == "budget_too_small"


def test_browse_filters_by_dimension_and_tag(store):
    seeded(store)
    s = surface(store)
    assert [i.node_id for i in s.browse_semantics("screening", dimension="kinetic").items]
    assert s.browse_semantics("screening", dimension="nonesuch").items == []
    assert s.browse_semantics("screening", tag="SOP").items
    assert s.browse_semantics("screening", tag="ReactionGraph").items
    assert s.browse_semantics("screening", tag="unrelated").items == []


def test_resolve_semantics_returns_the_node_in_full(store):
    seeded(store)
    node = surface(store).resolve_semantics(["node:chem:open", "node:chem:missing"]).nodes[0]
    assert node.node_id == "node:chem:open"
    assert node.owner_role == "Computational Chemistry Lead"
    assert node.triggers == ["new_target_scaffold_registered"]
    assert node.trust_state == "HITL"
    assert node.sources == ["src:transcript:2026-11-10-example-sync"]


def test_resolve_workflow_by_trigger_returns_template_steps_authority_and_trust(store):
    seeded(store)
    result = surface(store).resolve_workflow("new_target_scaffold_registered")
    assert [w.node_id for w in result.workflows] == ["node:chem:open"]
    flow = result.workflows[0]
    assert flow.template_id == "tpl:kinetic_sop:v1"
    assert flow.steps == [
        "Register the scaffold.",
        "A human reviews any novel scaffold before the high-fidelity tier.",
    ]
    assert flow.decision_authority == "human_required_for_novel_scaffolds"
    assert flow.trust_state == "HITL"


def test_resolve_workflow_by_node_id_and_unknown_input(store):
    seeded(store)
    s = surface(store)
    assert [w.node_id for w in s.resolve_workflow("node:chem:open").workflows] == ["node:chem:open"]
    assert s.resolve_workflow("node:chem:nonesuch").workflows == []
    assert s.resolve_workflow("no_such_trigger").workflows == []


def test_resolve_workflow_follows_inter_edges_and_reports_supersedes(store):
    a = make_node("node:chem:a", title="Alpha")
    b = make_node("node:chem:b", title="Beta")
    c = make_node("node:chem:c", title="Gamma", acl=(RESTRICTED,))
    publish(store, [a, b, c], [make_edge("edge:e1", "node:chem:a", "node:chem:b")])
    publish(
        store,
        [
            make_node(
                "node:chem:a",
                version=2,
                title="Alpha two",
                supersedes_version=1,
                supersedes_dimension="kinetic",
            )
        ],
    )
    flow = surface(store).resolve_workflow("node:chem:a").workflows[0]
    assert flow.version == 2 and flow.supersedes_version == 1
    assert [(r.node_id, r.relation, r.projection_scope) for r in flow.related] == [
        ("node:chem:b", "uses", "inter")
    ]


def test_flag_tools_append_a_flag_with_scopes_and_revision(store):
    publish(store, [make_node("node:chem:open")])
    s = surface(store, ("public", RESTRICTED))
    gap = s.flag_knowledge_gap("no step for X", ["node:chem:open@v1"], "detail", ["public"])
    patch = s.propose_patch("node:chem:open@v1", "step 2 is out of date")
    assert gap.accepted and patch.accepted and gap.flag_id != patch.flag_id
    lines = read_flags(store.root)
    assert [line["kind"] for line in lines] == ["gap", "patch"]
    assert lines[0]["effective_scopes"] == ["public"]
    assert lines[1]["effective_scopes"] == sorted({"public", RESTRICTED})
    assert lines[0]["graph_revision"] == str(store.current().revision) == "1"
    assert lines[1]["node_refs"] == ["node:chem:open@v1"]


def test_rate_limited_flag_is_reported_not_raised(store):
    (store.root / "config" / "flags.yaml").write_text("rate_per_minute: 2\n")
    s = surface(store)
    results = [s.flag_knowledge_gap(f"gap {i}") for i in range(3)]
    assert [r.accepted for r in results] == [True, True, False]
    assert results[2].reason == "rate_limited"
    assert len(read_flags(store.root)) == 2


def test_an_oversized_flag_is_refused_with_a_reason(store):
    result = surface(store).flag_knowledge_gap("big", detail="x" * 20000)
    assert result.accepted is False and result.reason == "invalid_or_too_large"
    assert read_flags(store.root) == []


def test_the_core_modules_do_not_import_mcp():
    import subprocess
    import sys

    code = (
        "import sys, hakf.mcp_server, hakf.mcp_stdio, hakf.cli, hakf.bench\n"
        "assert 'mcp' not in sys.modules, 'mcp was imported'\n"
    )
    subprocess.run([sys.executable, "-c", code], check=True)


# ---- OPR.0.3.0.8: `hakf watch slack` ------------------------------------------------------------

import fcntl  # noqa: E402
import logging  # noqa: E402
import os  # noqa: E402
import signal  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import textwrap  # noqa: E402
import threading  # noqa: E402
from pathlib import Path  # noqa: E402

import yaml  # noqa: E402
from typer.testing import CliRunner  # noqa: E402

import hakf.cli as cli  # noqa: E402
from hakf.connectors import slack  # noqa: E402
from tests.unit import test_slack as slack_fx  # noqa: E402
from tests.unit.test_slack_socket import FakeClient  # noqa: E402

runner = CliRunner()
LOCK = Path("queue") / "state" / ".watch.lock"


def hakf(*args, **kw):
    return runner.invoke(cli.app, [str(a) for a in args], **kw)


def write_slack_config(root: Path) -> None:
    (root / "config").mkdir(exist_ok=True)
    (root / "config" / "connectors.yaml").write_text(
        yaml.safe_dump(
            {
                "slack": {
                    "team_id": slack_fx.TEAM,
                    "token_env": "HAKF_TEST_SLACK_BOT",
                    "app_token_env": "HAKF_TEST_SLACK_APP",
                    "channels": [{"id": slack_fx.CHAN, "acl_scopes": ["team"]}],
                }
            }
        )
    )


def watch_env(tmp_path, monkeypatch):
    """A Slack instance on disk, tokens in the environment, the transport and clock faked."""
    env = slack_fx.make_env(tmp_path)
    write_slack_config(env.root)
    slack_fx.standard_thread(env)
    monkeypatch.setenv("HAKF_TEST_SLACK_BOT", "bot-value-not-a-token")
    monkeypatch.setenv("HAKF_TEST_SLACK_APP", "app-value-not-a-token")
    monkeypatch.setattr(cli, "_module_installed", lambda name: True)
    monkeypatch.setattr(cli, "_make_transport", lambda connector_id: env.api)
    monkeypatch.setattr(cli, "SystemClock", lambda: env.clock)
    monkeypatch.setattr(cli, "WATCH_POLL_S", 0)
    return env


def use_client(monkeypatch, client: FakeClient) -> list:
    seen: list = []

    def factory(app):
        seen.append(app)
        return client

    monkeypatch.setattr(cli, "_socket_client_factory", lambda: factory)
    return seen


def lock_is_held(root: Path) -> bool:
    fd = os.open(root / LOCK, os.O_RDWR | os.O_CREAT)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    finally:
        os.close(fd)
    return False


def test_watch_refuses_without_the_slack_extra_naming_it(tmp_path, monkeypatch):
    env = watch_env(tmp_path, monkeypatch)
    monkeypatch.setattr(cli, "_module_installed", lambda name: name != "slack_sdk")
    out = hakf("watch", "slack", "--root", env.root)
    assert out.exit_code == 2 and "[slack]" in out.output
    assert not (env.root / LOCK).exists()


@pytest.mark.parametrize("missing", ["HAKF_TEST_SLACK_APP", "HAKF_TEST_SLACK_BOT"])
def test_watch_refuses_without_a_token_variable_naming_it_only(tmp_path, monkeypatch, missing):
    env = watch_env(tmp_path, monkeypatch)
    monkeypatch.delenv(missing)
    client = FakeClient()
    use_client(monkeypatch, client)
    out = hakf("watch", "slack", "--root", env.root)
    assert out.exit_code == 2 and missing in out.output
    assert "bot-value" not in out.output and "app-value" not in out.output
    assert not client.connected and not (env.root / LOCK).exists()


def test_watch_refuses_without_a_slack_section(tmp_path, monkeypatch):
    env = watch_env(tmp_path, monkeypatch)
    (env.root / "config" / "connectors.yaml").write_text("roots: []\n")
    out = hakf("watch", "slack", "--root", env.root)
    assert out.exit_code == 2 and "slack" in out.output


def test_a_second_watcher_refuses_while_the_lock_is_held(tmp_path, monkeypatch):
    env = watch_env(tmp_path, monkeypatch)
    client = FakeClient()
    use_client(monkeypatch, client)
    (env.root / LOCK).parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(env.root / LOCK, os.O_RDWR | os.O_CREAT)
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    try:
        out = hakf("watch", "slack", "--root", env.root)
    finally:
        os.close(fd)
    assert out.exit_code == 1 and "watch lock" in out.output
    assert not client.connected


@pytest.mark.parametrize("sig", [signal.SIGINT, signal.SIGTERM])
def test_a_signal_stops_the_watcher_closes_the_client_and_exits_0(tmp_path, monkeypatch, sig):
    env = watch_env(tmp_path, monkeypatch)
    client = FakeClient()
    seen = use_client(monkeypatch, client)
    held: list[bool] = []
    previous = signal.getsignal(sig)

    def tick() -> None:
        if client.ticks == 3:
            held.append(lock_is_held(env.root))
            os.kill(os.getpid(), sig)
        assert client.ticks < 50, "the signal did not stop the watcher"

    client.on_tick = tick
    out = hakf("watch", "slack", "--root", env.root)
    assert out.exit_code == 0, out.output
    assert client.connected and client.closed
    assert held == [True]  # the lock is held while it runs ...
    assert not lock_is_held(env.root)  # ... and released on exit
    assert signal.getsignal(sig) is previous  # the handler is put back
    assert len(seen) == 1 and repr(seen[0]) == "***"
    assert len(env.work_items()) == 4  # the connect-time backfill ran
    assert "bot-value" not in out.output and "app-value" not in out.output


def test_the_signal_handler_stops_the_watcher_without_calling_event_set(tmp_path, monkeypatch):
    """D32-0402: ``Event.set`` in a handler can deadlock on the lock ``wait`` holds."""
    env = watch_env(tmp_path, monkeypatch)
    client = FakeClient()
    use_client(monkeypatch, client)
    stops: list[threading.Event] = []
    handlers: dict = {}
    real_watcher, real_signal = slack.SlackWatcher, signal.signal

    def refuse() -> None:
        raise AssertionError("the signal handler called Event.set")

    def watcher(config, factory, clock, stop, **kw):
        stops.append(stop)
        monkeypatch.setattr(stop, "set", refuse)
        return real_watcher(config, factory, clock, stop, **kw)

    def record(sig, handler):
        handlers.setdefault(sig, handler)  # the first call installs, the second restores
        return real_signal(sig, handler)

    def tick() -> None:
        if client.ticks == 3:
            handlers[signal.SIGTERM](signal.SIGTERM, None)
        assert client.ticks < 50, "the handler did not stop the watcher"

    monkeypatch.setattr(slack, "SlackWatcher", watcher)  # watch_slack imports it when it runs
    monkeypatch.setattr(signal, "signal", record)
    client.on_tick = tick
    out = hakf("watch", "slack", "--root", env.root)
    assert out.exit_code == 0, out.output
    assert client.closed and client.ticks <= 5
    (stop,) = stops
    assert stop.is_set() and stop.wait(0)


_CHILD = """
import sys
import hakf.cli as cli
from tests.unit.test_slack_socket import FakeClient

class Client(FakeClient):
    def connect(self):
        super().connect()
        print("ready", flush=True)

class Api:
    def request(self, *a, **k):
        import json
        from hakf.connectors.http import HttpResponse
        body = {"ok": True, "messages": [], "has_more": False}
        return HttpResponse(200, {}, json.dumps(body).encode())

cli._module_installed = lambda name: True
cli._socket_client_factory = lambda: (lambda app: Client())
cli._make_transport = lambda connector_id: Api()
cli.WATCH_POLL_S = 0.05
sys.argv = ["hakf", "watch", "slack", "--root", sys.argv[1]]
cli.app()
"""


# Wall budgets for the real child: a hang fails with a message instead of blocking the suite. On an
# idle host "ready" took at most 0.23 s and the exit after SIGTERM at most 0.07 s (10 runs).
READY_S = 60
EXIT_S = 60


def _kill_and_stderr(proc: subprocess.Popen) -> str:
    """Kill the child, then return its stderr (reading it from a live child would block)."""
    proc.kill()
    return proc.communicate()[1]


def _await_ready(proc: subprocess.Popen) -> None:
    """Wait at most ``READY_S`` for the child's "ready" line."""
    assert proc.stdout is not None
    lines: list[str] = []
    reader = threading.Thread(target=lambda: lines.append(proc.stdout.readline()), daemon=True)
    reader.start()
    reader.join(READY_S)
    if reader.is_alive():
        proc.kill()  # closes the pipe's write end, which releases the reader thread
        reader.join()
        pytest.fail(f"child not ready within READY_S={READY_S}s:\n{_kill_and_stderr(proc)}")
    if lines[0].strip() != "ready":
        pytest.fail(f"child printed {lines[0]!r}, not 'ready':\n{_kill_and_stderr(proc)}")


def test_sigterm_to_a_real_process_exits_0(tmp_path):
    root = tmp_path / "inst"
    root.mkdir()
    write_slack_config(root)
    env = {**os.environ, "HAKF_TEST_SLACK_BOT": "b-not-a-token", "HAKF_TEST_SLACK_APP": "a-not"}
    repo = Path(__file__).resolve().parents[2]
    env["PYTHONPATH"] = os.pathsep.join([str(repo), env.get("PYTHONPATH", "")])
    proc = subprocess.Popen(
        [sys.executable, "-c", textwrap.dedent(_CHILD), str(root)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
        cwd=repo,
    )
    try:
        # connect() prints "ready" once the signal handlers are installed
        _await_ready(proc)
        proc.send_signal(signal.SIGTERM)
        try:
            _, err = proc.communicate(timeout=EXIT_S)
        except subprocess.TimeoutExpired:
            stderr = _kill_and_stderr(proc)
            pytest.fail(f"child still running EXIT_S={EXIT_S}s after SIGTERM:\n{stderr}")
    finally:
        if proc.poll() is None:
            proc.kill()
    assert proc.returncode == 0, err


# ---- OPR.0.3.0.8: `hakf quarantine list` and `hakf scan-secrets` --------------------------------

import json as _json  # noqa: E402
import sqlite3  # noqa: E402

from tests.unit.test_git_store import open_store as _open_store  # noqa: E402


def planted_instance(tmp_path: Path, token: str | None = None) -> Path:
    """An instance with revision 0, and (when ``token``) the token in every scanned location."""
    root = tmp_path / "inst"
    root.mkdir()
    _open_store(root)
    (root / "queue" / "state").mkdir(parents=True, exist_ok=True)
    if token is None:
        return root
    snap = root / "graph" / ".snapshots" / "0" / "nodes"
    snap.mkdir(parents=True, exist_ok=True)
    (snap / "n1.md").write_text(f"---\nid: n1\n---\nnote {token}\n")
    staged = root / "graph" / ".staging" / "b1"
    (staged / "nodes").mkdir(parents=True)
    (staged / "nodes" / "n2.md").write_text(f"staged {token}\n")
    (staged / "bundle.json").write_text("{}")
    for rel in (
        "queue/flags/flags.jsonl",
        "queue/flags/resolutions.jsonl",
        "queue/bundles/discarded.jsonl",
    ):
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(_json.dumps({"detail": f"see {token}"}) + "\n")
    db = sqlite3.connect(root / "queue" / "state" / "connector_state.sqlite")
    from hakf.connectors.base import StateStore

    StateStore(root).close()  # create the tables
    db.execute(
        "INSERT INTO work_items (id, chunk_hash, payload, state, created_at)"
        " VALUES ('wi:1', 'h1', ?, 'pending', 't')",
        (_json.dumps({"text": f"payload {token}"}),),
    )
    db.commit()
    db.close()
    return root


def test_quarantine_list_counts_by_connector_and_pattern_and_prints_no_text_or_hash(
    tmp_path, fake_tokens
):
    inst = local_surface_instance(tmp_path, fake_tokens)
    out = hakf("quarantine", "list", "--root", inst)
    assert out.exit_code == 0, out.output
    assert "local_fs" in out.output and "github_token" in out.output and "2" in out.output
    db = sqlite3.connect(inst / "queue" / "state" / "connector_state.sqlite")
    hashes = [h for (h,) in db.execute("SELECT chunk_hash FROM quarantined_chunks")]
    db.close()
    assert hashes and not any(h in out.output for h in hashes)
    for token in (fake_tokens["github_token"], fake_tokens["slack_token"]):
        assert token not in out.output
    as_json = hakf("quarantine", "list", "--root", inst, "--json")
    rows = _json.loads(as_json.stdout)
    assert {"connector_id": "local_fs", "pattern_id": "github_token", "count": 2} in rows
    assert all(set(r) == {"connector_id", "pattern_id", "count"} for r in rows)


def test_quarantine_list_on_a_fresh_instance_is_empty_and_creates_nothing(tmp_path):
    inst = planted_instance(tmp_path)
    out = hakf("quarantine", "list", "--root", inst)
    assert out.exit_code == 0 and "no quarantined chunks" in out.output
    assert not (inst / "queue" / "state" / "connector_state.sqlite").exists()
    assert _json.loads(hakf("quarantine", "list", "--root", inst, "--json").stdout) == []


def local_surface_instance(tmp_path: Path, fake_tokens: dict[str, str]) -> Path:
    inst = tmp_path / "inst"
    (inst / "src").mkdir(parents=True)
    gh = fake_tokens["github_token"]
    (inst / "src" / "a.md").write_text(f"first {gh}\n")
    (inst / "src" / "b.md").write_text(f"second {gh}\n")
    (inst / "src" / "c.md").write_text("clean text here\n")
    (inst / "config").mkdir()
    (inst / "config" / "connectors.yaml").write_text(
        yaml.safe_dump({"roots": [{"path": "src", "source_type": "doc"}]})
    )
    assert hakf("ingest", "--root", inst).exit_code == 0
    return inst


def test_scan_secrets_is_clean_on_a_clean_instance(tmp_path):
    inst = planted_instance(tmp_path)
    out = hakf("scan-secrets", "--root", inst)
    assert out.exit_code == 0 and "clean" in out.output


@pytest.mark.parametrize(
    "pattern_id", ["github_token", "slack_app_token", "private_key", "url_credentials", "jwt"]
)
def test_scan_secrets_finds_a_planted_token_everywhere_and_prints_no_byte_of_it(
    tmp_path, fake_tokens, caplog, capsys, assert_no_leak, pattern_id
):
    token = fake_tokens[pattern_id]
    inst = planted_instance(tmp_path, token)
    before = {p: p.read_bytes() for p in sorted(inst.rglob("*")) if p.is_file()}
    with caplog.at_level(logging.DEBUG):
        out = hakf("scan-secrets", "--root", inst)
    assert out.exit_code == 3, out.output
    locations = [
        "graph/.snapshots/0/nodes/n1.md",
        "graph/.staging/b1/nodes/n2.md",
        "queue/flags/flags.jsonl",
        "queue/flags/resolutions.jsonl",
        "queue/bundles/discarded.jsonl",
        "work_items:1",
    ]
    for location in locations:
        line = next(ln for ln in out.output.splitlines() if ln.startswith(location))
        assert f"{pattern_id}=" in line
    # the scan never prints or logs a match, and it writes nothing into the instance
    (tmp_path / "empty").mkdir()
    assert_no_leak(tmp_path / "empty", token, caplog, capsys)
    # (a read-only open of a WAL database may add -shm/-wal side files; nothing else changes)
    after = {p: p.read_bytes() for p in sorted(inst.rglob("*")) if p.is_file()}
    assert {p: b for p, b in after.items() if p in before} == before
    assert {p.name for p in after if p not in before} <= {
        "connector_state.sqlite-shm",
        "connector_state.sqlite-wal",
    }
    assert token not in out.output and token[: len(token) // 2] not in out.output


def test_scan_secrets_covers_every_retained_snapshot(tmp_path, fake_tokens):
    token = fake_tokens["github_token"]
    inst = planted_instance(tmp_path)
    for rev in ("0", "1"):
        nodes = inst / "graph" / ".snapshots" / rev / "nodes"
        nodes.mkdir(parents=True, exist_ok=True)
        (nodes / "n.md").write_text(f"x {token}\n")
    out = hakf("scan-secrets", "--root", inst)
    assert out.exit_code == 3
    assert "graph/.snapshots/0/nodes/n.md" in out.output
    assert "graph/.snapshots/1/nodes/n.md" in out.output


def test_the_new_verbs_never_print_a_token_a_key_or_a_secret_in_help_or_errors(
    tmp_path, monkeypatch, fake_tokens
):
    from hakf.connectors.keyed import instance_key

    monkeypatch.setenv("HAKF_TEST_SLACK_BOT", fake_tokens["slack_token"])
    monkeypatch.setenv("HAKF_TEST_SLACK_APP", fake_tokens["slack_app_token"])
    inst = local_surface_instance(tmp_path, fake_tokens)
    key = instance_key(inst, create=False)
    seen = []
    for args in (
        ("ingest", "--help"),
        ("watch", "slack", "--help"),
        ("quarantine", "list", "--help"),
        ("scan-secrets", "--help"),
        ("ingest", "--root", inst, "--connector", "nope"),
        ("watch", "slack", "--root", inst),  # no slack section: an error path
        ("quarantine", "list", "--root", inst),
        ("scan-secrets", "--root", inst),
    ):
        out = hakf(*args)
        seen.append(out.output)
    blob = "\n".join(seen)
    for secret in (
        fake_tokens["github_token"],
        fake_tokens["slack_token"],
        fake_tokens["slack_app_token"],
        key.hex(),
        "instance_hmac",
    ):
        assert secret not in blob


def test_no_new_verb_is_exposed_through_the_mcp_server():
    from hakf import mcp_server

    exposed = {name for name in dir(mcp_server.Surface) if not name.startswith("_")}
    for word in ("ingest", "watch", "quarantine", "scan", "secrets"):
        assert not any(word in name for name in exposed)
