---
intent: 'Build HAKF (Metis) v0.2.0: real NLI scorers and live judges behind the protocols frozen at v0.1.0, with a temperature-calibration harness, judge cost metering, a triage benchmark and the v0.1.0 audit follow-ups, all buildable and testable offline, plus TJ-run live steps whose outputs land in tests/candidate_outputs/.'
hacf_schema: 1
hacf_type: SuperPRD
hacf_status: draft
lore_refs: [ADR-0002, ADR-0005, ADR-0006, ADR-0007, STORY-0001, STORY-0002]
---

# SuperPRD: HAKF (Metis) v0.2.0 — Real Models, Calibrated (Stage 0 completion)

> Author: spec-architect (row `qitem-20261125101152-bad02c96`). Base: `f82eb52`, the audited and
> mission-closed v0.1.0 (`missions/release-0.1.0/`, 17 slices, 5 replans R40-R44).
> **Iterative:** `spec/compiled/architecture.yml` holds 15 Module nodes, all clean. Every section below
> is written against that graph and the code at `f82eb52`.
> TJ answered all seven questions (row `qitem-20261125135038-a95c7e9aebc834fb`, relayed by
> `advisor-lead@kernel`): Q1 B, Q2 A, Q3 A, Q4 A, Q5 B, Q6 A, Q7 A. Marks like **(TJ, Q1 B)** cite
> them. These are a new v0.2.0 series. The draft also cites TJ's v0.1.0 Q1-Q8 answers, for
> example Q6 A (CPU-only torch), but only in plain text, never as a **(TJ, …)** mark. Q1 B was **not** the recommendation, so the calibration takes both dev sets.

## 1. Introduction & Goals

### Problem
v0.1.0 proved the knowledge-factory loop with mock NLI scorers and mock judges. Its accepted risk R-1
says exactly what that does not prove: mocks pass where real models may fail. Four concrete gaps sit
in the code at `f82eb52`:

1. **NLI is uncalibrated and unexercised.** `CrossEncoderNLIScorer` (`src/hakf/curate/nli.py`) has
   never loaded real weights. `nli.temperature` is `1.0`, a placeholder, in `config/triage.yaml` and
   `hakf/defaults.py`. The routing thresholds (`entail_threshold 0.6`, `contra_threshold 0.5`,
   veto band) were chosen against mock logits.
2. **Judges cost nothing, because nothing is metered.** `DspyJudge.evaluate` returns
   `input_tokens=0, output_tokens=0, cost_usd=0.0` (`src/hakf/gates/judge_dspy.py`). There is no price
   table.
3. **The latency baseline does not touch the models.** `hakf bench packet` times packet assembly and
   Stage A. Neither calls an NLI scorer or a judge. Re-running it "with real models" (plan, RT-M05)
   would measure nothing new. The model-bound cost is Stage B triage, and it is not benchmarked.
4. **The v0.1.0 audits deferred nine follow-ups** (`~/.hacf/metis-hakf-hacf/followups.md`). Two of
   them are latent correctness gaps in trust and approval.

### Solution overview (v0.2.0)
- **Overnight-buildable code (no credentials, no TJ, no network)** that makes real models pluggable,
  measurable and safe to run:
  - a per-model NLI calibration config and a hardened cross-encoder adapter;
  - `hakf calibrate nli`: fits a temperature T\* on the MNLI and SNLI dev sets and writes a reliability
    report with ECE;
  - judge token and USD metering from a price table in config, with a per-run budget cap;
  - `hakf bench triage`, a Stage B benchmark, and a v0.2.0 baseline;
  - the live test harness for calibration, the golden slice and the triage bench, plus a mock-vs-live
    route diff;
  - the v0.1.0 follow-up fixes that belong here.
- **TJ-run steps** in TJ's own environment and with TJ's credentials: download the weights and the dev
  file, then run the three live tests. Their outputs go to `tests/candidate_outputs/`. TJ reviews them
  and alone promotes T\* into config and the live baseline into `benchmarks/`.

`pytest` stays offline. Nothing in v0.2.0 needs network, weights or credentials to build or test.

### Audience
- **TJ:** Canon Steward and the only operator of the live run.
- **The build seats:** every overnight slice is testable with mocks and stubs.

## 2. Confidence Mandate

**Score: 9/10.** The design rests on code I read at `f82eb52`, and TJ has answered every open
decision (below). One point is held back: two facts cannot be verified offline, and the build must verify them (§7 R-2, R-3):
  - how the locked `dspy` 3.5.0 reaches Anthropic and reports token usage (`litellm` is **not** in
    `uv.lock`, and `dspy` is not installed in `.venv`);
  - whether `sentence-transformers` 6.3.0's `CrossEncoder` takes `token=` and `local_files_only=`.

