---
id: OPR.0.2.0.9
slice: 09-live-harness
mission: release-0.2.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Build the TJ-run live harness: a shadow-mode golden rerun where mocks drive state and live models are recorded, a route diff, a pre-spend preflight, a guard-on live_offline marker, git-ignored candidate outputs and a secret scan, all tested offline."
depends_on: [OPR.0.2.0.5, OPR.0.2.0.6, OPR.0.2.0.7, OPR.0.2.0.8]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: hakf_live
parent: null
hacf_touches: ["src/hakf/live/**", "tests/unit/test_live_*.py", "tests/live/**", tests/conftest.py, tests/integration/conftest.py, tests/integration/world.py, pyproject.toml, ".gitignore", src/hakf/gates/judge_dspy.py, src/hakf/cli.py, tests/unit/test_judges.py, tests/unit/test_cli.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: The live harness: shadow-mode golden rerun, route diff, preflight and output guards

## Intent

Build everything TJ needs to run T3 and T4, and test all of it offline. The live golden rerun runs
in **shadow mode**: mock scorer and judges drive state through all 12 §5.9 steps, exactly as
offline, while the live scorer and judges see the same inputs and are recorded. The run therefore
always finishes and records every divergence (R205).

The harness also covers:
- a preflight that fails before spend;
- a `live_offline` marker that keeps the socket guard on;
- a `.gitignore` entry for candidate outputs;
- a secret scan of the outputs.

Context the builder needs:
- **Authority:** mission `missions/release-0.2.0/SPEC.md` §5.0 R205, R208, R209, R210, R212, R216,
  R217, R225 (call count), R226; §5.4 "Live layout", `route_diff.json`, "Live env"; US-210, US-211,
  US-221 to US-224.
- **Ledger:**
  - **New node `hakf_live`** (Module), depending on `hakf_triage`, `hakf_gates_judge` and
    `hakf_golden_slice`. It owns `src/hakf/live/**` and `tests/unit/test_live_*.py`.
  - Register it with `python3 .agents/scripts/hyper_ledger.py ensure-node` from this spec.
  - `tests/live/**`, `tests/conftest.py`, `pyproject.toml` and `.gitignore` stay with
    `hakf_scaffold`. `tests/integration/**` files stay with `hakf_golden_slice` (R212).
- **Code facts (read at resolve):**
  - `tests/conftest.py` lifts the socket guard for any `live` test under `HAKF_LIVE=1`, and skips
    `live` tests otherwise.
  - The markers are declared in `pyproject.toml` `[tool.pytest.ini_options] markers`.
  - `tests/integration/conftest.py` builds the golden `World`: `scorer: MockNLIScorer`, `curator()`
    builds `build_ensemble(load_config(root))`, plus `curate`, `approve` and `ingest`.
  - `tests/integration/test_golden_slice.py` runs §5.9 as ordered `test_step_*` functions that
    share a module `STATE`.
  - `bootstrap(..., ensemble=None)` accepts an injected ensemble.
  - The Curator's Stage B engine is `StageBTriageEngine(HybridNodeIndex(nodes), scorer, cfg)`.
  - `tests/candidate_outputs/` is **not** in `.gitignore`.
- **From earlier slices:**
  - slice 5: the adapter, `load_triage_config`, `model_revision`;
  - slice 6: `run_calibration`;
  - slice 7: `build_ensemble(..., prices, meter)`, `get_budget_meter`, `load_prices`, `redact`, the
    detail constants;
  - slice 8: `run_triage_bench`.

**Replan R230/R231 (`HACF-Replan-Of: OPR.0.2.0.7`).** The slice 07 audit (row
`qitem-20261125145922-cffe8479`, PASS, with findings) raised two points:
- **F-A:** with the `0.0` placeholder prices and `HAKF_ACCEPT_UNVERIFIED_PRICES=1`, every charge is
  $0, so the $5 cap never trips. That is live spend with no cap.
- **F-B:** the meter's charge rows use the key `cost_usd`, not `usd`.

This slice gains requirement 10 (a fail-closed refusal of non-positive prices) and the `cost_usd`
notes in requirement 6. Slice 07 is audited and unchanged as a spec. This slice edits its code
(`gates/judge_dspy.py`, node `hakf_gates_judge`) and `cli.py` (`hakf_surface`) for R230 only.

## 1. The Confidence Mandate

**Score: 9/10.**
- **Settled:** the shadow design needs no protocol change. `ShadowJudge` *is* a `Judge`, and the
  route diff uses two ordinary engines over one index. Every live path is exercised offline by
  substituting mocks (mock vs mock-with-table, `MockJudge` vs a scripted judge), so the harness logic
  is fully tested.
- **Held back:** the golden *replay* mechanism (requirement 5). It must reuse the golden step
  functions without copying their logic. If calling them outside pytest needs a small refactor of
  `tests/integration/conftest.py`, the constraint is that no golden assertion changes.

## Mini-requirements

1. **Markers and guard (R209, US-222):**
   - `pyproject.toml` declares `live_offline: live inputs, no network; socket guard stays on`.
   - In `tests/conftest.py`:
     - both `live` and `live_offline` skip unless `HAKF_LIVE=1`;
     - the guard is lifted **only** for `live`;
     - `live_offline` tests run with the guard on.
   - Test: a `live_offline` test body that opens a socket under `HAKF_LIVE=1` raises
     `NetworkBlocked`. Use `pytester`, or a subprocess with the env set.
2. **`tests/live/conftest.py`:**
   - **The `run_dir` fixture** (session-scoped, R226): `tests/candidate_outputs/v0.2.0/<run_id>/`,
     where `run_id` = UTC `YYYYMMDDTHHMMSSZ-<6 hex>`.
   - **At live-test start** (fail, not skip, under `HAKF_LIVE=1`; US-223), these must hold:
     - `HF_HUB_OFFLINE == "1"` and `TRANSFORMERS_OFFLINE == "1"`;
     - each required input is present;
     - every `HAKF_NLI_DEV` path resolves **outside** the repository root (R210).
   - **`run.json`** is written at session end with the §5.4 fields and `mode: "shadow"`.
3. **`.gitignore` (R210, US-221):** add `tests/candidate_outputs/`. A test runs `git check-ignore
   -q tests/candidate_outputs/x` and asserts exit 0. It skips when `git` is absent.
4. **`src/hakf/live/`:**
   - **`shadow.py`:**
     - `ShadowSink` collects records;
     - `ShadowJudge(primary, shadow, sink, step_ref)` implements `Judge`: it evaluates both, records
       `{step, judge_id, node_ref, primary: verdict|error, shadow: verdict|error}` (each outcome
       via `model_dump`, and `detail` through `redact`), and returns the primary's outcome
       unchanged.
   - **`route_diff.py`:**
     - `diff_routes(nodes, texts, mock_scorer, live_scorer, mock_cfg, live_cfg, step) -> list[dict]`
       builds **one** `HybridNodeIndex(nodes)` and two engines;
     - for each claim from `decompose(text)`, it takes candidates once from the index and routes
       with both engines on those candidates;
     - rows are `{step, claim_hash: pair_key(claim, ""), mock_route, live_route, mock_matched_ref,
       live_matched_ref, mock_probs, live_probs, diverged}`.
   - **`preflight.py`** (R208, US-224):
     - `check_cross_encoder() -> list[str]`: the missing kwargs among `token`,
       `local_files_only`, `revision`, `trust_remote_code`, `device` and `max_length` in
       `inspect.signature(CrossEncoder.__init__)`. Accept `**kwargs` only if the docs say they are
       forwarded; otherwise flag it.
     - `check_dspy() -> list[str]`: `LM` accepts `cache` and `max_tokens`, and a usage path exists
       (`Prediction.get_lm_usage` or a `track_usage` setting).
     - Both raise nothing and return mismatches.
   - **`outputs.py`:**
     - `write_json(run_dir, name, obj)` (sorted keys);
     - `scan_for_secrets(run_dir, env) -> list[str]` returns **file names only**: it checks for any
       ≥ 8-character substring of env values whose names contain `KEY`, `TOKEN` or `SECRET`,
       comparing in memory and never printing a value (US-211);
     - `inside_repo(path) -> bool`.
5. **The golden replay (R205):** `hakf.live` needs no test-only code. The replay lives in the live
   test and a helper it imports:
   - **Reuse, don't copy:** it calls the §5.9 step functions of
     `tests/integration/test_golden_slice.py` in order, on a `World` whose scorer is the mock and
     whose ensemble (curator and bootstrap) is `ShadowJudge`-wrapped. If `World` or the `golden`
     fixture cannot be built outside pytest, factor the construction into an importable helper in
     `tests/integration/conftest.py` (or `tests/integration/world.py`, registered on
     `hakf_golden_slice`). Add an `ensemble`/`scorer_shadow` hook. Change no assertion.
   - **Stage B shadowing:** before each `World.curate` call (wrap the method), call `diff_routes` on
     the items' texts with the current snapshot's nodes.
   - **Step 11:** NLI is shadowed, but the ensemble is the plain mock with no live judge (D-206).
   - **All 12 steps run**, and the golden assertions still hold, because mocks drive state.
6. **`tests/live/test_golden_live.py`** (`@pytest.mark.live`, T4):
   - preflight both (fail on any mismatch, before any model call);
   - the live scorer is the adapter for `nli.model`, and the live judges are
     `build_ensemble(JudgeConfig(backend="dspy", judges=defaults), prices=load_prices(<repo>),
     meter=get_budget_meter())`;
   - the replay writes `route_diff.json`, `verdicts.json` (the shadow records), `cost.json`
     (`meter.report()`) and `run.json`;
   - **R231, `cost.json`:** the charge rows are as audited in slice 7:
     `{judge_id, model, input_tokens, output_tokens, cost_usd, estimated, outcome}`. Read
     `cost_usd`, never `usd`. A parse failure is charged with `outcome: "ok"` (the provider call
     succeeded), while its `JudgeError.kind` in `verdicts.json` is `parse_failure`. Do not expect a
     `parse_failure` outcome in `cost.json`; join on judge and call order if needed;
   - **assertions (structure only):**
     - every shadow judge record is a verdict or an error;
     - `spent_usd <= cap + max one-call ceiling`;
     - every charge is > 0;
     - the secret scan is empty.
   - **DO NOT** assert route equality.
7. **`tests/live/test_calibration_live.py`** (`@pytest.mark.live_offline`, T3):
   - preflight the cross-encoder;
   - for each model in `nli.models`, `run_calibration` over the `HAKF_NLI_DEV` files writes
     `calibration/<model-slug>/report.{json,md}`;
   - assert the report has its fields and `n_eval > 0`;
   - do **not** assert suspect = false (that is TJ's T5 review).
8. **`tests/live/test_bench_triage_live.py`** (`@pytest.mark.live_offline`, T3):
   `run_triage_bench` with the cross-encoder on `examples/reaction-screening` (a copy) writes
   `bench_triage.json`.
9. **The offline harness tests** (`tests/unit/test_live_*.py`, plain `pytest`):
   - `diff_routes`: mock vs mock-with-table that forces one divergence → one `diverged: true` row.
   - `ShadowJudge` returns the primary's outcome, records the shadow's, and redacts.
   - Preflight against stub modules: a stub with all kwargs → `[]`; a stub missing `token` →
     names it.
   - `scan_for_secrets` finds a planted fake value and returns only file names. Its message never
     contains the value.
   - `inside_repo`.
   - **The full shadow replay offline** (mock vs mock-with-table and `MockJudge` vs scripted judges,
     outputs to `tmp_path`):
     - all 12 steps complete;
     - `route_diff.json` has rows for every Stage B point;
     - no shadow judge record has step 11;
     - the test **records the number of shadow judge calls** (printed and asserted stable). The
       runbook (slice 11) uses it for T4's call and spend estimate (R225).
10. **R230, a non-positive price is no price (fail closed, before spend):**
    - **`DspyJudge.evaluate`:** right after the price lookup, a price whose `input <= 0` or
      `output <= 0` returns `JudgeError(kind="other", detail=DETAIL_UNPRICED_MODEL)`, with no
      charge and no provider call. This holds **whatever** `HAKF_ACCEPT_UNVERIFIED_PRICES` says.
      That override now only waives the missing `source`/`as_of` on a price TJ entered; it can no
      longer admit a placeholder.
    - **Usage clamp:** provider usage with a negative token count is treated as unavailable, so
      the ceiling is charged with `estimated=True` (the audit's minor note).
    - **`hakf validate`:** with `backend: dspy`, a resolved judge model whose price is
      non-positive → FAIL, naming the model (the same message family as unpriced).
    - **Live preflight:** `preflight.check_prices(prices, models) -> list[str]` names every
      resolved judge model that is missing, non-positive, or unverified without the override.
      `test_golden_live.py` calls it before any model call and fails on a non-empty result.
    - **Tests** (`tests/unit/test_judges.py`, `tests/unit/test_cli.py`,
      `tests/unit/test_live_preflight.py`):
      - `0.0`/`0.0` prices with the override set → refused, the meter untouched, no LM
        constructed;
      - a negative output price → refused;
      - negative usage → ceiling charged;
      - validate FAILs on the shipped placeholder `config/prices.yaml` under `backend: dspy`;
      - `check_prices` cases.

## 3. Implementation Plan (Task List)

- [x] Task 1: the markers, the guard change and its test; `.gitignore` and its check test.
- [x] Task 2: `src/hakf/live/` (`shadow`, `route_diff`, `preflight`, `outputs`) with unit tests.
- [x] Task 3: the golden replay helper (with the minimal `World` hook, if needed) and the offline
  full-replay test.
- [x] Task 4: `tests/live/conftest.py` and the three live tests. Confirm they **skip** under plain
  `pytest` and **fail** (not skip) under `HAKF_LIVE=1` with no inputs. Show this by running with
  `HAKF_LIVE=1` and no inputs, never with real inputs.
- [x] Task 4b (R230): the non-positive-price refusal, the usage clamp, the validate FAIL and
  `check_prices`, with failing-first tests. Then confirm `tests/unit/test_protocols_frozen.py`
  still passes.
- [x] Task 5: register `hakf_live` in the ledger, then run the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** run any live test with real inputs, keys or weights. Never set `ANTHROPIC_API_KEY`.
- **DO NOT** read or write `tests/candidate_outputs/` except through the `HAKF_LIVE=1` no-input
  failure check (which must fail before writing). Offline tests write only to `tmp_path`.
- **DO NOT** change any assertion in `tests/integration/test_golden_slice.py`.
- **DO NOT** assert mock-vs-live route equality anywhere.
- **DO NOT** lift the socket guard for `live_offline` tests.
- **DO NOT** add a protocol method. `ShadowJudge` implements the existing `Judge`.
- **DO NOT** write env values, keys or dataset text to any output.
- **DO NOT** let any env var or flag admit a zero or negative price (R230). Do not change the
  `0.0` placeholders in `config/prices.yaml`: real prices are TJ's at T0.
- **DO NOT** change `JudgeError`/`JudgeVerdict` or add a new `detail` value. A non-positive price
  reuses `unpriced_model`.

## Proof contract

- [ ] `live_offline` keeps the guard on under `HAKF_LIVE=1` (test). `git check-ignore` covers
  candidate outputs (test).
- [ ] The offline full shadow replay completes all 12 steps, with route-diff rows and no step-11
  judge records. The shadow judge call count is recorded in the report.
- [ ] The preflight stubs pass and fail as specified. The secret scan finds a planted value without
  printing it.
- [ ] Under plain `pytest` the three live tests skip. Under `HAKF_LIVE=1` with no inputs they fail
  with named reasons.
- [ ] R230: a zero or negative price is refused before spend even with
  `HAKF_ACCEPT_UNVERIFIED_PRICES=1`; validate FAILs on the placeholders; `check_prices` gates the
  live golden test; negative usage charges the ceiling (tests).
- [ ] Node `hakf_live` is registered. The oracle exits 0, and the golden assertions are unchanged
  (`git diff` of `test_golden_slice.py` shows no assertion edits).

## Source material

- `missions/release-0.2.0/SPEC.md` §5.0 R205, R208-R210, R212, R216, R217, R226, R230, R231; §5.4
- The slice 07 audit: row `qitem-20261125145922-cffe8479`; `src/hakf/gates/budget.py`
  (`charge`, `report`), `src/hakf/gates/judge_dspy.py` (`evaluate`)
- `tests/conftest.py`, `tests/integration/conftest.py`, `tests/integration/test_golden_slice.py`,
  `pyproject.toml:56-58`, `.gitignore`, `src/hakf/curate/curator.py:212`,
  `src/hakf/curate/bootstrap.py:237`
- `missions/release-0.1.0/SPEC.md` §5.9 (the 12 steps)

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slices 5, 6, 7 and 8 (adapter, `run_calibration`, metering/budget, triage bench).
- Slice 11 depends on it (the runbook cites the recorded call count).
