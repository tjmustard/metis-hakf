"""The evals/ skeleton: schemas, thresholds loader, report writer, import hygiene."""

import ast
import copy
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml
from pydantic import TypeAdapter, ValidationError

from evals import reports, schemas, thresholds
from evals.reports import ReportTargetError, write_report
from evals.schemas import (
    EvalSample,
    JudgeEvalReport,
    MutationRecord,
    MutationSample,
    NLIEvalReport,
    NLIEvalSample,
    UXEvalReport,
)
from evals.thresholds import ThresholdError, load_thresholds

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config" / "evals.yaml"
NOW = datetime(2026, 11, 25, 21, 0, tzinfo=timezone.utc)


# ---- package shape (US-304) ----


def test_evals_package_imports_and_init_is_empty():
    import evals

    assert evals.__name__ == "evals"
    assert (ROOT / "evals" / "__init__.py").read_text(encoding="utf-8").strip() == ""
    assert {schemas, thresholds, reports}


# ---- schemas (US-301) ----


def sample() -> NLIEvalSample:
    return NLIEvalSample(
        premise_node_id="node:1",
        premise_text="The yield is high.",
        hypothesis="The yield is low.",
        label="contradiction",
        source_doi="10.1039/d5dd00543d",
        mutation="negate",
    )


def report(cls):
    return cls(
        version="0.3.1",
        run_id="run-1",
        created_at=NOW,
        thresholds={"nli": {"ece": {"max": 0.05}}},
        metrics={"ece": 0.01},
        gate_status="measure",
    )


def mutation() -> MutationSample:
    return MutationSample(
        operator="MUT-KIN",
        variant="gate_stripped",
        case_id="c1",
        target_node_id="node:1",
        seed=0,
        before={"nodes": [], "edges": []},
        after={"nodes": [], "edges": []},
        expected="REJECT",
        label_source="operator-rule",
        modified=False,
    )


MODELS = [
    sample(),
    mutation(),
    MutationRecord(sample_id="s1", mutation="negate", detail=None),
    report(NLIEvalReport),
    report(JudgeEvalReport),
    report(UXEvalReport),
]


@pytest.mark.parametrize("obj", MODELS, ids=lambda o: type(o).__name__)
def test_model_json_round_trip(obj):
    again = type(obj).model_validate_json(obj.model_dump_json())
    assert again == obj
    assert json.loads(obj.model_dump_json())["schema_version"] == 1


@pytest.mark.parametrize("obj", MODELS, ids=lambda o: type(o).__name__)
def test_unknown_field_and_wrong_schema_version_are_rejected(obj):
    data = obj.model_dump(mode="json")
    with pytest.raises(ValidationError):
        type(obj).model_validate({**data, "surprise": 1})
    with pytest.raises(ValidationError):
        type(obj).model_validate({**data, "schema_version": 2})


def test_eval_sample_union_discriminates_on_kind():
    adapter = TypeAdapter(EvalSample)
    assert isinstance(adapter.validate_python(sample().model_dump()), NLIEvalSample)
    assert isinstance(adapter.validate_python(mutation().model_dump()), MutationSample)
    with pytest.raises(ValidationError):
        adapter.validate_python({**sample().model_dump(), "kind": "other"})


def test_sample_and_report_field_constraints():
    data = sample().model_dump()
    with pytest.raises(ValidationError):
        NLIEvalSample.model_validate({**data, "label": "maybe"})
    with pytest.raises(ValidationError):
        NLIEvalSample.model_validate({**data, "hypothesis_origin": "human"})
    rd = report(NLIEvalReport).model_dump()
    with pytest.raises(ValidationError):
        NLIEvalReport.model_validate({**rd, "gate_status": "block"})
    with pytest.raises(ValidationError):
        NLIEvalReport.model_validate({**rd, "created_at": datetime(2026, 1, 1)})  # naive


# ---- thresholds (US-302) ----


def raw() -> dict:
    return yaml.safe_load(CONFIG.read_text(encoding="utf-8"))