The score becomes 9 once TJ answers. Resolve lifts it to 9 or 10 after the red team.

### Decisions log (TJ)
Question row `qitem-20261125101756-c8ae8ea7bcb6ca77`; answers row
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

### The questions as asked (kept for the red team)
| # | Question | Options | Recommendation |
|---|---|---|---|
| TJ-Q1 | The public NLI dev set for calibrating T\* | A: MultiNLI `dev_mismatched` (ModernCE's own reported eval split, ~9.8k pairs; mostly OANC, some CC BY / CC BY-SA 3.0). B: A plus SNLI `dev` (CC BY-SA 4.0). C: no public set; wait for in-domain pairs at v0.5.0 | **A.** The model card's headline evals are MNLI-mismatched (0.903) and SNLI-test. Its training data is AllNLI (the SNLI+MNLI *train* splits), so the dev split is held out. MNLI covers 10 genres, while SNLI is all image captions. The file is used at run time only and never committed or redistributed. Only aggregates (T\*, ECE, bins) are written, so ShareAlike is not triggered. ANLI is CC BY-NC and **forbidden** |
| TJ-Q2 | The ModernCE runtime, given Q6 A (CPU-only torch, no `nvidia-*`) | A: run both `-base-nli` and `-large-nli` on the CPU torch already in the lock; ONNX and GPU deferred. B: also add `optimum[onnxruntime]` for an ONNX base (a new dependency and licence audit). C: run `-large` on a GPU in a separate environment outside the lock | **A.** The plan line "base (CPU/ONNX) and large (GPU/MPS)" collides with Q6 A: a GPU torch cannot be in the lock. CPU large is slow (~395M params) but bounded: ~10k dev pairs plus the golden slice. Nothing new enters the lock |
| TJ-Q3 | The CLI default `--scorer` for `hakf triage` / `hakf curate` (now `cross-encoder`, which needs `[triage]`) | A: `mock` by default; `cross-encoder` opt-in. B: keep `cross-encoder`. C: auto (`cross-encoder` when `[triage]` is installed, else `mock` with a warning) | **A.** Offline-first is a plan constraint ("model downloads … opt-in only"). A bare `hakf curate` must not try to download weights. With C, behaviour would change silently with what is installed |
| TJ-Q4 | numpy/scipy Linux wheels bundle `libgfortran` (GPL-3.0 + GCC Runtime Library Exception) and `libquadmath` (LGPL-2.1+) | A: accept and record each as a named `bundled_runtime` note on the numpy/scipy allowlist entries, with a test pinning the set. B: accept with no record (status quo). C: forbid (blocks core `numpy`) | **A.** The GCC exception covers exactly this case, the LGPL library is unmodified and dynamically linked, and HAKF redistributes neither wheel. Recording it keeps H5's "every package reviewed" honest |
| TJ-Q5 | When TJ reviews the 138 allowlist entries marked `reviewed_by = "agent:build-execute (pending TJ review)"` | A: before the v0.2.0 tag. B: before the v0.8.0 release candidate, as a release gate; meanwhile each **new** entry is still flagged. C: agent review suffices | **B.** Nothing in v0.2.0 adds a dependency under A of Q2, and v0.8.0 is where distribution is decided |
| TJ-Q6 | The default live-run spend cap (`HAKF_LIVE_MAX_USD`) | A: $5. B: $20. C: no cap | **A.** The live golden rerun runs §5.9 steps 1-10 and 12 with real judges (~4 bundles × 3 judges). Step 11's 15/20/25-pass promotion runs stay on mock judges (§5.4). TJ can raise the cap per run with the env var |
| TJ-Q7 | The model-backed `NodeSynthesizer` that the v0.1.0 mission (R2) placed at v0.2.0. The plan's v0.2.0 list omits it | A: defer to v0.4.0 (free-form documents first need it). B: build it in v0.2.0. C: drop it | **A.** The deterministic `TemplateFillSynthesizer` routes the golden fixtures today. A model synthesizer adds a second novel output and more spend to a version whose job is calibrating triage and judges. The protocol is unchanged either way |

## 3. Scope

### In scope (v0.2.0): proposed slices (resolve compiles; order is a recommendation)

**Overnight-buildable** (no credentials, no network, no TJ; every test offline):
1. **Follow-up fixes: trust and approval** (`hakf_gates_trust`, `hakf_curator`, `hakf_surface`):
   - F1, R1 reconciled: **any** flag with non-empty `node_refs` counts against those nodes' templates
     until resolved, whatever its kind (the mission R1 rule, fail closed). Slice 09's allowlist of
     kinds (`gap|patch|contradiction_rejected`) goes. `tests/unit/test_trust.py:150` flips: a
     `ratification_missing` flag with `node_refs` **blocks**.
   - F2, carried-bundle dedupe: `_carry_forward` (`curate/approve.py`) reuses an existing
     `carried_forward` bundle with the same event set, and the stage and sidecar write happen under
     the store's writer lock. Two concurrent stale approvals produce one carried bundle and one
     demotion.
   - F3, discard: a human-only `hakf discard <bundle_id>` (TTY confirmer, refuses `agent:*`, as for
     `approve`). It records `{bundle_id, actor, ts, reason}` to append-only
     `queue/bundles/discarded.jsonl`. `approve`, `auto_promote` and `list` treat a discarded bundle as
     gone. `approve` also refuses a **node-free seed bundle** (rev 0 → 1 with zero nodes) with
     `EmptySeed`, so `AlreadySeeded` can no longer lock an instance out.
   - F4, `Template.min_provenance_refs` becomes `int >= 1` (`core/templates.py:76`). All three
     starter templates already have 1, so no Canon file changes and no migration is needed.
   - F5, the bundled runtime libraries (TJ, Q4 A): a `bundled_runtime` note on the numpy and scipy
     allowlist entries, pinned by a licence-test case (§5.6).
2. **NLI adapter and configuration** (`hakf_triage`, `hakf_surface`):
   - per-model calibration in `config/triage.yaml`:
     `nli.models: {<model_id>: {temperature, label_order, calibrated: {dev_sha256s, ece, n, fitted_at} | null}}`,
     with `nli.model` selecting one;
   - `defaults.py` mirrors it, and the existing equality test holds;
   - `CrossEncoderNLIScorer` gains `device="cpu"`, `local_files_only` (default **True**) and
     `token=False`, all from config (§5.4);
   - the stale "unverified" `label_order` comments are corrected (follow-up, audit 07);
   - the CLI default scorer is `mock` **(TJ, Q3 A)**.
3. **The calibration harness** (`hakf_triage`, new CLI verb in `hakf_surface`):
   - `hakf calibrate nli --dev <file.jsonl> [--dev <file.jsonl> …] --model <id> --out <dir>`. There
     are two dev sets (TJ, Q1 B): MultiNLI `dev_mismatched` and SNLI `dev`;
   - it reads the NYU MNLI/SNLI JSONL format (`sentence1`, `sentence2`, `gold_label`; `-` rows are
     skipped);
   - it fits T\* on a deterministic half and reports on the other half, without numpy-external
     optimisers;
   - it writes `report.json` and `report.md`;
   - it **proposes** a config patch and never writes config (§5.4).
4. **Judge metering and budget** (`hakf_gates_judge`):
   - `config/prices.yaml` holds USD per million input/output tokens, keyed by model id, each entry
     with `source` and `as_of`;
   - `DspyJudge` fills `input_tokens`, `output_tokens` and `cost_usd` from the provider usage;
   - with `backend: dspy`, `hakf validate` fails when a configured judge model has no price;
   - a `BudgetMeter` makes every `DspyJudge` call after the cap is reached return
     `JudgeError(kind="other", detail="budget_exceeded")`, so the gate fails closed;
   - tests use a stub `dspy` module injected into `sys.modules`; `dspy` is never installed for the
     test suite.
5. **The triage benchmark** (`hakf_surface`):
   - `hakf bench triage --scorer mock|cross-encoder` times Stage B per claim (p50/p95) over the
     golden fixtures;
   - `benchmarks/baseline-v0.2.0.json` holds the packet and Stage A numbers rerun, plus mock triage;
   - the cross-encoder triage number is a TJ-run candidate (T3).
6. **The live harness and route diff** (`tests/live/`, `hakf_golden_slice`):
   - `test_calibration_live.py`, `test_golden_live.py` and `test_bench_triage_live.py`, all
     `@pytest.mark.live`, skipped unless `HAKF_LIVE=1` and their inputs are present;
   - each writes to `tests/candidate_outputs/v0.2.0/<run_id>/`;
   - `hakf.live.route_diff` compares the mock and live route tables per claim. It is tested offline as
     mock vs mock-with-table.
7. **Docs** (scribe):
   - restore the README's source-authority precedence list (it is in canon
     `constitution.yaml: source_authority_precedence`, read by `core/canon.py authority()`);
   - add a "Live run (TJ)" runbook to the README;
   - add a CHANGELOG v0.2.0 entry.

