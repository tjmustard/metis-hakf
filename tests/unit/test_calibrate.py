"""Calibration harness: the fit, ECE, the split, dedupe and the label-order check (offline)."""

import json
from datetime import datetime, timezone

import numpy as np
import pytest

import hakf.calibrate as cal
from hakf.core.clock import FixedClock
from hakf.curate.nli import LABELS, MockNLIScorer, pair_key
from hakf.curate.triage import softmax

NATIVE = ("contradiction", "entailment", "neutral")  # the default config order
CLOCK = FixedClock(datetime(2026, 11, 25, tzinfo=timezone.utc))
N = 5000


def synth(n=N, seed=0, true_t=2.0, std=3.0, tag="a", order=NATIVE):
    """Return ``(rows, table)``: rows ``(p, h, gold)``, table ``pair_key -> native logits``."""
    rng = np.random.default_rng(seed)
    z = rng.normal(0.0, std, (n, 3))
    probs = softmax(z, true_t)
    rows, table = [], {}
    for i in range(n):
        col = rng.choice(3, p=probs[i])
        p, h = f"premise {tag} {i}", f"hypothesis {tag} {i}"
        rows.append((p, h, order[col]))
        table[pair_key(p, h)] = z[i]
    return rows, table


def write_dev(path, rows, extra=()):
    lines = [
        json.dumps({"sentence1": p, "sentence2": h, "gold_label": g, "pairID": "x"})
        for p, h, g in [*rows, *extra]
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def run(paths, table, order=NATIVE):
    return cal.run_calibration(
        paths, MockNLIScorer(table=table), "m", order, clock=CLOCK, model_revision="rev1"
    )


@pytest.fixture(scope="module")
def good(tmp_path_factory):
    d = tmp_path_factory.mktemp("good")
    rows, table = synth()
    return write_dev(d / "dev.jsonl", rows), table


def test_recovers_the_temperature_and_ece_drops(good):  # US-201, n=5000 seed 0
    path, table = good
    rec = run([path], table)
    assert abs(rec["t_star"] - 2.0) < 0.1
    assert rec["ece_after"] < rec["ece_before"]
    assert rec["nll_after"] < rec["nll_before"]
    assert rec["t_star_valid"] and not rec["label_order_suspect"]
    assert rec["n_fit"] + rec["n_eval"] == N
    assert "temperature" in rec["proposed_patch"] and "2026-11-25" in rec["proposed_patch"]
    assert "rev1" in rec["proposed_patch"]


def test_permuted_columns_are_suspect_with_no_patch(good):  # US-203
    path, table = good
    rec = run([path], table, order=("entailment", "neutral", "contradiction"))
    assert rec["label_order_suspect"] and not rec["t_star_valid"]
    assert rec["proposed_patch"] is None
    best = max(rec["permutations"], key=lambda p: p["accuracy"])
    assert best["order"] == list(NATIVE)
    assert len(rec["permutations"]) == 6


def test_fit_temperature_is_exact_on_a_flat_optimum_free_case():
    rng = np.random.default_rng(1)
    z = rng.normal(0, 3, (4000, 3))
    y = np.array([rng.choice(3, p=p) for p in softmax(z, 0.5)])
    assert abs(cal.fit_temperature(z, y) - 0.5) < 0.1


def test_ece_bins_partition_the_rows():
    p = softmax(np.random.default_rng(0).normal(0, 2, (300, 3)))
    value, bins = cal.ece(p, np.zeros(300, dtype=int))
    assert len(bins) == 15 and sum(b["count"] for b in bins) == 300
    assert 0.0 <= value <= 1.0
    assert cal.ece(np.eye(3)[[0, 1, 2]], np.array([0, 1, 2]))[0] == 0.0


def test_dash_rows_and_bad_lines_are_skipped(tmp_path):
    rows = [("a b", "c d", "entailment")]
    path = write_dev(tmp_path / "d.jsonl", rows, extra=[("x", "y", "-")])
    with path.open("a") as f:
        f.write("not json\n")
    dev = cal.read_dev(path)
    assert dev.rows == rows and dev.skipped == 2
    assert len(dev.sha256) == 64


def test_conflicting_duplicates_are_dropped_and_counted(tmp_path):
    rows, table = synth(n=200, seed=3)
    p, h, g = rows[0]
    other = next(x for x in NATIVE if x != g)
    a = write_dev(tmp_path / "a.jsonl", rows)
    b = write_dev(tmp_path / "b.jsonl", [(p, h, other)])
    devs = [cal.read_dev(a), cal.read_dev(b)]
    kept, conflicts = cal._dedupe(devs)
    assert conflicts == 1 and len(kept) == 199
    assert pair_key(p, h) not in {pair_key(x[0], x[1]) for x in kept}
    assert run([a, b], table)["n_conflicts"] == 1


def test_an_equal_duplicate_keeps_the_first(tmp_path):
    rows, _ = synth(n=50, seed=4)
    a = write_dev(tmp_path / "a.jsonl", rows)
    b = write_dev(tmp_path / "b.jsonl", rows[:10])
    kept, conflicts = cal._dedupe([cal.read_dev(a), cal.read_dev(b)])
    assert conflicts == 0 and len(kept) == 50 and {k[3] for k in kept} == {0}


def test_the_split_is_deterministic_and_balanced(good):
    path, _ = good
    rows = cal.read_dev(path).rows
    first = [cal.split_half(p, h) for p, h, _ in rows]
    assert first == [cal.split_half(p, h) for p, h, _ in rows]
    assert 0.45 < sum(first) / len(first) < 0.55
    assert cal.split_half("A  b", "c") == cal.split_half("a b", "C")  # pair_key normalises


def test_two_dev_files_give_pooled_and_per_dev_figures(tmp_path):
    ra, ta = synth(n=1500, seed=5, tag="a")
    rb, tb = synth(n=1500, seed=6, tag="b")
    a, b = write_dev(tmp_path / "a.jsonl", ra), write_dev(tmp_path / "b.jsonl", rb)
    rec = run([a, b], {**ta, **tb})
    assert [d["name"] for d in rec["per_dev"]] == ["a.jsonl", "b.jsonl"]
    assert all(d["n_eval"] > 0 and len(d["dev_sha256"]) == 64 for d in rec["per_dev"])
    assert sum(d["n_eval"] for d in rec["per_dev"]) == rec["n_eval"]
    assert len(rec["dev_sha256s"]) == 2 and rec["n_conflicts"] == 0


def test_no_usable_rows_raises(tmp_path):
    path = write_dev(tmp_path / "d.jsonl", [("a", "b", "-")])
    with pytest.raises(cal.CalibrationError):
        run([path], {})
    with pytest.raises(cal.CalibrationError):
        run([tmp_path / "missing.jsonl"], {})


def test_the_report_markdown_has_the_tables_and_a_fenced_patch(good):
    rec = run(list([good[0]]), good[1])
    md = cal.report_markdown(rec)
    assert "## Per dev file" in md and "## Reliability bins" in md and "```yaml" in md


def test_calibrate_writes_no_files_and_imports_no_forbidden_library():
    src = cal.__file__
    text = open(src, encoding="utf-8").read()
    for banned in ("scipy", "sklearn", "datasets", "pyarrow", "write_text", "open("):
        assert banned not in text.replace("Path(path)", "")
    assert LABELS == ("entailment", "neutral", "contradiction")
