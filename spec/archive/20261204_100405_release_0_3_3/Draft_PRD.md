---
intent: 'Tier B: a live_offline eval that scores StageBTriageEngine with the local ModernCE weights on the chemistry NLI pairs, MNLI/SNLI dev and the v0.3.2 MUT-NUM mutations, and writes a measure-mode report for TJ.'
hacf_schema: 1
hacf_type: SuperPRD
hacf_status: draft
lore_refs: [ADR-0002, ADR-0012, ADR-0023, ADR-0024, ADR-0026, ADR-0027, STORY-0007]
---

# SuperPRD: HAKF (Metis) v0.3.3 — Tier B, the in-domain NLI evaluation

## Intent

Measure how well Stage B (`StageBTriageEngine`) routes claims when it runs on the real local NLI
weights, so TJ can decide which numbers block from v0.3.4 on. The deliverable is one eval harness
under `evals/`, a `live_offline` test TJ runs on his machine with the socket guard on, and a report in
`tests/candidate_outputs/v0.3.3/<run_id>/` that holds every `config/evals.yaml` `nli` leaf, its bound
and whether it would pass. Nothing is enforced in this release (TJ, TE Q4: measure, then enforce), and
`config/triage.yaml` is only read.

Branch `feature/hakf-v0.3.3`, base `322acce` (the v0.3.2 line plus the HACF v0.6.9 kit). TJ, advisor
row `qitem-20261204160348-9c94f4504094b567`: "Full build" (v0.3.3 builds before the earlier tags; the
tags still go in order).

## 1. Introduction & Goals

### Problem
Every Stage B test so far runs on `MockNLIScorer`. The real models were only used to fit a temperature
(v0.2.0 T3, `hakf calibrate nli`) and to time Stage B on the reaction-screening example (v0.2.0 T3
bench). Nobody has measured what Stage B *decides* with the real weights: how many contradictions it
misses, how often a SKIP is wrong, whether the calibrated temperature holds on chemistry text, and what
a batch of 16 costs on this CPU. The Gemini plan's targets (contradiction recall ≥ 0.96, `MUT-NUM`
recall 1.00, SKIP precision ≥ 0.98, ECE ≤ 0.05) are already leaves in `config/evals.yaml`, all
`status: measure`, with no harness that produces them.

### Solution overview
- **`evals/nli_eval.py`** (library, outside the wheel): loaders, a fail-closed cached scorer, per-pair
  Stage B routing, the metrics, and the report assembly. It imports product code read-only and changes
  no `src/` file (ADR-0023).
- **`tests/live/test_nli_eval_live.py`** (`live_offline`, one case per configured model): the only
  entry point that loads weights. TJ runs it through the shared host queue.
- **The report** is an `NLIEvalReport` written by `evals.reports.write_report` under
  `tests/candidate_outputs/v0.3.3/<run_id>/`, plus a Markdown view. TJ reviews it and decides which
  leaves become `enforce` in v0.3.4, and the `cpu_p95_ms_batch16` bound.

### Audience
TJ (runs the eval, reads the report, sets the v0.3.4 gates); the v0.3.4 architect (reads the blocking
baselines); the v0.5.0 architect (threshold work: the v0.2.0 T5 decision put 59 route divergences down
to `threshold-v0.5.0`, and this report is the first per-label evidence for that work).

## 2. Confidence Mandate

**Score: 9/10.** The code paths are read and the design reuses them. TJ settled scope, licences, memory
and the gated data (§2.2, all A). What remains open is the build risk in §7.

### 2.1 Settled by the architect (derived from the code; red team, challenge these)

- **D-1. Home: `evals/`, not a `hakf eval nli` CLI verb.** A verb lives in `src/hakf/cli.py`, which
  ADR-0023 forbids in a test/eval release. `evals/` already holds the thresholds, reports, mutator and
  time gate, and `src/hakf` never imports it. (TJ E1 A.)