**TJ-run** (TJ's environment and credentials; outputs to `tests/candidate_outputs/`, never promoted by a
seat):
- **T1:** `hf download dleemiller/ModernCE-base-nli` and `…/ModernCE-large-nli` into TJ's HF cache.
- **T2:** obtain the two dev files (TJ, Q1 B) at paths TJ chooses:
  - MultiNLI `multinli_1.0_dev_mismatched.jsonl` from the NYU distribution;
  - SNLI `snli_1.0_dev.jsonl` from the Stanford distribution.
- **T3:**
  `HAKF_LIVE=1 HAKF_NLI_DEV=<mnli path>:<snli path> UV_OFFLINE=1 uv run --frozen --extra triage pytest tests/live/test_calibration_live.py tests/live/test_bench_triage_live.py`.
  It writes the reliability reports per model and the live triage timings.
- **T4:**
  `HAKF_LIVE=1 ANTHROPIC_API_KEY=… uv run --frozen --extra triage --extra judge pytest tests/live/test_golden_live.py`.
  It writes the route diff, verdicts, cost and transcript of the live golden rerun.
- **T5:** TJ reviews the outputs and applies them:
  - TJ applies T\* to `config/triage.yaml` using the proposed patch;
  - TJ promotes the live baseline to `benchmarks/`;
  - each mock-vs-live divergence is triaged into the plan's Change Log.

