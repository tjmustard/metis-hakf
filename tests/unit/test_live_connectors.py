"""The live connector harness (L1-L3), offline: preconditions, secret scan, layout, R340, L3."""

import json
import subprocess
from pathlib import Path

import pytest

from hakf import __version__
from hakf.connectors.config import ConnectorsConfig
from hakf.connectors.keyed import KEY_RELPATH, instance_key
from hakf.live import connectors as lc
from hakf.live.outputs import scan_for_secrets

REPO = Path(__file__).resolve().parents[2]

# Clearly fake, token-shaped strings (never a real token).
FAKE_BOT = "xoxb-FAKE-0000-0000-notarealtoken0001"
FAKE_APP = "xapp-FAKE-0000-0000-notarealtoken0002"
FAKE_GH = "ghp_FAKEFAKEFAKEnotarealtoken000003"

CONFIG = ConnectorsConfig.model_validate(
    {
        "slack": {
            "team_id": "T0FAKE",
            "token_env": "FAKE_SLACK_BOT",
            "app_token_env": "FAKE_SLACK_APP",
            "channels": [{"id": "C0FAKE", "acl_scopes": ["public"]}],
        },
        "github": {
            "token_env": "FAKE_GH_PAT",
            "repos": [{"owner": "o", "repo": "r", "acl_scopes": ["public"]}],
        },
    }
)
ENV = {"FAKE_SLACK_BOT": FAKE_BOT, "FAKE_SLACK_APP": FAKE_APP, "FAKE_GH_PAT": FAKE_GH}


def _find(_name):
    return object()


def _which(_name):
    return "/usr/bin/git"


@pytest.fixture
def instance(tmp_path):
    root = tmp_path / "inst"
    root.mkdir()
    return root


def pre(root, **kw):
    kw.setdefault("env", ENV)
    kw.setdefault("find_spec", _find)
    kw.setdefault("which", _which)
    return lc.live_preconditions(root, CONFIG, **kw)


# ---- live_preconditions ----


def test_preconditions_clean_run_is_empty(instance):
    assert pre(instance) == []


def test_preconditions_root_unset_or_blank():
    assert pre(None) == ["HAKF_ROOT is not set"]
    assert pre("  ") == ["HAKF_ROOT is not set"]


def test_preconditions_root_inside_repo(tmp_path):
    inside = tmp_path / "repo" / "inst"
    inside.mkdir(parents=True)
    got = pre(inside, repo=tmp_path / "repo")
    assert any("inside the repository" in p for p in got)
    assert pre(REPO)  # the repository itself is refused too


def test_preconditions_missing_directory(tmp_path):
    assert pre(tmp_path / "nope") == ["HAKF_ROOT is not a directory"]


@pytest.mark.parametrize("var", ["FAKE_SLACK_BOT", "FAKE_SLACK_APP", "FAKE_GH_PAT"])
def test_preconditions_name_an_unset_token_and_never_print_a_value(instance, var):
    env = {k: v for k, v in ENV.items() if k != var}
    got = pre(instance, env=env)
    assert [p for p in got if var in p]
    joined = " ".join(got)
    assert not any(v in joined for v in ENV.values())
    # a blank value is unset
    assert [p for p in pre(instance, env={**ENV, var: "  "}) if var in p]


def test_preconditions_needs_scopes_the_check(instance):
    env = {"FAKE_GH_PAT": FAKE_GH}  # no slack tokens
    assert pre(instance, env=env, needs=("github",)) == []
    assert len(pre(instance, env=env, needs=("slack",))) == 2


def test_preconditions_missing_extras(instance):
    def only_slack(name):
        return object() if name == "slack_sdk" else None

    got = pre(instance, find_spec=only_slack)
    assert got == ["the [github] extra is not installed (run in .venv-extras)"]
    assert pre(instance, find_spec=lambda _n: None, needs=("slack",)) == [
        "the [slack] extra is not installed (run in .venv-extras)"
    ]


def test_preconditions_git_absent(instance):
    assert pre(instance, which=lambda _n: None) == ["git is not on PATH"]


def test_preconditions_missing_config_section(instance):
    cfg = ConnectorsConfig()
    got = lc.live_preconditions(
        instance, cfg, env=ENV, find_spec=_find, which=_which, needs=("slack", "github")
    )
    assert got == [
        "config/connectors.yaml has no slack: section",
        "config/connectors.yaml has no github: section",
    ]


