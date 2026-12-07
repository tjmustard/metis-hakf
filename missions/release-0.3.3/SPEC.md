---
id: OPR.0.3.3
mission: release-0.3.3
stage: wip
verified: "2026-12-04 against scaffold (hyper_scope mission create)"
created: "2026-12-04"
intent: "Tier B: a live_offline eval that scores StageBTriageEngine with the local ModernCE weights on the chemistry NLI pairs, MNLI/SNLI dev and the v0.3.2 MUT-NUM mutations, and writes a measure-mode report for TJ."
depends_on: []
hacf_schema: 1
hacf_type: SuperPRD
hacf_status: compiled
node_id: null
lore_refs: [ADR-0002, ADR-0012, ADR-0023, ADR-0024, ADR-0026, ADR-0027, STORY-0007]
hacf_source: {draft: spec/active/Draft_PRD.md}
---

# SuperPRD: HAKF (Metis) v0.3.3 — Tier B, the in-domain NLI evaluation

## Intent

Measure what Stage B (`StageBTriageEngine`) **decides** when it runs on the real local NLI weights, so TJ can
choose which `nli` leaves block from v0.3.4 on. The release is one eval library under `evals/`, one
`live_offline` test that TJ runs on his machine through the host queue with the socket guard on, and a
measure-mode report in `tests/candidate_outputs/v0.3.3/<run_id>/` that holds every `config/evals.yaml` `nli`
leaf with its value, bound, n, miss count, interval and `would_pass`. Nothing is enforced in this release
(TJ, TE Q4: measure, then enforce). `src/` and `config/triage.yaml` are not changed (ADR-0023, TJ E1 A).

- **Base:** `322acce` (the v0.3.2 line plus the HACF v0.6.9 kit). **Branch:** `feature/hakf-v0.3.3`. Only the
  lead pushes. The `-live` worktrees are never touched by a seat.
- **What this file is for:** the compiled mission SuperPRD for feature `hakf-v0.3.3`, built by spec-resolve
  (row `qitem-20261204175557-87566fb2`) from the architect's Draft PRD and the red team's report (copies at
  `~/.hacf/metis-hakf-hacf/drafts/release-0.3.3/`). Each slice's `SPEC.md` is its MiniPRD. §5.0 is the
  trade-off log: every High and Medium finding is folded in or rejected there with a checkable reason.

## 1. Introduction & Goals

### Problem
Every Stage B test so far runs on `MockNLIScorer`. The real models were used only to fit a temperature
(v0.2.0 T3) and to time Stage B on one example (v0.2.0 T3 bench). Nobody has measured what Stage B decides
with the real weights: how many contradictions it misses, how often a SKIP is wrong, whether the calibrated
temperature still holds, and what a batch of 16 costs on this CPU. The targets are already `nli` leaves in
`config/evals.yaml`, all `status: measure`, with no harness that produces them.

### Solution overview
- **`evals/nli_eval.py`** (outside the wheel): loaders, an exact-key fail-closed `CachedNLIScorer`, a
  pre-scoring driver that learns every pair the engine asks for **from the engine itself** (R33-03), routing
  in two premise forms (sentence and whole node, R33-01), the metrics with n, misses and Wilson intervals, the
  calibration integrity check, the latency timer, the mutation routing, and the report assembly. It imports
  product code read-only.
- **`tests/live/test_nli_eval_live.py`** (`live_offline`, one case per configured model, explicit ids
  `base` and `large`, one model per process): the only entry point that loads weights.
- **The report:** one `NLIEvalReport` per run (per model) through `evals.reports.write_report`, plus a
  Markdown view in the same run directory, re-scanned for secrets. TJ reads it at R2.

### Audience
TJ (runs R1, reads the report, chooses the v0.3.4 gates and the premise form at R2); the v0.3.4 architect
(the blocking baselines); the v0.5.0 architect (the first per-label evidence for `threshold-v0.5.0`).

### What the numbers are and are not (stated in every report header)
The gated chemistry rates measure Stage B's **decision rule** with retrieval held fixed, in two premise
forms: the one-sentence premise of the pair, and the whole gold node named by `premise_node_id` (the text
production scores against). They are not end-to-end curate. At these n a gate is a miss-count gate (R33-07).

## 2. Confidence Mandate

**Score: 9/10.** Every High and Medium finding has a decision in §5.0, derived from the code read
(`src/hakf/curate/{triage,nli}.py`, `src/hakf/calibrate.py`, `evals/{reports,schemas,thresholds,mutator,
corpus}.py`, `tests/live/conftest.py`, `config/{triage,evals}.yaml`, `hacf-host.py job run --help`). Held back
one point: the large model's real peak RSS and the run's wall time are unmeasured until R1, so the R1
runbook's `--ram-mb` for the large job is an estimate, labelled as one (R33-02).

### 2.1 TJ's decisions (binding; quoted from the Draft §2.2)
TJ answered row `qitem-20261204161453-a8f892fa12d12c06` (relay `qitem-20261204174819-a7f3886d`):
- **E1:** "evals/ script (Recommended)" → **A**: `evals/nli_eval.py` plus the `live_offline` test, no `src/`
  change.
- **E2:** "Drop all three (Recommended)" → **A**: ContractNLI, SciNLI and RAGTruth are dropped from v0.3.3 and
  recorded as dropped, not permanently excluded; a later release (for example v0.3.4) may bring one back
  under a licence check.
- **E3:** "Two queued jobs (Recommended)" → **A**: one `live_offline` case per model, two queued host jobs,
  base then large, each recording its own peak RSS.