**The release gate.** The mission can close on slices 1-7 overnight. **The v0.2.0 tag waits for T3-T5**,
because the plan's Done-when needs a recorded live run and a fitted T\*. The lead holds the tag. Code
work on v0.3.0 may start meanwhile only with TJ's say-so (no autonomous-run grant).

### Out of scope (v0.2.0), each landed in a named version
- **Models and runtimes:** ONNX and GPU runtimes go to v0.5.0 (with in-domain T\*), **(TJ, Q2 A)**; the
  model-backed `NodeSynthesizer` goes to v0.4.0, **(TJ, Q7 A)**; a real (non-hashing) `Embedder` goes to
  v0.4.0, with documents.
- **Connector work:** the connector `domain` key and multi-paragraph chunks go to v0.3.0 (connectors)
  and v0.4.0 (docling). These are v0.1.0 builder findings, now constraints recorded at R41.
- **Policy and housekeeping:**
  - the allowlist TJ review is a v0.8.0 gate, **(TJ, Q5 B)**;
  - the fadaab6 Co-Authored-By trailer is already with TJ (squash-merge recommendation); it is not
    v0.2.0 work;
  - `.git/info/exclude` for `CLAUDE.local.md` and `.claude/plugins/` is the lead's housekeeping.
- **Retuning routing thresholds** (`entail_threshold` etc.) from live results: v0.5.0, on in-domain
  pairs. v0.2.0 only **records** divergences.

## 4. User Stories (Atomic)

