"""T3: fit a temperature per NLI model on the real dev files. Run by TJ: HAKF_LIVE=1."""

import json

import pytest

from hakf.calibrate import report_markdown, run_calibration
from hakf.cli import _calibration_scorer
from hakf.core.clock import SystemClock
from hakf.curate.triage import load_nli_models, load_triage_config
from hakf.live.outputs import write_json
from hakf.live.preflight import check_cross_encoder
from tests.live.conftest import REPO, model_slug

pytestmark = pytest.mark.live_offline

FIELDS = (
    "model_id", "model_revision", "dev_sha256s", "n_fit", "n_eval", "label_order",
    "permutations", "label_order_suspect", "accuracy", "ece_before", "ece_after", "t_star",
    "per_dev", "proposed_patch",
)  # fmt: skip


def test_calibration_per_model(dev_paths, run_dir, run_info):
    assert check_cross_encoder() == []  # before any model load
    path = REPO / "config" / "triage.yaml"
    models = load_nli_models(path)
    cfg = load_triage_config(path)
    for model_id, entry in models.items():
        scorer = _calibration_scorer(model_id, cfg, entry.get("revision"))
        record = run_calibration(
            dev_paths,
            scorer,
            model_id,
            entry["label_order"],
            clock=SystemClock(),
            model_revision=getattr(scorer, "model_revision", None),
        )
        out = run_dir / "calibration" / model_slug(model_id)
        write_json(out, "report.json", record)
        (out / "report.md").write_text(report_markdown(record), encoding="utf-8")
        run_info["models"].append(model_id)
        run_info["nli_revisions"][model_id] = record["model_revision"]
        assert all(f in record for f in FIELDS)
        assert record["n_eval"] > 0
        assert json.loads((out / "report.json").read_text())["model_id"] == model_id
        # Not asserted: label_order_suspect is False. That is TJ's T5 review of the report.