- **D-2. The unit of evaluation is one pair routed through the real engine.** Each (premise, hypothesis)
  pair becomes a one-node `HybridNodeIndex` whose node's indexed text is exactly the premise (empty
  title, premise as the Context summary, no sections, so `node_text` returns the premise), and the
  engine routes `Claim(hypothesis)` with `candidates=[(ref, 1.0)]`. That runs the real decision rule:
  the numeric check, the contradiction threshold, the entailment threshold and the reverse-direction
  veto, with retrieval held fixed so a retrieval miss cannot hide a model miss. Route → NLI label:
  `SKIP` → entailment, `CONTRADICTION` → contradiction, `NOVEL_EXTENSION` → neutral (the mapping the
  NOTICE file of the pairs already uses).
- **D-3. Score in batches, route from a cache.** `StageBTriageEngine.route` calls the scorer one pair at
  a time, which on CPU would make ~20 k dev pairs take hours longer than v0.2.0's calibration did. The
  eval pre-scores the forward pairs in batches of `nli.batch_size` (16), then the reverse pairs only for
  the rows whose forward probabilities put them in the veto band (`entail_threshold ≤ p_entail <
  veto_band_hi` and `p_contra < contra_threshold`), and hands the engine a `CachedNLIScorer` keyed by
  `pair_key`. **A cache miss raises**; it never falls back to rules the way `MockNLIScorer` does. A
  Tier A test proves the cached route equals the direct route on the same scorer.
- **D-4. Calibration reuses `hakf.calibrate`, no second fitter.** The eval calls `fit_temperature`,
  `ece` (15 bins) and `split_half` on the cached dev logits; it does not call `run_calibration`, because
  that would score the 20 k dev pairs a second time. The **gated `ece`** is the ECE of the *configured*
  temperature (`nli.models.<id>.temperature`, the one Stage B uses) on the dev **eval half**
  (`split_half == 1`), so it never scores the half the temperature was fitted on. The report also
  shows a refitted T\* on the fit half and its ECE, and the chemistry-pair ECE with its n (116 is too
  few rows for a stable 15-bin ECE, so it is shown, not gated). A refit that differs from the configured
  T yields a proposed patch as text only, like `hakf calibrate nli`.
- **D-5. `MUT-NUM` recall runs end to end with retrieval.** The seed-0 mutator gives 17 `MUT-NUM` cases
  over 4 gold nodes. Each mutated sentence is routed as a claim against a `HybridNodeIndex` of the gold
  nodes from `evals.corpus.load_gold` (no publish, no store, no git), with the real scorer. Recall is
  the share routed `CONTRADICTION`. Because the numeric check runs before the model, this measures
  retrieval plus sentence alignment under the real scorer more than the model; the report says so.
  `MUT-TEMP` mutated claims are routed the same way and reported as a diagnostic (Stage B must say
  `CONTRADICTION` before the authority rule can act, ADR-0026), with no gated leaf.
- **D-6. Latency: `cpu_p95_ms_batch16`** is the wall time of one `scorer.score()` call on 16 chemistry
  pairs, p95 over 50 timed batches after 3 warm-up batches, per model, with `torch.get_num_threads()`,
  the CPU model string and the host's 1-minute load per CPU recorded beside it. The bound stays `null`
  in this release; the report states the measurement and TJ sets the bound (Gemini's 450 ms assumed
  ONNX, ADR-0002 keeps torch on CPU).
- **D-7. Which numbers feed the gated leaves (TJ E4 A).** In-domain first:
  `contradiction_recall`, `contradiction_precision`, `skip_precision` and `skip_yield` are computed on
  the 116 chemistry pairs; `mut_num_recall` on the 17 `MUT-NUM` cases; `ece` on the MNLI + SNLI eval
  half (D-4); `cpu_p95_ms_batch16` on chemistry batches. Every metric is also reported per dataset
  (chemistry, MNLI dev_mismatched, SNLI dev) with its confusion matrix and n.
  `skip_yield` is the share of gold-entailment pairs routed `SKIP`.