| ID | User Story | Acceptance Criteria | Priority |
|---|---|---|---|
| US-201 | As TJ, I want T\* fitted on the public NLI dev sets (TJ, Q1 B: MNLI `dev_mismatched` + SNLI `dev`) | Given one or more NYU-format JSONL files, `hakf calibrate nli` fits one T\* on the union of their fit halves. It writes `report.json` with the combined figures and, under `per_dev`, the same eval figures for each file (`{name, dev_sha256, n_eval, accuracy, ece_before, ece_after}`). The combined record is `{model_id, model_revision, dev_sha256s, n_fit, n_eval, label_order, accuracy, nll_before, nll_after, ece_before, ece_after, t_star, bins:[{lo, hi, count, conf, acc}]}` and `report.md`. On synthetic logits drawn at T=2.0, the fitted T\* is within 0.1 of 2.0 and `ece_after < ece_before` (offline test). The fit and eval halves are disjoint and deterministic (sha256 of the pair) | P0 |
| US-202 | As TJ, I want calibration to propose, not write | `config/triage.yaml` is byte-identical after a run. The report holds a `proposed_patch` (YAML) for `nli.models.<id>` | P0 |
| US-203 | As TJ, I want a wrong `label_order` caught | When accuracy under the configured order is < 0.5 and some permutation scores ≥ 0.8, the report sets `label_order_suspect: true` with the best permutation, and the CLI exits 3 | P0 |
| US-204 | As an operator, I want the NLI model chosen and calibrated in config | `nli.model` selects an entry; the triage temperature is that entry's `temperature`. A missing entry fails `hakf validate`. `defaults.py` equals `config/triage.yaml` (test) | P0 |
| US-205 | As TJ, I want HAKF never to read my HF token or download silently | `CrossEncoderNLIScorer` passes `token=False` and `local_files_only=True` unless config says otherwise. A test with a stub `sentence_transformers` asserts both kwargs. `grep` finds no `huggingface/token`, `HF_TOKEN` or `.cache/huggingface` read in `src/` (test) | P0 |
| US-206 | As TJ, I want judge spend metered in USD | With a stub `dspy` reporting usage `{prompt_tokens: 1000, completion_tokens: 200}` and a price of 3/15 USD/Mtok, the verdict records 1000/200 tokens and `cost_usd == 0.006`. `EnsembleResult` sums them (existing) | P0 |
| US-207 | As TJ, I want an unpriced model refused before spend | With `backend: dspy`, `hakf validate` exits non-zero naming each judge model that has no price. A mock backend needs no prices | P0 |
| US-208 | As TJ, I want a hard spend cap | With the cap at C, the call that would start after metered spend ≥ C returns `JudgeError(kind="other", detail="budget_exceeded")` without calling the provider. The ensemble escalates (fail closed). The cap comes from `HAKF_LIVE_MAX_USD` or config; the default is $5 **(TJ, Q6 A)** | P0 |
| US-209 | As an operator, I want Stage B latency measured | `hakf bench triage --scorer mock` writes p50/p95 ms per claim with machine info, in the same JSON shape as `bench packet`. `benchmarks/baseline-v0.2.0.json` holds packet, Stage A and mock triage | P1 |
| US-210 | As TJ, I want a live golden rerun that records rather than asserts routes | `test_golden_live.py` runs §5.9 steps 1-10 and 12 with the cross-encoder and DSPy judges, and step 11 with mock judges. It asserts structure (every judge returns a verdict or `JudgeError`; `cost_usd > 0`; the budget holds), not route equality. It writes `route_diff.json` (`{claim_hash, step, mock_route, live_route, mock_probs, live_probs}`), `verdicts.json`, `cost.json` and `run.json` to `tests/candidate_outputs/v0.2.0/<run_id>/` | P0 |
| US-211 | As TJ, I want no secret in candidate outputs | After a live test, a check confirms that no output file contains the value of `ANTHROPIC_API_KEY` (compared in memory, never printed) | P0 |
| US-212 | As a curator, I want any attributed flag to block promotion (R1) | A flag of **any** kind with `node_refs` blocks HOTL promotion of those nodes' templates until resolved. A flag with no `node_refs` blocks nothing | P0 |
| US-213 | As a curator, I want one carried bundle per stale event set | Two concurrent stale approvals of the same node-free bundle produce one `carried_forward` bundle. The contradiction demotes once (test with two processes) | P1 |
| US-214 | As a Canon Steward, I want to discard a staged bundle | `hakf discard <id>` with a TTY confirmer appends to `queue/bundles/discarded.jsonl`. An `agent:*` actor or a missing TTY is refused. A discarded bundle can no longer be approved or auto-promoted | P0 |
| US-215 | As a new instance owner, I want an empty seed refused | Approving a seed bundle whose nodes were all rejected raises `EmptySeed`, the revision stays 0, and `hakf bootstrap` can run again | P0 |
| US-216 | As a Canon Steward, I want every template to need at least one provenance reference | A template with `min_provenance_refs: 0` fails `TemplateRegistry` load. The starter templates still load | P1 |
| US-217 | As TJ, I want offline CI unchanged | `UV_OFFLINE=1 uv run --frozen pytest -q` passes with no extras installed, the socket guard on and no new package in `uv.lock`. The licence test reports 0 forbidden or unknown | P0 |

## 5. Technical Specifications

### 5.1 Architecture and trade-offs
- **D-201, H6 holds: no frozen protocol changes.** Each change and why it is not a protocol change:

  | Protocol | v0.2.0 change | A protocol change? |
  |---|---|---|
  | `NLIScorer.score(pairs) -> (n,3) logits` | none; the adapter constructor gains kwargs | No: the constructor is the adapter, RT-M07 |
  | `Judge.evaluate` / `JudgeError` | `DspyJudge` fills `input_tokens`/`output_tokens`/`cost_usd`, fields `JudgeVerdict` already has. The budget and missing-usage failures use the existing `kind="other"`, with `detail="budget_exceeded"` / `"usage_unavailable"` | No. `JudgeError.kind` is a closed `Literal["timeout","parse_failure","refusal","other"]` (`core/models.py:152`), and it is **not** widened |
  | `Embedder`, `NodeSynthesizer` | none | No |
  | `HypergraphStore` (ABC: `current/read/stage_bundle/promote/list_bundles`) | discard is a Tier 2 append-only record (`queue/bundles/discarded.jsonl`), honoured in `curate/approve.py`; no store method is added | No. A `discard_bundle` store method was considered and rejected because it would widen the ABC |

- **D-202, a numpy-only calibration.** T\* minimises the mean NLL of `softmax(logits / T)` on the fit
  half. It uses a golden-section search over `log T ∈ [log 0.05, log 20]` to a tolerance of 1e-4,
  then reports on the eval half. ECE uses 15 equal-width bins on the max probability. No `scipy`
  call and no new dependency.
