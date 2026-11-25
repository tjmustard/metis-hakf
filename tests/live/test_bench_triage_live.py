"""T3: time Stage B with the real cross-encoder on a copy of the example. Run by TJ."""

import shutil

import pytest

from hakf.bench import run_triage_bench
from hakf.curate.nli import CrossEncoderNLIScorer
from hakf.curate.triage import load_triage_config
from hakf.live.outputs import write_json
from hakf.live.preflight import check_cross_encoder
from tests.live.conftest import REPO

pytestmark = pytest.mark.live_offline

ITERATIONS = 5


def test_triage_bench_with_the_cross_encoder(live_env, run_dir, run_info, tmp_path):
    assert check_cross_encoder() == []  # before any model load
    root = tmp_path / "reaction-screening"
    shutil.copytree(REPO / "examples" / "reaction-screening", root)
    cfg = load_triage_config(REPO / "config" / "triage.yaml")
    scorer = CrossEncoderNLIScorer(config=cfg)
    record = run_triage_bench(
        root, scorer, ITERATIONS, triage_config=cfg, scorer_name="cross-encoder"
    )
    write_json(run_dir, "bench_triage.json", record)
    run_info["models"].append(cfg.model)
    assert record["scorer"] == "cross-encoder" and record["claims"] > 0
