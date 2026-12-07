# RedTeam_Report: HAKF (Metis) v0.3.3 — Tier B, the in-domain NLI evaluation

**For:** `/hyper-resolve` (spec-resolve), then TJ for the items marked **TJ**.
**Input:** `spec/active/Draft_PRD.md` (SuperPRD draft, base `322acce`, branch `feature/hakf-v0.3.3`) and the
uncommitted v0.3.3 section and Change Log of `HAKF_Living_Master_Plan.md`.
**Row:** `qitem-20261204174937-26251157`. No code, network or model was run. `spec/archive/` and
`tests/candidate_outputs/` were not read.

**What was read, and how:** `src/hakf/curate/{triage,nli,retrieval}.py`, `src/hakf/calibrate.py`,
`src/hakf/core/models.py` (Node), `evals/{schemas,reports,thresholds,corpus,mutator}.py`,
`config/{triage,evals}.yaml`, `tests/conftest.py`, `tests/live/conftest.py`, README "T3"/"T4" runbooks,
`evals/fixtures/chem_cat_opt_v1/{NOTICE,nli_calibration_pairs.jsonl}` (counted with a short python3 read:
116 rows; 48 contradiction / 38 entailment / 30 neutral; 12 premise nodes; mutation types paraphrase 38,
unsupported-extension 30, numeric 18, antonym 15, negation 12, scope 2, entity-swap 1; no multi-sentence
premise or hypothesis), `~/.openrig/specs/metis-hakf-hacf/bin/hacf-host.py` (`job run --help` and its
docstring). Lore: `hyper_lore.py list --json` (47 nodes; non-CANON: STORY-0018, ADR-0029, both PROPOSED
by agent, neither bears on this draft). Ledger: `hyper_ledger.py impact --nodes hakf_evals` →
`["hakf_evals"]`. Code graph: `hyper_codegraph.py search` returned `status: stale_index` (and the
codebase-memory MCP server did not connect this session), so the code reads above stand in for it.

**TJ's E1-E4 answers are taken as binding.** No finding challenges a choice; three ask TJ to look at how
one is implemented (H1, M3, M4).

## Findings summary

