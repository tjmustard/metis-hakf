---
id: OPR.0.2.0
mission: release-0.2.0
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope mission create)"
created: "2026-11-25"
intent: "Build HAKF (Metis) v0.2.0: real NLI scorers and live judges behind the protocols frozen at v0.1.0, with a temperature-calibration harness, judge cost metering, a triage benchmark and the v0.1.0 audit follow-ups, all buildable and testable offline, plus TJ-run live steps whose outputs land in tests/candidate_outputs/."
depends_on: []
hacf_schema: 1
hacf_type: SuperPRD
hacf_status: compiled
node_id: null
lore_refs: [ADR-0002, ADR-0005, ADR-0006, ADR-0007, STORY-0001, STORY-0002]
hacf_source: {draft: spec/active/Draft_PRD.md}
---

# SuperPRD: HAKF (Metis) v0.2.0 — Real Models, Calibrated (Stage 0 completion)

## Intent

Build HAKF (Metis) v0.2.0: real NLI scorers and live judges behind the protocols frozen at v0.1.0,
with a temperature-calibration harness, metered and capped judge spend, a Stage B triage benchmark
and the v0.1.0 audit follow-ups. All of it is buildable and testable offline. TJ-run live steps write
their outputs to `tests/candidate_outputs/` for TJ alone to review and promote.

- **Base:** `6c63702` (tip of `feature/hakf-v0.1.0`; the same tree as the pre-rewrite `f82eb52`).
  v0.1.0 is merged to `main` (`73fac65`), tagged `v0.1.0` and pushed. Any "f82eb52" or "push held"
  in the archived Draft is stale.
- **Branch:** `feature/hakf-v0.2.0`. Only the lead pushes.
- **Inputs:** the Draft PRD (spec-architect) and the RedTeam report (spec-red-team, 31 findings).
  Copies are at `~/.hacf/metis-hakf-hacf/drafts/release-0.2.0/`. §5.0 disposes of every finding.

## 1. Introduction & Goals

### Problem
v0.1.0 proved the knowledge-factory loop with mock scorers and mock judges. Its accepted risk R-1
says what that does not prove: mocks pass where real models may fail. The code at `6c63702` has
four gaps:
1. **NLI is uncalibrated.** `CrossEncoderNLIScorer` (`src/hakf/curate/nli.py`) has never loaded
   real weights. `nli.temperature` is the placeholder `1.0`. The thresholds were set against mock
   logits.
2. **Judge spend is unmetered.** `DspyJudge.evaluate` returns `input_tokens=0, output_tokens=0,
   cost_usd=0.0`. There is no price table and no cap.
3. **Nothing benchmarks the model-bound stage.** `hakf bench packet` times packet assembly and
   Stage A, which call no model. Stage B triage is the model-bound cost.
4. **The v0.1.0 audits deferred follow-ups.** Two are latent correctness gaps in trust and approval.

Two further facts are known now (red team):
- **The red team's RT-201 said the `[judge]` extra cannot reach Anthropic as locked.** TJ chose A (a
  lock-change slice). Slice 10's first build then showed that the premise is false: dspy 3.5.0 routes
  `anthropic/` natively. No lock change is needed (R232).
- **Two library facts can only be checked on TJ's machine** (RT-208): the `CrossEncoder` constructor
  kwargs in sentence-transformers, and the dspy usage API. The live preflight (R208) checks both
  before any spend.

### Solution overview (v0.2.0)
- **Overnight slices** (no network, weights or credentials; every test offline under plain
  `pytest`): §3.
- **TJ-run steps T0-T5** in TJ's environment, with TJ's credentials. Their outputs go to
  `tests/candidate_outputs/v0.2.0/<run_id>/`. TJ alone applies T\*, promotes the live baseline and
  triages divergences.

### Audience
- **TJ:** Canon Steward and the only operator of the live run.
- **The build seats:** every slice is testable with mocks and `sys.modules` stubs.

## 2. Confidence Mandate

**Score: 9/10.**
- **Settled:** each design point rests on code read at `6c63702`. TJ's v0.2.0 Q1-Q7 are binding.
  All 31 red-team findings have a decision in §5.0.
- **Open:** nothing. TJ answered R201 with A (row `qitem-20261125152416-0aafef068fc23309`). R232
  then found that no lock change is needed; slice 10 pins the native route. T4 stays on the tag gate.
- **Held back from 10:** two library facts (RT-208) stay unverified until TJ's live preflight:
  - `CrossEncoder.__init__` taking `token`, `local_files_only`, `revision`, `trust_remote_code`,
    `device` and `max_length`;
  - dspy 3.5.0's usage path (`track_usage` / `Prediction.get_lm_usage()`).

  The slices pin what HAKF *passes* with stub tests. The preflight fails loudly on a mismatch before
  any spend. Each slice report must state that these facts are unverified.

### Decisions log (TJ, binding)
- **v0.2.0 questions:** question row `qitem-20261125101756-c8ae8ea7bcb6ca77`; answers row
  `qitem-20261125135038-a95c7e9aebc834fb`, relayed by `advisor-lead@kernel`.

| # | TJ's answer (quoted) |
|---|---|
| Q1 | "Q1 B (NOT the recommendation): MultiNLI dev_mismatched PLUS SNLI dev (CC BY-SA 4.0). Both are run-time downloads, never committed or redistributed; only aggregates are written." |
| Q2 | "Q2 A: base and large on the locked CPU torch; ONNX and GPU move to v0.5.0." |
| Q3 | "Q3 A: the CLI default --scorer is mock; cross-encoder is opt-in." |
| Q4 | "Q4 A: accept libgfortran/libquadmath as named bundled-runtime notes, pinned by a test." |
| Q5 | "Q5 B: TJ reviews the 138 pending allowlist entries before the v0.8.0 RC, as a release gate." |
| Q6 | "Q6 A: HAKF_LIVE_MAX_USD defaults to 5." |
| Q7 | "Q7 A: the model-backed NodeSynthesizer is deferred to v0.4.0." |
| R201 | "Q1 A, the recommendation": "Add one lock-change slice to v0.2.0, with a one-time network grant for that slice only … preferring dspy[anthropic] over litellm … The licence test must pass, with new entries marked 'pending TJ review' … Stop with no lock change if any package fails. T4 stays on the v0.2.0 tag gate. Never read or print API keys; the live run uses TJ's environment." (question `qitem-20261125140221-1b36ff60258b443f`; answer row `qitem-20261125152416-0aafef068fc23309`, relayed by `advisor-lead@kernel`) |

- **Standing grant:** TJ (row `qitem-20261125064146-ef661a0b594c54e2`): "Start and continue work on
  metis and eta. They can work through the night. Pushing when ready to."
- **v0.1.0 decisions still bind:** TJ's v0.1.0 Q1-Q8 (CPU-only torch, `[hnx]` only for hypernetx,
  MPL-2.0 only unmodified, and the rest).