- **D-203, the dev files are TJ's input, not a dependency.** The harness reads local JSONL paths. MNLI
  and SNLI share the NYU JSONL format (`sentence1`, `sentence2`, `gold_label`), so one reader serves
  both. There is one T\* per model, fitted on the pooled fit halves, and ECE is reported per set and
  pooled. A large gap between the two sets' ECE is itself a reviewable finding for T5. No
  `datasets`/`pyarrow` enters the lock, and no dataset text is committed. Offline tests use synthetic
  pairs and logits written for the test. `report.json` records each file's `dev_sha256`, so a run is
  reproducible without redistributing the data.
- **D-204, the live run separates download from execution.** HAKF never downloads. T1 is TJ's `hf`
  command. Live tests run with `local_files_only=True` and `HF_HUB_OFFLINE=1`, so a missing weight is
  a clear error, not a silent fetch. ModernCE is a public MIT model, so `token=False` loses nothing.
- **D-205, the live golden run records divergence, it does not gate on it.** This follows the plan's
  Done-when: "routes every fixture as the mocks do, **or** each divergence is triaged". Asserting
  equality would make the live run a flaky test. Recording it makes divergence a reviewable output.
- **D-206, step 11 stays on mock judges in the live run.** 60 promotion bundles × 3 real judges is
  the bulk of spend and proves nothing the 4 real bundles of steps 1-10 do not.
- **D-207, discard is a record, not a deletion.** It keeps staging auditable and matches ADR-0006's
  append-only log pattern for flags.
- **D-208, R1 follows the mission text, fail closed.** Slice 09's narrowing was harmless only because
  no producer attached `node_refs` to other kinds. Fail-closed is the safer default for a trust gate
  (ADR-0005 makes live trust ledger-driven, so a missed block is silent).

### 5.2 Blast radius (measured)
`python3 .agents/scripts/hyper_ledger.py impact --files` over the files v0.2.0 edits:
`curate/nli.py`, `gates/judge_dspy.py`, `gates/judge_config.py`, `gates/trust.py`, `curate/curator.py`,
`curate/approve.py`, `cli.py`, `bench.py`, `core/templates.py` and `defaults.py`.
- **Touched nodes:** `hakf_canon`, `hakf_curator`, `hakf_gates_judge`, `hakf_gates_trust`,
  `hakf_surface`, `hakf_triage`. `unmapped: []`.
- **Blast radius:** those, plus `hakf_bootstrap`, `hakf_compiler`, `hakf_connectors`,
  `hakf_context_compiler`, `hakf_golden_slice`, `hakf_rig_metis` and `hakf_store`.
- The golden slice is in the radius, so every slice reruns the full offline suite. The 443-pass,
  4-skip baseline is the floor.
- **New files:**
  - `src/hakf/calibrate.py` → `hakf_triage`;
  - `src/hakf/live/route_diff.py` and `tests/live/*` → a new node `hakf_live`, depending on
    `hakf_golden_slice` and `hakf_triage`, which slice 6 registers with
    `hyper_ledger.py ensure-node --from-spec … --dimension Module`;
  - `config/prices.yaml` → `hakf_gates_judge`.

### 5.3 Execution checklist (recommended order)
1. Trust and approval follow-ups F1-F4 (no model code; smallest blast radius first).
2. The NLI adapter and config.
3. The calibration harness (depends on 2).
4. Judge metering and budget.
5. The triage benchmark (depends on 2).
6. The live harness and route diff (depends on 2-5).
7. Docs.

Then T1-T5 (TJ). The overnight build covers items 1-7. The tag waits for T5.

### 5.4 Contracts
- **`config/triage.yaml` (v0.2.0):**
  ```yaml
  nli:
    model: dleemiller/ModernCE-base-nli
    device: cpu
    local_files_only: true
    models:
      dleemiller/ModernCE-base-nli:
        temperature: 1.0          # T*; TJ applies the calibrated value (T5)
        label_order: [contradiction, entailment, neutral]
        calibrated: null          # {dev_sha256s, ece, n, fitted_at} once TJ applies a report
      dleemiller/ModernCE-large-nli:
        temperature: 1.0
        label_order: [contradiction, entailment, neutral]
        calibrated: null
    entail_threshold: 0.6       # unchanged; retuning is v0.5.0
    contra_threshold: 0.5
    veto_band_hi: 0.9
    veto_threshold: 0.5
  ```
  Reading the v0.1.0 shape (a top-level `nli.temperature` and `label_order`) still works and maps to
  the selected model, so existing instances need no migration.
