"""TrustGate: pass, promotion, demotion, ROI, attribution and resolutions (slice 09)."""

import io
import json
import subprocess
import sys
import tokenize
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml

from hakf.core import canon as cg
from hakf.core.clock import FixedClock
from hakf.core.models import FlagResolution, GapFlag
from hakf.core.templates import TemplateRegistry
from hakf.gates import trust
from hakf.gates.judge import EnsembleResult
from hakf.queue.flags import append_flag
from hakf.queue.resolutions import append_resolution, unresolved_flags

SRC = Path(__file__).resolve().parents[2] / "src" / "hakf"
T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)
REG = TemplateRegistry.load(Path(cg.PACKAGED_CANON))
TEMPLATE_IDS = sorted(REG.templates)
DC, KS = "tpl:domain_concept:v1", "tpl:kinetic_sop:v1"


def clock() -> FixedClock:
    return FixedClock(T0)


def result(verdict: str = "CONFIDENT_ACCEPT", unanimous: bool = True) -> EnsembleResult:
    return EnsembleResult(verdict=verdict, unanimous=unanimous, outcomes=[], invariants={})


def run(ledger, tid, n, *, templates=REG.templates, unresolved=None, res=None, approved=True):
    """Feed ``n`` single-node bundles for ``tid``; return the last promoted list."""
    promoted: list[str] = []
    for i in range(n):
        nid = f"n{i}-{ledger.get(tid).total_runs}"
        promoted = trust.record_bundle(
            ledger,
            {tid: [nid]},
            {nid: res or result()},
            approved,
            f"b{i}",
            clock(),
            templates=templates,
            unresolved=unresolved,
        )
    return promoted


def flag(flag_id, kind="gap", refs=()):
    return GapFlag(
        flag_id=flag_id,
        ts=T0,
        kind=kind,
        effective_scopes=["team"],
        intent="i",
        node_refs=list(refs),
        detail="d",
        graph_revision="r1",
    )


def resolution(flag_id):
    return FlagResolution(flag_id=flag_id, resolution="resolved", actor="human", ts=T0)


@pytest.mark.parametrize("tid", TEMPLATE_IDS)
def test_exact_threshold_promotes_and_one_fewer_does_not(tid):
    need = REG.templates[tid].promotion_policy.min_consecutive_passes
    a = trust.TrustLedger()
    assert run(a, tid, need - 1) == []
    assert a.get(tid).state == "HITL"
    b = trust.TrustLedger()
    assert run(b, tid, need) == [tid]
    assert b.get(tid).state == "HOTL"
    assert b.get(tid).history[-1].event == "promote"
    assert b.get(tid).total_runs == need


def test_thresholds_come_from_templates():
    assert [REG.templates[t].promotion_policy.min_consecutive_passes for t in TEMPLATE_IDS] == [
        {"tpl:decision_record:v1": 25, DC: 15, KS: 20}[t] for t in TEMPLATE_IDS
    ]


@pytest.mark.parametrize(
    "res,approved",
    [
        (result(unanimous=False), True),
        (result("ESCALATE_TO_HUMAN"), True),
        (result("REJECT"), True),
        (result(), False),
        (None, True),
    ],
)
def test_non_pass_resets_count(res, approved):
    tid = TEMPLATE_IDS[0]
    ledger = trust.TrustLedger()
    run(ledger, tid, 3)
    assert ledger.get(tid).consecutive_passes == 3
    trust.record_bundle(
        ledger,
        {tid: ["x"]},
        {"x": res} if res else {},
        approved,
        "b",
        clock(),
        templates=REG.templates,
    )
    assert ledger.get(tid).consecutive_passes == 0


def test_multi_node_bundle_counts_each_node_and_failure_resets_midway():
    tid = TEMPLATE_IDS[0]
    ledger = trust.TrustLedger()
    trust.record_bundle(
        ledger,
        {tid: ["a", "b", "c"]},
        {"a": result(), "b": result("REJECT"), "c": result()},
        True,
        "b1",
        clock(),
        templates=REG.templates,
    )
    assert (ledger.get(tid).total_runs, ledger.get(tid).consecutive_passes) == (3, 1)


def test_unanimity_policy_off_accepts_non_unanimous_accept(tmp_path):
    tid = TEMPLATE_IDS[0]
    tpl = REG.templates[tid].model_copy(deep=True)
    tpl.promotion_policy.require_unanimous_confident_accept = False
    ledger = trust.TrustLedger()
    run(ledger, tid, 1, templates={tid: tpl}, res=result(unanimous=False))
    assert ledger.get(tid).consecutive_passes == 1


