"""The offline-time gate (OPR.0.3.2.2, US-323..US-325).

No test here runs pytest again or asserts a duration: the measurement is a stub.
"""

from pathlib import Path

import pytest
import yaml

from evals import time_gate, time_offline
from evals.thresholds import ThresholdError, load_thresholds

CONFIG = Path(__file__).resolve().parents[2] / "config" / "evals.yaml"
CPUS = 10
QUIET, BUSY = 1.0, 9.0  # per CPU: 0.1 and 0.9, either side of the shipped 0.75
FULL, FAST = "tier_a_full_s", "tier_a_fast_s"


def raw() -> dict:
    return yaml.safe_load(CONFIG.read_text(encoding="utf-8"))


def dump(tmp_path, data) -> Path:
    path = tmp_path / "evals.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return path


# ---- bounds (US-323, R32-23) ----


@pytest.mark.parametrize("token", [".nan", ".inf", "-.inf", "1.0e+999"])
@pytest.mark.parametrize(
    ("leaf", "line"),
    [("ece", "ece: {max: 0.05,"), ("tier_a_full_s", "tier_a_full_s: {max: 120,")],
)
def test_a_non_finite_bound_is_refused(tmp_path, token, leaf, line):
    text = CONFIG.read_text(encoding="utf-8")
    assert line in text
    path = tmp_path / "evals.yaml"
    path.write_text(text.replace(line, f"{leaf}: {{max: {token},"), encoding="utf-8")
    with pytest.raises(ThresholdError, match="finite"):
        load_thresholds(path)


def test_a_non_finite_min_bound_is_refused(tmp_path):
    data = raw()
    data["nli"]["contradiction_recall"]["min"] = float("nan")
    with pytest.raises(ThresholdError, match="finite"):
        load_thresholds(dump(tmp_path, data))


@pytest.mark.parametrize("leaf", [FAST, FULL, "busy_load1_per_cpu"])
@pytest.mark.parametrize("bound", [0, 0.0, -1, -0.5])
def test_an_offline_max_at_or_below_zero_is_refused(tmp_path, leaf, bound):
    data = raw()
    data["offline"][leaf]["max"] = bound
    with pytest.raises(ThresholdError, match="positive"):
        load_thresholds(dump(tmp_path, data))


@pytest.mark.parametrize("bound", [1, None])
def test_an_offline_min_bound_is_refused(tmp_path, bound):
    data = raw()
    data["offline"][FAST] = {"min": bound, "status": "enforce"}
    with pytest.raises(ThresholdError, match="not min"):
        load_thresholds(dump(tmp_path, data))


def test_a_zero_max_outside_offline_still_loads(tmp_path):
    data = raw()
    assert data["ux"]["acl_leak_rate"]["max"] == 0.0
    assert load_thresholds(dump(tmp_path, data)).ux["acl_leak_rate"].max == 0.0


# ---- the structured measurement (R32-29) ----


def test_timed_run_samples_the_load_on_both_sides(monkeypatch):
    loads = iter([(1.5, 0.0, 0.0), (2.5, 0.0, 0.0)])
    monkeypatch.setattr(time_offline.os, "getloadavg", lambda: next(loads))
    monkeypatch.setattr(time_offline, "run_once", lambda paths: (3.0, 1, {"failed": 1}))
    assert time_offline.timed_run(()) == {
        "wall_s": 3.0,
        "exit": 1,
        "summary": {"failed": 1},
        "load1_start": 1.5,
        "load1_end": 2.5,
    }


# ---- the gate (US-324, US-325, R32-20..R32-22) ----


def result(wall, code=0, start=QUIET, end=QUIET) -> dict:
    return {"wall_s": wall, "exit": code, "summary": {}, "load1_start": start, "load1_end": end}


@pytest.fixture
def gate(monkeypatch):
    """Run ``time_gate.main`` on stubbed runs; each tier takes a list of results, repeated."""
    calls = []
    monkeypatch.setattr(time_gate.os, "cpu_count", lambda: CPUS)
    monkeypatch.setattr(time_offline, "machine_facts", lambda: "facts")

    def go(*argv, full=None, fast=None):
        queues = {
            (): list(full or [result(60.0)]),
            time_offline.TIER_A_FAST_PATHS: list(fast or [result(5.0)]),
        }

        def stub(paths):
            calls.append(paths)
            queue = queues[paths]
            return queue[(calls.count(paths) - 1) % len(queue)]

        monkeypatch.setattr(time_offline, "timed_run", stub)
        return time_gate.main(list(argv))

    go.calls = calls
    return go


def test_exit_constants_are_pinned():
    codes = (
        time_gate.EXIT_PASS,
        time_gate.EXIT_BREACH,
        time_gate.EXIT_UNKNOWN,
        time_gate.EXIT_CONFIG,
    )
    assert codes == (0, 10, 11, 12)
    assert not set(codes[1:]) & set(range(1, 6)), "pytest uses 1-5"


def test_pass_runs_each_tier_three_times(gate, capsys):
    assert gate() == 0
    assert gate.calls.count(()) == 3
    assert gate.calls.count(time_offline.TIER_A_FAST_PATHS) == 3
    assert "result: pass" in capsys.readouterr().out