| ID | Sev | Section | Finding | Rests on |
|---|---|---|---|---|
| H1 | **High** | D-2, D-7 | Gated rates are measured on a one-sentence premise; production scores the claim against the **whole node text**. The eval can pass where production fails. **TJ** | `triage.py` `route()` uses `index.texts[r]` = `node_text()`; STORY-0007 |
| H2 | **High** | R1 | R1 is not runnable as written: no `--extra triage`, `UV_OFFLINE=1`, `--frozen`; the queued large job times out (exit 75) behind base; `--ram-mb 3000` is below the host floor | README T3 line 330; `hacf-host.py` docstring (floor 6144, wait 3600 s, exit 75) |
| M1 | Med | D-3 | Veto-band selection re-implements the engine's rule; a mismatch fails closed only after the hour-long forward pass; cache lifetime/key unspecified | `triage.py` `_route_node` |
| M2 | Med | D-8 | The per-model config swap names temperature, label order, revision but not `model`; with `model_revision` null the wrong weights could run silently | `nli.py` `CrossEncoderNLIScorer(config=)`; `config/triage.yaml` |
| M3 | Med | D-4 | No label-order check (run_calibration's is skipped) and the gated ECE re-derives the stored `calibrated.ece` by construction; it is also the one gate not on chemistry data. **TJ** (wording of E4) | `calibrate.py`; `config/triage.yaml` `calibrated` |
| M4 | Med | D-7, §7 | 116 clustered synthetic rows: ≥ 0.96 recall on n = 48 and ≥ 0.98 SKIP precision are effectively "≤ 1 miss" and "0 false SKIPs"; possible in-sample reuse in v0.5.0. **TJ** (for R2) | fixture counts above |
| M5 | Med | D-5 | `mut_num_recall` = 1.00 is close to guaranteed by construction; how the mutated sentence is extracted and whether D-5 uses the cache are unspecified | `mutator.py` `_valid_move`, `_num`, `_temp` |
| M6 | Med | D-6 | `cpu_p95_ms_batch16` times 16 short sentence pairs; production batches are claim × node-text pairs up to 1024 tokens | `triage.py` `route()`; `max_length: 1024` |
| M7 | Med | D-8, D-9, D-10, E3 | Two jobs means two run ids and two reports: "reported beside it" cannot happen; the Markdown view escapes `write_report`'s guard and scan; `run_dir` fixture writes under v0.2.0; RSS is per process | `evals/reports.py`; `tests/live/conftest.py` |
| M8 | Med | D-9 | `would_pass`/`gate_status` undefined for a null value under a non-null bound, and for an enforced leaf whose value or bound is null | ADR-0027 ("unknown does not count") |
| M9 | Med | D-10, §6 | MNLI/SNLI text can leak through exception messages, pytest tracebacks and the host-queue job output, not only reports | v0.2.0 Q1 B; RT-M06 |
| M10 | Med | §3 | The 116.35 s / 3.65 s Tier A margin has no cited measurement; it appears only in the Draft | ADR-0027 |
| L1 | Low | Master plan | The v0.3.3 section body still says ContractNLI/SciNLI are used if licences verify, "Fetch any added dataset files", and "reuses `hakf calibrate nli`" | TJ E2 A; D-4 |
| L2 | Low | §5.2 | The live test lands under `hakf_live` (`tests/live/**`); its impact was not run | `architecture.yml` `hakf_live` |
| L3 | Low | D-11 | The dev-sha preflight accepts a subset of the calibrated files | `calibrated.dev_sha256s` |
| L4 | Low | D-3 | Batched (padded) scoring vs production's per-call scoring can move borderline pairs | `nli.py` `predict(batch_size=)` |
| L5 | Low | D-10 | `model_revision` was null in v0.2.0; the report cannot prove which weights ran | `config/triage.yaml` comment |
| L6 | Low | §3 slice 03 | Collection hygiene: no module-level torch/sentence-transformers import; `resource` is Unix-only | Tier A budget |
| L7 | Low | R1 | `-k base`/`-k large` are substring matches | pytest `-k` |
| L8 | Low | D-2 | `Claim(hypothesis)` bypasses `decompose`, which production applies | `triage.py` `triage()` |
| L9 | Low | D-5 | The 17-case count is not asserted at run time | `mutator.py` `generate` |
| L10 | Low | D-7 | 18 of 48 chemistry contradictions are numeric and decided by the rule before the model; no per-reason or per-mutation breakdown is required | fixture counts |

**Counts:** Critical 0 · High 2 · Medium 10 · Low 10.

---

## Intent and §1 Introduction & Goals Analysis

* **Clarifying Questions:**
  - The problem statement asks "what Stage B *decides* with the real weights" and "what a batch of 16 costs
    on this CPU". Is the target production Stage B (claim against retrieved whole nodes, k = 5) or the
    decision rule in isolation? D-2 measures the second and the report must say so (H1, M6).
  - The v0.5.0 audience will use "the first per-label evidence" for threshold work. Will v0.5.0 tune
    thresholds on the same 116 pairs that v0.3.4 enforces gates on? (M4)
* **What-If Scenarios:**
  - TJ enforces `contradiction_recall ≥ 0.96` in v0.3.4 on the strength of a sentence-premise number,
    and production curate, scoring claims against whole node text, misses contradictions the gate never
    saw (H1).
* **Points for Improvement:**
  - State in the Intent and in the report header that the gated rates measure the decision rule on
    sentence-level premises with retrieval held fixed, not end-to-end curate (H1).

## §2.1 D-1 (home in `evals/`) Analysis

* **Clarifying Questions:** none on the choice (TJ E1 A). Which ledger node owns
  `tests/live/test_nli_eval_live.py`? `tests/live/**` sits under `hakf_live`, not `hakf_evals` (L2).
* **What-If Scenarios:** an `evals/nli_eval.py` helper that the live test imports pulls
  `sentence_transformers` or `torch` at import; Tier A collection of the live module then pays the
  import or errors where the `triage` extra is absent (L6).
* **Points for Improvement:** run `hyper_ledger.py impact` for `hakf_live` too, and keep every heavy
  import inside the live test body (L2, L6).

## §2.1 D-2 (one pair through the real engine) Analysis

* **Clarifying Questions:**
  - Production `StageBTriageEngine.route()` scores `(index.texts[ref], claim)` where
    `index.texts[ref] = node_text(node)` — title, context summary and every section, joined. D-2 makes the
    premise one sentence. Which number should gate: the sentence form, the node form, or both? (H1, **TJ**)
  - Is the hypothesis routed as `Claim(hypothesis)` or as each claim of `decompose(hypothesis)`, as
    `triage()` does? (L8)
* **What-If Scenarios:**
  - **H1.** ModernCE sees a 1-sentence premise in the eval and a 10-30-sentence premise (up to 1024
    tokens, truncated beyond) in production. Entailment and contradiction probabilities usually soften
    as the premise grows; `p_contra ≥ 0.5` and `p_entail ≥ 0.6` fire less often. The eval reports high
    contradiction recall and SKIP yield, production misses contradictions, and nothing in v0.3.3 measures
    the gap. D-5 does not cover it: MUT-NUM is decided by the numeric rule before the model is read.
  - The §5.1 rejection ("other sentences can entail a hypothesis labelled neutral") holds for the 30
    **neutral** rows only. A hypothesis that contradicts one sentence of a node contradicts the node, and
    one entailed by a sentence of a node is entailed by the node. So contradiction recall and SKIP yield
    can be measured validly against the whole node via `premise_node_id`.
* **Points for Improvement:**
  - **H1:** add a node-premise pass: for the 48 contradiction and 38 entailment rows, a one-node index of
    the gold node named by `premise_node_id` (from `load_gold`), same engine, same cache discipline.
    Report `contradiction_recall` and `skip_yield` in both forms with the delta. Precision rates stay
    sentence-form (neutral rows are unreliable at node level). TJ decides at R2 which form gates in
    v0.3.4; the Draft should say the choice is open. Cost: 86 more forward pairs per model, long texts.
  - **L8:** route `decompose(hypothesis)`; a row that decomposes to ≠ 1 claim is reported, not silently
    routed whole (the current 116 rows are all single sentences; MNLI/SNLI may not be).

## §2.1 D-3 (batched scoring, cached routing) Analysis

* **Clarifying Questions:**
  - Is the cache in memory for one process only, or persisted between runs? If persisted, what is its
    key? `pair_key` alone carries no model id, revision, label order or `max_length` (M1).
  - The band rule is computed with which temperature? It must be each model's configured T (the engine
    applies `softmax(logits, cfg.temperature)` before comparing), not T = 1.
