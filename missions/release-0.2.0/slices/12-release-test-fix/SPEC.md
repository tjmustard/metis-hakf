---
id: OPR.0.2.0.12
slice: 12-release-test-fix
mission: release-0.2.0
status: active
stage: wip
verified: "2026-11-26 against scaffold (hyper_scope slice create)"
created: "2026-11-26"
intent: "Make the offline suite green after the v0.2.0 runbook is followed: placeholder and default tests use constructed copies, shipped-file tests check validity only, and test_inside_repo does not assume the checkout directory name, with no src change and no behaviour unpinned."
depends_on: [OPR.0.2.0.11]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: hakf_scaffold
parent: null
hacf_touches: [tests/unit/test_triage.py, tests/unit/test_bench.py, tests/unit/test_budget.py, tests/unit/test_cli.py, tests/unit/test_live_preflight.py, tests/unit/test_live_harness.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: v0.2.0 release test fix: tests stop pinning operator-edited repo state

## Intent

Make the offline suite green after TJ follows the v0.2.0 runbook (T0 prices, T5 calibration and
baseline), without weakening any behaviour it pins. Test-only: no `src/` change.

Context the builder needs:
- **Authority:** mission `missions/release-0.2.0/SPEC.md` §5.0 **R233** (this slice), R230 (a `0.0`
  price is always refused), §3 "TJ-run steps" T0 and T5.
- **Ledger:** node `hakf_scaffold`. The test files are registered on `hakf_triage`
  (`test_triage.py`), `hakf_gates_judge` (`test_budget.py`), `hakf_surface` (`test_bench.py`,
  `test_cli.py`) and `hakf_live` (`tests/unit/test_live_*.py`). No ledger mapping changes.
- **The state the suite must pass on** (this worktree, `feature/hakf-v0.2.0`):
  - `config/prices.yaml`: TJ's real positive prices (T0, `f886b07`), `unverified: false`;
  - `config/judges.yaml`: backend `dspy` (T0, `f886b07`);
  - `config/triage.yaml`: calibrated temperatures, pinned revisions, `calibrated` blocks (T5,
    `eb18223`);
  - `benchmarks/baseline-v0.2.0.json`: `triage.scorer == "cross-encoder"` (T5, `eb18223`).
- **Baseline:** at `eb18223`, `UV_OFFLINE=1 uv run --frozen pytest -q` gives 6 failed, 607 passed,
  10 skipped. The six are listed in the mini-requirements.

## 1. The Confidence Mandate

**Score: 9/10.** Six named tests, each with its replacement stated below, all inside the test tree.
The point held back: a repo-root operator file can also be read by a test not on this list, which
fails only on some future operator value. The builder greps `tests/` for other reads of
`config/*.yaml` and `benchmarks/*.json` from the repo root and reports each one. The builder changes
only the six listed tests; any other hit is a note in the proof, not an edit.

## Mini-requirements

General rule (R233):
- A test of placeholder or default behaviour builds its own placeholder or default copy in
  `tmp_path`, or in memory. It never reads the repo-root `config/*.yaml` or `benchmarks/*.json`
  for that.
- A test of a shipped file checks validity only: the file loads, validates, and has its required
  sections or models. It does not assert operator-entered values.

1. **`tests/unit/test_triage.py::test_config_yaml_matches_defaults`** is replaced by:
   - (a) a YAML dumped from `TRIAGE_DEFAULTS` into `tmp_path` loads equal to
     `load_triage_config(None)`, and `load_triage_config(None).k == TRIAGE_DEFAULTS["retrieval"]["k"]`
     (the round trip and the `k` default stay pinned);
   - (b) the repo-root `config/triage.yaml` loads through `load_triage_config` without error, and
     its per-model entries name the same model ids as `TRIAGE_DEFAULTS`, each with a `label_order`.
     No temperature, revision or `calibrated` value is asserted.
2. **`tests/unit/test_bench.py::test_the_committed_v020_baseline_has_the_three_sections`** keeps
   `baseline_for == "v0.2.0"`, the three sections and `triage.nodes > 0`. It drops
   `triage.scorer == "mock"` for: the scorer is a non-empty string. The mock scorer's bench output
   stays pinned by the existing test at `test_bench.py:71` (`record["scorer"] == "mock"` on a run
   in `tmp_path`); the builder confirms that test still passes and does not edit it.
3. **`tests/unit/test_budget.py::test_packaged_prices_are_unverified_zero_placeholders`** is split
   (the builder names both tests):
   - (a) the repo-root `config/prices.yaml` loads through `load_prices`, and
     `table.models() == sorted(d["model"] for d in JUDGE_DEFAULTS)`;
   - (b) a placeholder `prices.yaml` written to `tmp_path` (each `JUDGE_DEFAULTS` model at
     `{input: 0.0, output: 0.0, source: null, as_of: null, unverified: true}`) loads as exactly
     `(0.0, 0.0, None, None, True)` per model.
   - The `startswith("# T0: TJ confirms")` header assertion is dropped and not replaced (R233: T0
     overwrites it by design).
4. **`tests/unit/test_cli.py::test_validate_fails_the_shipped_placeholder_prices_under_dspy`** writes
   the same constructed placeholder `prices.yaml` into `tmp_path/config/` instead of copying the
   repo-root file. Both assertions stay (`FAIL config/prices.yaml` and the first
   `JUDGE_DEFAULTS` model in the output). The test is renamed to say "placeholder", not "shipped".
5. **`tests/unit/test_live_preflight.py::test_check_prices_fails_the_shipped_placeholders`** loads
   the constructed placeholder file from `tmp_path` through `load_prices`, and asserts
   `check_prices(table, table.models(), OVERRIDE)` is non-empty with every entry containing
   `non-positive` (R230 under the override). The test is renamed to say "placeholder".
6. **`tests/unit/test_live_harness.py::test_inside_repo`**: the last assertion uses
   `REPO / ".." / REPO.name / "tests"` in place of the literal `"hakf"`. The other four assertions
   are unchanged.

The placeholder YAML may be one small module-level helper in each file that needs it. No new shared
module and no `conftest.py` change.

## 3. Implementation Plan (Task List)

- [x] Task 1: run the oracle at `eb18223` and record the 6 failures (the baseline above).
- [x] Task 2: grep `tests/` for other repo-root reads of `config/*.yaml` and `benchmarks/*.json`;
  record the hits in the proof.
- [x] Task 3: requirements 1-6, one test file at a time, running that file after each.
- [x] Task 4: show that each constructed-placeholder test still detects what it pinned. Revert the
  placeholder to a positive price in a scratch run and see requirements 3b, 4 and 5 fail; then
  restore. Record the commands and results in the proof.
- [x] Task 5: the oracle, fully green in this worktree with TJ's T0 and D1-D3 values in place.

## 4. The Negative Space (Constraints)

- **DO NOT** edit `src/`, `config/`, `benchmarks/`, `HAKF_Living_Master_Plan.md`, `README.md` or any
  file outside the six test files. The stale header comment of `config/triage.yaml` ("Mirrors
  hakf.defaults.TRIAGE_DEFAULTS") is a note to the lead, not an edit.
- **DO NOT** assert TJ's live values (prices, temperatures, revisions, scorer name).
- **DO NOT** mark, skip or xfail any of the six tests.
- **DO NOT** weaken the R230 refusal: a `0.0` price fails `hakf validate` and `check_prices`, under
  the override, on the constructed copy.
- **DO NOT** use the network, or read `tests/candidate_outputs/`.
- **DO NOT** hand-edit `spec/compiled/architecture.yml`.

## Proof contract

- [ ] The six tests pass in this worktree at TJ's T0 and D1-D3 values.
- [ ] Requirements 3b, 4 and 5 fail on a positive-price copy (Task 4, recorded).
- [ ] The other repo-root reads in `tests/` are listed (Task 2), with no edit.
- [ ] `git diff --stat` names only the six test files, plus this slice's own PROOF/PROGRESS.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.2.0/SPEC.md` §5.0 R230, R233; §3
- `tests/unit/test_triage.py`, `test_bench.py`, `test_budget.py`, `test_cli.py`,
  `test_live_preflight.py`, `test_live_harness.py`
- `src/hakf/defaults.py` (`TRIAGE_DEFAULTS`, `JUDGE_DEFAULTS`), `src/hakf/gates/budget.py`
  (`load_prices`), `src/hakf/live/preflight.py` (`check_prices`), `src/hakf/live/outputs.py`
  (`inside_repo`): read only

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 11 (audited). This slice runs after TJ's T0 (`f886b07`) and T5 (`eb18223`) commits.