- **E4:** "Chemistry data (Recommended)" → **A**: the gated leaves are computed in-domain; the option's own
  text says "ECE comes from the MNLI+SNLI eval half because 116 rows is too few for a stable 15-bin ECE".

### 2.2 Lead rulings on the red team's "Needs TJ" items (row `qitem-20261204175557-87566fb2`)
- **H1:** compute and report **both** premise forms; which one gates in v0.3.4 is TJ's choice at R2, and the
  report puts the two side by side (R33-01).
- **M3:** settled by TJ's E4 A text quoted above; add the label-order check and the stored-`calibrated.ece`
  integrity assertion (R33-05).
- **M4:** the hold-out question is a v0.3.4/v0.5.0 decision for TJ at R2 (§3 "R2 review list"); v0.3.3
  reports intervals and miss counts beside each rate (R33-07).

### 2.3 Settled by the architect and kept (Draft D-1..D-11, amended by §5.0)
D-1 (home in `evals/`), D-2 (one pair through the real engine, retrieval held fixed), D-4 (calibration reuse,
gated ECE at the configured T on the eval half), D-7 (gated data), D-8 (gated model is `nli.model`) and D-11
(fail-loud preflight) stand as amended in §5.0 and §5.1.

## 3. Scope

### In scope: overnight slices (offline, table scorers, no network; one at a time, in order)

| Slice | What it builds | Tier A it adds (budget) |
|---|---|---|
| 01 `nli-eval-core` (OPR.0.3.3.1) | `evals/nli_eval.py` core: chemistry and dev loaders; `exact_key` and the fail-closed `CachedNLIScorer`; the multi-round pre-scoring driver (R33-03); sentence-form and node-form routing (R33-01); the decompose rule (R33-17); the route→label map; per-dataset confusion matrices, the four rates with n, misses and Wilson intervals; the per-reason and per-mutation breakdown (R33-19); text-free errors (R33-10). `tests/unit/test_nli_eval_core.py`. | ≤ 0.4 s |
| 02 `nli-eval-calibration-latency-mutations` (OPR.0.3.3.2) | Gated and refit ECE on the dev halves with the integrity and label-order checks and class-wise reliability (R33-05); the latency timer in two batch shapes with the load guard (R33-08); `MUT-NUM`/`MUT-TEMP` extraction and routing over the gold nodes (R33-06); the per-model config builder (R33-04); the batched-vs-per-call comparator (R33-14); the RSS reader (R33-16). `tests/unit/test_nli_eval_metrics.py`. | ≤ 0.4 s |
| 03 `nli-eval-report-and-live` (OPR.0.3.3.3) | Leaf evaluation with the null rules (R33-09); `build_report` and the Markdown view with the re-scan (R33-11); the dev-sha set preflight (R33-13); the `run_dir_v033` fixture; `tests/live/test_nli_eval_live.py` (explicit ids, one model per process); the README R1 runbook (R33-02). `tests/unit/test_nli_eval_report.py`. | ≤ 0.3 s; the live test is collected and skipped |
| 04 `purge-tty-dev-fd` (OPR.0.3.3.4, replan R33-25) | Test-only: `tests/unit/test_purge_tty.py` counts the child's descriptors through `/dev/fd` (fallback `/proc/self/fd` only when `/dev/fd` is missing) with a liveness probe, so the fd-leak check is as strict on macOS as on Linux. No `src/`, `config/` or `uv.lock` change. | about 0 s (no test added) |

**Total Tier A budget ≤ 1.1 s** (R33-12 for how it is measured). No weights, no network and no
`load_gold` publish in Tier A.

### TJ-run steps (no seat runs these)

- **R1. Run the eval**, once per model, as two host-queue jobs, base first (TJ E3 A). The exact lines are in
  the README section slice 03 writes, and are these (R33-02):
  ```
  uv sync --frozen --extra triage      # once, warms the cache; network allowed here only
  : "${HAKF_NLI_DEV:?export HAKF_NLI_DEV=<mnli dev_mismatched>:<snli dev> first, as for T3}"
  H=~/.openrig/specs/metis-hakf-hacf/bin/hacf-host.py
  python3 $H job run --job hakf-nli-eval-base --ram-mb 4096 --wait-s 7200 --rig metis-hakf-hacf -- \
    env HAKF_LIVE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 UV_OFFLINE=1 HAKF_NLI_DEV="$HAKF_NLI_DEV" \
    uv run --frozen --extra triage pytest -m live_offline "tests/live/test_nli_eval_live.py::test_nli_eval[base]" \
  && python3 $H job run --job hakf-nli-eval-large --ram-mb 8192 --wait-s 7200 --rig metis-hakf-hacf -- \
    env HAKF_LIVE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 UV_OFFLINE=1 HAKF_NLI_DEV="$HAKF_NLI_DEV" \
    uv run --frozen --extra triage pytest -m live_offline "tests/live/test_nli_eval_live.py::test_nli_eval[large]"
  ```
  It runs as written in a shell where `HAKF_NLI_DEV` names the two dev files (the T3 setting); the first line
  stops with a message when it is unset. The `&&` enqueues the large job only after the base job **exits 0**, so the large ticket never waits behind
  base and cannot time out on it. Exit **75** is `host busy`: nothing ran, run the same line again. No paid API
  is called, so there is no spend. R1 starts only after slice 03 is audited, and never while a slice audit's
  `evals.time_gate` is running on this host.