- **D-8. Which model feeds the gated leaves:** the configured `nli.model` (today
  `dleemiller/ModernCE-base-nli`). The other model in `nli.models` is measured the same way and reported
  beside it. Each model's engine is `load_triage_config` with that model's `temperature`, `label_order`
  and `revision` swapped in (the shared thresholds stay as configured), so the eval builds Stage B from
  `config/triage.yaml` as curate does (STORY-0007).
- **D-9. Report shape.** No schema change: `NLIEvalReport.thresholds` holds the `nli` leaves as read,
  `metrics` holds `{model_id: {leaf: value, ...}, "per_dataset": ..., "diagnostics": ...}`, and
  `gate_status` is `measure` while every leaf is `measure`. Each leaf carries `would_pass`. If any leaf
  is `enforce` (v0.3.4 on), `gate_status` is `fail` when an enforced leaf fails, else `pass`. A leaf
  whose bound is `null` reports `would_pass: null`.
- **D-10. What the report holds and never holds.** MNLI and SNLI appear only as aggregates (TJ, v0.2.0
  Q1 B): counts, rates, confusion matrices, ECE bins, the files' sha256 and row counts, no premise or
  hypothesis text. Chemistry misses are listed by row index, `premise_node_id`, gold label and route
  (the text is already in the repository). Run facts: run id, git sha, both model revisions as loaded
  (`model_revision`), the dev sha256s checked against `calibrated.dev_sha256s`, and peak RSS from
  `resource.getrusage(RUSAGE_SELF).ru_maxrss` (the host queue does not record RSS).
- **D-11. Inputs and fail-loud preflight.** The dev files come from `HAKF_NLI_DEV` as in v0.2.0
  (outside the repository; `tests/live/conftest.py` `dev_paths` and `live_env` are reused: missing
  `HF_HUB_OFFLINE=1`/`TRANSFORMERS_OFFLINE=1`, an unset or in-repo path is a named failure, never a
  skip, US-223). A dev file whose sha256 is not in the model's `calibrated.dev_sha256s` fails before any
  model loads: ECE against a temperature fitted on other data is meaningless. `check_cross_encoder()`
  runs before the first load.

### 2.2 TJ's decisions (binding)

TJ answered row `qitem-20261204161453-a8f892fa12d12c06` through advisor-lead@kernel on 12-04 between
about 16:40Z and 17:50Z (relay row `qitem-20261204174819-a7f3886d`). Verbatim:
- **E1:** "evals/ script (Recommended)" → **A**.
- **E2:** "Why do we want to drop these? ELI5". The advisor explained, and also offered keeping only SciNLI
  as a rough, non-gating side number. TJ chose "Drop all three (Recommended)" → **A**. The reasons are
  below. Dropped is recorded, not permanent: any of the three can come back in a later release, for
  example v0.3.4, under a licence check.
- **E3:** "Two queued jobs (Recommended)" → **A**.
- **E4:** "Chemistry data (Recommended)" → **A**.

Slice 04 is therefore out of scope. The four questions as they were asked:

- **E1. The eval's home.** A: `evals/nli_eval.py` plus the `live_offline` test, no `src/` change
  (recommended, D-1). B: a `hakf eval nli` CLI verb, which needs a one-time exception to ADR-0023 like
  ADR-0028. C: both, the verb a thin wrapper.
- **E2. ContractNLI, SciNLI, RAGTruth.** A: drop all three from v0.3.3 and record them as dropped
  (recommended: none is chemistry; SciNLI's four classes do not map onto entailment/neutral/
  contradiction; RAGTruth is span-level hallucination detection, not pairs; ContractNLI is
  document-level evidence over contracts). B: a one-time network grant, ADR-0024-style, to read their
  licence pages, then TJ fetches the files and slice 04 adds loaders. C: TJ checks the licences by hand
  and supplies files.
- **E3. The large model under memory pressure.** A: one `live_offline` case per model, run as two
  queued host jobs (`-k base`, then `-k large`), each declaring its RAM and recording its own peak RSS
  (recommended). B: base only in v0.3.3; large waits. C: both models in one queued job.