## 3. Scope

### In scope: overnight slices (execution order; every test offline)
| # | Slice | Node | What |
|---|---|---|---|
| 1 | `01-protocol-freeze` | `hakf_core_models` | A snapshot test of every frozen protocol signature and the `JudgeError`/`JudgeVerdict` schemas, taken at the v0.1.0 tree before anything else changes (R214) |
| 2 | `02-flag-attribution-templates` | `hakf_gates_trust` | F1: any flag with `node_refs` blocks (one predicate in `queue/resolutions.py`). F4: `min_provenance_refs >= 1` (R211, US-212, US-216) |
| 3 | `03-discard-carry-forward` | `hakf_curator` | F2: carried-bundle dedupe under a curate sidecar lock. F3: the human-only `hakf discard`; no seed lockout (R206, R207, R228) |
| 4 | `04-bundled-runtime-licence` | `hakf_scaffold` | F5: per-version `bundled_runtime` notes on the numpy/scipy allowlist entries, pinned by a licence-test case (R213) |
| 5 | `05-nli-config-adapter` | `hakf_triage` | Per-model NLI config, the hardened adapter (`token=False`, `local_files_only`, `revision`, `trust_remote_code=False`), mock CLI default (R218, R219, R225) |
| 6 | `06-calibration-harness` | `hakf_triage` | `hakf calibrate nli`: a numpy T\* fit, ECE, label-order check, a proposed patch, never writes config (R220, R223) |
| 7 | `07-judge-metering-budget` | `hakf_gates_judge` | `config/prices.yaml`, metering from provider usage, a process-wide `BudgetMeter` that charges every provider call, unpriced/unverified refusal, redaction (R202-R204, R215, R216, R221) |
| 8 | `08-bench-triage` | `hakf_surface` | `hakf bench triage` and `benchmarks/baseline-v0.2.0.json`; v0.1.0 baseline byte-identical (R224); `hakf curate` honours `config/triage.yaml` (R229) |
| 9 | `09-live-harness` | `hakf_live` (new) | The shadow-mode live harness, route diff, live preflight, `live_offline` marker, `.gitignore`, secret scan (R205, R208-R210, R217, R226); non-positive prices refused before spend (R230) |
| 10 | `10-judge-provider-lock` | `hakf_scaffold` | **No lock change** (R232): record that dspy 3.5.0 reaches Anthropic natively, pin that route in the live preflight (`check_dspy`), and raise the `[judge]` floor to `dspy>=3.5.0` if the lock diff is one specifier line |
| 11 | `11-docs` | `hakf_scaffold` | The README authority list, the live-run runbook with cost/time estimates, the CHANGELOG |
| 12 | `12-release-test-fix` | `hakf_scaffold` | Test-only (R233): placeholder/default tests use constructed copies; shipped-file tests check validity; `test_inside_repo` does not assume the directory name |

### TJ-run steps (no seat runs or promotes these)
Every output goes to `tests/candidate_outputs/v0.2.0/<run_id>/`. The runbook (slice 11) carries the
exact commands.

| Step | What | Gates |
|---|---|---|
| **T0** | TJ enters real, positive input/output prices for the three judge models in `config/prices.yaml` before any live run. TJ either sets `source` and `as_of` and clears `unverified`, or leaves `unverified: true` and runs T4 with `HAKF_ACCEPT_UNVERIFIED_PRICES=1`, which only waives the citation. The `0.0` placeholders are refused before spend whatever TJ sets (R221, R230) | v0.2.0 tag (as part of T4) |
| **T1** | `hf download dleemiller/ModernCE-base-nli` and `…-large-nli` into TJ's HF cache (optionally `--revision <sha>`) | v0.2.0 tag |
| **T2** | TJ obtains MNLI `multinli_1.0_dev_mismatched.jsonl` and SNLI `snli_1.0_dev.jsonl` at paths **outside the repository** (TJ, Q1 B) | v0.2.0 tag |
| **T3** | `HAKF_LIVE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HAKF_NLI_DEV=<mnli>:<snli> UV_OFFLINE=1 uv run --frozen --extra triage pytest -m live_offline tests/live/` runs the live calibration (both models) and the live triage bench, with the socket guard on | v0.2.0 tag |
| **T4** | `HAKF_LIVE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 ANTHROPIC_API_KEY=… uv run --frozen --extra triage --extra judge pytest tests/live/test_golden_live.py` runs the shadow-mode live golden rerun | v0.2.0 tag (TJ, R201 A) |
| **T5** | TJ reviews the outputs, applies T\* (and `revision`) to `config/triage.yaml` from the proposed patch, promotes the live triage baseline into `benchmarks/`, and triages each route divergence in the plan's Change Log (MP-2 format) | v0.2.0 tag |

**What closes what:**
- **Mission close:** slices 1-12 audited (slice 12 added by R233; the close is re-run at the release step). No
  TJ-run step gates the mission close.
- **The v0.2.0 tag:** waits for T0-T5 (T4 stays on the gate: TJ, R201 A). The lead holds it.

### Out of scope (v0.2.0), each landed in a named version
- **v0.5.0:** ONNX and GPU runtimes (TJ, Q2 A); in-domain T\*; retuning the routing thresholds from
  the v0.2.0 divergences.
- **v0.4.0:** the model-backed `NodeSynthesizer` (TJ, Q7 A); a real `Embedder`; multi-paragraph
  chunks.