- **R2. Review** the two reports. TJ decides, recorded in the master plan's Change Log:
  1. which `nli` leaves become `enforce` in v0.3.4;
  2. which premise form gates `contradiction_recall` and `skip_yield` (sentence or node; R33-01);
  3. which batch shape the `cpu_p95_ms_batch16` bound applies to, and the bound (R33-08);
  4. whether a held-out split of the 116 chemistry pairs is reserved from v0.5.0 threshold tuning before
     v0.3.4 enforces on them (M4, R33-07);
  5. whether to apply any refit-temperature patch the report proposes (text only; TJ's to apply);
  6. the `--ram-mb` for future large-model jobs, from the recorded peak RSS (R33-02).

### What gates the v0.3.3 tag

- Slices 01-04 audited; the offline suite green; `uv run python -m evals.time_gate` exits 0 on a quiet host
  (ADR-0027; unknown does not count).
- R1 done: the base report exists with every `nli` leaf, its bound and `would_pass`, written with the socket
  guard on, from a run with `UV_OFFLINE=1`; the R33-05 calibration integrity check passed in that run. The
  large report is wanted for R2 but does not block the tag if its job could not be admitted (TJ notes why).
- R2 done and recorded.
- The R33-24 own-commit check holds for `src/ config/triage.yaml config/evals.yaml uv.lock` (no plain
  `git diff 322acce`: released versions arrive by merge), unless TJ applied a patch himself.
- Tags in order: v0.2.0, v0.3.0, v0.3.1 and v0.3.2 first.

### Out of scope (each in a named version)
- Enforcing any `nli` leaf: v0.3.4, after R2.
- Changing Stage B thresholds or the temperature: TJ's patch, or v0.5.0 threshold work.
- ONNX, GPU or MPS timing: v0.5.0 (ADR-0002, TJ v0.2.0 Q2 A).
- Judge evaluation, `MUT-KIN` and `MUT-PROV` judging: v0.3.4.
- A `hakf eval` CLI verb (TJ E1 A).
- ContractNLI, SciNLI and RAGTruth (TJ E2 A): dropped for v0.3.3; a later release may bring them back under
  a licence check.
- A tool that compares the base and large reports: TJ reads the two Markdown views side by side at R2 (R33-11).

## 4. User Stories (Atomic)

The Draft's US-3301..US-3312, amended by §5.0 (changed text is marked with its R-id), and US-3313..US-3320
added from the red team.

| ID | User Story | Acceptance Criteria (as compiled) | Slice |
|---|---|---|---|
| US-3301 | One command scores Stage B on the real weights | The `live_offline` test has one case per model with explicit ids `base` and `large` (R33-15); under `HAKF_LIVE=1` with the offline env set it runs, socket guard on; without `HAKF_LIVE` it is skipped. A second model in the same process fails with a named reason (R33-11) | 03 |
| US-3302 | Stage B's decisions measured, not the model's argmax | Every pair is routed by `StageBTriageEngine.route` with the per-model config; **(R33-03)** the pair set the engine asks for is learned from the engine by the driver, never re-derived; a Tier A test routes band-edge pairs (`p_entail` exactly 0.6 and 0.9, `p_contra` exactly 0.5, a numeric short-circuit) and asserts every key the engine requests was pre-scored and that the cached route equals the direct route on the same table scorer | 01 |
| US-3303 | Contradiction recall and precision, SKIP precision and yield, per dataset | Confusion matrix and the four rates per dataset; gated values from D-7; n, miss count and a Wilson 95 % interval beside every rate (R33-07); an empty denominator gives `null`, never 0 | 01 |
| US-3304 | `MUT-NUM` recall from the v0.3.2 mutator | **(R33-06)** the mutated sentence is extracted by the rule in slice 02; cases routed with k = 5 retrieval over the gold nodes through the driver; misses listed by case id; n and the mutator's `skipped` counter reported; beside it, the recall of the 18 chemistry `numeric` rows and the share of all CONTRADICTION routes whose reason is `numeric`; `MUT-TEMP` Stage B recall as a diagnostic | 02, 03 |
| US-3305 | ECE after T\* from the existing calibration code | Uses `hakf.calibrate.fit_temperature`/`ece`/`split_half`; gated ECE at the configured T on the eval half; refit T\* and its ECE shown; **(R33-05)** integrity check against `calibrated.ece`/`calibrated.n` and the label-order permutation check before any chemistry routing; class-wise reliability for entailment and contradiction as a diagnostic, computed with the same `ece` | 02 |
| US-3306 | A CPU p95 for 16 pairs | **(R33-08)** two shapes, `sentence16` (chemistry pairs) and `node16` (whole gold node × hypothesis); 3 warm-up + 50 timed `score()` calls each; p95, threads, CPU model and load per CPU before and after; a shape measured while load exceeds `offline.busy_load1_per_cpu` reads `null` with reason `busy`; the leaf holds `node16`; the bound stays `null` | 02, 03 |
| US-3307 | The report where candidates wait | `write_report(report, "v0.3.3", run_id)`; refuses anything outside `tests/candidate_outputs/`; **(R33-11)** the Markdown view is written into the same run directory and the directory is scanned again; a hit removes both files and fails | 03 |
| US-3308 | Each leaf compared to its bound, nothing enforced | Every `nli` leaf with value, bound, status and `would_pass`; **(R33-09)** null value with a non-null bound → `would_pass: false`; null bound → `would_pass: null`; `gate_status` is `measure` while every leaf is `measure`, and when any leaf is `enforce` it is `fail` if an enforced leaf's `would_pass` is not `true`, else `pass` | 03 |
| US-3309 | No MNLI/SNLI text anywhere | A Tier A test writes a full report from a fixture dev set and finds none of its premise or hypothesis strings in **any file of the run directory** (R33-10); `NLIEvalError` messages carry only the dataset name, row index and key | 01, 03 |
| US-3310 | A wrong input fails before a model loads | Missing env, in-repo dev path, **(R33-13)** a supplied dev-sha set not equal to `calibrated.dev_sha256s`, a premise node id not in the gold graph, or a cache miss fails with a named reason; the live test fails via `pytest.fail(..., pytrace=False)` | 01, 03 |
| US-3311 | The memory cost recorded | Peak RSS (MiB) of the run's process, labelled process-wide, in the report (R33-11, R33-16) | 02, 03 |
| US-3312 | The triage config left alone | The eval never writes `config/triage.yaml`; a refit only proposes a patch as text | 02 |
| US-3313 | Both premise forms side by side | **(R33-01)** `contradiction_recall` and `skip_yield` are computed in sentence form and node form (48 + 38 rows), with the delta, in one table; precisions stay sentence form; the leaf value is the sentence form and the report says the form choice is TJ's at R2 | 01, 03 |
| US-3314 | The right weights, provably | **(R33-04)** each model's config is `dataclasses.replace(cfg, model=id, temperature=…, label_order=…, revision=…)`; Tier A asserts `cfg.model == id` for every `nli.models` entry; the live test asserts `scorer.model_id == id` before scoring | 02, 03 |
| US-3315 | One report per run | **(R33-11)** a run scores one model and writes one report; it marks `gating: true` only when the model is `nli.model` | 03 |
| US-3316 | The mutation leaf is honest about what it measures | **(R33-06)** the report states that `mut_num_recall` measures retrieval and sentence alignment under the numeric rule, with the two comparison numbers of US-3304 beside it | 03 |
| US-3317 | Batched scoring checked against production's per-call scoring | **(R33-14)** a fixed 64-pair chemistry sample is re-scored one pair per call; max abs logit difference and route flips are reported | 02, 03 |
| US-3318 | Heavy imports stay out of Tier A | **(R33-16)** no module-level `torch`, `sentence_transformers` or `resource` import in `evals/nli_eval.py` or the live module; an `ast` test pins it | 01, 03 |
| US-3319 | A preflight for gold ids | Every chemistry `premise_node_id` resolves to a gold node before any model loads | 01, 03 |
| US-3320 | Per-reason and per-mutation recall | **(R33-19)** chemistry contradiction recall broken down by route reason (`numeric`, `nli`, `veto`) and by the row's `mutation` | 01 |

## 5. Technical Specifications

### 5.0 Trade-off log (resolve; every red-team finding)
"Accept" means the red team's recommendation is adopted as written in its report (copy at
`~/.hacf/metis-hakf-hacf/drafts/release-0.3.3/RedTeam_Report.md`), refined by the text here. Slices cite R-ids.