def test_preconditions_unreadable_config_names_the_type_only(instance):
    (instance / "config").mkdir()
    (instance / "config" / "connectors.yaml").write_text("slack: [not, a, mapping]\n")
    got = lc.live_preconditions(instance, None, env=ENV, find_spec=_find, which=_which)
    assert len(got) == 1 and got[0].startswith("config/connectors.yaml is unreadable (")


def test_token_env_names(instance):
    assert lc.token_env_names(CONFIG) == ["FAKE_GH_PAT", "FAKE_SLACK_APP", "FAKE_SLACK_BOT"]
    assert lc.token_env_names(ConnectorsConfig()) == []


# ---- the SDK signature checks ----


def test_check_slack_sdk_passes_on_the_installed_shapes_or_reports_absence():
    out = lc.check_slack_sdk()
    # Without the extra it names the absence; with it, the installed SDK matches what we rely on.
    assert out == [] or out == ["slack_sdk unavailable: ModuleNotFoundError"]


def test_check_slack_sdk_reports_mismatches():
    class Client:
        def __init__(self, app_token):  # lacks logger and the trace flags
            pass

        def connect(self):
            pass

    class Response:
        def __init__(self, id):  # envelope_id renamed
            pass

    out = lc.check_slack_sdk(Client, Response)
    assert "SocketModeClient.__init__ lacks logger" in out
    assert "SocketModeClient lacks close()" in out
    assert "SocketModeResponse.__init__ lacks envelope_id" in out


def test_check_gidgethub_reports_mismatches_and_accepts_a_match():
    class Good:
        class RateLimit:
            remaining: int

        @staticmethod
        def create_headers(requester, *, accept=""):
            return {}

        @staticmethod
        def decipher_response(status_code, headers, body):
            return None

    assert lc.check_gidgethub(Good) == []

    class Bad:
        class RateLimit:
            pass

        @staticmethod
        def create_headers(who):
            return {}

        @staticmethod
        def decipher_response(code, headers, body):
            return None

    out = lc.check_gidgethub(Bad)
    assert "sansio.create_headers lacks requester" in out
    assert "sansio.decipher_response lacks status_code" in out
    assert "sansio.RateLimit has no remaining" in out


# ---- the extended secret scan (R325) ----


def test_scan_catches_a_planted_value_under_a_freely_named_env_var(tmp_path):
    run = tmp_path / "run"
    run.mkdir()
    (run / "a.json").write_text(f'{{"note": "{FAKE_BOT}"}}')
    (run / "b.json").write_text("clean")
    env = {"MY_SLACK_THING": FAKE_BOT}  # no KEY/TOKEN/SECRET in the name
    assert scan_for_secrets(run, env) == []
    assert scan_for_secrets(run, env, ["MY_SLACK_THING"]) == ["a.json"]


def test_scan_extra_names_never_return_the_value(tmp_path):
    run = tmp_path / "run"
    run.mkdir()
    (run / "a.json").write_text(FAKE_APP)
    hits = scan_for_secrets(run, {"X": FAKE_APP}, ["X"])
    assert hits == ["a.json"] and FAKE_APP not in repr(hits)


# ---- run dir, run.json, and the §5.4 layout ----


def test_candidate_dir_layout():
    run_id = lc.new_run_id()
    got = lc.candidate_dir(run_id)
    assert got == REPO / "tests" / "candidate_outputs" / "v0.3.0" / run_id
    assert lc.new_run_id() != run_id


def test_candidate_outputs_stay_git_ignored():
    r = subprocess.run(
        ["git", "check-ignore", "-q", "tests/candidate_outputs/x"], cwd=REPO, check=False
    )
    assert r.returncode == 0
    r = subprocess.run(
        ["git", "check-ignore", "-q", f"tests/candidate_outputs/v0.3.0/{lc.new_run_id()}/run.json"],
        cwd=REPO,
        check=False,
    )
    assert r.returncode == 0


def test_run_json_fields(tmp_path):
    path = lc.write_run_json(
        tmp_path / "run",
        run_id="20261125T000000Z-abc123",
        connector_ids=["slack", "github_git"],
        channel_ids=["C0FAKE"],
        repo_ids=["o/r"],
        counts={"work_items": 3, "quarantined": 0},
        started="2026-11-25T00:00:00+00:00",
    )
    assert path.name == "run.json" and path.parent.name == "run"
    body = json.loads(path.read_text())
    assert body == {
        "channel_ids": ["C0FAKE"],
        "connector_ids": ["github_git", "slack"],
        "counts": {"quarantined": 0, "work_items": 3},
        "hakf_version": __version__,
        "repo_ids": ["o/r"],
        "run_id": "20261125T000000Z-abc123",
        "started": "2026-11-25T00:00:00+00:00",
    }