def test_unresolved_flag_blocks_and_resolution_unblocks(tmp_path):
    tid = DC
    need = REG.templates[tid].promotion_policy.min_consecutive_passes
    nodes = {"n1": tid, "n2": KS}
    append_flag(tmp_path, flag("f1", "gap", ["n1"]))
    append_flag(tmp_path, flag("f2", "gap", []))  # attributed to nothing
    append_flag(tmp_path, flag("f3", "gap", ["n2"]))  # another template
    append_flag(tmp_path, flag("f4", "ratification_missing", ["n1"]))  # any kind blocks (R211)
    assert unresolved_flags(tmp_path, tid, nodes) == 2
    ledger = trust.TrustLedger()
    blocked = run(ledger, tid, need, unresolved={tid: unresolved_flags(tmp_path, tid, nodes)})
    assert blocked == [] and ledger.get(tid).state == "HITL"
    assert ledger.get(tid).consecutive_passes == need
    append_resolution(tmp_path, resolution("f1"))
    assert unresolved_flags(tmp_path, tid, nodes) == 1
    append_resolution(tmp_path, resolution("f4"))
    assert unresolved_flags(tmp_path, tid, nodes) == 0
    assert run(ledger, tid, 1, unresolved={tid: 0}) == [tid]


def test_gap_flag_without_refs_blocks_nothing(tmp_path):
    append_flag(tmp_path, flag("f", "gap", []))
    assert all(unresolved_flags(tmp_path, t, {"n": t}) == 0 for t in TEMPLATE_IDS)


def test_unresolved_accepts_node_objects_and_counts_a_flag_once(tmp_path):
    class N:
        template_id = DC

    append_flag(tmp_path, flag("f", "patch", ["a", "b"]))
    assert unresolved_flags(tmp_path, DC, {"a": N(), "b": N()}) == 1
    assert unresolved_flags(tmp_path, DC, {}) == 0


@pytest.mark.parametrize("trigger", trust.TRIGGERS)
@pytest.mark.parametrize("tid", TEMPLATE_IDS)
def test_each_trigger_demotes_from_hotl(tid, trigger):
    ledger = trust.TrustLedger()
    run(ledger, tid, REG.templates[tid].promotion_policy.min_consecutive_passes)
    assert ledger.get(tid).state == "HOTL"
    assert trust.demote(ledger, tid, trigger, templates=REG.templates, clock=clock()) is True
    entry = ledger.get(tid)
    assert (entry.state, entry.consecutive_passes) == ("HITL", 0)
    assert entry.history[-1].event == f"demote:{trigger}"
    assert entry.history[-1].from_state == "HOTL"
    assert entry.human_overrides == (trigger in ("human_edit", "human_override"))
    assert entry.contradictions == (trigger == "contradiction")


def test_disabled_policy_flags_suppress_their_triggers(tmp_path):
    tid = DC
    raw = yaml.safe_load(
        (Path(cg.PACKAGED_CANON) / "templates" / "domain_concept.yaml").read_text(encoding="utf-8")
    )
    raw["promotion_policy"]["demote_on_human_edit"] = False
    raw["promotion_policy"]["demote_on_contradiction"] = False
    canon = tmp_path / "canon"
    (canon / "templates").mkdir(parents=True)
    (canon / "constitution.yaml").write_text(
        (Path(cg.PACKAGED_CANON) / "constitution.yaml").read_text(encoding="utf-8")
    )
    (canon / "templates" / "domain_concept.yaml").write_text(yaml.safe_dump(raw))
    templates = TemplateRegistry.load(canon).templates
    ledger = trust.TrustLedger()
    run(ledger, tid, templates[tid].promotion_policy.min_consecutive_passes, templates=templates)
    for trig in ("human_edit", "human_override", "contradiction"):
        assert trust.demote(ledger, tid, trig, templates=templates, clock=clock()) is False
    assert ledger.get(tid).state == "HOTL"
    assert (ledger.get(tid).human_overrides, ledger.get(tid).contradictions) == (0, 0)
    for trig in ("escalate", "reject"):  # always demote
        run(
            ledger, tid, templates[tid].promotion_policy.min_consecutive_passes, templates=templates
        )
        ledger.get(tid).state = "HOTL"
        assert trust.demote(ledger, tid, trig, templates=templates, clock=clock()) is True