| R | Finding (sev) | Decision |
|---|---|---|
| R33-01 | H1 (High) sentence premise vs whole-node premise | **Lead ruling: compute both.** Node form routes each of the 48 contradiction and 38 entailment chemistry rows against a one-node `HybridNodeIndex` of the gold node named by `premise_node_id` (from `evals.corpus.load_gold(examples/chem-cat-opt-v1)`, no publish), candidates `[(ref, 1.0)]`, same engine and driver. `contradiction_recall` and `skip_yield` are reported in both forms with the delta, in one "premise form" table at the top of the Markdown; the two precisions stay sentence form (neutral gold rows can be entailed by a node's other sentences). The leaf value stays the sentence form in v0.3.3, and the table says "which form gates in v0.3.4 is TJ's choice at R2". The §5.1 rejection in the Draft is narrowed to the neutral rows. Cost: 86 more forward pairs per model, with long premises |
| R33-02 | H2 (High) R1 not runnable as written | Accept, with the runbook in §3 R1. (1) `UV_OFFLINE=1 uv run --frozen --extra triage`, and a one-time `uv sync --frozen --extra triage` cache warm, as README T3/T4. (2) **RAM, honestly:** admission is `MemAvailable ≥ max(6144, ram_mb + 2048)` and is not a cap. No peak RSS for either model has ever been measured (the host queue records none; v0.2.0 T3 did not). Base gets `--ram-mb 4096`, so admission is exactly the 6144 MB floor. Large gets `--ram-mb 8192` (admission 10240 MB), an estimate above the floor for ModernCE-large with `max_length` 1024 node-form batches, labelled as an estimate in the README; the peak RSS each run records replaces both figures at R2. (3) **Order, not a raised wait:** the large job is enqueued by `&&` only after the base job exits 0, so it never queues behind base; `--wait-s 7200` (the real flag, per `job run --help`) on each covers another rig's heavy job and is not a change to `HACF_HEAVY_WAIT_S`, which no one raises. (4) Exit 75 = not run, re-run the line. (5) Selection by pytest node id (R33-15). (6) R1 never overlaps a slice audit's `time_gate`. The README's line is the one in §3, character for character, and a Tier A README test pins its flags |
| R33-03 | M1 (Med) veto-band rule re-implemented | Accept the engine-derived driver. `prescore(items, real_scorer, batch_size)` runs rounds: route every item with a `RecordingScorer` over the cache so far, which returns cached logits and, on a miss, records the exact pair and aborts that item (a private exception the driver catches); batch-score the recorded pairs with the real scorer; repeat. Round 1 learns the forward pairs, round 2 the reverse (veto-band) pairs; a third round with any miss raises `NLIEvalError("driver_not_converged", …)`. **The round bound is amended by R33-23** (a miss after round `2 + c`, `c` the most candidates an item routes against). Final routing uses the strict `CachedNLIScorer`. The cache is **in memory, one per model per process**, never persisted. Keys are `exact_key(premise, hypothesis)` = sha256 of the raw texts joined by NUL, **not** `pair_key`, so two chemistry rows differing only by case are scored separately. The temperature is the engine's own (per-model config), so no T mismatch is possible |
| R33-04 | M2 (Med) model not swapped | Accept as written (US-3314). `model_config(model_id, path)` in `evals/nli_eval.py` mirrors the replace that `hakf.cli._calibration_scorer` does, but with the entry's own `label_order` |
| R33-05 | M3 (Med) label order and stored ECE | **Settled by TJ E4 A** (§2.1): `ece` is computed on the MNLI+SNLI eval half. Added: (a) **integrity check**: the eval-half n equals `calibrated.n` exactly, and the recomputed ECE at the configured T is within 0.002 absolute of `calibrated.ece` (the stored value was taken at the unrounded T\*; the configured T is its rounding); a mismatch fails with `calibration_integrity` naming the two numbers and n, before any chemistry routing (aggregates only). (b) **label-order check**: the argmax accuracy of each of the six permutations of the cached `LABELS`-order eval-half logits (via `reorder_logits`) against the identity; a best permutation ≥ `hakf.calibrate.SUSPECT_GAP` above identity fails with `label_order_suspect`. (c) Class-wise reliability for entailment and contradiction, diagnostic only, computed by calling `hakf.calibrate.ece` on the two-column matrix `[1 − p_c, p_c]` with binary labels (no second ECE implementation). The cached logits come from `CrossEncoderNLIScorer.score`, already in `LABELS` order, and are never reordered again |
| R33-06 | M5 (Med) `MUT-NUM` near-tautological, extraction unspecified | Accept. **Extraction:** for `MUT-NUM`, decompose the summary and every section of `before` and `after` nodes (as `triage._sentences` does, via `hakf.curate.claims.decompose`); the mutated sentence is the one sentence of `after` absent from `before`; any other count is `extraction_failed` for that case, reported and counted as a miss. For `MUT-TEMP`, the claim is `after.provenance[-1].quote_snippet`. **Scorer path:** the same driver with retrieval on (`candidates=None`, k = 5, `HybridNodeIndex` over all gold nodes), so forward keys `(node_text(g), claim)` are learned from the engine. **Honesty:** US-3304 and US-3316 comparison numbers. L9: n and the mutator's `skipped` counter are reported, not asserted against 17 |
| R33-07 | M4 (Med) small n, possible in-sample reuse | **Lead ruling:** report a Wilson 95 % interval and the miss count beside every rate, and state in the report that at these n each gate is a miss-count gate (for example 46/48 = 0.958 fails ≥ 0.96). The hold-out decision is item 4 of TJ's R2 list. No split is made in v0.3.3 |
| R33-08 | M6 (Med) latency measures short pairs only | Accept. Two shapes: `sentence16` (16 chemistry pairs, sentence form) and `node16` (16 `(node_text(gold[premise_node_id]), hypothesis)` pairs from the first 16 chemistry rows in file order). The leaf `cpu_p95_ms_batch16` holds `node16`, the production shape; `sentence16` is beside it; the shape choice is R2 item 3. `load1 / os.cpu_count()` is read before and after each shape; when either exceeds `offline.busy_load1_per_cpu.max` (read with `evals.thresholds.load_thresholds`), that shape's p95 is `null` with `unknown: busy` and the raw timings stay in diagnostics |
| R33-09 | M8 (Med) null semantics | Accept as written (US-3308), pinned in Tier A for each combination (value null/non-null × bound null/non-null × status measure/enforce) |
| R33-10 | M9 (Med) dev text through errors and output | Accept as written. `NLIEvalError` takes `(reason, dataset, index, key)` only; the live test fails with `pytest.fail(..., pytrace=False)` for named reasons and asserts nothing on structures that hold dev text; it prints only aggregates. The US-3309 test scans every file in the run directory. §6 gains the constraint |
| R33-11 | M7 (Med) two jobs, two reports, Markdown outside the guard, RSS per process | Accept. One report per run holding only the model that run scored, with `gating` true when it is `nli.model`; the base-vs-large comparison is TJ's at R2 (both Markdowns use the same fixed table order, so they read side by side). The Markdown is written into the run directory returned by `write_report`, then `scan_for_secrets(run_dir, os.environ)` runs again; a hit deletes the report and the Markdown and fails. A new `run_dir_v033` fixture in `tests/live/conftest.py` (the v0.2.0 `run_dir` is untouched). A module-level guard in the live test refuses to load a second model in one process (`one_model_per_process`). RSS is labelled `peak_rss_mib_process` |
| R33-12 | M10 (Med) the 116.35 s / 3.65 s margin is uncited | **The number is rejected; the budget stays.** No source for 116.35 s exists in the repository. The cited Tier A readings are 113.76 s (v0.3.2 slice 07 builder, load1 5.7 → 3.2, `missions/release-0.3.2/NOTES.md`) and 117.29 s (busy host, load1 3.9 → 7.2, `slices/07-kinetic-body-and-watch-stop/proof/07-qa.md`), both at 1771 passed; no quiet-host `evals.time_gate` exists (CHANGELOG "Open before the v0.3.2 tag"). So the margin is 2.71-6.24 s and unknown on a quiet host. Each slice's ≤ budget is measured on **its own new test files**: `uv run --frozen pytest -q -p no:cacheprovider <new files>`, three runs, median of pytest's reported seconds, recorded in NOTES. The audit also records `uv run python -m evals.time_offline` before and after with load (the lead's M10 rule); a whole-suite delta is information, not a breach. A `time_gate` 10 or 11 at mission close goes to the lead, never "fixed" by dropping a test |
| R33-13 | L3 (Low) dev-sha subset accepted | Accept: the set of supplied sha256s must equal `set(calibrated.dev_sha256s)` of **each** configured model; any difference is named before a model loads |
| R33-14 | L4 (Low) batched vs per-call scoring | Accept: 64 chemistry pairs (the first 64 in file order, sentence form) re-scored one pair per call; report max abs logit difference and the count of route flips against the batched result |
| R33-15 | L7 (Low) `-k` substring | Accept: `MODEL_IDS = {"base": "dleemiller/ModernCE-base-nli", "large": "dleemiller/ModernCE-large-nli"}` in the live test; parametrize ids are its keys; R1 selects by node id; a Tier A test asserts its values equal the keys of `load_nli_models(config/triage.yaml)` |
| R33-16 | L6 (Low) collection hygiene | Accept: heavy and Unix-only imports inside function bodies; `peak_rss_mib()` imports `resource` inside and returns `None` where it is missing; `ru_maxrss` is KiB on Linux and bytes on macOS (`sys.platform == "darwin"`) |
| R33-17 | L8 (Low) `decompose` bypassed | Accept: each hypothesis is decomposed; exactly one claim is routed as that claim; zero or several claims excludes the row from the routing rates and counts it in `excluded_multi_claim` per dataset (the ECE uses every row, as `run_calibration` does). The chemistry set must have 0 such rows; a non-zero count there fails |
| R33-18 | L5 (Low) revision not provable | Accept in part: the report records the configured `revision` pin and `model_revision` as loaded (null today), and the R33-04 model id assertion. Hashing weight files is not added: `local_files_only` with a pinned `revision` already fails loud when that snapshot is absent. Residual risk stated in the report |
| R33-19 | L10 (Low) numeric share hidden | Accept as written (US-3320) |
| R33-20 | L1 (Low) master plan body stale | Accept: the v0.3.3 bullets are rewritten in this resolve commit to match E2 A and D-4 |
| R33-21 | L2 (Low) live test's node | Accept: `tests/live/**` belongs to `hakf_scaffold` (`spec/compiled/architecture.yml`), as does `README.md`; `hyper_ledger.py impact --nodes hakf_scaffold` gives all 17 nodes, `--nodes hakf_live` gives `hakf_evals, hakf_live`. The new live test and the conftest fixture add test files only and change no module's behaviour; the audit records them under `hakf_scaffold` and the new `evals/` files under `hakf_evals` |
| R33-22 | §3 "R1 and audits must not overlap"; tag gate additions | Accept: in §3 R1 and the tag gate list |
| R33-23 | Replan (lead row `qitem-20261204205153-cd18e9b9`; slice 01 builder handback `qitem-20261204182818-88fa8cc5`, audit ruling 2 in `qitem-20261204192315-de87b347`, NOTES field note): `_route_node` (`src/hakf/curate/triage.py:217-240`) asks each veto-band reverse pair in its **own** `score` call, one candidate at a time, and `route` (`:191-215`) visits every kept candidate without stopping early. With retrieval (k = 5, R33-06) an item with two or more candidates in the veto band still misses in round 3, so R33-03's "third round" raises `driver_not_converged` on a correct run | **The bound follows what the engine can ask for.** One `route` makes at most `1 + c` scorer calls: one forward batch over its kept candidates, then at most one reverse call per candidate, where `c = min(k, len(candidates))` ≤ `cfg.k`. `prescore` scores the misses of round r, so an item needs at most `1 + c` scoring rounds and one more round that misses nothing. **Rule:** every `prescore` call passes `max_rounds = 2 + c_max`, with `c_max = cfg.k` when any item retrieves (`candidates=None`) and `c_max` = the longest fixed candidate list otherwise (1 for the sentence and node forms and the dev set, so the default `max_rounds=3` is already `2 + 1` there). `prescore` already stops at the first round that misses nothing, so a run takes only the rounds it needs. A miss in round `2 + c_max` is still a defect and raises `driver_not_converged` (fail-closed, bounded). **No slice 01 code changes:** slice 01's `prescore(…, max_rounds=…)` (`evals/nli_eval.py:201-240`) takes the bound as a parameter, and slice 01's own callers route one candidate. Slice 02 owns the change: its mutation routing passes `max_rounds=2 + cfg.k`, and its Tier A test pins the bound exactly (req 4). ADR-0030's decision 2 is amended to match (PROPOSED, not approved) |
| R33-24 | Replan (same lead row; the RT-1406 pattern of v0.3.2's R32-33): released versions arrive on this branch **by merge**. `ca94762` (the forward merge of `feature/hakf-v0.3.2` at `bb88727`, carrying the v0.3.1 release through `48aedf6`) brings `src/hakf/__init__.py` (0.3.0 → 0.3.1) and `uv.lock`; a later forward merge of the v0.3.2 release brings 0.3.2 the same way. So a plain `git diff 322acce -- src/ uv.lock` (§3 tag gate, §8, slice 02 and 03 proofs) is non-empty though no v0.3.3 slice wrote either file | The `src/`, `config/`, `uv.lock` and frozen-`evals/` gates cover **this mission's own commits**; ADR-0023 is unchanged. The **own-commit check**, with `B=322acce` and `P` the gate's path list, passes only when all three steps hold: (1) `git log --first-parent --merges --format=%h $B..HEAD` lists exactly `1b53e59` and `ca94762` (`1b53e59`: the forward merge of the v0.3.2 release, `main` at `c708a81`). **Any later merge into this branch must be appended to this list** in the same commit or the next, before the check is run; (2) `git show --cc --format= <m> -- $P` prints nothing for each listed merge (no hand-made change inside a merge); (3) `git log --first-parent --no-merges --name-only --format= $B..HEAD -- $P \| sort -u` prints nothing. Write `P` out literally (zsh does not split an unquoted `$P`, which makes steps 2-3 vacuously empty). Mission gate `P` = `src/ config/triage.yaml config/evals.yaml uv.lock`; each slice proof names its own `P`. Slice 01 (audited) keeps its wording; this row governs how it is read |
| R33-25 | Replan (lead row `qitem-20261204225005-e813ebba`): TJ's Mac Mini runner trial of the v0.3.2 suite (advisor row `qitem-20261204221234-219ebbb912ebd56a`) had 6 failures in `tests/unit/test_purge_tty.py`: its `_CONFIRM` child script lists `/proc/self/fd` (L45, L50) and macOS has no `/proc`. The six are the five `test_the_confirmation_on_a_real_terminal` cases and `test_without_a_controlling_terminal_it_is_not_interactive` | **Lead ruling:** count through `/dev/fd`, which Linux and macOS both have, falling back to `/proc/self/fd` only when `/dev/fd` is missing; **do not** mark the tests Linux-only; the fd-leak check stays as strict as it is. **Linux equivalence** (resolve, this host): `/dev/fd` is a symlink to `/proc/self/fd`, both list the same descriptors and one more open descriptor raises the count by 1, so Linux needs no compensation. **Strictness elsewhere:** the child probes the listing (open one descriptor, the count must rise by exactly 1 and fall back) and exits non-zero if it does not, so a static `/dev/fd` (0-2 only, as on FreeBSD without `fdescfs`) fails the test instead of passing vacuously. New test-only slice 04 (`hakf_store`'s test file); no `src/`, `config/` or `uv.lock` change; the R33-24 own-commit check is unchanged. Tier A cost about 0 s |

### 5.1 Architecture (the Draft's D-1..D-11 as amended)
- **D-2 + R33-01, R33-17:** sentence form builds a one-node index whose node's `node_text` is exactly the
  premise (empty title, premise as the Context summary, no sections; slice 01 asserts the equality); node form
  uses the gold node as is. Route → label: `SKIP` → entailment, `CONTRADICTION` → contradiction,
  `NOVEL_EXTENSION` → neutral.
- **D-3 → R33-03:** the driver replaces the hand-written band predicate.
- **D-4 + R33-05:** calibration on the dev set; integrity and label-order checks run before routing.
- **D-5 → R33-06. D-6 → R33-08. D-9 → R33-09, R33-11. D-10 + R33-10, R33-18. D-11 + R33-13, US-3319.**
- **Order inside one live run:** preflight (env, dev-sha set, gold ids, `check_cross_encoder()`) → load one
  model (asserted id) → score dev (driver) → calibration integrity and label order → chemistry sentence and
  node forms → mutations → latency → per-call comparator → RSS → report + Markdown + re-scan.

### 5.2 Blast radius
`hyper_ledger.py impact --nodes hakf_evals` → `["hakf_evals"]`; `--nodes hakf_live` → `["hakf_evals",
"hakf_live"]`; `tests/live/**` and `README.md` are `hakf_scaffold` files (R33-21). New files: `evals/nli_eval.py`,
`tests/unit/test_nli_eval_{core,metrics,report}.py`, `tests/live/test_nli_eval_live.py`; edited:
`tests/live/conftest.py` (one fixture and one constant added), `README.md` (the R1 section), and
`missions/release-0.3.3/NOTES.md`. Imported read-only: `hakf.calibrate`, `hakf.curate.{triage,nli,retrieval,
claims}`, `hakf.live.{outputs,preflight}`, `evals.{reports,schemas,thresholds,corpus,mutator}`. Not changed:
`src/`, `config/triage.yaml`, `config/evals.yaml`, `evals/schemas.py`, `evals/thresholds.py`, `pyproject.toml`
markers, `uv.lock`.

### 5.3 Contracts
- `exact_key(premise: str, hypothesis: str) -> str`.
- `CachedNLIScorer(table: Mapping[str, Sequence[float]])` satisfies `NLIScorer`; logits in `LABELS` order;
  a miss raises `NLIEvalError("cache_miss", dataset, index, key)`.
- `NLIEvalError(reason: str, dataset: str | None = None, index: int | None = None, key: str | None = None)`;
  `str()` is `"<reason> dataset=<d> index=<i> key=<k[:12]>"`, never text.
- `prescore(items, scorer, *, batch_size, max_rounds=3) -> dict[str, np.ndarray]` (callers pass `max_rounds = 2 + c_max`, R33-23) where each item can route
  itself with a given scorer; `route_items(items, cached) -> list[Route]`.
- `sentence_node(premise) -> Node`; `route_label(Route) -> NLILabel`.
- `rate(num, den) -> {"value": float | None, "n": int, "misses": int, "ci95": [lo, hi] | None}` (Wilson).
- `model_config(model_id, path) -> TriageConfig`.
- `run_nli_eval(...) -> dict` (one model's metrics block); `build_report(...) -> NLIEvalReport`;
  `report_markdown(report) -> str`; `leaf_status(value, leaf) -> bool | None`; `gate_status(leaves) -> GateStatus`.
- Metric keys are exactly the `nli` leaf names of `evals/thresholds.py` `LEAVES["nli"]`.
- `metrics` = `{"model": id, "gating": bool, "leaves": {leaf: {value, bound, status, would_pass, n, misses,
  ci95}}, "premise_form": {...}, "per_dataset": {...}, "calibration": {...}, "mutations": {...},
  "latency": {...}, "per_call_check": {...}, "run": {...}}`.

### 5.4 Dependencies
No new dependency. Weights and dev files are on TJ's machine (v0.2.0 T1/T2). `torch` CPU and
`sentence-transformers` are in the `triage` extra. The host queue is
`~/.openrig/specs/metis-hakf-hacf/bin/hacf-host.py`.

## 6. Negative Constraints

- **DO NOT** change any file under `src/` (ADR-0023, TJ E1 A); a new test failing for a product cause stops
  the slice for a lead replan.
- **DO NOT** write `config/triage.yaml`, or change `config/evals.yaml`, `evals/schemas.py`, `evals/thresholds.py`
  or the frozen protocols (H6, `tests/unit/test_protocols_frozen.py` passes unchanged).
- **DO NOT** download weights or datasets, or add a loader that can; no network in any test.
- **DO NOT** load a model in Tier A; Tier A uses table scorers only.
- **DO NOT** add a pytest marker; Tier B is `live_offline`.
- **DO NOT** add a second temperature fitter or ECE implementation.
- **DO NOT** put MNLI or SNLI text in any report, log, exception message, test output or committed file.
- **DO NOT** persist the logits cache.
- **DO NOT** import RAGAS, DeepEval, `hypernetx` or `dspy` on this path.
- **DO NOT** write `tests/candidate_outputs/` except from a TJ run; **DO NOT** promote anything from it.
- **DO NOT** raise `HACF_HEAVY_WAIT_S` on the host, in a script or in the README.

## 7. Risks & Mitigation

| Risk | Mitigation |
|---|---|
| Tier A breaches 120 s (margin 2.71-6.24 s, unknown on a quiet host) | Per-slice budgets measured on the new files (R33-12); no model or publish in Tier A; `time_offline` before and after per audit; a breach goes to the lead |
| The sentence-form number passes where production fails | Node form beside it; TJ picks the gating form at R2 (R33-01) |
| The large model exhausts memory | Separate job admitted at 10240 MB, one model per process, peak RSS recorded (R33-02, R33-11) |
| The large job times out behind base | Enqueued by `&&` after base exits 0; exit 75 means re-run (R33-02) |
| The driver and the engine disagree on a reverse pair | The driver learns pairs from the engine; a miss in round `2 + c_max` names the item (R33-03, R33-23) |
| Wrong weights or label order produce plausible numbers | Model id asserted; ECE/n integrity and permutation check before routing (R33-04, R33-05) |
| `mut_num_recall` reads as a model score | Comparison numbers and a stated limit beside it (R33-06) |
| Latency measures short pairs or a busy host | `node16` beside `sentence16`; busy → `null` (R33-08) |
| 116 rows give coarse rates | n, misses and Wilson intervals; R2 hold-out question (R33-07) |
| Dev text leaks through an error | Text-free error type, `pytrace=False`, run-directory-wide scan (R33-10) |

## 8. Success Metrics

- Offline: slices 01-04 audited; Tier A green; each slice inside its budget on its own files (R33-12);
  `test_protocols_frozen.py` unchanged and green; the R33-24 own-commit check holds for `src/ config/triage.yaml
  config/evals.yaml uv.lock` (merge list exactly `1b53e59` and `ca94762` per R33-24, each merge's `git show --cc` empty, own non-merge
  commits touch none of them).
- R1: the base report holds all seven `nli` leaves, each with value, bound, status, `would_pass`, n, misses
  and interval; the premise-form table; the per-dataset breakdown; the calibration integrity result; both
  latency shapes; peak RSS; written with the socket guard on and `UV_OFFLINE=1`.
- R2: TJ's six decisions (§3) recorded in the master plan's Change Log.
- `uv run python -m evals.time_gate` exits 0 on a quiet host before the tag.

## Slices

<!-- BEGIN HACF GENERATED: slices -->
| id | slice | intent |
|---|---|---|
| OPR.0.3.3.1 | slices/01-nli-eval-core | Build the core of evals/nli_eval.py: chemistry and dev loaders, an exact-key fail-closed cache filled by a driver that learns every pair from the engine itself, sentence-form and whole-node-form routing, and per-dataset confusion matrices and rates with n, misses and Wilson intervals, tested with table scorers only. |
| OPR.0.3.3.2 | slices/02-nli-eval-calibration-latency-mutations | Add the gated and refit ECE with the stored-ECE integrity and label-order checks, a two-shape CPU p95 timer with a busy-host guard, MUT-NUM and MUT-TEMP extraction and routing with retrieval over the gold nodes, the per-model config builder, the batched-versus-per-call comparator and the peak-RSS reader, tested with table scorers and injected clocks. |
| OPR.0.3.3.3 | slices/03-nli-eval-report-and-live | Assemble one measure-mode NLIEvalReport per run with every nli leaf, n, misses, interval and would_pass under the null rules, write it and its Markdown inside the candidate-output guard with a second secret scan, and give TJ a live_offline test with explicit model ids, one model per process and a fail-before-load preflight, plus a README runbook he can run unedited. |
| OPR.0.3.3.4 | slices/04-purge-tty-dev-fd | Make tests/unit/test_purge_tty.py count the child's open descriptors through /dev/fd, falling back to /proc/self/fd only when /dev/fd is missing, with a liveness probe so the fd-leak check stays as strict on macOS as on Linux, test-only and never Linux-only. |
<!-- END HACF GENERATED: slices -->

## Status

- compiled