- **`config/prices.yaml`:**
  `{currency: USD, unit: per_million_tokens, models: {<model_id>: {input, output, source, as_of}}}`.
  - The builder fills the three default judge models from Anthropic's published pricing, with its
    URL and date. If it cannot, the entries are marked `unverified: true`, `hakf validate` warns, and
    TJ confirms them at T4.
  - No price literal appears in `src/`.
- **`cost_usd` = `(in_tok × input + out_tok × output) / 1e6`, rounded to 6 decimals.**
  - Usage comes from the provider response through `dspy`.
  - If `dspy` exposes no usage, the verdict is a `JudgeError(kind="other", detail="usage_unavailable")`.
    That fails closed and is not counted at zero.
- **Budget:** `BudgetMeter(cap_usd)` is per process and injected into `build_ensemble`.
  - `charge()` is called after each verdict.
  - `check()` is called before each provider call.
  - The cap comes from `HAKF_LIVE_MAX_USD` or `config/judges.yaml: budget_usd`; neither present means
    the default of $5 **(TJ, Q6 A)**.
- **Calibration:**
  - The halves are split by `int(sha256(premise\0hypothesis), 16) % 2`.
  - The report fields are as in US-201.
  - `proposed_patch` is the YAML for `nli.models.<id>.{temperature, calibrated}`.
  - Exit codes: 0 ok; 2 bad input; 3 `label_order_suspect`.
- **The live output layout:**
  `tests/candidate_outputs/v0.2.0/<run_id>/{run.json, route_diff.json, verdicts.json, cost.json, calibration/<model>/report.{json,md}, bench_triage.json}`.
  - `run.json` = `{run_id, started, git_sha, models, nli_revisions, judge_models, budget_usd, spent_usd, hakf_version}`.
  - Never written: env values, the token, or dataset text beyond 0 example pairs.
- **The live env contract (TJ-provided only):**
  - `HAKF_LIVE=1`;
  - `HAKF_NLI_DEV`: the dev-file paths, separated by `os.pathsep` (MNLI and SNLI, TJ Q1 B);
  - `ANTHROPIC_API_KEY`, read by the provider library and never by HAKF code;
  - `HAKF_LIVE_MAX_USD`, which is optional.
  - Each live test skips with a named reason when an input is absent.

### 5.5 Dependencies
- **No new package.** Everything uses `numpy` (core), the existing `[triage]` (`sentence-transformers`
  6.3.0, CPU `torch` 2.14.1, `onnxruntime` 1.23.2, already locked) and `[judge]` (`dspy` 3.5.0, already
  locked).
- If T4 shows that `dspy` 3.5.0 needs an Anthropic provider package that is not in the lock, **that is
  a finding**, not an install. The builder or TJ reports it, and the lead routes a licence-verified
  lock change as a replan (ADR-0002 rules; R40/STORY-0001 is the precedent).
- TJ chose Q2 A, so `optimum[onnxruntime]` is not added.

### 5.6 Licence verification (this draft)
- **Checked 2026-11-25 on the HF model card:**
  - `dleemiller/ModernCE-base-nli` is MIT, trained on SBERT AllNLI (SNLI+MNLI train), and its
    headline evals are MNLI-mismatched (0.903) and SNLI-test;
  - `-large-nli` is the same family.
- **Datasets** (not dependencies, run-time inputs only):
  - MultiNLI is mostly OANC, with some CC BY 3.0 and CC BY-SA 3.0 (HF card `nyu-mll/multi_nli`);
  - SNLI is CC BY-SA 4.0 (HF card `stanfordnlp/snli`; an older card revision said CC BY 4.0);
  - ANLI is CC BY-NC and **forbidden**.
- **The numpy/scipy bundled runtime libraries (TJ, Q4 A):** they are accepted. Slice 1 adds a named
  `bundled_runtime` note (`libgfortran`: GPL-3.0 WITH GCC-exception-3.1; `libquadmath`:
  LGPL-2.1-or-later) to the numpy and scipy allowlist entries. A licence-test case pins exactly that
  set, so a new bundled library fails closed.

### 5.7 Configuration and secrets
- The RT-M06 rules carry over:
  - credentials come only from the environment, at run time, and only from TJ;
  - HAKF code reads no credential at all; the provider libraries do;
  - nothing reads the HF token file, and `token=False` stops `sentence-transformers` from doing so.
- US-205 and US-211 are the tests.
- No seat runs T1-T5, sets `ANTHROPIC_API_KEY`, or reads candidate outputs during stage work.

### 5.8 Offline CI
- **Unchanged:** `UV_OFFLINE=1 uv run --frozen pytest -q`, the R24 socket guard, and `live` tests
  skipped unless `HAKF_LIVE=1`.
- New adapter tests stub `sentence_transformers` and `dspy` through `sys.modules`. They never need the
  extras installed.