- **E4. What the gated leaves are computed on.** A: in-domain, as D-7 (recommended). B: pooled over all
  datasets. C: MNLI + SNLI only, chemistry as a diagnostic.

## 3. Scope

### In scope: overnight slices (offline, mock scorer, no network; one at a time)

| Slice | What it builds | Tier A it adds (budget) |
|---|---|---|
| 01 `nli-eval-core` | `evals/nli_eval.py`: chemistry-pair loader (validates each row as `NLIEvalSample`), dev loader (reuses `hakf.calibrate.read_dev`, dedupe and conflict rule as `_dedupe`), `CachedNLIScorer` (fail-closed miss), batched forward/veto-band reverse pre-scoring, per-pair routing (D-2), route→label map, per-dataset confusion matrix and the four rate metrics. `tests/unit/test_nli_eval_core.py`. | ≤ 0.4 s: table scorer only, ≤ 30 synthetic pairs, no gold graph |
| 02 `nli-eval-calibration-latency-mutations` | ECE at configured T and refit T\* on the dev halves (D-4); p95 timer with an injected clock (D-6); `MUT-NUM` and `MUT-TEMP` routing over `load_gold` (D-5); peak RSS reader; model-config builder (D-8). `tests/unit/test_nli_eval_metrics.py`. | ≤ 0.4 s: injected timer; mutation routing tested on 2 hand-built cases, not the full mutator run |
| 03 `nli-eval-report-and-live` | Report assembly (D-9, D-10), leaf evaluation from `load_thresholds`, `write_report` to `v0.3.3`, the Markdown view, the dev-sha preflight (D-11), `tests/live/test_nli_eval_live.py` (`live_offline`, one case per model in `nli.models`), the runbook in `evals/README` or the README "Test tiers" section with the host-queue command. `tests/unit/test_nli_eval_report.py`. | ≤ 0.3 s; the live test is collected and skipped |

Total Tier A budget ≤ 1.1 s against the 3.65 s margin (116.35 s of 120 s). Each slice's audit records
`uv run python -m evals.time_offline` before and after.

### TJ-run steps (no seat runs these)

