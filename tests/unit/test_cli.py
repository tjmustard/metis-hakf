"""The ``hakf`` CLI through typer's CliRunner: human verbs, validate, status, bench."""

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

import hakf.cli as cli
from hakf.confirm import NotInteractive, TTYConfirmer
from hakf.queue.flags import read_flags, reset_rate_limiter
from hakf.queue.resolutions import read_resolved_ids
from tests.contract.store_contract import make_node, publish
from tests.unit.test_bootstrap import ensemble, make_instance
from tests.unit.test_git_store import open_store

runner = CliRunner()
NOW = datetime(2026, 6, 1, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _fresh_limiter():
    reset_rate_limiter()


@pytest.fixture
def root(tmp_path):
    open_store(tmp_path)
    return tmp_path


def hakf(*args, **kw):
    return runner.invoke(cli.app, [str(a) for a in args], **kw)


def say_yes(monkeypatch):
    """Stand in for a person at a terminal who types ``yes``."""
    seen: list[str] = []

    def factory(detail=""):
        def confirm(summary):
            seen.append(summary + "\n" + detail)
            return True

        return confirm

    monkeypatch.setattr(cli, "TTYConfirmer", factory)
    return seen


def staged_seed(tmp_path):
    from hakf.curate.bootstrap import bootstrap

    inst, store, clock = make_instance(tmp_path)
    report = bootstrap(inst, store=store, ensemble=ensemble(), clock=clock)
    assert report.bundle_id
    return inst, store, report.bundle_id


# -- the confirmer ----------------------------------------------------------------------------


class Tty:
    def __init__(self, tty):
        self.tty = tty

    def isatty(self):
        return self.tty


def test_confirmer_refuses_without_a_terminal_and_never_asks():
    asked = []
    confirmer = TTYConfirmer(stdin=Tty(False), ask=lambda p: asked.append(p) or "yes")
    with pytest.raises(NotInteractive, match="requires an interactive terminal"):
        confirmer("approve it")
    assert asked == []


@pytest.mark.parametrize(
    "answer,ok", [("yes", True), (" yes ", True), ("y", False), ("YES", False), ("", False)]
)
def test_confirmer_needs_the_word_yes(answer, ok, capsys):
    prompts = []
    confirmer = TTYConfirmer(
        "DETAIL LINE", stdin=Tty(True), ask=lambda p: prompts.append(p) or answer
    )
    assert confirmer("do the thing") is ok
    assert prompts == ['Type "yes" to confirm: ']
    err = capsys.readouterr().err
    assert "do the thing" in err and "DETAIL LINE" in err


def test_no_environment_variable_bypasses_the_confirmer(monkeypatch):
    for name in ("HAKF_YES", "HAKF_ASSUME_YES", "HAKF_NONINTERACTIVE", "CI", "YES"):
        monkeypatch.setenv(name, "1")
    with pytest.raises(NotInteractive):
        TTYConfirmer(stdin=Tty(False))("x")


def test_no_human_verb_has_a_bypass_flag():
    for command in (cli.approve, cli.discard, cli.ratify, cli.init, cli.flag_dismiss):
        import inspect

        names = " ".join(inspect.signature(command).parameters)
        assert "yes" not in names and "force" not in names and "confirm" not in names


# -- human verbs ------------------------------------------------------------------------------


def test_approve_without_a_tty_exits_nonzero_and_promotes_nothing(tmp_path):
    inst, store, bundle = staged_seed(tmp_path)
    result = hakf("approve", bundle, "--root", inst)
    assert result.exit_code != 0
    assert "requires an interactive terminal" in result.output
    assert store.current().revision == 0
    assert bundle in store.list_bundles()


def test_approve_with_a_person_promotes_and_shows_the_bundle_detail(tmp_path, monkeypatch):
    inst, store, bundle = staged_seed(tmp_path)
    seen = say_yes(monkeypatch)
    result = hakf("approve", bundle, "--root", inst)
    assert result.exit_code == 0, result.output
    assert store.current().revision == 1
    assert bundle in seen[0] and "route: human" in seen[0]


def test_the_approve_prompt_lists_escalations_and_demotion_events(tmp_path):
    staging = tmp_path / "graph" / ".staging" / "b1"
    staging.mkdir(parents=True)
    manifest = {
        "route": "human",
        "nodes": ["node:a:b@v1"],
        "verdicts": {
            "escalations": [
                {
                    "ref": "node:a:c@v1",
                    "template_id": "tpl:x",
                    "reason": "judge_escalate",
                    "detail": "d",
                }
            ],
            "events": [
                {
                    "trigger": "reject",
                    "template_id": "tpl:x",
                    "ref": "node:a:c@v1",
                    "reason": "judge_reject",
                }
            ],
        },
    }
    (staging / "bundle.json").write_text(json.dumps(manifest))
    detail = cli._bundle_detail(tmp_path, "b1")
    assert "ESCALATION node:a:c@v1 [tpl:x] judge_escalate: d" in detail
    assert "DEMOTION EVENT reject on node:a:c@v1 [tpl:x]: judge_reject" in detail
    assert cli._bundle_detail(tmp_path, "../escape") == ""


def test_init_without_a_tty_creates_nothing(tmp_path):
    target = tmp_path / "inst"
    result = hakf("init", target)
    assert result.exit_code != 0 and "requires an interactive terminal" in result.output
    assert not target.exists()


def test_init_with_a_person_creates_an_instance_that_validates(tmp_path, monkeypatch):
    target = tmp_path / "inst"
    say_yes(monkeypatch)
    assert hakf("init", target).exit_code == 0
    assert hakf("validate", "--root", target).exit_code == 0
    assert hakf("status", "--root", target).exit_code == 0


def test_ratify_needs_a_person_and_records_a_source(root, tmp_path, monkeypatch):
    src = tmp_path / "decision.md"
    src.write_text("We decided.")
    args = ("ratify", src, "--kind", "source", "--reason", "reviewed", "--root", root)
    assert hakf(*args).exit_code != 0
    say_yes(monkeypatch)
    assert hakf(*args).exit_code == 0
    last = [json.loads(x) for x in (root / "ratifications.jsonl").read_text().splitlines()][-1]
    assert last["kind"] == "source" and last["reason"] == "reviewed"
    assert last["actor"].startswith("human:")


def test_ratify_canon_blesses_an_edited_canon_file_and_clears_drift(root, monkeypatch):
    target = root / "canon" / "constitution.yaml"
    target.write_text(target.read_text() + "\n# reviewed edit\n")
    assert hakf("validate", "--root", root).exit_code == 1
    say_yes(monkeypatch)
    result = hakf("ratify", target, "--kind", "canon", "--reason", "edit", "--root", root)
    assert result.exit_code == 0, result.output
    assert hakf("validate", "--root", root).exit_code == 0


def test_ratify_canon_refuses_a_path_outside_the_canon(root, tmp_path, monkeypatch):
    say_yes(monkeypatch)
    outside = tmp_path / "elsewhere.yaml"
    outside.write_text("a: 1")
    result = hakf("ratify", outside, "--kind", "canon", "--reason", "x", "--root", root)
    assert result.exit_code == 2


def test_ratify_rejects_an_unknown_kind(root, tmp_path):
    f = tmp_path / "f.md"
    f.write_text("x")
    assert hakf("ratify", f, "--kind", "other", "--reason", "x", "--root", root).exit_code == 2


def test_flag_then_dismiss(root, monkeypatch):
    made = hakf("flag", "--intent", "missing step", "--scopes", "public", "--root", root)
    assert made.exit_code == 0, made.output
    flag_id = made.output.strip()
    assert [f["flag_id"] for f in read_flags(root)] == [flag_id]

    assert hakf("flag", "dismiss", flag_id, "--root", root).exit_code != 0
    assert read_resolved_ids(root) == set()
    say_yes(monkeypatch)
    assert hakf("flag", "dismiss", flag_id, "--root", root).exit_code == 0
    assert read_resolved_ids(root) == {flag_id}
    assert hakf("flag", "dismiss", flag_id, "--root", root).exit_code == 1  # already resolved
    assert hakf("flag", "dismiss", "flag:nope", "--root", root).exit_code == 1


def test_flag_needs_scopes_and_an_intent(root):
    assert hakf("flag", "--intent", "x", "--root", root).exit_code != 0
    assert hakf("flag", "--scopes", "public", "--root", root).exit_code == 2


# -- validate ---------------------------------------------------------------------------------


def test_validate_passes_a_good_instance(root):
    result = hakf("validate", "--root", root)
    assert result.exit_code == 0, result.output
    assert "FAIL" not in result.output and result.output.strip().endswith("valid")


def test_validate_catches_a_duplicate_judge_id(root):
    path = root / "config" / "judges.yaml"
    data = yaml.safe_load(path.read_text())
    data["judges"][1]["id"] = data["judges"][0]["id"]
    path.write_text(yaml.safe_dump(data))
    result = hakf("validate", "--root", root)
    assert result.exit_code == 1
    assert "FAIL config/judges.yaml" in result.output


def test_validate_catches_canon_drift(root):
    target = root / "canon" / "constitution.yaml"
    target.write_text(target.read_text() + "\n# tampered\n")
    result = hakf("validate", "--root", root)
    assert result.exit_code == 1
    assert "FAIL canon drift" in result.output


def test_validate_catches_a_bad_connectors_and_store_config(root):
    (root / "config" / "connectors.yaml").write_text("roots: [{path: x}]\n")
    (root / "config" / "store.yaml").write_text("retain_snapshots: 1\n")
    result = hakf("validate", "--root", root)
    assert result.exit_code == 1
    assert "FAIL config/connectors.yaml" in result.output
    assert "FAIL config/store.yaml" in result.output


def test_validate_catches_a_snapshot_file_that_no_longer_matches_its_manifest(root):
    publish(open_store(root), [make_node()])
    assert hakf("validate", "--root", root).exit_code == 0
    node_file = next((root / "graph" / ".snapshots" / "1" / "nodes").glob("*.md"))
    node_file.write_text(node_file.read_text() + "\ntampered\n")
    result = hakf("validate", "--root", root)
    assert result.exit_code == 1
    assert "FAIL snapshot manifest hashes" in result.output and "1/nodes/" in result.output


# -- status, compile, bench -------------------------------------------------------------------


def test_status_shows_revision_etag_and_per_template_trust(root):
    store = open_store(root)
    publish(store, [make_node()])
    result = hakf("status", "--root", root)
    assert result.exit_code == 0
    lines = result.output.splitlines()
    assert lines[0] == "revision: 1"
    assert lines[1] == f"etag: {store.current().etag}"
    assert "template tpl:kinetic_sop:v1: HITL passes=0 runs=0" in lines
    assert any(line.startswith("template tpl:domain_concept") for line in lines)


def test_root_can_come_from_the_environment(root):
    result = runner.invoke(cli.app, ["status"], env={"HAKF_ROOT": str(root)})
    assert result.exit_code == 0 and "revision: 0" in result.output


def test_a_missing_instance_is_an_error_not_a_traceback(tmp_path):
    result = hakf("status", "--root", tmp_path / "nowhere")
    assert result.exit_code != 0


def test_compile_writes_the_snapshot_graph(root):
    store = open_store(root)
    publish(store, [make_node()])
    out = root / "elsewhere" / "g.json"
    assert hakf("compile", "--root", root, "--out", out).exit_code == 0
    assert out.read_bytes() == (store.current().path / "hypergraph.json").read_bytes()
    assert hakf("compile", "--root", root).exit_code == 0
    assert (root / "graph" / ".compiled" / "hypergraph.json").read_bytes() == out.read_bytes()


def test_bench_packet_writes_the_baseline_with_percentile_keys(tmp_path):
    inst, store, clock = make_instance(tmp_path)
    publish(store, [make_node()])
    result = hakf("bench", "packet", "--root", inst, "--iterations", "3")
    assert result.exit_code == 0, result.output
    record = json.loads((inst / "benchmarks" / "baseline-v0.1.0.json").read_text())
    assert set(record) == {
        "hakf_version",
        "python",
        "platform",
        "iterations",
        "packet_ms",
        "stage_a_chunk_ms",
        "revision",
    }
    assert record["iterations"] == 3 and record["revision"] == 1
    for key in ("packet_ms", "stage_a_chunk_ms"):
        assert set(record[key]) == {"p50", "p95"}
        assert record[key]["p50"] is not None and record[key]["p95"] >= record[key]["p50"]
    assert not (inst / "queue" / "flags" / "flags.jsonl").exists()  # the bench touched no flags


def test_bench_with_no_sources_reports_null_stage_a(root):
    assert hakf("bench", "packet", "--root", root, "--iterations", "2").exit_code == 0
    record = json.loads((root / "benchmarks" / "baseline-v0.1.0.json").read_text())
    assert record["stage_a_chunk_ms"] == {"p50": None, "p95": None}
    assert hakf("bench", "packet", "--root", root, "--iterations", "0").exit_code == 2


# -- the pipeline commands --------------------------------------------------------------------


def test_triage_and_curate_run_offline_with_the_mock_scorer(tmp_path):
    inst, store, _ = make_instance(tmp_path)
    triaged = hakf("triage", "--root", inst, "--scorer", "mock")
    assert triaged.exit_code == 0, triaged.output
    assert "NOVEL_EXTENSION" in triaged.output and store.list_bundles() == []
    curated = hakf("curate", "--root", inst, "--scorer", "mock")
    assert curated.exit_code == 0, curated.output
    assert "bundle:" in curated.output
    bundle = store.list_bundles()[0]
    shown = hakf("judge", bundle, "--root", inst)
    assert shown.exit_code == 0 and "CONFIDENT_ACCEPT" in shown.output


def test_curate_accepts_resolves_and_rejects_an_unknown_flag(tmp_path):
    inst, _, _ = make_instance(tmp_path)
    result = hakf("curate", "--root", inst, "--scorer", "mock", "--resolves", "flag:missing")
    assert result.exit_code == 1 and "UnknownFlag" in result.output


def test_bootstrap_command_stages_a_seed_bundle(tmp_path):
    inst, store, _ = make_instance(tmp_path)
    result = hakf("bootstrap", "--root", inst, "--cap", "3")
    assert result.exit_code == 0, result.output
    assert len(store.list_bundles()) == 1


def test_judge_of_an_unknown_bundle_is_an_error(root):
    assert hakf("judge", "nope", "--root", root).exit_code == 1
    assert hakf("judge", "../../etc", "--root", root).exit_code == 1


def test_serve_without_the_mcp_extra_names_the_extra(root, monkeypatch):
    import sys

    monkeypatch.setitem(sys.modules, "mcp.server.fastmcp", None)
    result = hakf("serve", "--root", root, "--scopes", "public")
    assert result.exit_code == 1 and "hakf[mcp]" in result.output


def test_serve_requires_scopes(root):
    result = hakf("serve", "--root", root)
    assert result.exit_code == 1 and "scopes are required" in result.output


def test_version_still_prints():
    assert hakf("version").exit_code == 0


def staged_escalation(tmp_path):
    """A staged node-free bundle with one escalation and no demotion: a discardable bundle."""
    inst, store, clock = make_instance(tmp_path)
    esc = {"template_id": "tpl:x", "ref": "node:a:b@v1", "reason": "judge_escalate", "detail": "d"}
    manifest = {
        "base_revision": 0,
        "actor": "human:test",
        "route": "t",
        "verdicts": {"nodes": {}, "escalations": [esc], "events": []},
    }
    return inst, store, store.stage_bundle(manifest, [], [], [])


def test_discard_without_a_tty_exits_nonzero_and_records_nothing(tmp_path):
    inst, store, bundle = staged_escalation(tmp_path)
    result = hakf("discard", bundle, "--reason", "stale", "--root", inst)
    assert result.exit_code != 0
    assert "requires an interactive terminal" in result.output
    assert not (inst / "queue" / "bundles" / "discarded.jsonl").exists()


def test_discard_with_a_person_records_it_and_judge_shows_it(tmp_path, monkeypatch):
    inst, store, bundle = staged_escalation(tmp_path)
    seen = say_yes(monkeypatch)
    result = hakf("discard", bundle, "--reason", "stale", "--root", inst)
    assert result.exit_code == 0, result.output
    assert bundle in seen[0] and "ESCALATION" in seen[0]
    assert bundle in store.list_bundles()  # a record, not a deletion
    judged = hakf("judge", bundle, "--root", inst)
    assert judged.exit_code == 0 and "DISCARDED" in judged.output


def test_discard_of_a_bundle_with_demotions_exits_nonzero_with_the_message(tmp_path, monkeypatch):
    inst, store, bundle = staged_seed(tmp_path)  # a seed with nodes; add an event to refuse it
    path = inst / "graph" / ".staging" / bundle / "bundle.json"
    data = json.loads(path.read_text())
    data["verdicts"]["events"] = [{"trigger": "reject", "template_id": "t", "ref": "r"}]
    path.write_text(json.dumps(data))
    say_yes(monkeypatch)
    result = hakf("discard", bundle, "--reason", "x", "--root", inst)
    assert result.exit_code == 1
    assert "DiscardRefused" in result.output and "demotion cannot be discarded" in result.output


def test_a_discarded_bundle_cannot_be_approved_from_the_cli(tmp_path, monkeypatch):
    inst, store, bundle = staged_escalation(tmp_path)
    say_yes(monkeypatch)
    assert hakf("discard", bundle, "--reason", "stale", "--root", inst).exit_code == 0
    result = hakf("approve", bundle, "--root", inst)
    assert result.exit_code == 1 and "BundleNotFound" in result.output


def test_judge_of_a_live_bundle_has_no_discarded_line(tmp_path):
    inst, _store, bundle = staged_escalation(tmp_path)
    assert "DISCARDED" not in hakf("judge", bundle, "--root", inst).output


# -- the NLI scorer default and the triage config checks (US-204, US-205, US-225) ---------------


def test_triage_and_curate_default_to_the_mock_scorer(tmp_path):
    for verb in ("triage", "curate"):
        help_text = hakf(verb, "--help").output
        assert "default: mock" in " ".join(help_text.split())
        assert "opt-in" in help_text
    inst, store, _ = make_instance(tmp_path)
    assert hakf("triage", "--root", inst).exit_code == 0  # no --scorer: offline, no extra needed


def test_the_cross_encoder_is_built_from_the_instance_config(tmp_path, monkeypatch):
    inst, _, _ = make_instance(tmp_path)
    (inst / "config" / "triage.yaml").write_text(
        "nli:\n  temperature: 4.0\n  label_order: [entailment, neutral, contradiction]\n"
    )
    seen = {}

    class Spy:
        def __init__(self, *args, config=None, **kw):
            seen["config"] = config

    monkeypatch.setattr("hakf.curate.nli.CrossEncoderNLIScorer", Spy)
    cli._scorer("cross-encoder", inst)
    assert seen["config"].temperature == 4.0
    assert seen["config"].label_order == ("entailment", "neutral", "contradiction")


def test_validate_fails_a_triage_file_with_both_shapes(root):
    (root / "config" / "triage.yaml").write_text(
        "nli:\n  temperature: 2.0\n  models:\n    dleemiller/ModernCE-base-nli:\n"
        "      temperature: 1.0\n      label_order: [contradiction, entailment, neutral]\n"
    )
    result = hakf("validate", "--root", root)
    assert result.exit_code == 1
    assert "FAIL config/triage.yaml: TriageConfigError" in result.output


def test_validate_fails_when_the_selected_model_has_no_entry(root):
    (root / "config" / "triage.yaml").write_text("nli:\n  model: org/missing\n")
    result = hakf("validate", "--root", root)
    assert result.exit_code == 1 and "org/missing" in result.output


MISMATCH = (
    "nli:\n  models:\n    dleemiller/ModernCE-base-nli:\n      temperature: 1.0\n"
    "      label_order: [contradiction, entailment, neutral]\n      revision: aaa\n"
    "      calibrated: {model_revision: bbb}\n"
)


def test_validate_warns_on_a_calibrated_revision_mismatch_but_stays_valid(root):
    (root / "config" / "triage.yaml").write_text(MISMATCH)
    result = hakf("validate", "--root", root)
    assert result.exit_code == 0, result.output
    assert "WARN config/triage.yaml" in result.output and "bbb" in result.output
    assert result.output.rstrip().endswith("valid")


def test_validate_is_quiet_when_the_revisions_agree_or_one_is_unset(root):
    (root / "config" / "triage.yaml").write_text(MISMATCH.replace("bbb", "aaa"))
    assert "WARN" not in hakf("validate", "--root", root).output
    (root / "config" / "triage.yaml").write_text(
        MISMATCH.replace("revision: aaa", "revision: null")
    )
    assert "WARN" not in hakf("validate", "--root", root).output


@pytest.mark.parametrize("verb", ["triage", "curate"])
def test_scorer_help_names_the_triage_extra(verb):
    # Rich markup would eat an unescaped [triage] as a tag and render "needs the  extra".
    result = runner.invoke(cli.app, [verb, "--help"], env={"COLUMNS": "200", "NO_COLOR": "1"})
    assert result.exit_code == 0
    assert "[triage]" in result.output


# -- hakf calibrate nli (OPR.0.2.0.6) ---------------------------------------------------------


def _calibration_instance(tmp_path):
    import hashlib
    import shutil
    from pathlib import Path

    from tests.unit.test_calibrate import N, synth, write_dev

    inst = tmp_path / "inst"
    (inst / "config").mkdir(parents=True)
    shutil.copy(Path("config/triage.yaml"), inst / "config" / "triage.yaml")
    rows, table = synth(n=N)
    dev = write_dev(tmp_path / "dev.jsonl", rows)
    cfg = inst / "config" / "triage.yaml"
    return inst, dev, table, hashlib.sha256(cfg.read_bytes()).hexdigest()


def _fake_scorer(monkeypatch, table):
    from hakf.curate.nli import MockNLIScorer

    monkeypatch.setattr(cli, "_calibration_scorer", lambda m, c, r=None: MockNLIScorer(table=table))


def test_calibrate_nli_runs_end_to_end_and_leaves_config_untouched(tmp_path, monkeypatch):
    import hashlib

    from hakf.defaults import NLI_MODEL

    inst, dev, table, before = _calibration_instance(tmp_path)
    repo_before = hashlib.sha256(Path("config/triage.yaml").read_bytes()).hexdigest()
    _fake_scorer(monkeypatch, table)
    out = tmp_path / "out"
    r = hakf("calibrate", "nli", "--dev", dev, "--model", NLI_MODEL, "--out", out, "--root", inst)
    assert r.exit_code == 0, r.output
    assert hashlib.sha256(Path("config/triage.yaml").read_bytes()).hexdigest() == repo_before
    rec = json.loads((out / "report.json").read_text())
    assert abs(rec["t_star"] - 2.0) < 0.1 and rec["proposed_patch"]
    assert "```yaml" in (out / "report.md").read_text()
    after = hashlib.sha256((inst / "config" / "triage.yaml").read_bytes()).hexdigest()
    assert after == before  # US-202
    assert sorted(p.name for p in out.iterdir()) == ["report.json", "report.md"]


def test_calibrate_nli_exits_3_on_a_suspect_label_order(tmp_path, monkeypatch):
    from hakf.curate.nli import MockNLIScorer
    from hakf.defaults import NLI_MODEL

    inst, dev, table, _ = _calibration_instance(tmp_path)
    cfg = inst / "config" / "triage.yaml"
    data = yaml.safe_load(cfg.read_text())
    data["nli"]["models"][NLI_MODEL]["label_order"] = ["entailment", "neutral", "contradiction"]
    cfg.write_text(yaml.safe_dump(data))
    monkeypatch.setattr(cli, "_calibration_scorer", lambda m, c, r=None: MockNLIScorer(table=table))
    out = tmp_path / "out"
    r = hakf("calibrate", "nli", "--dev", dev, "--model", NLI_MODEL, "--out", out, "--root", inst)
    assert r.exit_code == 3
    assert json.loads((out / "report.json").read_text())["proposed_patch"] is None


def test_calibrate_nli_exits_2_on_bad_input(tmp_path, monkeypatch):
    from hakf.defaults import NLI_MODEL

    inst, dev, table, _ = _calibration_instance(tmp_path)
    _fake_scorer(monkeypatch, table)
    out = tmp_path / "out"
    common = ["--out", out, "--root", inst]
    assert hakf("calibrate", "nli", "--dev", dev, "--model", "nope", *common).exit_code == 2
    missing = tmp_path / "missing.jsonl"
    assert hakf("calibrate", "nli", "--dev", missing, "--model", NLI_MODEL, *common).exit_code == 2
    empty = tmp_path / "empty.jsonl"
    empty.write_text(json.dumps({"sentence1": "a", "sentence2": "b", "gold_label": "-"}) + "\n")
    assert hakf("calibrate", "nli", "--dev", empty, "--model", NLI_MODEL, *common).exit_code == 2


@pytest.mark.parametrize(
    "model_id,pin",
    [
        ("dleemiller/ModernCE-base-nli", "aaaa_base_sha"),
        ("dleemiller/ModernCE-large-nli", "bbbb_large_sha"),
    ],
)
def test_calibrate_nli_loads_each_model_at_its_own_revision_and_records_the_loaded_commit(
    tmp_path, monkeypatch, model_id, pin
):
    """U1/U2: no factory patch; a stubbed CrossEncoder sees the model id and revision."""
    import sys
    import types

    import numpy as np

    from hakf.curate.nli import pair_key

    inst, dev, table, _ = _calibration_instance(tmp_path)
    cfg = inst / "config" / "triage.yaml"
    data = yaml.safe_load(cfg.read_text())
    data["nli"]["models"]["dleemiller/ModernCE-base-nli"]["revision"] = "aaaa_base_sha"
    data["nli"]["models"]["dleemiller/ModernCE-large-nli"]["revision"] = "bbbb_large_sha"
    cfg.write_text(yaml.safe_dump(data))
    seen = {}

    class StubCE:
        def __init__(self, name, **kw):
            seen["name"], seen["revision"] = name, kw.get("revision")
            self.config = types.SimpleNamespace(_commit_hash="cccc_loaded_commit")

        def predict(self, pairs, apply_softmax=False, batch_size=32):
            return np.array([table[pair_key(*p)] for p in pairs])

    monkeypatch.setitem(
        sys.modules, "sentence_transformers", types.SimpleNamespace(CrossEncoder=StubCE)
    )
    out = tmp_path / "out"
    r = hakf("calibrate", "nli", "--dev", dev, "--model", model_id, "--out", out, "--root", inst)
    assert r.exit_code == 0, r.output
    assert seen == {"name": model_id, "revision": pin}
    rec = json.loads((out / "report.json").read_text())
    assert rec["model_revision"] == "cccc_loaded_commit"
    assert "cccc_loaded_commit" in json.dumps(rec["proposed_patch"])


# -- bench triage and the triage config (OPR.0.2.0.8, R229) ---------------------------------------

V020 = Path("benchmarks") / "baseline-v0.2.0.json"
TRIAGE_YAML = (
    "nli:\n  entail_threshold: 0.8\n  models:\n    custom/nli:\n      temperature: 2.5\n"
    "      label_order: [contradiction, entailment, neutral]\n  model: custom/nli\n"
)


def test_bench_triage_on_a_seeded_instance_reports_the_snapshot(tmp_path):
    inst, store, _ = make_instance(tmp_path)
    publish(store, [make_node()])
    result = hakf("bench", "triage", "--root", inst, "--iterations", "2")
    assert result.exit_code == 0, result.output
    record = json.loads((inst / V020).read_text())["triage"]
    assert record["node_source"] == "snapshot" and record["scorer"] == "mock"
    assert {"claims", "nodes", "iterations", "claim_ms", "routes"} <= set(record)


def test_bench_triage_on_a_revision_zero_instance_seeds_a_copy(tmp_path):
    inst, _, _ = make_instance(tmp_path)
    before = sorted(p.relative_to(inst) for p in inst.rglob("*") if p.is_file())
    assert hakf("bench", "triage", "--root", inst, "--iterations", "1").exit_code == 0
    record = json.loads((inst / V020).read_text())["triage"]
    assert record["node_source"] == "staged_seed" and record["nodes"] > 0
    after = sorted(p.relative_to(inst) for p in inst.rglob("*") if p.is_file())
    assert after == sorted([*before, V020])  # only the baseline is new


def test_bench_triage_merges_under_the_packet_numbers(tmp_path):
    inst, store, _ = make_instance(tmp_path)
    publish(store, [make_node()])
    out = (inst / V020).as_posix()  # absolute: a relative --out is against the working directory
    packet = ["bench", "packet", "--root", inst, "--iterations", "2", "--out", out]
    assert hakf(*packet, "--baseline-for", "v0.2.0").exit_code == 0
    assert hakf("bench", "triage", "--root", inst, "--iterations", "2").exit_code == 0
    record = json.loads((inst / V020).read_text())
    assert record["baseline_for"] == "v0.2.0" and "hakf_version" in record
    assert {"packet_ms", "stage_a_chunk_ms", "triage"} <= set(record)
    assert not (inst / "benchmarks" / "baseline-v0.1.0.json").exists()


def test_bench_triage_rejects_iterations_below_one(tmp_path):
    inst, _, _ = make_instance(tmp_path)
    assert hakf("bench", "triage", "--root", inst, "--iterations", "0").exit_code == 2
    assert not (inst / V020).exists()


def test_bench_triage_defaults_to_the_mock_scorer():
    assert "default: mock" in " ".join(hakf("bench", "triage", "--help").output.split())


def _spy_curator(monkeypatch):
    seen = {}

    def spy(*args, **kw):
        seen["cfg"] = kw.get("triage_config")
        raise cli.HakfError("stop here")

    monkeypatch.setattr("hakf.curate.curator.Curator", spy)
    return seen


def test_curate_builds_stage_b_from_the_triage_file(tmp_path, monkeypatch):
    from hakf.curate.triage import load_triage_config

    inst, _, _ = make_instance(tmp_path)
    (inst / "config" / "triage.yaml").write_text(TRIAGE_YAML)
    seen = _spy_curator(monkeypatch)
    hakf("curate", "--root", inst)
    expected = load_triage_config(inst / "config" / "triage.yaml")
    assert seen["cfg"] == expected
    assert expected.temperature == 2.5 and expected.entail_threshold == 0.8


def test_curate_without_a_triage_file_gets_the_defaults(tmp_path, monkeypatch):
    from hakf.curate.triage import load_triage_config

    inst, _, _ = make_instance(tmp_path)
    seen = _spy_curator(monkeypatch)
    hakf("curate", "--root", inst)
    assert seen["cfg"] == load_triage_config(None)


def test_triage_and_curate_receive_equal_configs_from_one_file(tmp_path, monkeypatch):
    inst, _, _ = make_instance(tmp_path)
    (inst / "config" / "triage.yaml").write_text(TRIAGE_YAML)
    seen = _spy_curator(monkeypatch)
    hakf("curate", "--root", inst)
    engine_cfg = {}
    real = cli._triage_config

    def capture(root):
        engine_cfg["cfg"] = real(root)
        return engine_cfg["cfg"]

    monkeypatch.setattr(cli, "_triage_config", capture)
    assert hakf("triage", "--root", inst).exit_code == 0
    assert engine_cfg["cfg"] == seen["cfg"] == real(inst)


@pytest.mark.parametrize("verb", ["triage", "curate"])
def test_a_bad_triage_file_fails_both_commands_with_its_message(tmp_path, verb):
    inst, _, _ = make_instance(tmp_path)
    (inst / "config" / "triage.yaml").write_text(
        "nli:\n  temperature: 2.0\n  models:\n    a/b: {temperature: 1.0, label_order: [x]}\n"
    )
    result = hakf(verb, "--root", inst)
    assert result.exit_code == 1 and "TriageConfigError" in result.output


# ---- R230: validate fails a non-positive price under the dspy backend ----


def _write_placeholder_prices(root, models):
    entry = {"input": 0.0, "output": 0.0, "source": None, "as_of": None, "unverified": True}
    (root / "config" / "prices.yaml").write_text(
        yaml.safe_dump({"models": {m: dict(entry) for m in models}})
    )


def test_validate_fails_placeholder_prices_under_dspy(tmp_path):
    from hakf.defaults import JUDGE_DEFAULTS

    open_store(tmp_path)
    (tmp_path / "config").mkdir(exist_ok=True)
    (tmp_path / "config" / "judges.yaml").write_text(
        yaml.safe_dump({"backend": "dspy", "judges": JUDGE_DEFAULTS})
    )
    _write_placeholder_prices(tmp_path, [d["model"] for d in JUDGE_DEFAULTS])
    out = CliRunner().invoke(cli.app, ["validate", "--root", str(tmp_path)])
    assert "FAIL config/prices.yaml" in out.output
    assert JUDGE_DEFAULTS[0]["model"] in out.output


# ---- OPR.0.3.0.8: _build_connectors and `hakf ingest` ------------------------------------------

from hakf.connectors.http import ConnectorError  # noqa: E402
from tests.unit import test_slack as slack_fx  # noqa: E402
from tests.unit.test_github import _commit, _repo  # noqa: E402


def write_connectors(inst: Path, **sections) -> None:
    (inst / "config").mkdir(parents=True, exist_ok=True)
    (inst / "config" / "connectors.yaml").write_text(yaml.safe_dump(sections))


def local_instance(tmp_path: Path, text: str = "A short note about the blue supplier.\n") -> Path:
    inst = tmp_path / "inst"
    (inst / "src").mkdir(parents=True)
    (inst / "src" / "note.md").write_text(text)
    write_connectors(inst, roots=[{"path": "src", "source_type": "doc"}])
    return inst


def _mk(path: Path) -> Path:
    path.mkdir(parents=True)
    return path


def slack_section() -> dict:
    return {
        "team_id": slack_fx.TEAM,
        "token_env": "HAKF_TEST_SLACK_BOT",
        "app_token_env": "HAKF_TEST_SLACK_APP",
        "channels": [{"id": slack_fx.CHAN, "acl_scopes": ["team"], "domain": "ops"}],
    }


def installed(monkeypatch, **flags: bool) -> None:
    """Pretend the named modules are (un)installed: ``installed(m, gidgethub=False)``."""
    monkeypatch.setattr(cli, "_module_installed", lambda name: flags.get(name, True))


def ids(entries) -> list[str]:
    return [e.id for e in entries if e.skip is None]


def test_build_connectors_defaults_to_local_fs_and_orders_the_rest(tmp_path, monkeypatch):
    installed(monkeypatch)
    inst = local_instance(tmp_path)
    assert ids(cli._build_connectors(inst)) == ["local_fs"]
    repo = _repo(tmp_path)
    write_connectors(
        inst,
        roots=[{"path": "src", "source_type": "doc"}],
        github={
            "token_env": "HAKF_TEST_GH",
            "repos": [{"owner": "o", "repo": "r", "path": str(repo), "acl_scopes": ["team"]}],
        },
        slack=slack_section(),
    )
    monkeypatch.setenv("HAKF_TEST_GH", "gh-value-not-a-token")
    monkeypatch.setenv("HAKF_TEST_SLACK_BOT", "bot-value-not-a-token")
    entries = cli._build_connectors(inst)
    assert ids(entries) == ["local_fs", "github_git", "github_api", "slack"]


def test_build_connectors_skips_a_missing_extra_with_one_named_line(tmp_path, monkeypatch):
    installed(monkeypatch, gidgethub=False)
    monkeypatch.setenv("HAKF_TEST_GH", "gh-value-not-a-token")
    inst = local_instance(tmp_path)
    write_connectors(
        inst,
        github={
            "token_env": "HAKF_TEST_GH",
            "repos": [{"owner": "o", "repo": "r", "acl_scopes": ["team"]}],
        },
    )
    entries = cli._build_connectors(inst)
    assert ids(entries) == ["local_fs"]
    [skipped] = [e for e in entries if e.skip]
    assert skipped.id == "github_api" and "[github]" in skipped.skip and "\n" not in skipped.skip


def test_build_connectors_skips_a_connector_whose_token_is_unset_naming_the_variable(
    tmp_path, monkeypatch
):
    installed(monkeypatch)
    monkeypatch.delenv("HAKF_TEST_GH", raising=False)
    inst = local_instance(tmp_path)
    write_connectors(
        inst,
        github={
            "token_env": "HAKF_TEST_GH",
            "repos": [{"owner": "o", "repo": "r", "acl_scopes": ["team"]}],
        },
    )
    [skipped] = [e for e in cli._build_connectors(inst) if e.skip]
    assert "HAKF_TEST_GH" in skipped.skip


def test_build_connectors_only_selects_by_id_and_rejects_an_unknown_id(tmp_path, monkeypatch):
    installed(monkeypatch)
    inst = local_instance(tmp_path)
    assert ids(cli._build_connectors(inst, only="local_fs")) == ["local_fs"]
    with pytest.raises(cli.typer.Exit) as ei:
        cli._build_connectors(inst, only="nope")
    assert ei.value.exit_code == 2


def test_ingest_prints_counts_per_connector_and_never_text(tmp_path):
    inst = local_instance(tmp_path)
    first = hakf("ingest", "--root", inst)
    assert first.exit_code == 0, first.output
    assert "local_fs: new=1 quarantined=0 tombstoned=0" in first.output
    assert "blue supplier" not in first.output
    again = hakf("ingest", "--root", inst)
    assert again.exit_code == 0 and "local_fs: new=0 quarantined=0 tombstoned=0" in again.output


def test_ingest_counts_a_quarantined_chunk_and_prints_no_byte_of_it(
    tmp_path, fake_tokens, caplog, capsys, assert_no_leak
):
    token = fake_tokens["github_token"]
    inst = local_instance(tmp_path, f"deploy with {token} today\n")
    result = hakf("ingest", "--root", inst)
    assert result.exit_code == 0, result.output
    assert "quarantined=1" in result.output and "new=0" in result.output
    assert token not in result.output
    # the source file itself holds the token; the instance state must not
    assert_no_leak(inst / "queue", token, caplog, capsys)


def test_ingest_connector_option_runs_one_connector(tmp_path):
    inst = local_instance(tmp_path)
    out = hakf("ingest", "--root", inst, "--connector", "local_fs")
    assert out.exit_code == 0 and out.output.count(": new=") == 1
    bad = hakf("ingest", "--root", inst, "--connector", "nope")
    assert bad.exit_code == 2 and "nope" in bad.output


def test_ingest_through_the_slack_backfill_with_a_fixture_transport(tmp_path, monkeypatch):
    inst = local_instance(tmp_path)
    write_connectors(inst, slack=slack_section())
    monkeypatch.setenv("HAKF_TEST_SLACK_BOT", "bot-value-not-a-token")
    env = slack_fx.make_env(_mk(tmp_path / "other"))
    slack_fx.standard_thread(env)
    monkeypatch.setattr(cli, "_make_transport", lambda connector_id: env.api)
    monkeypatch.setattr(cli, "SystemClock", lambda: env.clock)
    out = hakf("ingest", "--root", inst, "--connector", "slack")
    assert out.exit_code == 0, out.output
    assert "slack: new=4 quarantined=0 tombstoned=0" in out.output
    assert "supplier" not in out.output


def test_ingest_through_github_git_reads_the_local_clone(tmp_path, monkeypatch):
    installed(monkeypatch)
    repo = _repo(tmp_path)
    _commit(repo, "first change", "why it matters")
    _commit(repo, "second change")
    inst = local_instance(tmp_path)
    write_connectors(
        inst,
        github={
            "token_env": "HAKF_TEST_GH",
            "repos": [{"owner": "o", "repo": "r", "path": str(repo), "acl_scopes": ["team"]}],
        },
    )
    monkeypatch.setenv("HAKF_TEST_GH", "gh-value-not-a-token")
    out = hakf("ingest", "--root", inst, "--connector", "github_git")
    assert out.exit_code == 0, out.output
    assert "github_git: new=2 quarantined=0 tombstoned=0" in out.output


@pytest.mark.extras
def test_ingest_through_github_api_with_fixtures(tmp_path, monkeypatch):
    from hakf.connectors.http import FixtureTransport
    from tests.unit.test_github import FIXTURES

    inst = local_instance(tmp_path)
    write_connectors(
        inst,
        github={
            "token_env": "HAKF_TEST_GH",
            "repos": [{"owner": "octo", "repo": "demo", "acl_scopes": ["team"]}],
        },
    )
    monkeypatch.setenv("HAKF_TEST_GH", "gh-value-not-a-token")
    monkeypatch.setattr(cli, "_make_transport", lambda cid: FixtureTransport(FIXTURES))
    out = hakf("ingest", "--root", inst, "--connector", "github_api")
    assert out.exit_code == 0, out.output
    assert "github_api: new=" in out.output and "new=0 " not in out.output


def test_ingest_prints_one_skip_line_and_exits_0_without_the_github_extra(tmp_path, monkeypatch):
    installed(monkeypatch, gidgethub=False)
    monkeypatch.setenv("HAKF_TEST_GH", "gh-value-not-a-token")
    inst = local_instance(tmp_path)
    write_connectors(
        inst,
        roots=[{"path": "src", "source_type": "doc"}],
        github={
            "token_env": "HAKF_TEST_GH",
            "repos": [{"owner": "o", "repo": "r", "acl_scopes": ["team"]}],
        },
    )
    out = hakf("ingest", "--root", inst)
    assert out.exit_code == 0, out.output
    assert out.output.count("github_api") == 1 and "[github]" in out.output
    assert "local_fs: new=1" in out.output
    explicit = hakf("ingest", "--root", inst, "--connector", "github_api")
    assert explicit.exit_code == 2 and "[github]" in explicit.output


def test_a_connector_error_exits_1_with_its_id_only_message(tmp_path, monkeypatch):
    inst = local_instance(tmp_path)

    def boom():
        raise ConnectorError("github_git", "https://api.example.invalid/repos/o/r?token=X", 500)

    entry = cli._Entry("github_git", None, lambda store: boom)
    monkeypatch.setattr(cli, "_build_connectors", lambda *a, **k: [entry])
    out = hakf("ingest", "--root", inst)
    assert out.exit_code == 1
    assert "github_git" in out.output and "token=X" not in out.output


def test_triage_and_curate_ingest_every_configured_connector(tmp_path, monkeypatch):
    seen: list[str] = []
    real = cli._build_connectors

    def spy(*a, **k):
        entries = real(*a, **k)
        seen.extend(e.id for e in entries)
        return entries

    monkeypatch.setattr(cli, "_build_connectors", spy)
    inst, _store, _ = make_instance(tmp_path)
    assert hakf("triage", "--root", inst, "--scorer", "mock").exit_code == 0
    assert "local_fs" in seen


# -- slice 13: compile honours a purge (R343) --------------------------------------------------


def _journal(root, purge_id="0123456789abcdef"):
    path = root / "queue" / "purge-pending" / f"{purge_id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{}", encoding="utf-8")
    return path


