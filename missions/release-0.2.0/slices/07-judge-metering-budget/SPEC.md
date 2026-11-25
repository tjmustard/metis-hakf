---
id: OPR.0.2.0.7
slice: 07-judge-metering-budget
mission: release-0.2.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Meter every DSPy judge call in tokens and USD from a config price table, charge a strictly parsed process-wide budget for every started call (a ceiling when usage is missing), and refuse unpriced, unverified or over-cap calls before spend."
depends_on: [OPR.0.2.0.1]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: hakf_gates_judge
parent: null
hacf_touches: [src/hakf/gates/budget.py, src/hakf/gates/judge_dspy.py, src/hakf/gates/judge_config.py, src/hakf/defaults.py, src/hakf/cli.py, src/hakf/curate/bootstrap.py, config/prices.yaml, tests/unit/test_budget.py, tests/unit/test_judges.py, tests/unit/test_cli.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Judge metering and a fail-closed, process-wide budget

## Intent

Make every DSPy judge call cost what it cost. Fill `input_tokens`, `output_tokens` and `cost_usd`
from provider usage and a price table in config. Charge a process-wide meter for **every call that
reached the provider**: errors too, with a conservative ceiling when usage is missing. Refuse,
before any spend, calls that are over the cap, unpriced, or on unverified prices. No frozen protocol
changes.

Context the builder needs:
- **Authority:** mission `missions/release-0.2.0/SPEC.md` §5.0 R202, R203, R204, R214 (detail
  constants), R215, R216, R221; §5.4 "Cost" and "Budget"; US-206, US-207, US-208, US-211 (redaction
  half), US-219, US-226. TJ Q6 A ($5 default).
- **Ledger:** node `hakf_gates_judge`.
  - New: `src/hakf/gates/budget.py`, `config/prices.yaml`, `tests/unit/test_budget.py`.
  - Edited: `gates/judge_dspy.py`, `gates/judge_config.py`, `defaults.py` (`hakf_triage`;
    `JUDGE_PROVIDER_PREFIX`), `cli.py` (`hakf_surface`; validate, plus prices at the
    `build_ensemble` call sites) and `curate/bootstrap.py` (`hakf_bootstrap`; its `build_ensemble`
    call).
- **Code facts (read at resolve):**
  - `DspyJudge.evaluate` builds `dspy.LM(f"anthropic/{self.model}")` per call with no `cache` and
    no `max_tokens`, and returns zeros for tokens and cost.
  - Its `except Exception` turns any provider error into `JudgeError(kind="other", detail=f"{type}:
    {exc}")`.
  - `JudgeEnsemble` sums cost only over `JudgeVerdict`s, which is why the meter, not the ensemble,
    must see errored spend.
  - `build_ensemble(config, env)` is called from `cli.py:355` and `curate/bootstrap.py:237`.
  - `JudgeConfig` is `extra="forbid"`.
- **Facts unverified offline (R208):** dspy 3.5.0's `LM(cache=, max_tokens=)` and its usage path.
  Stubs pin what HAKF passes. The slice 9 preflight verifies it live. Say so in the report.

## 1. The Confidence Mandate

**Score: 9/10.** The metering arithmetic, the charging points and the refusal order are fully
specified and testable with a `sys.modules` dspy stub. Every call site of `build_ensemble` was found.
One point is held back for the unverified dspy usage API (R215), which the design absorbs: a missing
usage is charged at the ceiling and fails closed.

## Mini-requirements

1. **`gates/budget.py`:**
   - **Detail constants:** `DETAIL_BUDGET_EXCEEDED = "budget_exceeded"`, `DETAIL_USAGE_UNAVAILABLE
     = "usage_unavailable"`, `DETAIL_UNPRICED_MODEL = "unpriced_model"`, `DETAIL_UNVERIFIED_PRICE
     = "unverified_price"`.
   - **`PriceTable`:** `load_prices(root) -> PriceTable` reads `<root>/config/prices.yaml`. A
     missing file gives an empty table. `price(model) -> Price | None`, with
     `Price{input, output, source, as_of, unverified}`. An invalid file raises `PriceConfigError`.
   - **`BudgetMeter(cap_usd)`:**
     - `check() -> bool` (False when `spent >= cap`);
     - `charge(judge_id, model, in_tok, out_tok, usd, *, estimated, outcome)`;
     - `spent`;
     - `report() -> {cap_usd, spent_usd, calls, charges}`.
   - **The process singleton:** `get_budget_meter(root=None)` builds the meter once from
     `HAKF_LIVE_MAX_USD`, else `<root>/config/judges.yaml: budget_usd`, else 5.0.
     `reset_budget_meter()` is for tests.
   - **Strict parse (R204):** the cap must be a finite float > 0. `abc`, `nan`, `inf`, `0` and `-1`
     each raise `BudgetConfigError` at construction. Each case is tested.
   - **Cost:** `cost(price, in_tok, out_tok) = round((in_tok * input + out_tok * output) / 1e6, 6)`.
2. **`config/prices.yaml` (R221):**
   - shape `{currency: USD, unit: per_million_tokens, models: {...}}`;
   - one entry for each `defaults.py` judge model, `{input: 0.0, output: 0.0, source: null, as_of:
     null, unverified: true}`;
   - a header comment: "T0: TJ confirms these from Anthropic's published pricing; seats never fill
     them".
   - No price literal in `src/` (grep test).
3. **`JudgeConfig`** gains `max_tokens: int = 1024` (≥ 1) and `budget_usd: float | None = None`.
   `build_ensemble(config, env=None, *, prices=None, meter=None)` passes `prices`, `meter or
   get_budget_meter()`, and `max_tokens` to each `DspyJudge`. The mock backend ignores all three.
   The callers in `cli.py` and `bootstrap.py` pass `prices=load_prices(root)`.
4. **`DspyJudge.evaluate` order:**
   1. **Refusals with no charge and no provider call:**
      - the resolved model has no price → `JudgeError(kind="other", detail=DETAIL_UNPRICED_MODEL)`;
      - the price is `unverified` and `HAKF_ACCEPT_UNVERIFIED_PRICES` ≠ `"1"` →
        `DETAIL_UNVERIFIED_PRICE`;
      - `not meter.check()` → `DETAIL_BUDGET_EXCEEDED`.
   2. **The call:**
      - `lm = dspy.LM(JUDGE_PROVIDER_PREFIX + model, cache=False, max_tokens=max_tokens)`;
      - `with dspy.context(lm=lm, track_usage=True): out = predict(...)`;
      - `JUDGE_PROVIDER_PREFIX = "anthropic/"` lives in `defaults.py`.
   3. **Charge immediately after `predict` returns, before parsing.** The usage is
      `out.get_lm_usage()`, summed over entries: `prompt_tokens` (or `input_tokens`) and
      `completion_tokens` (or `output_tokens`).
      - Usage present → charge it (`estimated=False`).
      - Usage absent, empty or unreadable → charge the **ceiling**: `in = ceil(prompt_bytes / 2)`
        over the UTF-8 bytes of instructions + candidate + parent + findings, and `out =
        max_tokens`, with `estimated=True`. Return `JudgeError(detail=DETAIL_USAGE_UNAVAILABLE)`.
   4. **If `predict` raises:** charge the ceiling (`estimated=True`, `outcome` = the error kind),
      then return the `JudgeError` as today.
   5. **Parse** as today. A verdict records the metered tokens and `cost_usd`. A parse failure
      still has its charge in the meter (US-219).
5. **Redaction (R216):** every `detail` from `DspyJudge` passes through `redact(detail, env)`:
   - `sk-[A-Za-z0-9_-]{8,}` → `sk-***`;
   - any ≥ 8-character substring of the value of an env var whose name contains `KEY`, `TOKEN` or
     `SECRET` → `***`, comparing in memory;
   - then the result is truncated to 300 characters.
6. **`hakf validate`:**
   - `config/prices.yaml` schema → ok/FAIL;
   - with `backend: dspy`, each resolved judge model (env overrides included) with no price → FAIL,
     naming the models (US-207); each with an `unverified` price → WARN;
   - the mock backend → no price check.
7. **Tests** (`tests/unit/test_budget.py`, `tests/unit/test_judges.py`), with a stub `dspy` in
   `sys.modules` (Signature/InputField/OutputField/Predict/LM/context) that records LM kwargs and
   returns scripted outputs:
   - **US-206:** usage 1000/200 at prices 3/15 → `cost_usd == 0.006` on the verdict and in the meter.
   - **US-219:**
     - an unparseable verdict with usage → meter charged, `parse_failure`;
     - no usage → ceiling charged, `usage_unavailable`;
     - `predict` raising → ceiling charged;
     - none of them is ever 0.
   - **US-208:** cap 0.01 with each call costing 0.006 → the second call is allowed, and the third is
     `budget_exceeded` with no LM constructed. The ensemble verdict escalates.
   - **R203:** two `build_ensemble` calls share one meter (spent totals add).
   - **US-207:** unpriced and unverified refusals with no LM constructed; the env override
     `HAKF_ACCEPT_UNVERIFIED_PRICES=1` admits them.
   - **US-226:** the LM kwargs include `cache=False` and `max_tokens`; the context gets
     `track_usage=True`.
   - Redaction of a planted fake key in an exception message.
   - The strict cap parsing cases.
   - The validate FAIL/WARN/mock cases (CLI runner).

## 3. Implementation Plan (Task List)

- [ ] Task 1: the dspy stub fixture and the failing tests.
- [ ] Task 2: `gates/budget.py` (constants, prices, meter, singleton, strict parse, redact).
- [ ] Task 3: `config/prices.yaml`, and `JUDGE_PROVIDER_PREFIX` in `defaults.py`.
- [ ] Task 4: `judge_config.py` (fields, `build_ensemble` kwargs) and `judge_dspy.py` (the ordered
  flow above).
- [ ] Task 5: the call sites in `cli.py` and `bootstrap.py`, and `hakf validate`.
- [ ] Task 6: the oracle. Confirm that `tests/unit/test_protocols_frozen.py` passes (no
  `JudgeError`/`JudgeVerdict` change).

## 4. The Negative Space (Constraints)

- **DO NOT** add fields to `JudgeError` or `JudgeVerdict`, or widen `JudgeError.kind` (H6).
- **DO NOT** charge zero for a call that started, or skip charging on any error path.
- **DO NOT** write any price value other than the `0.0` + `unverified: true` placeholders. No
  price comes from memory (R221).
- **DO NOT** install dspy for tests, or import it at module import time.
- **DO NOT** read or print `ANTHROPIC_API_KEY` or any env value. Redaction compares in memory only.
- **DO NOT** hard-code the provider prefix or a model id outside `defaults.py`.

## Proof contract

- [ ] US-206's 0.006 arithmetic holds on the verdict and in the meter.
- [ ] Every started-call error path charges a non-zero amount (three tests).
- [ ] The cap refuses with no provider call. The meter is shared across ensembles. All five bad cap
  strings raise.
- [ ] Unpriced and unverified models are refused at run time, and validate FAILs/WARNs.
- [ ] The stub shows `cache=False`, `max_tokens` and `track_usage=True`.
- [ ] A planted secret is redacted from `detail`.
- [ ] The oracle exits 0, with the protocol snapshot green.

## Source material

- `missions/release-0.2.0/SPEC.md` §5.0 R202-R204, R214-R216, R221; §5.4
- `src/hakf/gates/judge_dspy.py`, `src/hakf/gates/judge_config.py`,
  `src/hakf/gates/judge.py:120-219`, `src/hakf/core/models.py:134-160`, `src/hakf/defaults.py`,
  `src/hakf/cli.py:162-196, 355`, `src/hakf/curate/bootstrap.py:237`

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 1 (the protocol snapshot guards `JudgeError`/`JudgeVerdict`).
- Slice 9 depends on it (the shadow judges, `cost.json` from `meter.report()`).
- Slice 10 (R201) may change only `JUDGE_PROVIDER_PREFIX` and the lock.