def dump(tmp_path, data) -> Path:
    p = tmp_path / "evals.yaml"
    p.write_text(yaml.safe_dump(data), encoding="utf-8")
    return p


def test_shipped_file_loads_and_only_the_offline_leaves_enforce():
    t = load_thresholds(CONFIG)
    leaves = [leaf for g in thresholds.GROUPS for leaf in t.group(g).values()]
    assert len(leaves) == 7 + 6 + 6 + 3
    measured = [leaf for g in thresholds.GROUPS if g != "offline" for leaf in t.group(g).values()]
    assert {leaf.status for leaf in measured} == {"measure"}
    assert {name: (leaf.max, leaf.status) for name, leaf in t.offline.items()} == {
        "tier_a_fast_s": (15, "enforce"),
        "tier_a_full_s": (120, "enforce"),
        "busy_load1_per_cpu": (0.75, "enforce"),
    }
    assert t.nli["cpu_p95_ms_batch16"].max is None
    assert t.nli["contradiction_recall"].min == 0.96
    assert "canon_leak_rate" in t.ux
    assert "stretch targets are deliberately omitted" in CONFIG.read_text(encoding="utf-8")


def test_each_leaf_has_exactly_one_bound():
    for g in thresholds.GROUPS:
        for name, leaf in raw()[g].items():
            assert len({"min", "max"} & leaf.keys()) == 1, f"{g}.{name}"


def _mutations():
    def drop_group(d):
        del d["ux"]

    def extra_group(d):
        d["extra"] = {}

    def drop_status(d):
        del d["nli"]["ece"]["status"]

    def drop_bound(d):
        del d["nli"]["ece"]["max"]

    def both_bounds(d):
        d["nli"]["ece"]["min"] = 0.0

    def unknown_leaf_key(d):
        d["nli"]["ece"]["stretch"] = 0.01

    def block_status(d):
        d["nli"]["ece"]["status"] = "block"

    def wrong_schema(d):
        d["schema"] = 2

    def no_schema(d):
        del d["schema"]

    def empty_group(d):
        d["offline"] = {}

    def non_number(d):
        d["nli"]["ece"]["max"] = "low"

    def leaf_not_mapping(d):
        d["nli"]["ece"] = 0.05

    def drop_leaf(d):
        del d["nli"]["ece"]

    def typo_leaf(d):
        d["nli"]["contradiction_recal"] = d["nli"].pop("contradiction_recall")

    def unknown_leaf(d):
        d["ux"]["foo"] = {"max": 1, "status": "measure"}

    def string_bound(d):
        d["nli"]["ece"]["max"] = "0.05"

    def bool_bound(d):
        d["nli"]["ece"]["max"] = True

    def bool_min_bound(d):
        d["nli"]["contradiction_recall"]["min"] = False

    def bool_schema(d):
        d["schema"] = True

    def float_schema(d):
        d["schema"] = 1.0

    def string_schema(d):
        d["schema"] = "1"

    return [
        drop_leaf, typo_leaf, unknown_leaf, string_bound, bool_bound, bool_min_bound,
        bool_schema, float_schema, string_schema,
        drop_group, extra_group, drop_status, drop_bound, both_bounds, unknown_leaf_key,
        block_status, wrong_schema, no_schema, empty_group, non_number, leaf_not_mapping,
    ]  # fmt: skip


@pytest.mark.parametrize("mutate", _mutations(), ids=lambda f: f.__name__)
def test_loader_rejects_a_bad_file(tmp_path, mutate):
    data = copy.deepcopy(raw())
    mutate(data)
    with pytest.raises(ThresholdError):
        load_thresholds(dump(tmp_path, data))


def test_expected_leaf_names_match_the_shipped_file():
    assert {g: set(thresholds.LEAVES[g]) for g in thresholds.GROUPS} == {
        g: set(raw()[g]) for g in thresholds.GROUPS
    }