def test_compile_refuses_while_a_purge_journal_exists_and_writes_nothing(root):
    store = open_store(root)
    publish(store, [make_node()])
    out = root / "elsewhere" / "g.json"
    _journal(root)
    result = hakf("compile", "--root", root, "--out", out)
    assert result.exit_code == 1
    assert "PurgeInProgress" in result.output and "0123456789abcdef" in result.output
    assert not out.exists() and not out.parent.exists()
    assert not (root / "graph" / ".compiled" / "hypergraph.json").exists()


def test_compile_takes_the_store_lock(root):
    import threading

    store = open_store(root)
    publish(store, [make_node()])
    out = root / "g.json"
    done = threading.Event()
    seen: list[int] = []

    def compile_it() -> None:
        seen.append(hakf("compile", "--root", root, "--out", out).exit_code)
        done.set()

    worker = threading.Thread(target=compile_it)
    with store._locked():
        worker.start()
        assert not done.wait(0.5)  # blocked on graph/.lock while another writer holds it
        assert not out.exists()
    assert done.wait(10)
    worker.join()
    assert seen == [0] and out.exists()


def test_compile_waits_for_a_purge_then_refuses_on_its_journal(root):
    import threading

    store = open_store(root)
    publish(store, [make_node()])
    out = root / "g.json"
    done = threading.Event()
    seen: list[int] = []

    def compile_it() -> None:
        seen.append(hakf("compile", "--root", root, "--out", out).exit_code)
        done.set()

    worker = threading.Thread(target=compile_it)
    with store._locked():
        _journal(root)  # a purge, holding the lock, has published its journal
        worker.start()
        assert not done.wait(0.5)
    assert done.wait(10)
    worker.join()
    assert seen == [1] and not out.exists()