def test_a_median_equal_to_the_bound_passes(gate):
    assert gate(full=[result(120.0)], fast=[result(15.0)]) == 0


def test_the_median_is_judged_not_the_worst_run(gate):
    assert gate(fast=[result(5.0), result(99.0), result(6.0)]) == 0


@pytest.mark.parametrize(("tier", "bound"), [("full", 120), ("fast", 15)])
def test_a_breach_on_a_quiet_host_exits_10(gate, capsys, tier, bound):
    assert gate(**{tier: [result(500.0)]}) == 10
    name = FULL if tier == "full" else FAST
    assert f"result: breach: {name} median=500.00 max={float(bound)}" in capsys.readouterr().out


@pytest.mark.parametrize("sample", ["start", "end"])
def test_a_breach_on_a_busy_host_is_unknown(gate, capsys, sample):
    runs = [result(500.0), result(500.0, **{sample: BUSY}), result(500.0)]
    assert gate(fast=runs) == 11
    assert "result: unknown (host load)" in capsys.readouterr().out


def test_load_at_the_threshold_is_not_busy(gate):
    assert gate(fast=[result(500.0, start=7.5, end=7.5)]) == 10


def test_another_tiers_load_does_not_excuse_a_breach(gate):
    assert gate(full=[result(60.0, end=BUSY)], fast=[result(500.0)]) == 10


def test_a_busy_breach_outranks_a_quiet_one(gate):
    assert gate(full=[result(500.0, end=BUSY)], fast=[result(500.0)]) == 11


def test_an_unreadable_load_cannot_make_a_breach_a_fail(gate):
    assert gate(fast=[result(500.0, start=None, end=None)]) == 11


def test_under_the_bound_on_a_busy_host_passes(gate):
    busy = [result(5.0, start=BUSY, end=BUSY)]
    assert gate(full=busy, fast=busy) == 0


@pytest.mark.parametrize("code", [1, 3])
def test_a_pytest_exit_wins_over_timing(gate, capsys, code):
    runs = [result(500.0), result(500.0, code=code, end=BUSY), result(500.0)]
    assert gate(fast=runs) == code
    out = capsys.readouterr().out
    assert f"pytest_exit={code}" in out
    assert "breach" not in out and "unknown (" not in out


def test_an_unmeasured_enforce_leaf_is_unknown(gate, capsys):
    assert gate("--fast-only") == 11
    assert () not in gate.calls
    assert f"result: unknown (not measured: {FULL})" in capsys.readouterr().out


def test_a_breach_outranks_an_unmeasured_leaf(gate):
    assert gate("--fast-only", fast=[result(500.0)]) == 10


def test_a_measure_leaf_is_printed_and_not_judged(gate, monkeypatch, tmp_path, capsys):
    data = raw()
    data["offline"][FULL] = {"max": None, "status": "measure"}
    monkeypatch.setattr(time_gate, "CONFIG", dump(tmp_path, data))
    assert gate(full=[result(500.0)]) == 0
    assert f"{FULL}: median=500.00 max=None status=measure" in capsys.readouterr().out
    assert gate("--fast-only") == 0


def _null_enforce(d):
    d["offline"][FAST]["max"] = None


def _missing_bound(d):
    del d["offline"][FULL]["max"]


def _load_leaf_measures(d):
    d["offline"]["busy_load1_per_cpu"]["status"] = "measure"


def _load_leaf_null(d):
    d["offline"]["busy_load1_per_cpu"]["max"] = None


def _load_leaf_infinite(d):
    d["offline"]["busy_load1_per_cpu"]["max"] = float("inf")


def _load_leaf_missing(d):
    del d["offline"]["busy_load1_per_cpu"]


@pytest.mark.parametrize(
    "mutate",
    [
        _null_enforce,
        _missing_bound,
        _load_leaf_measures,
        _load_leaf_null,
        _load_leaf_infinite,
        _load_leaf_missing,
    ],
    ids=lambda f: f.__name__,
)
def test_bad_config_exits_12_before_any_run(gate, monkeypatch, tmp_path, mutate):
    data = raw()
    mutate(data)
    monkeypatch.setattr(time_gate, "CONFIG", dump(tmp_path, data))
    assert gate() == 12
    assert gate.calls == []


@pytest.mark.parametrize("content", [None, b"offline: [", b"\xff\xfe\x00"])
def test_an_unreadable_config_exits_12(gate, monkeypatch, tmp_path, content):
    path = tmp_path / "evals.yaml"
    if content is not None:
        path.write_bytes(content)
    monkeypatch.setattr(time_gate, "CONFIG", path)
    assert gate() == 12
    assert gate.calls == []


def test_fewer_than_three_runs_is_a_usage_error(gate):
    with pytest.raises(SystemExit) as info:
        gate("--runs", "2")
    assert info.value.code == 2
    assert gate.calls == []


def test_more_runs_are_allowed(gate):
    assert gate("--runs", "5") == 0
    assert gate.calls.count(()) == 5