def test_loader_has_no_numeric_default():
    tree = ast.parse((ROOT / "evals" / "thresholds.py").read_text(encoding="utf-8"))
    nums = {
        n.value
        for n in ast.walk(tree)
        if isinstance(n, ast.Constant)
        and isinstance(n.value, (int, float))
        and not isinstance(n.value, bool)
    }
    assert nums <= {1}, nums  # only the schema version literal
    for leaf_cls in (thresholds.Leaf,):
        assert leaf_cls.model_fields["min"].default is None
        assert leaf_cls.model_fields["status"].is_required()


# ---- report writer (US-303) ----


def test_write_report_lands_under_candidate_outputs(tmp_path):
    path = write_report(report(NLIEvalReport), "0.3.1", "run-1", base=tmp_path)
    assert path == tmp_path / "tests" / "candidate_outputs" / "0.3.1" / "run-1" / "nli_report.json"
    assert NLIEvalReport.model_validate_json(path.read_text(encoding="utf-8")) == report(
        NLIEvalReport
    )
    names = {
        write_report(report(c), "0.3.1", "run-2", base=tmp_path).name
        for c in (NLIEvalReport, JudgeEvalReport, UXEvalReport)
    }
    assert names == {"nli_report.json", "judge_report.json", "ux_report.json"}


@pytest.mark.parametrize(
    ("version", "run_id"),
    [("../fixtures", "x"), ("0.3.1", "../../fixtures/x"), ("..", "x"), ("a/b", "c"), ("", "x")],
)
def test_write_report_refuses_anything_but_a_run_dir_under_candidates(tmp_path, version, run_id):
    with pytest.raises(ReportTargetError):
        write_report(report(NLIEvalReport), version, run_id, base=tmp_path)
    assert not (tmp_path / "tests" / "fixtures").exists()


def test_write_report_refuses_when_candidates_resolves_into_fixtures(tmp_path):
    (tmp_path / "tests" / "fixtures").mkdir(parents=True)
    (tmp_path / "tests" / "candidate_outputs").symlink_to(tmp_path / "tests" / "fixtures")
    with pytest.raises(ReportTargetError):
        write_report(report(NLIEvalReport), "0.3.1", "run-1", base=tmp_path)
    assert list((tmp_path / "tests" / "fixtures").iterdir()) == []


def test_write_report_removes_a_report_that_holds_a_secret(tmp_path, monkeypatch):
    monkeypatch.setenv("EVAL_TEST_TOKEN", "s3cr3t-value-123456")
    bad = report(NLIEvalReport).model_copy(update={"metrics": {"leak": "s3cr3t-value-123456"}})
    with pytest.raises(ValueError, match="secret") as info:
        write_report(bad, "0.3.1", "run-1", base=tmp_path)
    assert "s3cr3t" not in str(info.value)
    assert not (tmp_path / "tests/candidate_outputs/0.3.1/run-1/nli_report.json").exists()


def test_default_base_is_the_repo_root():
    assert reports.REPO == ROOT


# ---- import hygiene (US-304) ----

HEAVY = ("dspy", "torch", "transformers", "sentence_transformers", "hypernetx")


def _forbidden_names() -> set[str]:
    from tests.unit.test_licences import POLICY

    return {n.replace("-", "_").lower() for n in POLICY["forbidden_names"]}


def test_importing_evals_loads_no_heavy_module():
    names = sorted(set(HEAVY) | _forbidden_names())
    code = (
        "import sys, evals, evals.schemas, evals.thresholds, evals.reports\n"
        f"bad = [n for n in {names!r} if n in sys.modules]\n"
        "assert not bad, bad\n"
    )
    subprocess.run([sys.executable, "-c", code], check=True, cwd=ROOT)


def test_no_src_module_imports_evals():
    offenders = []
    for p in (ROOT / "src" / "hakf").rglob("*.py"):
        for node in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            mods = []
            if isinstance(node, ast.Import):
                mods = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                mods = [node.module]
            if any(m == "evals" or m.startswith("evals.") for m in mods):
                offenders.append(str(p.relative_to(ROOT)))
    assert not offenders, offenders