def test_run_json_refuses_text_and_non_integer_counts(tmp_path):
    base = {"run_id": "r", "connector_ids": ["slack"]}
    with pytest.raises(ValueError, match="channel_ids"):
        lc.write_run_json(tmp_path, channel_ids=["a message with spaces"], **base)
    with pytest.raises(ValueError, match="repo_ids"):
        lc.write_run_json(tmp_path, repo_ids=["x\nsecret"], **base)
    with pytest.raises(ValueError, match="counts"):
        lc.write_run_json(tmp_path, counts={"text": "hello"}, **base)
    with pytest.raises(ValueError, match="counts"):
        lc.write_run_json(tmp_path, counts={"flag": True}, **base)
    assert not (tmp_path / "run.json").exists()


# ---- R340: the post-run checks ----


def _run(tmp_path):
    run = tmp_path / "run"
    run.mkdir()
    (run / "run.json").write_text("{}")
    return run


def test_post_run_clean(tmp_path, instance):
    instance_key(instance)
    assert lc.post_run_checks(_run(tmp_path), instance, ENV, lc.token_env_names(CONFIG)) == []


def test_post_run_flags_a_token_value_without_printing_it(tmp_path, instance):
    run = _run(tmp_path)
    (run / "slack_bundle.json").write_text(f"leak {FAKE_GH}")
    got = lc.post_run_checks(run, instance, ENV, lc.token_env_names(CONFIG))
    assert got == ["secret scan: a configured secret value is in slack_bundle.json"]
    assert FAKE_GH not in " ".join(got)


def test_post_run_flags_a_queue_state_copy_and_state_files(tmp_path, instance):
    run = _run(tmp_path)
    (run / "inst" / "queue" / "state").mkdir(parents=True)
    (run / "inst" / "queue" / "state" / "connector_state.sqlite").write_text("x")
    got = lc.post_run_checks(run, instance, {})
    assert any("queue/state copy" in p for p in got)
    assert any("instance state" in p for p in got)
    other = tmp_path / "run2"
    other.mkdir()
    (other / "instance_hmac.key").write_text("x")
    (other / "connector_state.sqlite-wal").write_text("x")
    names = [p for p in lc.post_run_checks(other, instance, {}) if "instance state" in p]
    assert len(names) == 2


def test_post_run_flags_the_key_bytes_raw_and_hex_without_printing_them(tmp_path, instance):
    key = instance_key(instance)
    assert (instance / KEY_RELPATH).is_file()
    raw, hexed = _run(tmp_path), tmp_path / "hexrun"
    hexed.mkdir()
    (raw / "dump.bin").write_bytes(b"prefix" + key + b"suffix")
    (hexed / "dump.txt").write_text(f"k={key.hex()}")
    for run, name in ((raw, "dump.bin"), (hexed, "dump.txt")):
        got = lc.post_run_checks(run, instance, {})
        assert got == [f"R340: {name} holds the instance key's bytes"]
        assert key.hex() not in " ".join(got)


def test_post_run_without_a_key_skips_the_key_check_and_creates_none(tmp_path, instance):
    run = _run(tmp_path)
    assert lc.post_run_checks(run, instance, {}) == []
    assert not (instance / KEY_RELPATH).exists()


# ---- L3 record ----


def _bench_file(tmp_path, **extra):
    path = tmp_path / "bench.json"
    path.write_text(
        json.dumps(
            {
                "packet_ms": {"p50": 1.0, "p95": 2.0},
                "under_ingest": {"ratio_p95": 1.2, "reference_baseline": 1.9, **extra},
            }
        )
    )
    return path


def test_record_bench_copies_the_record_with_the_v020_p95(tmp_path):
    out = lc.record_bench(tmp_path / "run", _bench_file(tmp_path))
    assert out.name == "bench_packet_ingest.json"
    body = json.loads(out.read_text())
    assert body["under_ingest"]["ratio_p95"] == 1.2
    assert body["v020_packet_p95_ms"] == 1.9
    assert body["packet_ms"] == {"p50": 1.0, "p95": 2.0}


def test_record_bench_explicit_p95_wins(tmp_path):
    out = lc.record_bench(tmp_path / "run", _bench_file(tmp_path), 7.5)
    assert json.loads(out.read_text())["v020_packet_p95_ms"] == 7.5


def test_record_bench_refuses_a_record_without_under_ingest(tmp_path):
    path = tmp_path / "plain.json"
    path.write_text(json.dumps({"packet_ms": {}}))
    with pytest.raises(ValueError, match="under_ingest"):
        lc.record_bench(tmp_path / "run", path)
    with pytest.raises(ValueError, match="unreadable"):
        lc.record_bench(tmp_path / "run", tmp_path / "missing.json")
    assert not (tmp_path / "run").exists()


