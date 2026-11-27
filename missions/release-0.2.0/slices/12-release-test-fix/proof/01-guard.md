---
slice: OPR.0.2.0.12
candidate_sha: c5d175aa6444e717a2ef6b013b2ab3606d16e627
artifact_type: guard
verdict: PASS
money_evidence: "builder: oracle exit 0 (615 passed, 10 skipped), ruff clean;
  3b/4/5 fail on a positive-price copy"
---

## Builder evidence (OPR.0.2.0.12, Start 95c5140)

### Task 1: baseline
`UV_OFFLINE=1 uv run --frozen pytest -q` before any test edit (HEAD 95c5140; its diff from eb18223 is
planning files only): exit 1, 6 failed, 607 passed, 10 skipped. The six failures are the six listed tests.

### Task 2: other repo-root reads of config/*.yaml and benchmarks/*.json in tests/ (not edited)
- tests/unit/test_context_packets.py:103: loads config/packet.yaml and asserts it equals PacketConfig(). An operator edit would fail it.
- tests/unit/test_cli.py:541 (_calibration_instance): copies cwd-relative config/triage.yaml into a tmp instance; the calibrate tests run on that copy.
- tests/unit/test_cli.py:560,565: hash config/triage.yaml before and after (checks it is untouched; value-independent).
- tests/unit/test_bench.py:16,28,37: benchmarks/baseline-v0.1.0.json, pinned by sha to 6c63702 (frozen release file).
- tests/live/test_golden_live.py:26,32,34: load_prices, get_budget_meter and config/triage.yaml from the repo (live only, skipped offline).
- tests/live/test_bench_triage_live.py:23 and tests/live/test_calibration_live.py:26: config/triage.yaml (live only).

### Task 3: per-file runs after the edits (`UV_OFFLINE=1 uv run --frozen pytest -q tests/unit/test_<f>.py`)
All exit 0: triage 29 passed 1 skipped; bench 8 passed; budget 34 passed; cli 66 passed; live_preflight 17 passed; live_harness 10 passed.
`...test_bench.py::test_triage_bench_on_a_seeded_instance_uses_the_snapshot` (unedited, the mock-scorer pin): 1 passed.

### Task 4: positive-price copy
The three helpers were changed in place from input/output 0.0 to 1.0 (sed), then:
`UV_OFFLINE=1 uv run --frozen pytest -q` on test_budget.py::test_placeholder_prices_load_as_unverified_zeros,
test_cli.py::test_validate_fails_placeholder_prices_under_dspy,
test_live_preflight.py::test_check_prices_fails_placeholder_prices: exit 1, 3 failed
(3b: (1.0, 1.0, ...) != (0.0, 0.0, ...); 4: validate printed WARN, no `FAIL config/prices.yaml`; 5: check_prices returned []).
The files were restored from copies; `sha256sum -c` OK for all three.

### Task 5: oracle, TJ's T0 and D1-D3 values in place
- `UV_OFFLINE=1 uv run --frozen pytest -q`: exit 0, 615 passed, 10 skipped, 1 warning (fork DeprecationWarning).
- `uv run --frozen ruff check .`: exit 0.
- `uv run --frozen ruff format --check .`: exit 0, 169 files already formatted.

### Test names
Req 1: test_defaults_dumped_to_yaml_load_equal_to_the_defaults, test_shipped_triage_yaml_is_valid.
Req 3: test_shipped_prices_load_and_cover_the_default_judge_models, test_placeholder_prices_load_as_unverified_zeros.
Req 4: test_validate_fails_placeholder_prices_under_dspy. Req 5: test_check_prices_fails_placeholder_prices.