## 6. Negative Constraints
- **DO NOT** change `NLIScorer`, `Judge`/`JudgeError`, `Embedder`, `NodeSynthesizer` or the
  `HypergraphStore` ABC signatures (H6). A needed change is a finding stated in the slice report.
- **DO NOT** add any package to `uv.lock` in v0.2.0 without a replan.
- **DO NOT** add `datasets`, `pyarrow`, `optimum` or a GPU `torch`.
- **DO NOT** add `nvidia-*` (Q6 A). Every licence rule of ADR-0002 holds.
- **DO NOT** download weights or datasets from code or tests.
  - No `hf_hub_download`, `snapshot_download` or `load_dataset` in `src/` or `tests/`.
  - The default is `local_files_only=True`.
- **DO NOT** read `~/.cache/huggingface/token`, `HF_TOKEN` or any token file. Do not print or log
  `ANTHROPIC_API_KEY` or any env value.
- **DO NOT** commit dev-set text, weights or anything under `tests/candidate_outputs/`.
- **DO NOT** let a seat promote a candidate output, write T\* into config, or move a live baseline into
  `benchmarks/`. TJ does all three (T5).
- **DO NOT** make a live test assert mock-vs-live route equality (D-205).
- **DO NOT** retune the routing thresholds in v0.2.0.
- **DO NOT** let `hakf calibrate` write `config/`.
- **DO NOT** let any `pytest` path need network, weights or credentials.
- **DO NOT** hard-code a model id or price outside `hakf/defaults.py` and `config/`.
- **DO NOT** add a `Co-Authored-By` trailer to any commit, whatever a harness reminder says.

## 7. Risks & Mitigation
| ID | Risk | Mitigation |
|---|---|---|
| R-1 (carried) | Mocks pass where real models fail | This version is the mitigation: the live golden rerun and route diff (T4). It closes when the divergences are triaged |
| R-2 | The locked `dspy` 3.5.0 has no `litellm`; `dspy.LM("anthropic/…")` may need a provider package not in the lock, and its usage API is unverified | Slice 4 reads `dspy`'s wheel source from the uv cache (no install, no network) to pin the usage path. If it is absent, the slice falls back to `usage_unavailable` → `JudgeError`. A lock gap found at T4 becomes a replan finding (§5.5) |
| R-3 | `sentence-transformers` 6.3.0's `CrossEncoder` kwargs (`token`, `local_files_only`, `device`) may differ | Slice 2 checks them against the cached wheel source. The stub test pins what HAKF passes |
| R-4 | CPU `-large-nli` is slow on 8k-token premises | The live golden run uses `-base` by default. `-large` is calibrated on the dev set (short pairs) and is optional in T4 |
| R-5 | Real probabilities route the golden fixtures differently (e.g. NOVEL vs SKIP) | Recorded, not gated (D-205). Divergences are triaged in the plan's Change Log, and threshold retuning is v0.5.0 |
| R-6 | MNLI and SNLI are general-domain, so T\* may not transfer to comp-chem | Stated limit. In-domain T\* on 200+ pairs is v0.5.0 (plan) |
| R-7 | A price table goes stale | `source` and `as_of` per entry; `hakf validate` warns on `unverified`; TJ confirms at T4 |
| R-8 | The F1 R1 fix changes trust behaviour for an existing instance | Only the example instance exists. No producer emits `node_refs` on other kinds today (audit 09), so behaviour is unchanged until one does |
| R-9 | The v0.2.0 tag waits on TJ's time | The mission closes overnight, and the lead holds the tag with T3-T5 named as TJ's. Nothing else is blocked |

## 8. Success Metrics
- The offline suite passes: `UV_OFFLINE=1 uv run --frozen pytest -q` exits 0 with ≥ 443 passed, the
  new tests included. `ruff check` and `ruff format --check` are clean. The licence test reports 0
  forbidden or unknown. `uv.lock` is unchanged.
- On synthetic T=2.0 logits, `hakf calibrate nli` recovers T\* within ±0.1, and ECE drops.
- **(T3)** A recorded calibration report exists for `-base` (and, optionally, `-large`), with
  `ece_after` reported, `label_order_suspect: false`, and T\* applied by TJ.
- **(T4)** A recorded live golden run exists. Every judge call is metered with `cost_usd > 0`, total
  spend is ≤ the cap, no secret is in the outputs, and the route diff is triaged in the plan's Change
  Log.
- **H6:** `git diff f82eb52 -- src/hakf/curate/nli.py src/hakf/gates/judge.py src/hakf/store/base.py
  src/hakf/curate/synth.py` shows no change to a protocol signature.
- F1-F4 are each covered by a failing-then-passing test.