# ---- open_live_run, LiveRun, state counts, curate_pending ----


def _env(instance, **extra):
    return {**ENV, "HAKF_ROOT": str(instance), **extra}


def _write_config(instance):
    (instance / "config").mkdir(exist_ok=True)
    (instance / "config" / "connectors.yaml").write_text(
        "slack:\n  team_id: T0FAKE\n  token_env: FAKE_SLACK_BOT\n  app_token_env: FAKE_SLACK_APP\n"
        "  channels:\n    - {id: C0FAKE, acl_scopes: [public]}\n"
        "github:\n  token_env: FAKE_GH_PAT\n  repos:\n"
        "    - {owner: o, repo: r, acl_scopes: [public]}\n"
    )


def test_open_live_run_fails_with_named_reasons_and_writes_nothing(tmp_path, instance):
    repo = tmp_path / "repo"
    repo.mkdir()
    with pytest.raises(lc.LiveInputError) as err:
        lc.open_live_run(("slack",), {}, repo)
    assert str(err.value) == "live inputs: HAKF_ROOT is not set"
    _write_config(instance)
    env = _env(instance)
    del env["FAKE_SLACK_APP"]
    with pytest.raises(lc.LiveInputError, match="FAKE_SLACK_APP is not set"):
        lc.open_live_run(("slack",), env, repo)
    assert not (repo / "tests").exists()  # no run dir before every check has passed


def test_live_run_finish_writes_run_json_and_checks(tmp_path, instance):
    _write_config(instance)
    repo = tmp_path / "repo"
    repo.mkdir()
    # a stand-in for the extras check: this venv may not have them
    run = lc.LiveRun(
        instance,
        lc.load_connectors_config(instance),
        "rid",
        lc.candidate_dir("rid", repo),
        ("slack",),
        "2026-11-25T00:00:00+00:00",
    )
    run.run_dir.mkdir(parents=True)
    run.write("slack_bundle.json", {"ok": 1})
    run.counts["work_items"] = 4
    assert run.finish(ENV) == []
    body = json.loads((run.run_dir / "run.json").read_text())
    assert body["connector_ids"] == ["slack"] and body["channel_ids"] == ["C0FAKE"]
    assert body["repo_ids"] == [] and body["counts"] == {"work_items": 4}
    run.write("tombstones.json", {"leak": FAKE_APP})
    assert run.finish(ENV) == ["secret scan: a configured secret value is in tombstones.json"]


def test_state_counts_without_a_state_file_is_all_zero(instance):
    assert set(lc.state_counts(instance)) == set(lc._COUNT_KEYS)
    assert not any(lc.state_counts(instance).values())
    assert lc.tombstone_ids(instance) == [] and lc.quarantine_counts(instance) == []


def test_state_counts_reads_inbox_by_channel(instance):
    from hakf.connectors.base import StateStore

    store = StateStore(instance)
    try:
        store.inbox_insert("e1", "message", "C0FAKE", "1.1", "1.1", "2026-11-25T00:00:00")
        store.inbox_insert("e2", "message", "C0OTHER", "2.1", "2.1", "2026-11-25T00:00:00")
        store._db.execute("UPDATE slack_inbox SET processed_at = 'x' WHERE envelope_id = 'e1'")
    finally:
        store.close()
    got = lc.state_counts(instance, ["C0FAKE"])
    assert (got["inbox_total"], got["inbox_processed"]) == (1, 1)
    assert lc.state_counts(instance)["inbox_total"] == 2


def test_curate_pending_stages_a_bundle_with_mocks(tmp_path):
    from tests.integration.conftest import make_world

    world = make_world(tmp_path / "world")
    assert world.ingest(), "the example instance ingests at least one chunk"
    bundle = lc.curate_pending(world.root)
    assert bundle is not None and bundle.get("nodes")
    assert lc.state_counts(world.root)["work_items"] > 0
    assert world.store.list_bundles()  # staged only; approve and promote are the person's verbs


def test_curate_pending_with_nothing_pending_returns_none(tmp_path):
    from tests.integration.conftest import make_world

    world = make_world(tmp_path / "world")
    assert lc.curate_pending(world.root) is None


# ---- the live files themselves ----


def test_live_files_are_marked_live():
    for name in ("test_slack_live", "test_github_live"):
        text = (REPO / "tests" / "live" / f"{name}.py").read_text()
        assert "pytest.mark.live" in text
