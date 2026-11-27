"""The full shadow golden replay offline: mock vs a flipped mock, MockJudge vs scripted judges."""

from collections import Counter

from hakf.core.models import JudgeError, JudgeInvariants, JudgeVerdict
from hakf.curate.nli import MockNLIScorer
from hakf.curate.triage import load_triage_config
from hakf.gates.judge import JudgeEnsemble
from hakf.gates.judge_config import load_config
from tests.live.replay import run_shadow_replay

#: Shadow judge calls in one golden run: 12 at bootstrap, 6 each at steps 5, 7 and 8 (R225).
EXPECTED_SHADOW_CALLS = 30


class ScriptedJudge:
    """A stand-in live judge: rejects every third call, errors every fifth, else accepts."""

    def __init__(self, judge_id: str, model: str) -> None:
        self.judge_id, self.model, self.calls = judge_id, model, 0

    def evaluate(self, candidate, parent, context):
        self.calls += 1
        if self.calls % 5 == 0:
            return JudgeError(judge_id=self.judge_id, model=self.model, kind="other", detail="x")
        verdict = "REJECT" if self.calls % 3 == 0 else "CONFIDENT_ACCEPT"
        return JudgeVerdict(
            judge_id=self.judge_id,
            model=self.model,
            verdict=verdict,
            invariants=JudgeInvariants(
                canon_compliant=True,
                provenance_grounded=True,
                no_contradiction=True,
                template_complete=True,
            ),
            input_tokens=1,
            output_tokens=1,
            cost_usd=0.0,
            latency_ms=0,
        )


class FlippingScorer(MockNLIScorer):
    """The 'live' scorer: the mock's logits with entailment and contradiction swapped."""

    def score(self, pairs):
        out = super().score(pairs)
        return out[:, [2, 1, 0]] if len(pairs) else out


def _replay(tmp_path):
    cfg = load_triage_config(None)

    def panel(root):
        return JudgeEnsemble([ScriptedJudge(s.id, "scripted") for s in load_config(root).judges])

    return run_shadow_replay(
        tmp_path,
        live_scorer=FlippingScorer(),
        mock_cfg=cfg,
        live_cfg=cfg,
        live_panel=panel,
    )


def test_the_full_shadow_replay_runs_all_twelve_steps_offline(tmp_path):
    res = _replay(tmp_path / "a")
    singles = [s for s in res.steps if not s.startswith("step_11_12")]
    assert [s[:7] for s in singles] == [f"step_{i:02d}" for i in range(1, 11)]
    assert len([s for s in res.steps if s.startswith("step_11_12")]) == 3  # steps 11 and 12 x 3

    # route_diff has rows for every Stage B point (every `curate` call) and diverges somewhere
    assert res.stage_b_steps and set(res.stage_b_steps) == {r["step"] for r in res.route_rows}
    assert any(r["diverged"] for r in res.route_rows)
    assert all(
        set(r)
        == {
            "step",
            "claim_hash",
            "mock_route",
            "live_route",
            "mock_matched_ref",
            "live_matched_ref",
            "mock_probs",
            "live_probs",
            "diverged",
        }
        for r in res.route_rows
    )

    # shadow judges: none in step 11-12 (D-206); the primary (mock) outcome drove state
    assert res.shadow_records
    assert not any(r["step"].startswith("step_11_12") for r in res.shadow_records)
    assert {r["primary"]["outcome"] for r in res.shadow_records} == {"verdict"}
    assert {r["shadow"]["outcome"] for r in res.shadow_records} >= {"verdict", "error"}


def test_the_shadow_judge_call_count_is_stable_and_recorded(tmp_path, capsys):
    first = _replay(tmp_path / "a")
    second = _replay(tmp_path / "b")
    counts = Counter(r["step"] for r in first.shadow_records)
    total = len(first.shadow_records)
    with capsys.disabled():  # the runbook (slice 11) reads this for T4's call estimate (R225)
        print(f"\nSHADOW_JUDGE_CALLS={total} by_step={dict(sorted(counts.items()))}")
    assert total == len(second.shadow_records) == EXPECTED_SHADOW_CALLS
    assert Counter(r["step"] for r in second.shadow_records) == counts
