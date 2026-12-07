---
id: OPR.0.3.3.2
slice: 02-nli-eval-calibration-latency-mutations
mission: release-0.3.3
status: done
stage: wip
verified: "2026-12-04 against scaffold (hyper_scope slice create)"
created: "2026-12-04"
intent: "Add the gated and refit ECE with the stored-ECE integrity and label-order checks, a two-shape CPU p95 timer with a busy-host guard, MUT-NUM and MUT-TEMP extraction and routing with retrieval over the gold nodes, the per-model config builder, the batched-versus-per-call comparator and the peak-RSS reader, tested with table scorers and injected clocks."
depends_on: [OPR.0.3.3.1]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: audited
node_id: hakf_evals
parent: null
hacf_touches: [evals/nli_eval.py, tests/unit/test_nli_eval_metrics.py, missions/release-0.3.3/NOTES.md]
hacf_oracle: [[nice, "-n", "10", env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Calibration integrity, latency in two shapes, mutation routing and the per-model config

## Intent

Add to `evals/nli_eval.py` the gated and refit ECE on the dev halves with the stored-ECE integrity check and
the label-order check, class-wise reliability through the existing `ece`, a CPU p95 timer for two batch
shapes with a busy-host guard, `MUT-NUM` and `MUT-TEMP` extraction and routing with retrieval over the gold
nodes, the per-model config builder, the batched-versus-per-call comparator and the peak-RSS reader, all
tested with table scorers and injected clocks.

Context the builder needs:
- **Authority:** mission §5.0 R33-04, R33-05, R33-06, R33-08, R33-14, R33-16; D-4, D-6, D-8; US-3304,
  US-3305, US-3306, US-3311, US-3312, US-3314, US-3317.
- **Ledger:** `hakf_evals` (edits `evals/nli_eval.py`, adds `tests/unit/test_nli_eval_metrics.py`). Imports,
  never changes: `hakf.calibrate` (`fit_temperature`, `ece`, `split_half`, `SUSPECT_GAP`),
  `hakf.curate.nli` (`reorder_logits`, `LABELS`), `hakf.curate.triage` (`load_triage_config`,
  `load_nli_models`, `softmax`), `evals.mutator`, `evals.thresholds`.
- **Tier A budget:** ≤ 0.4 s for `tests/unit/test_nli_eval_metrics.py` (R33-12).
- **Test command:** `nice -n 10 env UV_OFFLINE=1 uv run --frozen pytest -q tests/unit/test_nli_eval_metrics.py`.

## 1. The Confidence Mandate

**Score: 9/10.** The calibration functions and their record are read (`calibrate.py:43-250`); the stored
`calibrated` blocks are in `config/triage.yaml`; the mutator's `before`/`after` shape and `_temp`'s
`incoming.quote_snippet = claim` are read (`evals/mutator.py:289-360`). Held back one point: the 0.002
tolerance on the stored ECE is reasoned (rounded T, same files, same dedupe) but only R1 shows the real gap;
if R1 fails it by a small margin, that is a lead question, not a silent widening.

## Mini-requirements

1. **Per-model config (R33-04).** `model_config(model_id, path) -> TriageConfig` =
   `dataclasses.replace(load_triage_config(path), model=model_id, temperature=float(entry["temperature"]),
   label_order=tuple(entry["label_order"]), revision=entry.get("revision"))` from `load_nli_models(path)`;
   an id with no entry raises `NLIEvalError("unknown_model")`. Tier A asserts, for every entry of the
   repository's `config/triage.yaml` (read only), `cfg.model == id` and the temperature, label order and
   revision equal the entry's; the shared thresholds equal the file's.
2. **Calibration (D-4, R33-05).** `calibration_block(dev_rows, cache, cfg, entry)` over the round-0 dev logits
   (already `LABELS` order; never reordered again):
   - `half = split_half(p, h)`; the gated `ece` = `ece(softmax(logits[ev], cfg.temperature), labels[ev])`
     (15 bins) with its bins; refit `t_star = fit_temperature(logits[fit], labels[fit])` and its eval-half ECE;
     per-dataset ECE at the configured T; the chemistry ECE with its n (shown, not gated). A refit is reported
     as a proposed patch text only, as `run_calibration` does, and never written.
   - **Integrity:** `n_eval == entry["calibrated"]["n"]` exactly, and `abs(ece − calibrated.ece) ≤ 0.002`;
     otherwise `NLIEvalError("calibration_integrity")` whose message carries the two ECEs and the two ns
     (numbers only). A missing `calibrated` block raises `NLIEvalError("not_calibrated")`.
   - **Label order:** argmax accuracy on the eval half for each of the six `itertools.permutations(LABELS)`
     via `reorder_logits`; identity is the configured order; best − identity ≥ `SUSPECT_GAP` raises
     `NLIEvalError("label_order_suspect")`. All six accuracies are kept for the report.
   - **Class-wise reliability:** for `c` in entailment, contradiction, `ece(np.column_stack([1 − p_c, p_c]),
     (labels == c).astype(int))`, diagnostic only.
3. **Latency (D-6, R33-08).** `time_batches(scorer, pairs16, *, warmup=3, timed=50, clock, load_reader,
   busy_max)` returns `{p95_ms, n_timed, load_before, load_after, unknown}`; p95 by
   `numpy.percentile(..., 95)` over the timed calls; `unknown: "busy"` and `p95_ms: null` when either load
   exceeds `busy_max`. `latency_block` runs it for `sentence16` and `node16` (the first 16 chemistry rows in
   file order; `node16` premises are `node_text` of the gold node named by `premise_node_id`), and records
   `torch.get_num_threads()` (imported inside), `platform.processor()` or `/proc/cpuinfo` model name, and
   `os.cpu_count()`. `busy_max` comes from `load_thresholds(config/evals.yaml).offline["busy_load1_per_cpu"].max`.
   Tier A injects the clock and load reader.
4. **Mutations (R33-06).** `mutation_claims(samples)`:
   - `MUT-NUM`: build `Node` from `before["nodes"][0]` and `after["nodes"][0]`; decompose the Context summary and
     each section of each (as `triage._sentences` does, with `decompose`); the claim is the single sentence of
     `after` not in `before`; any other count yields `extraction_failed` for that case.
   - `MUT-TEMP`: the claim is `after["nodes"][0]["provenance"][-1]["quote_snippet"]`.
   Routing goes through the slice 01 driver with retrieval on: one `HybridNodeIndex` over the gold nodes,
   `candidates=None`, the per-model config's `k`, and **`prescore(…, max_rounds=2 + cfg.k)`** (R33-23: one
   forward call plus at most one reverse call per kept candidate, plus one round that misses nothing). The
   slice 01 `prescore` is called, not changed.
   **Round-bound test (R33-23):** a table scorer and one item routed against `cfg.k` = 5 explicit candidates,
   every forward pair in the veto band (`entail_threshold ≤ p_entail < veto_band_hi`) and every reverse pair
   below `veto_threshold`: `prescore(max_rounds=2 + cfg.k)` converges and the cached route equals the direct
   route; `prescore(max_rounds=1 + cfg.k)` raises `driver_not_converged`. `mut_num_recall` = routed `CONTRADICTION` / n with misses by
   `case_id` (an `extraction_failed` case is a miss); beside it the n, the mutator's `skipped` counter, the
   recall of the chemistry rows whose `mutation` is `numeric` (from slice 01's breakdown), and the share of all
   chemistry `CONTRADICTION` routes whose reason is `numeric`. `MUT-TEMP` gives a diagnostic recall only.
   Tier A uses two hand-built `MutationSample`s (one per operator) over one hand-built gold node; it never runs
   `AdversarialMutator.generate()` or `load_gold` on the example.
5. **Per-call comparator (R33-14).** `per_call_check(scorer, pairs, batched_logits, cfg)`: the first 64
   chemistry pairs (sentence form) scored one per call; returns max abs logit difference and the number of route
   flips between routing with the batched and the per-call logits.
6. **Peak RSS (R33-16).** `peak_rss_mib()`: imports `resource` inside; `ru_maxrss` KiB on Linux, bytes on
   `darwin`; `None` when `resource` is missing. Reported as `peak_rss_mib_process`.

## 3. Implementation Plan (Task List)

- [x] Task 1: record `time_offline` before; `model_config` and its test (req 1).
- [x] Task 2: `calibration_block` with a synthetic logit set whose stored `calibrated` values are computed in
      the test; integrity pass, an n mismatch, an ECE mismatch, a column-swapped set tripping
      `label_order_suspect`, and class-wise reliability (req 2).
- [x] Task 3: `time_batches` with an injected clock and load reader: a quiet run, a busy-before and a
      busy-after run (req 3).
- [x] Task 4: mutation extraction and routing on two hand-built cases, including an extraction failure; the
      R33-23 round-bound test (req 4).
- [x] Task 5: `per_call_check` with a table scorer that differs per call on one pair (req 5); `peak_rss_mib`
      with `resource` absent (monkeypatched import) (req 6).
- [x] Task 6: three runs of the test command, median against ≤ 0.4 s in NOTES; the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** add a temperature fitter or an ECE function; call `hakf.calibrate`'s.
- **DO NOT** reorder logits that came from `CrossEncoderNLIScorer.score`; they are already in `LABELS` order.
- **DO NOT** write `config/triage.yaml`; a refit is text in the report only.
- **DO NOT** run the full mutator, load a model, read real dev files or publish gold in Tier A.
- **DO NOT** widen the 0.002 tolerance; a real-run failure goes to the lead.
- **DO NOT** change anything under `src/`, `config/`, `evals/schemas.py`, `evals/thresholds.py` or `evals/mutator.py`.

## Proof contract

- [ ] `model_config` returns the right `model`, temperature, label order and revision for both repository entries.
- [ ] The integrity check passes on consistent data and names `calibration_integrity` on an n or ECE mismatch;
      the column swap names `label_order_suspect`.
- [ ] Latency: p95 from the injected clock matches the expected value; busy → `null` with `unknown: busy`.
- [ ] Mutation routing: the hand-built `MUT-NUM` case routes `CONTRADICTION` with reason `numeric`; an
      extraction failure counts as a miss; mutation routing passes `max_rounds=2 + cfg.k`.
- [ ] Round bound (R33-23): five veto-band candidates converge at `max_rounds=2 + cfg.k` and raise
      `driver_not_converged` at `1 + cfg.k`.
- [ ] Comparator reports the planted difference and flip; RSS returns `None` without `resource`.
- [ ] NOTES: median ≤ 0.4 s; `time_offline` before and after with load; the oracle exits 0;
      the R33-24 own-commit check holds with `P` = `src/ config/ evals/schemas.py evals/thresholds.py
      evals/mutator.py uv.lock` (a plain `git diff <base>` also shows what forward merges brought).

## Source material

- `missions/release-0.3.3/SPEC.md` §5.0 R33-04..R33-08, R33-14, R33-16; §5.3
- `src/hakf/calibrate.py`, `src/hakf/curate/triage.py`, `src/hakf/curate/nli.py`, `src/hakf/cli.py`
  (`_calibration_scorer`, for the replace pattern), `config/triage.yaml`, `config/evals.yaml`,
  `evals/mutator.py` (`_num`, `_temp`, `skipped`), `evals/thresholds.py`

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 01 (`OPR.0.3.3.1`): the driver, the cache, the forms, the rates and the breakdown.
