"""T4: the golden rerun in shadow mode. Mocks drive state; live models are recorded. TJ runs it.

Never asserts route equality: a divergence is a finding for TJ's T5 triage, not a failure.
"""

import os

import pytest

from hakf.curate.nli import CrossEncoderNLIScorer
from hakf.curate.triage import load_triage_config
from hakf.defaults import JUDGE_DEFAULTS
from hakf.gates.budget import get_budget_meter, load_prices, reset_budget_meter
from hakf.gates.judge_config import JudgeConfig, build_ensemble, resolve_model
from hakf.live.outputs import scan_for_secrets, write_json
from hakf.live.preflight import check_cross_encoder, check_dspy, check_prices
from tests.live.conftest import REPO
from tests.live.replay import run_shadow_replay

pytestmark = pytest.mark.live


def test_golden_shadow_rerun(require_api_key, run_dir, run_info, tmp_path):
    cfg = JudgeConfig(backend="dspy", judges=JUDGE_DEFAULTS)
    models = sorted({resolve_model(spec, os.environ) for spec in cfg.judges})
    prices = load_prices(REPO)
    # R208 and R230: everything that can fail before spend fails here, before any model call.
    problems = check_cross_encoder() + check_dspy() + check_prices(prices, models, os.environ)
    assert problems == [], problems

    reset_budget_meter()
    meter = get_budget_meter(REPO)
    live_panel = build_ensemble(cfg, prices=prices, meter=meter)
    triage = load_triage_config(REPO / "config" / "triage.yaml")
    result = run_shadow_replay(
        tmp_path,
        live_scorer=CrossEncoderNLIScorer(config=triage),
        mock_cfg=triage,
        live_cfg=triage,
        live_panel=lambda _root: live_panel,
    )

    report = meter.report()
    write_json(run_dir, "route_diff.json", result.route_rows)
    write_json(run_dir, "verdicts.json", result.shadow_records)
    # R231: charge rows are {judge_id, model, input_tokens, output_tokens, cost_usd, estimated,
    # outcome}. A parse failure is charged with outcome "ok"; its JudgeError.kind (parse_failure)
    # is in verdicts.json. Do not look for a parse_failure outcome here.
    write_json(run_dir, "cost.json", report)
    run_info.update(
        models=[triage.model],
        judge_models=models,
        budget_usd=report["cap_usd"],
        spent_usd=report["spent_usd"],
    )

    # Structure only. No route equality is asserted anywhere (D-205).
    assert all(r["shadow"]["outcome"] in ("verdict", "error") for r in result.shadow_records)
    charges = report["charges"]
    ceiling = max((c["cost_usd"] for c in charges), default=0.0)
    assert report["spent_usd"] <= report["cap_usd"] + ceiling
    assert all(c["cost_usd"] > 0 for c in charges)
    assert scan_for_secrets(run_dir, os.environ) == []