def test_demote_in_hitl_resets_and_counts_and_unknown_trigger_raises():
    tid = TEMPLATE_IDS[0]
    ledger = trust.TrustLedger()
    run(ledger, tid, 2)
    trust.demote(ledger, tid, "contradiction", templates=REG.templates, clock=clock())
    assert (ledger.get(tid).consecutive_passes, ledger.get(tid).contradictions) == (0, 1)
    with pytest.raises(trust.TrustError):
        trust.demote(ledger, tid, "bogus", templates=REG.templates, clock=clock())
    with pytest.raises(trust.TrustError):
        trust.demote(ledger, "nope", "reject", templates=REG.templates, clock=clock())


def test_history_is_append_only_across_events():
    tid = DC
    ledger = trust.TrustLedger()
    run(ledger, tid, REG.templates[tid].promotion_policy.min_consecutive_passes)
    before = [r.model_dump() for r in ledger.get(tid).history]
    trust.demote(ledger, tid, "reject", templates=REG.templates, clock=clock())
    after = [r.model_dump() for r in ledger.get(tid).history]
    assert after[: len(before)] == before and len(after) == len(before) + 1


def test_roi_counters():
    ledger = trust.TrustLedger()
    trust.record_gap_flag(ledger, "t")
    assert ledger.get("t").gap_flag_rate == 0.0  # no retrievals yet
    trust.record_retrieval(ledger, "t", 4)
    assert ledger.get("t").gap_flag_rate == 0.25
    trust.record_gap_flag(ledger, "t")
    assert ledger.get("t").gap_flag_rate == 0.5
    trust.record_cost(ledger, "t", 0.25)
    trust.record_cost(ledger, "t", 0.5)
    assert ledger.get("t").cumulative_judge_cost_usd == 0.75
    assert trust.edit_distance("abc", "abc") == 0.0
    assert trust.edit_distance("abc", "xyz") == 1.0
    trust.record_human_edit(ledger, "t", 0.2)
    trust.record_human_edit(ledger, "t", 0.4)
    assert ledger.get("t").human_edit_distance == pytest.approx(0.3)


def test_load_dump_roundtrip_and_determinism(tmp_path):
    assert trust.load_ledger(tmp_path / "absent.json") == trust.TrustLedger()
    ledger = trust.TrustLedger()
    run(ledger, DC, 2)
    text = trust.dump_ledger(ledger)
    assert text == trust.dump_ledger(trust.ledger_from_dict(trust.ledger_to_dict(ledger)))
    assert ", " not in text and ": " not in text
    path = tmp_path / "trust_ledger.json"
    path.write_text(text, encoding="utf-8")
    assert trust.load_ledger(path) == ledger
    assert trust.ledger_from_dict({}) == trust.TrustLedger()


CHILD = (
    "import sys\n"
    "from datetime import datetime, timezone\n"
    "from hakf.core.models import FlagResolution\n"
    "from hakf.queue.resolutions import append_resolution\n"
    "root, tag = sys.argv[1], sys.argv[2]\n"
    "ts = datetime(2026, 1, 1, tzinfo=timezone.utc)\n"
    "for i in range(200):\n"
    "    append_resolution(root, FlagResolution(flag_id=f'{tag}-{i}', resolution='resolved',\n"
    "                      actor='h' * 500, ts=ts))\n"
)


def test_concurrent_append_resolution_keeps_400_intact_lines(tmp_path):
    procs = [
        subprocess.Popen([sys.executable, "-c", CHILD, str(tmp_path), tag]) for tag in ("a", "b")
    ]
    assert [p.wait(timeout=120) for p in procs] == [0, 0]
    lines = (tmp_path / "queue" / "flags" / "resolutions.jsonl").read_text().splitlines()
    assert len(lines) == 400
    ids = {json.loads(line)["flag_id"] for line in lines}
    assert len(ids) == 400


def test_no_threshold_literals_in_trust_module():
    source = (SRC / "gates" / "trust.py").read_text(encoding="utf-8")
    numbers = [
        tok.string
        for tok in tokenize.generate_tokens(io.StringIO(source).readline)
        if tok.type == tokenize.NUMBER
    ]
    assert not {"15", "20", "25"} & set(numbers), numbers