* **What-If Scenarios:**
  - **M1.** The eval's band predicate and `_route_node` drift (an edge at exactly `entail_threshold` or
    `veto_band_hi`, the numeric short-circuit, or a T mismatch). The engine asks for a reverse key that was
    not pre-scored; the cache raises — correctly, fail-closed — but only after the forward pass over
    ~19.6 k pairs, an hour or more of host-queue time, is thrown away.
  - A persisted cache keyed only by `pair_key` is reused by the large job or after a revision change:
    stale logits route silently. Nothing in the Draft rules this out.
  - `pair_key` lower-cases and collapses whitespace. Two chemistry rows that differ only by case get one
    cache entry, scored on whichever text came first, while the cased model would score them differently.
    (Dev rows are already deduped by `pair_key`, so this only matters for the chemistry and mutation sets.)
* **Points for Improvement:**
  - **M1:** derive the reverse set from the engine itself rather than a second copy of its rule: pass 1
    routes every pair over the forward cache with a recording scorer that records each reverse request and
    aborts that pair; batch-score the recorded reverse keys; pass 2 routes with the strict
    `CachedNLIScorer`. A miss in pass 2 is then a real defect.
  - Keep the cache in memory, one per model per process, and say so; if it is ever persisted, namespace it
    by `(model_id, revision, label_order, max_length)` and refuse a mismatch.
  - Tier A: test the band edges (`p_entail` exactly 0.6 and 0.9, `p_contra` exactly 0.5, the numeric
    short-circuit) with a table scorer, asserting the keys the engine requests ⊆ the keys pre-scored.
  - **L4:** in the live run, re-score a fixed 64-pair sample one pair per call, and report max |Δlogit|
    and any route flips against the batched result.