- **v0.3.0:** the connector `domain` key.
- **v0.8.0 gate:** TJ's review of the allowlist entries pending review (TJ, Q5 B).
- **Not v0.2.0 work:** the `.git/info/exclude` entries (the lead's housekeeping); the trailer rewrite
  (done).

## 4. User Stories (Atomic)

The Draft's US-201..US-217 stand, amended where §5.0 says so. US-218..US-226 are new.

| ID | User Story | Acceptance Criteria | Slice |
|---|---|---|---|
| US-201 | T\* fitted on both dev sets (TJ, Q1 B) | `hakf calibrate nli` fits one T\* on the union of the fit halves, with pooled and `per_dev` figures (fields in §5.4). Synthetic T=2.0 logits, n=5000, seed 0: T\* within 0.1 of 2.0 and `ece_after < ece_before` | 6 |
| US-202 | Calibration proposes, never writes | `config/triage.yaml` is byte-identical after a run. `report.json` has `proposed_patch` unless suspect | 6 |
| US-203 | A wrong `label_order` caught (R220) | All 6 permutations are scored. Suspect when the configured order trails the best permutation by ≥ 0.05 accuracy. Then exit 3, no `proposed_patch`, `t_star_valid: false` | 6 |
| US-204 | NLI model chosen in config (R218) | `nli.model` selects an entry. A missing entry fails `hakf validate`. The v0.1.0 shape still loads. Both shapes in one file is a validation error. `defaults.py` equals `config/triage.yaml` | 5 |
| US-205 | No HF token read, no silent download | Stub test: the adapter passes `token=False`, `local_files_only=True`, `trust_remote_code=False`, `device`, `revision`, `max_length`. A grep test finds no `huggingface/token`, `HF_TOKEN`, `.cache/huggingface`, `hf_hub_download`, `snapshot_download` or `load_dataset` in `src/` | 5 |
| US-206 | Judge spend metered | A stub dspy reporting 1000/200 tokens at 3/15 USD/Mtok gives `cost_usd == 0.006`, and the meter is charged 0.006 | 7 |
| US-207 | Unpriced model refused | `hakf validate` with `backend: dspy` fails, naming each unpriced judge model. At run time `DspyJudge` returns `JudgeError(kind="other", detail="unpriced_model")` with no provider call (R204) | 7 |
| US-208 | Hard spend cap (TJ, Q6 A) | With metered spend ≥ cap, the next `DspyJudge` call returns `detail="budget_exceeded"` with no provider call. The meter is process-wide (R203). The cap is parsed strictly (R204). Default $5 | 7 |
| US-209 | Stage B latency measured | `hakf bench triage --scorer mock` writes p50/p95 ms per claim. `baseline-v0.2.0.json` holds packet, Stage A and mock triage. `baseline-v0.1.0.json` is byte-identical | 8 |
| US-210 | A live golden rerun that always finishes (R205) | Shadow mode: mock scorer and judges drive all 12 steps. Live scorer and judges run on the same inputs and are recorded. Writes `run.json`, `route_diff.json`, `verdicts.json`, `cost.json` | 9 |
| US-211 | No secret in candidate outputs (R216) | Post-run scan: no ≥ 8-character substring of any `*KEY*`/`*TOKEN*`/`*SECRET*` env value appears in any output file (compared in memory, never printed). `JudgeError.detail` from `DspyJudge` is redacted and truncated to 300 characters | 7, 9 |
| US-212 | Any attributed flag blocks (R211) | A flag of any kind with `node_refs` blocks HOTL promotion of those nodes' templates until resolved, and `_attributed_resolving` subtracts it symmetrically | 2 |
| US-213 | One carried bundle per stale event set (R207) | Two processes approving the same **stale node-bearing** bundle concurrently (multiprocessing barrier) give one `carried_forward` bundle. Approving it demotes once | 3 |
| US-214 | Discard a staged bundle (R206) | `hakf discard <id> --reason <text>` (TTY confirmer, human only) appends to `queue/bundles/discarded.jsonl`. A bundle with R4 `events` is refused. A discarded bundle is refused by approve and auto-promote, ignored by `_pending_for`, and shown as `DISCARDED` by `hakf judge` | 3 |
| US-215 | An empty seed cannot lock an instance out (R228) | A node-free seed is approved like any node-free bundle, which applies its demotion events. `hakf bootstrap` refuses only when the snapshot holds a node, so it re-runs after an empty seed. `EmptySeed` does not exist | 3 |
| US-216 | `min_provenance_refs >= 1` | A template with 0 fails `TemplateRegistry` load. The starter templates still load | 2 |
| US-217 | Offline CI unchanged | `UV_OFFLINE=1 uv run --frozen pytest -q` passes with no extras installed and the socket guard on. No package is added to `uv.lock`. Its only permitted change is slice 10's `dspy` floor specifier line (R232). The licence test reports 0 forbidden or unknown | all |
| US-227 | `hakf curate` uses the configured triage (R229) | `hakf curate` and `hakf triage` build Stage B from `config/triage.yaml` through one helper, so a T\* applied at T5 reaches both | 8 |
| US-218 | Protocols frozen, mechanically (R214) | `tests/unit/test_protocols_frozen.py` compares live signatures and schemas against `tests/unit/protocols_v0.1.0.json`, taken at `6c63702` | 1 |
| US-219 | Every provider call charged (R202) | A stub dspy that returns an unparseable verdict *with* usage charges the meter. One without usage charges the ceiling. Neither is ever zero. The next call over the cap is refused | 7 |
| US-220 | Bundled runtime pinned (R213) | Each locked numpy/scipy version's allowlist entry carries `bundled_runtime` (or `bundled_runtime_pending = true`). The test pins the accepted set exactly | 4 |
| US-221 | Candidate outputs never committed (R210) | `git check-ignore -q tests/candidate_outputs/x` succeeds (test). `HAKF_NLI_DEV` paths inside the repository root fail the live test | 9 |
| US-222 | No-download enforced (R209) | `live_offline` tests keep the socket guard on under `HAKF_LIVE=1`. T4 fails at start unless `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1` | 9 |
| US-223 | Missing live input fails, not skips (R217) | Under `HAKF_LIVE=1`, a missing dev file, weight or key fails with a named reason. Without `HAKF_LIVE`, live tests skip | 9 |
| US-224 | Live preflight before spend (R208) | The first live assertion introspects `CrossEncoder.__init__` and the dspy usage API and fails with the mismatch before any model call | 9 |
| US-225 | Weights revision recorded (R219) | `nli.models.<id>.revision` (nullable) is passed through. Calibration records `model_revision` (the loaded config's commit hash, or null). `validate` warns when `calibrated.model_revision != revision` | 5, 6 |
| US-226 | dspy cache off (R215) | Stub test: `dspy.LM(...)` gets `cache=False` and `max_tokens`, and usage tracking is on | 7 |

## 5. Technical Specifications

### 5.0 Trade-off log (resolve; every red-team finding)
"Accept" means the red team's recommendation is adopted as written in the RedTeam report (copy at
`~/.hacf/metis-hakf-hacf/drafts/release-0.2.0/RedTeam_Report.md`), refined by the text here. R-ids
mirror RT-ids. Slices cite R-ids.

| R | Finding (sev) | Decision |
|---|---|---|
| R201 | RT-201 (Crit) `[judge]` cannot reach Anthropic | **TJ: A** (row `qitem-20261125152416-0aafef068fc23309`). Slice 10 is a lock-change slice with a one-time network grant for that slice only. It confirms from dspy 3.5.0's source which extra serves `anthropic/`, preferring `dspy[anthropic]` over litellm (litellm only if dspy cannot reach Anthropic without it, and only if its wheel passes the licence check). It adds the extra to `[judge]` and runs `uv lock` (additions only). New packages get allowlist entries marked pending TJ review (Q5 B). Any failing package means a full revert and no lock change. T4 stays on the v0.2.0 tag gate. The provider prefix stays one constant (`JUDGE_PROVIDER_PREFIX` in `defaults.py`), which slice 10 may change **Superseded in its lock-change part by R232:** no extra is needed. |
| R202 | RT-202 (Crit) cap fails open on errors | Accept. `DspyJudge` charges the process meter **after the provider call returns and before parsing**, whatever the outcome. Usage is missing on a call that started → charge the **ceiling**: `(ceil(prompt_bytes / 2) × input + max_tokens × output) / 1e6`, flagged `estimated: true`, and return `JudgeError(detail="usage_unavailable")`. An exception raised after the call started charges the ceiling too. Only refusals *before* the call (unpriced, unverified, budget, MissingExtra) charge nothing. Never charge zero for a started call. The meter keeps every charge (`{judge_id, model, input_tokens, output_tokens, cost_usd, estimated, outcome}`; key corrected by R231), so errored spend reaches `cost.json`. `JudgeError` stays unchanged (H6) |
| R203 | RT-203 (High) one meter per ensemble | Accept the singleton. `hakf.gates.budget.get_budget_meter()` is created once per process from env/config. `reset_budget_meter()` is for tests only. `build_ensemble(..., meter=None)` uses the singleton. Overshoot bound: calls are serial, so spend ≤ cap + one call's ceiling. `max_tokens` comes from `judges.yaml: max_tokens` (default 1024) |
| R204 | RT-204 (High) guards only in validate | Accept. At run time `DspyJudge` refuses before the call: `unpriced_model` (no price for the resolved model, env overrides included); `unverified_price` (entry `unverified: true` and `HAKF_ACCEPT_UNVERIFIED_PRICES` ≠ `1`). The cap is parsed strictly: a finite float > 0, else `BudgetConfigError` when the meter is built (the live test fails, never skips). `hakf validate`: unpriced → FAIL; unverified → WARN |
| R205 | RT-205 (High) live run stops at a gate | **Shadow mode** (decided here; the artifacts settle it). The plan's Done-when accepts "routes as the mocks do **or** each divergence is triaged", which needs a *complete* divergence record, and D-205 says record, don't gate. Stop-and-record gives a partial diff and is rejected. Mechanism, with no protocol change: (a) `ShadowJudge(primary, shadow, sink)` implements `Judge`: it runs both, records the shadow outcome and returns the primary's; (b) `route_diff(engine_mock, engine_live, texts, step)` routes the same claims against the same candidates with two `StageBTriageEngine`s that share one index. The live golden test calls (b) at every Stage B point and drives state with mocks. Steps 1-10 and 12 shadow judges and NLI. Step 11 shadows NLI only, with mock judges and no live judge (D-206) |
| R206 | RT-206 (High) discard launders trust | Accept. `discard` refuses a bundle carrying R4 `events`, including `carried_forward` bundles; those must be approved. A bundle with escalations needs a non-empty `--reason`. One definition, `is_discarded(root, id)` in `curate/discard.py`, is used by `approve`, `auto_promote`, `_pending_for`, `_carry_forward`'s reuse lookup and `hakf judge` (which prints `DISCARDED`). Checked at resolve: `hakf status`, the MCP surface and `bench` list no staged bundles, so they are unchanged. (Its old clause, "`EmptySeed` names `hakf discard <id>`", is replaced by R228.) |
| R207 | RT-207 (High) writer lock vs H6 | Accept. A curate-owned sidecar lock `graph/.staging/.curate.lock` (`fcntl.flock`, separate file) is held by `_carry_forward`, `discard`, and `approve`'s discard re-check through its promote. The dedupe key is `sha256(canonical JSON of sorted events + escalations)`, stored in the carried bundle's manifest as `carry_key`. No ABC change, no use of `_locked`. US-213 is corrected: the race is on a **node-bearing** stale bundle (`_carry_forward` acts only on those) |
| R208 | RT-208 (High) no wheel source offline | Accept. Stubs pin what HAKF passes. A live preflight (slice 9) is the first assertion of T3/T4: it introspects `inspect.signature(CrossEncoder.__init__)` for the six kwargs, and dspy for `LM(cache=, max_tokens=)` and a usage path (`Prediction.get_lm_usage` or `track_usage`). On a mismatch it fails, naming the gap. Slice reports state the facts are unverified |
| R209 | RT-209 (High) guard off for live | Accept. A new marker `live_offline` (calibration, triage bench): under `HAKF_LIVE=1` the socket guard stays **on**. `live` (golden) lifts it. T3/T4 set `HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1`, and every live test asserts both at start (fail). `trust_remote_code=False` is pinned |
| R210 | RT-210 (High) outputs not ignored | Accept. `tests/candidate_outputs/` goes in `.gitignore`, with a `git check-ignore` test. A `HAKF_NLI_DEV` path that resolves inside the repo root fails the live test |
| R211 | RT-211 (Med) F1 edit point | Accept. One predicate, `blocks(flag) -> bool` (not resolved and non-empty `node_refs`), in `queue/resolutions.py`, used by `unresolved_flags` and `approve._attributed_resolving`. `BLOCKING_KINDS` is removed. Slice 2 names `hakf_connectors` |
| R212 | RT-212 (Med) node ownership | Accept. New node `hakf_live` owns `src/hakf/live/**` and `tests/unit/test_live_*.py` only. `tests/live/**` stays with `hakf_scaffold`, `benchmarks/**` with `hakf_golden_slice`. Each slice lists its files per node, and the audit reconciles the ledger |
| R213 | RT-213 (Med) bundled-runtime pin / Q4 A | Within TJ's Q4 A intent; no question needed. Each locked numpy/scipy **version** entry carries `bundled_runtime = [...]`: the GPL/LGPL-family runtime libraries that version's manylinux x86_64 wheel licence file names, drawn from the accepted set `{"libgfortran (GPL-3.0-or-later WITH GCC-exception-3.1)", "libquadmath (LGPL-2.1-or-later)"}`. Verified offline from the uv archive cache at resolve: numpy 2.2.6 and 2.4.6 name both; numpy 2.5.5 names libgfortran only; scipy 1.18.1 names both. scipy 1.15.3 and 1.17.1 are not in the cache: the builder fills them if a wheel licence file is found, else sets `bundled_runtime_pending = true` (TJ reviews at v0.8.0, Q5 B). The test pins the table exactly. A note outside the accepted set, or a numpy/scipy entry with neither field, fails. macOS wheels (libgcc_s) are a recorded limit, not pinned |
| R214 | RT-214 (Med) H6 not mechanised | Accept. `tests/unit/test_protocols_frozen.py` plus `tests/unit/protocols_v0.1.0.json`. It covers `NLIScorer.score`, `Judge.evaluate`, `Embedder.embed`, the `NodeSynthesizer` methods, the `HypergraphStore` abstract methods and the `JudgeError`/`JudgeVerdict` JSON schemas. Built first (slice 1), so it captures `6c63702`. Reserved `detail` values are constants in `hakf/gates/budget.py`: `budget_exceeded`, `usage_unavailable`, `unpriced_model`, `unverified_price` |
| R215 | RT-215 (Med) dspy cache/usage | Accept. `dspy.LM(prefix+model, cache=False, max_tokens=…)`, usage tracking on, and usage read from `Prediction.get_lm_usage()` (summing `prompt_tokens`/`completion_tokens`, also accepting `input_tokens`/`output_tokens`). Stub-pinned; the live preflight verifies |
| R216 | RT-216 (Med) secret check narrow | Accept. `DspyJudge` redacts `detail` (`sk-[A-Za-z0-9_-]{8,}` → `sk-***`, and any ≥ 8-character substring of a `*KEY*`/`*TOKEN*`/`*SECRET*` env value → `***`) and truncates it to 300 characters. The live post-run scan covers every output file |
| R217 | RT-217 (Med) skip on missing | Accept: under `HAKF_LIVE=1`, missing inputs fail with a named reason |
| R218 | RT-218 (Med) shape/merge | Accept the rules. The file's `nli.models`, when present, **replaces** the default `models` (no merge). Legacy top-level `temperature`/`label_order` in the file with no `models` in the file map to `nli.model`'s entry. Both in the file → `TriageConfigError` (validate FAIL). Each case is tested |
| R219 | RT-219 (Med) weights revision | Accept, adapted: `revision: null` is allowed (TJ may pin a sha at T1/T5). `model_revision` is read from the loaded model's config (`_commit_hash`, via attribute, never a cache path). It is recorded in `report.json`/`run.json` and the proposed patch. `validate` warns on a mismatch when both are set |
| R220 | RT-220 (Med) label-order holes | Accept as in US-203 |
| R221 | RT-221 (Med) price verification | Accept. The builder writes the three default entries with `unverified: true`, `source: null`, `as_of: null`, and numeric placeholders `0.0`. No price comes from a model's memory. T0 is TJ's |
| R222 | RT-222 (Low) wrong versions | Accept: "the locked CPU torch" everywhere; no version literals |
| R223 | RT-223 (Low) calibration seams | Accept. Pure `fit_temperature(logits, labels)` and `ece(probs, labels, bins=15)` are tested directly. `run_calibration(dev_paths, scorer, model_id, label_order)` is the seam the CLI calls, tested with a fake scorer. The split uses `int(pair_key(p, h), 16) % 2` (normalised text). Dedupe by `pair_key` across files: equal gold keeps the first, conflicting gold drops all copies and counts `n_conflicts` |
| R224 | RT-224 (Low) baseline path | Accept. `write_baseline(root, record, relpath)`. `bench triage` writes `benchmarks/baseline-v0.2.0.json`. A test pins the sha256 of `baseline-v0.1.0.json` |
| R225 | RT-225 (Low) estimates | Accept. Config gains `nli.batch_size` (16) and `nli.max_length` (1024). The runbook states T3 (~19.6k pairs × 2 models, CPU) and T4 (judge calls computed by the builder from the golden steps, pairwise doubling included) estimates |
| R226 | RT-226 (Low) layout | Accept: a session-scoped `run_id` (one dir per pytest session); "transcript" dropped (`verdicts.json` carries it); "no dataset text" |
| R227 | RT-227 (Low) confidence text | Fixed in §2 |
| R228 | Replan OPR.0.2.0.3 (audit iteration 1, row `qitem-20261125143204-de9a1cd8`): the slice contradicted itself. R206 and the slice's requirement 3 refuse to discard any bundle with R4 `events`. Its requirement 6 and US-215 told the user to discard an empty seed. `bootstrap.py:258` stages a node-free seed only when it has escalations, and `bootstrap.py:317-331` adds one R4 event per escalation, so every real empty seed was neither approvable (`EmptySeed`) nor discardable, and its demotions could never apply | Resolve decision (the artifacts settle it; no TJ question). **Remove `EmptySeed`.** A node-free seed is approved like any node-free bundle, so its R4 events apply through `_promote`: on the Day-0 ledger every template is already HITL with 0 passes, so each event adds one demotion history line and changes no state. **`AlreadySeeded` fires iff the current snapshot holds at least one node file**, not iff `revision > 0`: seeding happens once, into an empty graph. This also removes a second latent lockout (a node-free `record_human_edit` at revision 0). R206 is unchanged: discard still never discards a demotion. Rejected: (b) let discard carry an empty seed's events forward, because the carried node-free bundle would be approved to revision 1 and hit the same `revision > 0` lockout, so (b) needs this predicate change anyway plus more machinery; (c) let discard drop Day-0 events, because that is laundering, however harmless today. Only slice 03 is recompiled. What the next build keeps from `017502f` and what changes is written in the slice. No seed changes. Commit trailer `HACF-Replan-Of: OPR.0.2.0.3` |
| R229 | Replan OPR.0.2.0.5 (audit row `qitem-20261125144910-60acf472`, deviation 1, a mission gap): `hakf curate` builds `Curator(...)` with no `triage_config` (`cli.py:381`, true since v0.1.0). Its Stage B therefore uses `TriageConfig()` defaults for temperature and every threshold, though `label_order` reaches it through the config-built adapter. A T\* applied at T5 would change `hakf triage` but not `hakf curate` | Resolve decision (wiring; no TJ question). **The fix goes into slice 08** (`hakf_surface`): it already edits `cli.py`, is unfinished and not in flight, and runs before slice 09 and T5. One helper, `_triage_config(root)`, feeds both `hakf triage` and `hakf curate` (`Curator(..., triage_config=…)`). It was checked at replan to be the only `Curator(` construction in `src/`. No change to `Curator`, the engine or any threshold. Slice 08 now also depends on slice 07, which edits the same `Curator(...)` line and already runs first in mission order. Rejected: a new slice (more ceremony for a one-line wiring change plus tests); slice 07 (judge metering, a different concern). Slice 05 is not changed. New US-227. Commit trailer `HACF-Replan-Of: OPR.0.2.0.5` |
| R230 | Slice 07 audit (row `qitem-20261125145922-cffe8479`, finding F-A): the shipped prices are `0.0` placeholders. Under T0's old option "run T4 with `HAKF_ACCEPT_UNVERIFIED_PRICES=1`", every charge is $0, so the $5 cap (TJ, Q6 A) never trips. The code matches R202/R221; the plan was the gap | Resolve decision (from the artifacts; it narrows TJ's options at T0 but takes no policy from TJ: the Q6 A cap only means something with positive prices). **Both:** (1) in code, a price with `input <= 0` or `output <= 0` is no price. `DspyJudge` refuses it before spend with `unpriced_model`, whatever `HAKF_ACCEPT_UNVERIFIED_PRICES` says; `hakf validate` FAILs on it; the live preflight `check_prices` gates T4; and negative provider usage is charged at the ceiling. (2) **T0 changes:** TJ must enter real positive prices before any live run, and the override only waives the missing `source`/`as_of`. Placed in **slice 09** (unfinished, owns the live preflight, runs before T4). Slice 07 stays audited; slice 09 edits its code. Commit trailer `HACF-Replan-Of: OPR.0.2.0.7` |
| R231 | Slice 07 audit, finding F-B: R202 named the charge-row key `usd`; the audited code uses `cost_usd`. A parse failure is charged with `outcome: "ok"` while its `JudgeError.kind` is `parse_failure` | Align the specs to the audited code: R202's key text corrected; slice 09 reads `cost_usd` and must not expect a `parse_failure` outcome in `cost.json`. No code change |
| R232 | Replan OPR.0.2.0.10 (builder halt, row `qitem-20261125153130-1f93c09c`): RT-201's premise is false for dspy 3.5.0. dspy vendors `lm15` (`dspy/_vendor/lm15/providers/anthropic.py`) and routes `anthropic/…` natively (`dspy/clients/engines/lm15_engine.py:69`). `anthropic` and `litellm` are optional extras, and litellm is only the optional `engine="litellm"` backend. In a scratch env from the **unchanged** lock, with neither SDK installed, `dspy.LM("anthropic/…")` resolved to `AnthropicLM`, and `check_dspy()` returned `[]`. Resolve had accepted RT-201 from the package metadata alone | Lead's ruling, adopted: **no lock change.** Adding `dspy[anthropic]` would put an unused SDK and its dependencies into the lock and allowlist with no effect on routing. TJ's intent (T4 reaches Anthropic, T4 on the tag gate) is kept by the narrower path; the lead informs TJ. Slice 10 is recompiled: (1) record the evidence; (2) `check_dspy` also proves an `anthropic/` LM is built without importing `litellm` or `anthropic`, so a dspy bump that drops native routing fails the preflight before spend; (3) the `[judge]` floor moves from `dspy>=3.4.1` to `>=3.5.0`, the verified version, under TJ's slice-10 `uv lock` grant, only if the `uv.lock` diff is that one specifier line, else it is reverted. `JUDGE_PROVIDER_PREFIX` is unchanged. Commit trailer `HACF-Replan-Of: OPR.0.2.0.10` |
| R233 | Replan OPR.0.2.0.11 (release step, lead row `qitem-20261126030134-09519ecdf097c126`; red-team report row `qitem-20261126030016-cfdf37be`): the runbook and five audited tests contradict each other. T0 and T5 tell TJ to replace exactly the shipped state that `test_triage.py::test_config_yaml_matches_defaults`, `test_bench.py::test_the_committed_v020_baseline_has_the_three_sections`, `test_budget.py::test_packaged_prices_are_unverified_zero_placeholders`, `test_cli.py::test_validate_fails_the_shipped_placeholder_prices_under_dspy` and `test_live_preflight.py::test_check_prices_fails_the_shipped_placeholders` pin, so the suite cannot be green once the runbook is followed (6 failed at `eb18223`). A sixth, `test_live_harness.py::test_inside_repo`, assumes the checkout directory is named `hakf` and already failed at `22c3b71` in a differently named worktree | Lead's ruling, adopted (the artifacts settle it; no TJ question). **New test-only slice 12** (`hakf_scaffold`), no `src/` change. A test of placeholder or default behaviour builds its own placeholder or default copy (a tmp `prices.yaml` of `0.0`/`unverified` entries for the `JUDGE_DEFAULTS` models; a tmp `triage.yaml` dumped from `TRIAGE_DEFAULTS`), never the operator-edited repo-root `config/*.yaml` or `benchmarks/*.json`. A test of a shipped file checks validity only: it loads, validates and has the required sections or models. Every behaviour pinned before stays pinned, the R230 refusal of `0.0` included, on the constructed copy. One shipped-state pin is dropped on purpose and not replaced: the `prices.yaml` first line `# T0: TJ confirms`, which T0 overwrites by design. `test_inside_repo` uses `REPO.name`. Rejected: (b) committing with known failures (the tag needs a green suite); asserting TJ's live values (they are operator state, and the next T5 would break it again). Slices 1-11 stay audited. Commit trailer `HACF-Replan-Of: OPR.0.2.0.11` |
| RMP | MP-1..MP-4 | Applied to `HAKF_Living_Master_Plan.md` (Change Log, 2026-11-25 resolve entry): MP-1 records the merge, tag, push and rewrite with shas; MP-2 makes Done-when testable (§8); MP-3 rewords the bundled-runtime constraint per R213; MP-4 adds T0 and names R201's owner |