- **R1. Run the eval** on his machine, through the host queue, once per model (TJ E3 A):
  ```
  python3 ~/.openrig/specs/metis-hakf-hacf/bin/hacf-host.py job run --job hakf-nli-eval-base \
    --ram-mb 3000 --rig metis-hakf-hacf -- env HAKF_LIVE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
    HAKF_NLI_DEV=<mnli>:<snli> uv run pytest -m live_offline tests/live/test_nli_eval_live.py -k base
  ```
  and the same with `-k large` and a larger `--ram-mb` (the slice 03 runbook carries the exact lines; the
  RAM figures are estimates the first run's peak RSS corrects). No paid API is called, so no spend.
  Expected wall time is of the order of v0.2.0's calibration run (both models, about 2 h) plus the
  veto-band reverse pass.
- **R2. Review the report** in `tests/candidate_outputs/v0.3.3/<run_id>/`. TJ decides which `nli` leaves
  become `enforce` in v0.3.4 and the `cpu_p95_ms_batch16` bound, applied as a patch to
  `config/evals.yaml` in v0.3.4 (or by TJ directly). Any triage temperature patch is TJ's to apply.

### What gates the v0.3.3 tag

- Slices 01-03 audited; the offline suite green; `uv run python -m evals.time_gate` exits 0 on a quiet
  host (ADR-0027; unknown does not count).
- R1 done: the report exists for the configured model, with every `nli` leaf, its bound and
  `would_pass`, written with the socket guard on.
- R2 done: TJ's review, and his choice of blocking leaves for v0.3.4, recorded in the master plan's
  Change Log.
- `git diff 322acce -- config/triage.yaml src/` is empty unless TJ applied a patch himself.
- Tags in order: v0.2.0, v0.3.0, v0.3.1 and v0.3.2 first.

### Out of scope (each in a named version)

- Enforcing any `nli` leaf: v0.3.4, after R2.
- Changing Stage B thresholds or the temperature: TJ's patch, or v0.5.0 threshold work.
- ONNX, GPU or MPS timing: v0.5.0 (ADR-0002, TJ v0.2.0 Q2 A).
- Judge evaluation, `MUT-KIN` and `MUT-PROV` judging: v0.3.4.
- A `hakf eval` CLI verb (TJ E1 A).
- ContractNLI, SciNLI and RAGTruth (TJ E2 A): dropped for v0.3.3; a later release may bring them back under a licence check.

## 4. User Stories (Atomic)

| ID | User Story | Acceptance Criteria | Priority |
|---|---|---|---|
| US-3301 | As TJ, I want one command that scores Stage B on the real weights | The `live_offline` test runs per model under `HAKF_LIVE=1`, offline env set, socket guard on; with `HAKF_LIVE` unset it is skipped | P0 |
| US-3302 | As TJ, I want Stage B's decisions measured, not just the model's argmax | Each pair is routed by `StageBTriageEngine.route` with the configured thresholds and veto; a Tier A test shows the cached route equals the uncached route for every pair of a fixture set | P0 |
| US-3303 | As TJ, I want contradiction recall and precision, SKIP precision and yield, per dataset | Confusion matrix and the four rates per dataset; gated values from D-7; n beside every rate; a rate with an empty denominator is `null`, not 0 | P0 |
| US-3304 | As TJ, I want `MUT-NUM` recall from the v0.3.2 mutator | 17 seed-0 cases routed with retrieval over the gold nodes; misses listed by case id; `MUT-TEMP` Stage B recall as a diagnostic | P0 |
| US-3305 | As TJ, I want ECE after T\* from the existing calibration code | Uses `hakf.calibrate.fit_temperature`/`ece`/`split_half`; gated ECE is at the configured T on the eval half; refit T\* and its ECE shown; no new fitter | P0 |
| US-3306 | As TJ, I want a CPU p95 for 16 claims | 3 warm-up + 50 timed `score()` calls of 16 pairs; p95, threads, CPU and load recorded; bound stays `null` | P0 |
| US-3307 | As TJ, I want the report where candidates wait for me | `write_report(report, "v0.3.3", run_id)`; refuses anything outside `tests/candidate_outputs/`; secret scan; JSON plus Markdown | P0 |
| US-3308 | As TJ, I want each leaf compared to its bound without anything being enforced | Every `nli` leaf present with value, bound, status and `would_pass`; `gate_status` `measure` while all leaves are `measure` | P0 |
| US-3309 | As TJ, I want no MNLI/SNLI text in the report | A Tier A test writes a report from a fixture dev set and finds none of its premise/hypothesis strings in the output | P0 |
| US-3310 | As TJ, I want a wrong input to fail before a model loads | Missing env, in-repo dev path, a dev sha256 not in `calibrated.dev_sha256s`, or a cache miss fails with a named reason | P0 |
| US-3311 | As the lead, I want the memory cost recorded | Peak RSS (MiB) per model in the report | P1 |
| US-3312 | As TJ, I want the triage config left alone | The eval never writes `config/triage.yaml`; a refit only proposes a patch as text | P0 |

## 5. Technical Specifications

### 5.1 Architecture and trade-offs

D-1..D-11 above. The rejected alternatives, for the red team:
- **Run `hakf calibrate nli` as a subprocess for ECE.** Rejected: it scores every dev pair again (about
  an hour per model), and its record is the calibration report, not the Stage B one.
- **Score MNLI/SNLI by model argmax only.** Rejected: that measures the model, not Stage B; the numeric
  check, thresholds and veto are what ship.
- **Route the chemistry pairs against the whole gold node.** Rejected for the gated numbers: the node's
  other sentences can entail a hypothesis labelled neutral against one sentence, which would count as a
  false SKIP. The end-to-end path is measured by D-5 instead.

### 5.2 Blast radius

`python3 .agents/scripts/hyper_ledger.py impact --nodes hakf_evals` → `["hakf_evals"]`. New files go
under `hakf_evals` (`evals/nli_eval.py`, its unit tests) and the live test under the node that owns
`tests/live/` (resolve maps it). Product modules are imported read-only: `hakf.calibrate`,
`hakf.curate.triage`, `hakf.curate.nli`, `hakf.curate.retrieval`, `hakf.live.outputs`,
`hakf.live.preflight`; `--files src/hakf/calibrate.py` reaches `hakf_triage` and nine more, which is
why none of them is edited. No change to `evals/schemas.py`, `evals/thresholds.py` or
`config/evals.yaml` (the seven `nli` leaves already exist).

### 5.3 Contracts

- `CachedNLIScorer(table: Mapping[str, Sequence[float]])` satisfies `NLIScorer`; returns logits in
  `LABELS` order; `KeyError`-derived `NLIEvalError` on a miss.
- `route_pair(premise, hypothesis, scorer, cfg) -> Route` and `route_label(Route) -> NLILabel`.
- `run_nli_eval(model_id, scorer, cfg, chem_pairs, dev_sets, mutations, *, timer, clock) -> dict`
  (the per-model metrics block); `build_report(...) -> NLIEvalReport`.
- Metric names are exactly the `nli` leaf names in `evals/thresholds.py` `LEAVES["nli"]`.

### 5.4 Dependencies

No new dependency. Weights and dev files are on TJ's machine already (v0.2.0 T1/T2). `torch` CPU and
`sentence-transformers` are in the `triage` extra. The host queue is
`~/.openrig/specs/metis-hakf-hacf/bin/hacf-host.py`.

## 6. Negative Constraints

- **DO NOT** change any file under `src/` (ADR-0023); a failing new test with a product root cause stops
  the slice for a lead replan.
- **DO NOT** write `config/triage.yaml`, or change `config/evals.yaml`, `evals/schemas.py` or
  `evals/thresholds.py`.
- **DO NOT** download weights or datasets, or add a loader that can (RT-M06); no network in any test.
- **DO NOT** load a model in Tier A; Tier A uses table scorers only.
- **DO NOT** add a pytest marker; Tier B is `live_offline`.
- **DO NOT** add a second temperature fitter or ECE implementation.
- **DO NOT** put MNLI or SNLI text in any report, log or committed file.
- **DO NOT** import RAGAS, DeepEval, `hypernetx` or `dspy` on this path.
- **DO NOT** promote anything from `tests/candidate_outputs/`; only TJ does.

## 7. Risks & Mitigation

| Risk | Mitigation |
|---|---|
| Tier A breaches 120 s (margin 3.65 s) | Per-slice budgets (≤ 1.1 s total), no model or gold publish in Tier A, `evals.time_offline` recorded per audit |
| The large model on CPU exhausts memory on a shared host | Separate queued job per model with declared RAM and peak RSS recorded (TJ E3 A) |
| ~20 k pairs make the run long | Batched pre-scoring; reverse pass only for the veto band; same order as v0.2.0's calibration run |
| 116 chemistry pairs give coarse rates (1/48 per contradiction) | n shown beside every rate; misses listed; TJ sets enforcement knowing the granularity |
| The configured T was fitted on the same dev files | Gated ECE uses only the eval half (D-4) |
| A cached route differs from a live route | Equality test in Tier A (US-3302); a miss fails closed |
| `MUT-NUM` recall reads as a model score | The report states it measures retrieval and alignment, since the numeric check runs first |

## 8. Success Metrics

- The report exists for the configured model with all seven `nli` leaves, each with value, bound and
  `would_pass`, and the per-dataset breakdown.
- Tier A grows by ≤ 1.1 s; `evals.time_gate` exits 0 on a quiet host.
- `config/triage.yaml` and `src/` unchanged since `322acce`.
- TJ's R2 decision on the v0.3.4 blocking leaves is recorded.