## §2.1 D-4 (calibration reuse, gated ECE) Analysis

* **Clarifying Questions:**
  - With the same two dev files (sha-checked), the same weights, the same `_dedupe` and the same
    `split_half`, the ECE of the configured T on the eval half is the number already stored as
    `calibrated.ece` (0.005288 base, 0.003783 large; n = 9776). Is the gated leaf meant as new evidence or
    as a regression check? (M3)
  - `run_calibration` checks all six label-order permutations (US-203) and refuses a patch when the
    configured order is suspect. The eval does not call it. What replaces that check? (M3)
  - TJ's E4 answer reads "the gates are computed on the chemistry data", while D-7 puts `ece` on
    MNLI + SNLI. Did TJ choose A knowing `ece` is the exception? (M3, **TJ**)
* **What-If Scenarios:**
  - `CachedNLIScorer` is fed logits that were reordered twice (once by `CrossEncoderNLIScorer.score`, once
    more by an eval copying `run_calibration`'s `reorder_logits` step). Both models use
    `[contradiction, entailment, neutral]`, so a double reorder permutes the columns: every rate is wrong
    and no check fires.
* **Points for Improvement:**
  - **M3:** assert, before any routing, that the recomputed eval-half ECE at the configured T matches
    `calibrated.ece` within a small tolerance and that the eval-half `n` equals `calibrated.n`; a mismatch
    fails with a named reason (wrong weights, label order, files or dedupe). This turns the gated ECE into
    an integrity check of the whole cache.
  - Reuse the permutation comparison by calling the same per-permutation accuracy on the cached eval-half
    logits (no new fitter is needed; it is an argmax comparison).
  - ECE scores the top-class confidence, while Stage B thresholds `p_entail` and `p_contra` directly.
    Report class-wise reliability for entailment and contradiction as a diagnostic beside the gated ECE.

## §2.1 D-5 (`MUT-NUM` recall with retrieval) Analysis

* **Clarifying Questions:**
  - `MutationSample` holds `before`/`after` node JSON, not a sentence. How is "each mutated sentence"
    extracted for MUT-NUM (a field diff over summary and sections?) and for MUT-TEMP
    (`after.provenance[-1].quote_snippet`)? (M5)
  - Does D-5 route with the real scorer directly or with a `CachedNLIScorer`? With retrieval the forward
    keys are `(node_text(g), claim)` for up to k = 5 gold nodes, which D-3's pre-scoring does not cover.
* **What-If Scenarios:**
  - **M5.** `_valid_move` only emits a case when `numeric_divergence(mutated, original)` is already true;
    the index holds the unmutated node; the mutated sentence's Jaccard to its original is ≈ 1. So the
    route is `CONTRADICTION/numeric` unless retrieval misses the target among 20 gold nodes, which a
    one-number edit almost never does. The leaf will read 1.00 and meet Gemini's target without testing
    the model, and v0.3.4 could enforce a gate that cannot fail. Production claims arrive paraphrased from a
    new source, not as a one-number edit of the stored sentence.
* **Points for Improvement:**
  - Name the extraction rule and the scorer path for D-5 in the slice 02 MiniPRD.
  - Report beside `mut_num_recall` the recall of the 18 chemistry `numeric` rows (paraphrased hypotheses,
    already routed in D-2) and the share of all CONTRADICTION routes whose reason is `numeric`, so TJ sees
    which numeric gate carries information (L10).
  - **L9:** assert the live MUT-NUM count (17 at seed 0) or report it with the mutator's `skipped`
    counter, so a changed mutator does not silently change n.

## §2.1 D-6 (CPU p95 latency) Analysis

* **Clarifying Questions:** "what a batch of 16 costs on this CPU" for which inputs? Chemistry pairs average
  a few dozen tokens; production pairs are `(node_text, claim)` with node texts up to `max_length` 1024.
  (M6)
* **What-If Scenarios:**
  - **M6.** TJ sets `cpu_p95_ms_batch16` from short-pair timings; a v0.3.4+ curate on real nodes is
    several times slower, but the gate keeps measuring short pairs and stays green.
  - The large job runs while seats hold the CPU; p95 measures contention. `busy_load1_per_cpu` (0.75,
    `config/evals.yaml`) already defines "busy" for ADR-0027.
* **Points for Improvement:**
  - Time a second batch shape: 16 `(node_text(g), claim)` pairs over the gold nodes. Report both; let TJ
    pick the gated one at R2.
  - Record load per CPU before and after the timed batches; mark the measurement `unknown` when either
    exceeds `busy_load1_per_cpu` rather than reporting a number.

## §2.1 D-7 / D-8 (gated data and model) Analysis

* **Clarifying Questions:**
  - D-8 swaps "that model's `temperature`, `label_order` and `revision`". Is `model` swapped as well? The
    scorer built with `config=cfg` loads `cfg.model`. (M2)
  - Are confidence intervals part of the report? (M4)
* **What-If Scenarios:**
  - **M2.** The builder swaps temperature but not `model`: the `-k large` job loads base weights with
    large's T and writes a "large" report. v0.2.0 found `_commit_hash` is `None` for these weights, so
    `model_revision` is null and nothing in the report contradicts the label. (Swapping `model` but not
    `revision` fails loud on `local_files_only`; the silent case is `model` unswapped.)
  - **M4.** n = 48 contradictions: 47/48 = 0.979 passes, 46/48 = 0.958 fails; 48/48 has a 95 % Wilson
    lower bound of about 0.93, so a perfect score cannot show recall ≥ 0.96. SKIP precision ≥ 0.98 on
    roughly 30-38 SKIP routes means zero false SKIPs. The rows cluster on 12 premise nodes and were written
    by the HAKF authors, so they are not independent. If v0.5.0 then tunes thresholds on this same file
    (named `nli_calibration_pairs`), the v0.3.4 gates become in-sample.
* **Points for Improvement:**
  - **M2:** build each model's config with `dataclasses.replace(cfg, model=id, temperature=…,
    label_order=…, revision=…)`; Tier A asserts `cfg.model == id` for every entry of `nli.models`; the live
    test asserts `scorer.model_id == id` before scoring.
  - **M4:** report a Wilson 95 % interval and the miss count beside every gated rate; state in the report
    that a gate at these n is a miss-count gate. **TJ:** before v0.3.4 enforcement, decide whether a
    held-out split of the chemistry pairs is reserved from v0.5.0 threshold tuning.
  - **L10:** break chemistry recall down by route reason (`numeric`, `nli`, `veto`) and by the row's
    `mutation` type (antonym, negation, numeric, scope, entity-swap); 18 of 48 contradictions are numeric.

## §2.1 D-9 / D-10 (report shape and content) Analysis

* **Clarifying Questions:**
  - With two jobs (E3 A) there are two run ids and two report directories. Which report carries the gated
    leaves? Where is "the other model … reported beside it" (D-8)? (M7)
  - What is `would_pass` when a leaf's value is null (empty denominator, US-3303) and its bound is not?
    What is `gate_status` when an **enforced** leaf has a null value or bound? (M8)
  - Where is the Markdown view written, and is it inside `write_report`'s path guard and secret scan? (M7)
* **What-If Scenarios:**
  - **M7.** `write_report` calls `scan_for_secrets(run_dir)` and returns; a Markdown file written after it
    is never scanned and never path-checked. Reusing the `run_dir`/`run_info` fixtures from
    `tests/live/conftest.py` writes `run.json` under `tests/candidate_outputs/v0.2.0/`.
  - **M7.** `ru_maxrss` is the process high-water mark: if TJ omits `-k`, both models load in one process
    and the large reading includes the base peak (and both models' memory at once on the host).
  - **M8.** In v0.3.4 an enforced `skip_precision` whose denominator is empty (no SKIP routes at all) has
    `would_pass: null`; the D-9 text "fail when an enforced leaf fails, else pass" yields `pass`.
* **Points for Improvement:**
  - **M7:** one report per run, holding only the model that run scored; the gated leaves come from the run
    whose model is `nli.model`; a later comparison of the two is the Markdown's job or TJ's. Write the
    Markdown into the same run directory before the scan, or scan again after it. Give v0.3.3 its own run-dir
    fixture. Refuse to score a second model in a process that already loaded one, or label RSS as
    process-wide.
  - **M8:** a null value with a non-null bound is `would_pass: false`; an enforced leaf with `would_pass`
    null makes `gate_status: fail` (ADR-0027: unknown never satisfies a gate). Pin both in Tier A.

## §2.1 D-11 (inputs and preflight) Analysis

* **Clarifying Questions:** must the supplied dev files equal the calibrated set, or only be members of it?
  (L3)
* **What-If Scenarios:**
  - **L3.** TJ passes only the MNLI file. Its sha is in `calibrated.dev_sha256s`, so the preflight passes;
    the eval half is a different set and the M3 integrity check (if added) fails late, or (if not) the
    gated ECE silently describes MNLI only.
  - **M9.** A cache miss raises `NLIEvalError` whose message, or pytest's assertion rewriting of a local
    tuple, carries a premise; the job's stdout lands in the terminal, the host-queue's output, or a CI log.
    D-10 and §6 cover reports, logs and committed files, but the error path is not designed.
* **Points for Improvement:**
  - **L3:** require the set of supplied shas to equal `calibrated.dev_sha256s`; report any difference by
    name before a model loads.
  - **M9:** `NLIEvalError` carries only the dataset name, row index and `pair_key`; the live test fails with
    `pytest.fail(..., pytrace=False)` for named reasons and never asserts on structures holding dev text.
    The US-3309 test also scans the Markdown, `run.json` and every file in the run directory.

## §2.2 TJ's decisions Analysis

* **Clarifying Questions:**
  - E3 A says "two queued host jobs, base then large". Is the large job enqueued after base finishes, or
    both at once? With `HACF_HEAVY_WAIT_S` at its default 3600 s, a large job queued behind a base run that
    takes over an hour exits 75 without running (H2).
  - E4 A: see M3 on `ece`.
* **What-If Scenarios:** E2 A is recorded as "dropped, not permanent", but the master plan's v0.3.3 body
  still asks TJ to "fetch any added dataset files" (L1); a reader could do it.
* **Points for Improvement:** L1: rewrite the v0.3.3 bullets (datasets beyond MNLI/SNLI, the TJ fetch step,
  "reuses `hakf calibrate nli`") to match E2 A and D-4.

## §3 Scope Analysis (slices, R1/R2, tag gates)

* **Clarifying Questions:**
  - Where does 116.35 s of 120 s come from? It is cited nowhere outside the Draft (`grep` over the repo,
    archive and candidate outputs excluded). Which command, sha and host load produced it? (M10)
  - Does R1 produce a partial report if the job is killed, and is a re-run a new run id?
* **What-If Scenarios:**
  - **H2 — R1 as written:**
    1. The command is `uv run pytest …`. The README's T3 line (`README.md:330`) is
       `UV_OFFLINE=1 uv run --frozen --extra triage pytest -m live_offline …`. Without `--extra triage`
       `sentence-transformers` is absent and the run fails with `MissingExtra`; without `UV_OFFLINE=1` and
       `--frozen`, uv may fetch packages or re-lock before the socket guard exists.
    2. `--ram-mb 3000` is below the host floor (`HACF_HOST_MIN_MB` 6144); admission is
       `MemAvailable ≥ max(floor, ram_mb + reserve_mb)`, so the figure decides nothing and limits nothing
       (it is an admission check, not a cap).
    3. Enqueued back to back, the large ticket waits behind a 1-2 h base run and hits the 3600 s wait:
       `host busy`, exit 75, nothing ran. The Draft says nothing about exit 75.
  - The 1-2 h job holds the heavy lock and saturates the CPU; an overnight slice audit's
    `evals.time_gate` on the same host reads `unknown` (11) or breaches.
  - **M10.** A 3 % margin on a shared host is inside run-to-run noise; a slice could be stopped by noise,
    or pass on a quiet night and breach later.
* **Points for Improvement:**
  - **H2:** put the exact R1 lines in the Draft, not only in a future runbook:
    `UV_OFFLINE=1 uv run --frozen --extra triage pytest -m live_offline tests/live/test_nli_eval_live.py
    -k <explicit id>`, with `--wait-s` above the expected base run (or "run large after base exits"),
    `--ram-mb` above the floor for large, the meaning of exit 75 ("not run; re-queue"), and a one-line
    warm-cache step (`uv sync --frozen --extra triage`, as README T4 does).
  - **L7:** parametrize with explicit ids (`base`, `large`) and select with `-k "base and not large"` or
    a node id, not a substring of the model id.
  - R1 and the slice audits' `time_gate` runs must not overlap; say so in the runbook.
  - **M10:** cite the baseline measurement in the Draft (command, sha, exit code, load), and say what a
    slice does if `time_gate` exits 10 by less than run-to-run variance.
  - Tag gates: add "the M3 integrity check passed" and "R1 ran with `UV_OFFLINE=1`" to what TJ confirms;
    the rest of the gate list is checkable as written.

## §4 User Stories Analysis

* **Clarifying Questions:** US-3302 "cached route equals uncached route for every pair of a fixture set":
  with a table scorer both are exact by construction; does the fixture include band-edge pairs? (M1)
* **What-If Scenarios:** US-3303 says a rate with an empty denominator is `null`; D-9 does not say what
  that does to `would_pass` (M8).
* **Points for Improvement:** add acceptance criteria for H1 (node-form diagnostic), M2 (model swap
  asserted), M3 (ECE/n integrity), M4 (interval and miss count beside each rate), M8 (null semantics),
  M9 (error messages carry no dev text).

## §5 Technical Specifications Analysis

* **Clarifying Questions:**
  - §5.3 `run_nli_eval(model_id, scorer, cfg, …)`: is `cfg` the per-model `TriageConfig` from M2, and is
    `scorer` the cached one for routing and the real one for latency?
  - §5.2: impact was run for `hakf_evals` only (L2).
* **What-If Scenarios:** `resource` is imported at module level in `evals/nli_eval.py`; the module is not
  importable on Windows, where `corpus.py` already guards Windows paths (L6).
* **Points for Improvement:** import `resource` inside the RSS reader with a null fallback; run
  `hyper_ledger.py impact --nodes hakf_live` and record the result.

## §6 Negative Constraints Analysis

* **Clarifying Questions:** does "no network" cover `uv` before pytest starts? (H2)
* **What-If Scenarios:** M9 (dev text in a traceback or job output).
* **Points for Improvement:** the constraints hold against the code read: no `src/` change is needed
  (`NLIScorer` is a Protocol, `CachedNLIScorer` satisfies it without touching the H6 snapshot, ADR-0012);
  `config/triage.yaml` is only read; no marker is added (`live_offline` exists in `pyproject.toml`).
  Add: "no dev text in exception messages or test output".

## §7 Risks & Mitigation Analysis

* **Clarifying Questions:** none beyond those above.
* **What-If Scenarios:** "A cached route differs from a live route — equality test in Tier A" mitigates the
  cache, not the premise form (H1) or the batch shape (L4).
* **Points for Improvement:** add rows for H1 (sentence vs node premise), M5 (tautological MUT-NUM leaf),
  M6 (latency shape), H2 (queue wait and exit 75) and M10 (margin source).

## §8 Success Metrics Analysis

* **Clarifying Questions:** "The report exists for the configured model with all seven `nli` leaves" — with
  E3 A, is a large report also required for the tag, or optional? (M7)
* **What-If Scenarios:** every leaf reads `would_pass: true` and TJ enforces them; H1, M4 and M5 mean the
  green is partly structural.
* **Points for Improvement:** success includes the report stating, per gated leaf, its n, miss count,
  interval, and what the leaf does not measure (sentence premise, numeric rule share).

---

## Needs TJ

1. **H1:** the gated chemistry rates use a one-sentence premise; production scores against the whole node.
   The proposal is a node-form pass for the contradiction and entailment rows, reported beside the
   sentence-form numbers. TJ chooses at R2 which form gates in v0.3.4. Resolve can build both now.
2. **M3:** E4 A ("gates on chemistry data") vs D-7's `ece` on MNLI + SNLI: confirm that `ece` is the
   intended exception. It re-derives the stored `calibrated.ece` and is best used as an integrity check.
3. **M4 (for R2):** at n = 48 / ~35 the gates are miss-count gates; decide whether to hold out part of the
   chemistry pairs from v0.5.0 threshold tuning before v0.3.4 enforces on them.

**Next step:** run `/hyper-resolve` to triage these findings.