### 5.1 Architecture and trade-offs (carried from the Draft, amended)
- **D-201, H6 holds.** No change to `NLIScorer`, `Judge`/`JudgeError`/`JudgeVerdict`, `Embedder`,
  `NodeSynthesizer` or the `HypergraphStore` ABC. Constructors, new modules, config and
  `detail` strings are not protocol changes. R214 mechanises it.
- **D-202, a numpy-only calibration.** T\* minimises mean NLL of `softmax(logits / T)` on the fit
  half by golden-section search over `log T ∈ [log 0.05, log 20]`, to a tolerance of 1e-4. ECE uses 15
  equal-width bins on the max probability.
- **D-203, dev files are TJ's input.** One NYU JSONL reader (`sentence1`, `sentence2`,
  `gold_label`; `-` rows skipped). One T\* per model on the pooled fit halves, with ECE pooled and
  per set.
- **D-204, HAKF never downloads.** T1 is TJ's. Enforced by R209.
- **D-205 → R205.** Shadow mode records divergence; it never gates on it.
- **D-206.** Step 11 uses mock judges and shadows NLI only.
- **D-207, discard is a record.** Append-only, as in ADR-0006.
- **D-208, R1 fail-closed.** R211.

### 5.2 Blast radius
- **Measured at resolve:**
  `python3 .agents/scripts/hyper_ledger.py impact --files src/hakf/curate/nli.py,src/hakf/gates/judge_dspy.py,src/hakf/queue/resolutions.py,src/hakf/curate/approve.py,src/hakf/core/templates.py,src/hakf/bench.py,src/hakf/cli.py,licenses/allowlist.toml,tests/conftest.py,.gitignore`
  touches `hakf_triage`, `hakf_gates_judge`, `hakf_connectors`, `hakf_curator`, `hakf_canon`,
  `hakf_surface` and `hakf_scaffold`. The radius covers all 15 nodes.
- **Floor:** every slice reruns the full offline suite. The 443-passed, 4-skipped baseline is the floor.
- **New files by node:**
  - `hakf_core_models`: `tests/unit/test_protocols_frozen.py`, `tests/unit/protocols_v0.1.0.json`.
  - `hakf_curator`: `src/hakf/curate/discard.py`.
  - `hakf_triage`: `src/hakf/calibrate.py`, `tests/unit/test_calibrate.py`.
  - `hakf_gates_judge`: `src/hakf/gates/budget.py`, `config/prices.yaml`, `tests/unit/test_budget.py`.
  - `hakf_live` (new; depends on `hakf_triage`, `hakf_gates_judge`, `hakf_golden_slice`):
    `src/hakf/live/__init__.py`, `src/hakf/live/route_diff.py`, `src/hakf/live/shadow.py`,
    `src/hakf/live/preflight.py`, `src/hakf/live/outputs.py`, `tests/unit/test_live_*.py`.
  - `hakf_scaffold`: `tests/live/conftest.py`, `tests/live/test_*_live.py`, `CHANGELOG.md`.
  - `hakf_golden_slice`: `benchmarks/baseline-v0.2.0.json`.

### 5.3 Execution order
Slices run in the order 1 → 12. Dependencies:
- 3 depends on 2 (both edit `approve.py`);
- 6 depends on 5;
- 8 depends on 5 and 7 (R229: both edit the `Curator(...)` line in `cli.py`);
- 9 depends on 5, 6, 7 and 8;
- 10 depends on 4, 7 and 9;
- 11 depends on 9 and 10.
- 12 depends on 11 (R233; it runs after TJ's T0 and T5 commits).

One slice at a time on the build loop.

### 5.4 Contracts
- **`config/triage.yaml` (v0.2.0):**
  ```yaml
  retrieval: {k: 5, min_retrieval: 0.0}
  nli:
    model: dleemiller/ModernCE-base-nli
    device: cpu
    local_files_only: true
    batch_size: 16
    max_length: 1024
    models:
      dleemiller/ModernCE-base-nli:
        temperature: 1.0
        label_order: [contradiction, entailment, neutral]
        revision: null
        calibrated: null   # {dev_sha256s, ece, n, model_revision, fitted_at} once TJ applies a report
      dleemiller/ModernCE-large-nli:
        temperature: 1.0
        label_order: [contradiction, entailment, neutral]
        revision: null
        calibrated: null
    entail_threshold: 0.6
    contra_threshold: 0.5
    veto_band_hi: 0.9
    veto_threshold: 0.5
  numeric_rel_tol: 0.01
  ```
  `TriageConfig.temperature`/`label_order` are resolved from the selected entry, so
  `StageBTriageEngine` is unchanged.
- **`config/prices.yaml`:** `{currency: USD, unit: per_million_tokens, models: {<id>: {input, output,
  source, as_of, unverified}}}`. Three entries (the `defaults.py` judge models), all
  `unverified: true` overnight. No price literal in `src/`.
- **Cost:** `cost_usd = round((in_tok × input + out_tok × output) / 1e6, 6)`.
- **Budget:**
  - The cap comes from `HAKF_LIVE_MAX_USD`, else `config/judges.yaml: budget_usd`, else 5.0 (TJ, Q6 A).
  - `check()` runs before each provider call; `charge()` runs after each provider call returns or
    raises.
  - `meter.report()` → `{cap_usd, spent_usd, calls, charges: [...]}` feeds `cost.json`.
- **Calibration report** (`report.json`):
  - per model: `{model_id, model_revision, dev_sha256s, n_fit, n_eval, n_conflicts, label_order,
    permutations: [{order, accuracy}], label_order_suspect, accuracy, nll_before, nll_after,
    ece_before, ece_after, t_star, t_star_valid, bins: [{lo, hi, count, conf, acc}],
    per_dev: [{name, dev_sha256, n_eval, accuracy, ece_before, ece_after}], proposed_patch}`;
  - plus `report.md`.
  - **Exit codes:** 0 ok; 2 bad input (missing file, no usable rows, unknown model); 3 suspect.
- **Live layout:** `tests/candidate_outputs/v0.2.0/<run_id>/{run.json, route_diff.json,
  verdicts.json, cost.json, calibration/<model-slug>/report.{json,md}, bench_triage.json}`.
  - `run_id` = UTC `YYYYMMDDTHHMMSSZ` + `-` + 6 hex characters, one per pytest session.
  - `run.json` = `{run_id, started, git_sha, hakf_version, models, nli_revisions, judge_models,
    budget_usd, spent_usd, mode: "shadow"}`.
  - Never written: env values, tokens, dataset text.
- **`route_diff.json` rows:** `{step, claim_hash, mock_route, live_route, mock_matched_ref,
  live_matched_ref, mock_probs, live_probs, diverged}`.
- **Live env (TJ-provided only):**
  - `HAKF_LIVE=1`;
  - `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1` (asserted);
  - `HAKF_NLI_DEV` (paths joined by `os.pathsep`, outside the repo);
  - `ANTHROPIC_API_KEY` (read only by the provider library);
  - `HAKF_LIVE_MAX_USD` (optional);
  - `HAKF_ACCEPT_UNVERIFIED_PRICES` (optional).
- **Discard record:** `queue/bundles/discarded.jsonl` lines
  `{bundle_id, actor, ts, reason}`, written with `flock` + one `write()` + fsync, under the
  curate lock.

### 5.5 Dependencies
- **No new package** in slices 1-9 and 11. They use `numpy` (core) and the locked `[triage]` and
  `[judge]` extras.
- No package is added to `uv.lock` (R232). Slice 10 may change only the `dspy` floor specifier line.
- No `datasets`, `pyarrow`, `optimum`, GPU `torch` or `nvidia-*`.

### 5.6 Licence verification
- **ModernCE base/large:** MIT (HF model card, checked by the architect 2026-11-25).
- **Datasets** are run-time inputs only, never committed:
  - MultiNLI: mostly OANC, with some CC BY 3.0 / CC BY-SA 3.0;
  - SNLI: CC BY-SA 4.0;
  - ANLI (CC BY-NC) is forbidden.
- **numpy/scipy bundled runtime libraries:** R213.

### 5.7 Configuration and secrets
- HAKF code reads no credential.
- No code reads the HF token file or any `.cache/huggingface` path.
- No seat runs T0-T5, sets a key, or reads `tests/candidate_outputs/`.

### 5.8 Offline CI
- **Command:** `UV_OFFLINE=1 uv run --frozen pytest -q`.
- **Socket guard:** on for everything except `live` tests under `HAKF_LIVE=1`.
- **Skipping:** `live` and `live_offline` tests skip without `HAKF_LIVE=1`.
- **Stubs:** new adapter tests stub `sentence_transformers` and `dspy` through `sys.modules`.

## 6. Negative Constraints
- **DO NOT** change a frozen protocol signature or the `JudgeError`/`JudgeVerdict` schemas (H6). A
  needed change is a finding, stated in the slice report.
- **DO NOT** add any package to `uv.lock` in v0.2.0 (R232).
- **DO NOT** add `datasets`, `pyarrow`, `optimum`, a GPU `torch` or `nvidia-*`.
- **DO NOT** download weights or datasets from code or tests. No `hf_hub_download`,
  `snapshot_download` or `load_dataset` in `src/` or `tests/`.
- **DO NOT** read `~/.cache/huggingface/token`, `HF_TOKEN` or any token file, or print or log any
  env value.
- **DO NOT** set `trust_remote_code=True`.
- **DO NOT** charge zero for a provider call that started (R202).
- **DO NOT** run a live judge with an unpriced model, a non-positive price (R230), or an
  unverified price without TJ's explicit override.
- **DO NOT** discard a bundle carrying R4 events.
- **DO NOT** commit dev-set text, weights, or anything under `tests/candidate_outputs/`.
- **DO NOT** let a seat promote a candidate output, write T\* into config, or move a live baseline into
  `benchmarks/`.
- **DO NOT** make a live test assert mock-vs-live route equality.
- **DO NOT** retune the routing thresholds.
- **DO NOT** let `hakf calibrate` write `config/`.
- **DO NOT** let any plain `pytest` path need network, weights or credentials.
- **DO NOT** hard-code a model id, price or provider prefix outside `hakf/defaults.py` and `config/`.
- **DO NOT** add a `Co-Authored-By` trailer to any commit, whatever a harness reminder says.

## 7. Risks & Mitigation
| ID | Risk | Mitigation |
|---|---|---|
| R-1 (carried) | Mocks pass where real models fail | The shadow-mode live run (T4) and the route diff. The risk closes when the divergences are triaged (T5) |
| R-2 | A dspy bump drops the native `anthropic/` route | Slice 10's `check_dspy` route check fails the T3/T4 preflight before spend (R232) |
| R-3 | sentence-transformers kwargs or the dspy usage API differ from the stubs | The live preflight (R208) fails before spend; a mismatch becomes a replan of slice 5 or 7 |
| R-4 | CPU `-large` is slow on long premises | `max_length` and `batch_size` in config. `-base` drives T4. The runbook gives estimates |
| R-5 | Real probabilities route the golden fixtures differently | Recorded, not gated. Retuning is v0.5.0 |
| R-6 | MNLI/SNLI are general-domain | Stated limit. In-domain T\* is v0.5.0 |
| R-7 | Prices go stale or are left as placeholders | `source`/`as_of`; `unverified` is refused live without TJ's override (T0); a non-positive price is refused always (R230) |
| R-8 | F1 changes trust behaviour | No producer emits `node_refs` on other kinds today (audit 09; RT-211), so behaviour is unchanged until one does |
| R-9 | The tag waits on TJ's time | The mission closes overnight; the lead holds the tag |
| R-10 | The cap fails open | R202-R204, each tested |
| R-11 | Trust laundering via discard | R206 |
| R-12 | Weights drift under a fitted T\* | R219 |

## 8. Success Metrics
- **Offline suite:** `UV_OFFLINE=1 uv run --frozen pytest -q` exits 0 with ≥ 443 passed. `ruff check`
  and `ruff format --check` are clean. The licence test reports 0 forbidden or unknown. `uv.lock`
  adds no package (R232).
- **H6:** `tests/unit/test_protocols_frozen.py` passes at mission close.
- **Calibration:** on synthetic T=2.0 logits, T\* is recovered within ±0.1 and ECE drops.
- **F1-F4:** each is covered by a test that fails on `6c63702` and passes after its slice.
- **Plan Done-when (MP-2), gating the tag:**
  - **T\* fitted:** a TJ-applied T\* for `-base` is in `config/triage.yaml`, with
    `calibrated.model_revision` set, `ece_after ≤ ece_before` and `label_order_suspect: false`.
  - **Live run recorded (T4; TJ, R201 A):** shadow mode completed all 12 steps. Every started judge
    call was charged, spend ≤ cap, and the secret scan is clean.
  - **Triaged:** each `route_diff.json` row with `diverged: true` has a Change Log line naming
    `claim_hash`, mock→live route and a disposition (`accept-live` | `threshold-v0.5.0` | `bug`).

## Slices

<!-- BEGIN HACF GENERATED: slices -->
| id | slice | intent |
|---|---|---|
| OPR.0.2.0.1 | slices/01-protocol-freeze | Snapshot every protocol frozen at v0.1.0 (signatures and the JudgeError/JudgeVerdict schemas) into a committed JSON and a test, taken before any other v0.2.0 change, so H6 is checked mechanically. |
| OPR.0.2.0.2 | slices/02-flag-attribution-templates | Make any flag with node_refs block its templates until resolved (one kind-free predicate shared by the count and the resolving subtraction) and require min_provenance_refs >= 1 on every template. |
| OPR.0.2.0.3 | slices/03-discard-carry-forward | Dedupe carried-forward bundles under a curate-owned sidecar lock, add a human-only hakf discard that refuses bundles carrying demotions, and stop an empty seed from locking an instance out (bootstrap refuses only when the graph holds a node), all without changing the store ABC. |
| OPR.0.2.0.4 | slices/04-bundled-runtime-licence | Record the GPL/LGPL-family runtime libraries each locked numpy/scipy wheel declares as bundled_runtime notes on its allowlist entry (or pending when not inspectable offline), pinned exactly by a licence test. |
| OPR.0.2.0.5 | slices/05-nli-config-adapter | Move NLI temperature, label order and revision into a per-model config with defined legacy and merge rules, harden the cross-encoder adapter (token=False, local_files_only, no remote code), and make mock the CLI default scorer. |
| OPR.0.2.0.6 | slices/06-calibration-harness | Add hakf calibrate nli: a numpy-only temperature fit and ECE over the MNLI and SNLI dev files with a six-permutation label-order check, writing a report and a proposed config patch but never writing config. |
| OPR.0.2.0.7 | slices/07-judge-metering-budget | Meter every DSPy judge call in tokens and USD from a config price table, charge a strictly parsed process-wide budget for every started call (a ceiling when usage is missing), and refuse unpriced, unverified or over-cap calls before spend. |
| OPR.0.2.0.8 | slices/08-bench-triage | Add hakf bench triage to time Stage B per claim and commit benchmarks/baseline-v0.2.0.json with packet, Stage A and mock triage numbers, leaving the v0.1.0 baseline byte-identical, and make hakf curate build Stage B from config/triage.yaml as hakf triage does. |
| OPR.0.2.0.9 | slices/09-live-harness | Build the TJ-run live harness: a shadow-mode golden rerun where mocks drive state and live models are recorded, a route diff, a pre-spend preflight, a guard-on live_offline marker, git-ignored candidate outputs and a secret scan, all tested offline. |
| OPR.0.2.0.10 | slices/10-judge-provider-lock | Record that dspy 3.5.0 already reaches Anthropic natively (no lock change, R232), pin that route in the live preflight, and raise the [judge] dspy floor to the verified 3.5.0 if the lock diff is one specifier line. |
| OPR.0.2.0.11 | slices/11-docs | Document v0.2.0: restore the README source-authority list from the Canon (tested), add the TJ live-run runbook T0-T5 with sourced estimates and the new verbs, and write the CHANGELOG entry. |
| OPR.0.2.0.12 | slices/12-release-test-fix | Make the offline suite green after the v0.2.0 runbook is followed: placeholder and default tests use constructed copies, shipped-file tests check validity only, and test_inside_repo does not assume the checkout directory name, with no src change and no behaviour unpinned. |
<!-- END HACF GENERATED: slices -->

## Status

- compiled
