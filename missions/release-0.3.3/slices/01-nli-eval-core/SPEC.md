---
id: OPR.0.3.3.1
slice: 01-nli-eval-core
mission: release-0.3.3
status: done
stage: wip
verified: "2026-12-04 against scaffold (hyper_scope slice create)"
created: "2026-12-04"
intent: "Build the core of evals/nli_eval.py: chemistry and dev loaders, an exact-key fail-closed cache filled by a driver that learns every pair from the engine itself, sentence-form and whole-node-form routing, and per-dataset confusion matrices and rates with n, misses and Wilson intervals, tested with table scorers only."
depends_on: []
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: audited
node_id: hakf_evals
parent: null
hacf_touches: [evals/nli_eval.py, tests/unit/test_nli_eval_core.py, missions/release-0.3.3/NOTES.md]
hacf_oracle: [[nice, "-n", "10", env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: The NLI eval core — loaders, the engine-derived cache, both premise forms and the rates

## Intent

Build the core of `evals/nli_eval.py`: load the chemistry pairs and the dev files, learn every pair Stage B
asks the scorer for from the engine itself and serve it from a fail-closed exact-key cache, route each pair in
sentence form and in whole-node form, and turn routes into per-dataset confusion matrices and rates with n,
misses and Wilson intervals, all tested with table scorers only.

Context the builder needs:
- **Authority:** mission §5.0 R33-01, R33-03, R33-07, R33-10, R33-16, R33-17, R33-19; §5.1; §5.3; US-3302,
  US-3303, US-3309 (error half), US-3310 (cache miss, gold ids), US-3313, US-3318, US-3319, US-3320.
- **Ledger:** `hakf_evals` (new `evals/nli_eval.py`, `tests/unit/test_nli_eval_core.py`). Imports, never
  changes: `hakf.curate.{triage,nli,retrieval,claims}`, `hakf.calibrate` (`read_dev`, `_dedupe`),
  `evals.schemas` (`NLIEvalSample`), `evals.corpus` (`load_gold`).
- **Tier A budget:** ≤ 0.4 s for `tests/unit/test_nli_eval_core.py`, measured as R33-12 says.
- **Test command:** `nice -n 10 env UV_OFFLINE=1 uv run --frozen pytest -q tests/unit/test_nli_eval_core.py`.

## 1. The Confidence Mandate

**Score: 9/10.** Every function maps onto read code: `StageBTriageEngine.route`/`_route_node`
(`src/hakf/curate/triage.py`), `node_text` and `HybridNodeIndex` (`retrieval.py`), `read_dev`/`_dedupe`
(`calibrate.py`), `NLIEvalSample` (`evals/schemas.py`). Held back one point: the minimal valid `Node` for the
sentence form (required fields `tier`, `node_family`, `template_id`, …) is built by the builder and pinned by
the `node_text == premise` assertion, not specified field by field here.

## Mini-requirements

1. **Loaders.** `load_chem_pairs(path=evals/fixtures/chem_cat_opt_v1/nli_calibration_pairs.jsonl)` validates
   each row as `NLIEvalSample` and returns them in file order. `load_dev(paths)` calls `hakf.calibrate.read_dev`
   per file and `_dedupe` over them, returning rows `(premise, hypothesis, gold, source_index)`, the
   `DevSet` shas and names, `n_conflicts` and skipped counts. No other parsing of dev files.
2. **`exact_key` and `CachedNLIScorer` (R33-03).** `exact_key` = sha256 of the raw premise and hypothesis
   joined by NUL (no case or whitespace folding). `CachedNLIScorer(table)` returns an `(n, 3)` array in
   `LABELS` order and raises `NLIEvalError("cache_miss", dataset, index, key)` on a miss; it satisfies
   `isinstance(x, NLIScorer)`.
3. **`NLIEvalError` (R33-10).** `NLIEvalError(reason, dataset=None, index=None, key=None)`; its `str()` is
   `"<reason> dataset=<d> index=<i> key=<first 12 hex>"` and holds no premise or hypothesis. A test raises
   it from a cache miss on a pair whose texts are unique marker strings and asserts neither marker appears in
   `str(exc)`, `repr(exc)` or the formatted traceback.
4. **The driver (R33-03).** `prescore(items, scorer, *, batch_size, max_rounds=3, seed_pairs=())`:
   `seed_pairs` (round 0) are scored first in batches of `batch_size` (the dev `(premise, hypothesis)` pairs
   go here so the ECE uses exactly the pairs `run_calibration` scored, even when `decompose` changes a claim's
   text). Each round routes every not-yet-complete item through its own engine with a `RecordingScorer` over
   the cache so far: a cached pair returns its logits; a missing pair is recorded and the item is aborted by a
   private exception the driver catches. The recorded pairs (deduped by `exact_key`) are batch-scored with
   the real scorer. After `max_rounds` rounds any miss raises `NLIEvalError("driver_not_converged", …)` naming
   the first item. The cache is a plain in-memory dict owned by the caller; nothing is written to disk.
   Each item's index is built once and reused across rounds.
5. **Sentence form (D-2).** `sentence_node(premise) -> Node`: a minimal valid node whose `node_text` is exactly
   `premise` (asserted in the function and in a test). The item routes `Claim` for the hypothesis against a
   one-node `HybridNodeIndex` with `candidates=[(ref, 1.0)]`.
6. **Node form (R33-01).** For the chemistry rows whose label is contradiction or entailment, the item routes
   the same claim against a one-node `HybridNodeIndex` of the gold node named by `premise_node_id`, with
   `candidates=[(ref, 1.0)]`. `check_gold_ids(pairs, gold_nodes)` raises `NLIEvalError("unknown_premise_node",
   "chem", index)` for an id not in the gold graph (US-3319). The gold nodes are passed in; Tier A uses a
   hand-built node, never `load_gold` on the example.
7. **Decompose rule (R33-17).** `decompose(hypothesis)` with exactly one claim routes that claim; zero or
   several claims excludes the row from routing and counts it in `excluded_multi_claim[dataset]`. A non-zero
   count for `chem` raises `NLIEvalError("chem_multi_claim", "chem", index)`.
8. **Labels and rates.** `route_label`: `SKIP` → entailment, `CONTRADICTION` → contradiction,
   `NOVEL_EXTENSION` → neutral. Per dataset, a 3×3 confusion matrix (gold × routed) and:
   `contradiction_recall` = routed C / gold C; `contradiction_precision` = gold C / routed C;
   `skip_precision` = gold E / routed SKIP; `skip_yield` = routed SKIP / gold E (D-7). Each is
   `rate(num, den) -> {"value", "n", "misses", "ci95"}` with a Wilson 95 % interval (z = 1.959964); an empty
   denominator gives `value: null`, `ci95: null`, never 0 (US-3303). Node form computes
   `contradiction_recall` and `skip_yield` only, and a `delta` (node − sentence) where both are non-null.
9. **Misses and breakdown (R33-19).** Chemistry misses listed as `{index, premise_node_id, gold, route, reason}`
   (no text needed; the text is in the repository). Chemistry contradiction recall broken down by route reason
   (`numeric`, `nli`, `veto`, plus `missed`) and by the row's `mutation`. Dev misses are counts only.
10. **Collection hygiene (R33-16).** No module-level import of `torch`, `sentence_transformers` or `resource`
    in `evals/nli_eval.py`; an `ast` test over the module's top-level imports pins it.

## 3. Implementation Plan (Task List)

- [x] Task 1: record `time_offline` before (R33-12); loaders and `NLIEvalError` (reqs 1, 3).
- [x] Task 2: `exact_key`, `CachedNLIScorer`, `RecordingScorer` and `prescore` (reqs 2, 4).
- [x] Task 3: band-edge tests: a table scorer gives `p_entail` exactly 0.6 and exactly 0.9 (after the
      configured T, so build the logits from the target probabilities), `p_contra` exactly 0.5, and a numeric
      short-circuit pair; assert the driver converges in ≤ 2 scoring rounds, every requested key was pre-scored,
      the veto-band pair got a reverse key and the 0.9 and numeric pairs did not, and the cached route equals
      the direct route with the table scorer for every pair (US-3302).
- [x] Task 4: sentence and node forms, gold-id check, decompose rule (reqs 5-7).
- [x] Task 5: confusion matrices, rates, Wilson, misses and breakdown (reqs 8-9), with a hand-computed
      fixture (≤ 30 synthetic pairs); the `ast` import test (req 10).
- [x] Task 6: run the test command three times and record the median against ≤ 0.4 s in
      `missions/release-0.3.3/NOTES.md`; run the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** change anything under `src/`, `config/`, `evals/schemas.py` or `evals/thresholds.py`.
- **DO NOT** copy the engine's thresholds or band rule into the eval; the driver learns pairs from the engine.
- **DO NOT** key the cache by `pair_key`; **DO NOT** persist it.
- **DO NOT** put a premise or hypothesis into an exception message, a log line or a repr.
- **DO NOT** load a model, read real dev files, call `load_gold` on the example or `publish_gold` in Tier A.
- **DO NOT** add a pytest marker.

## Proof contract

- [ ] The band-edge test shows the engine's requested keys ⊆ the pre-scored keys and cached route == direct
      route for every fixture pair; a forced third-round miss raises `driver_not_converged`.
- [ ] `sentence_node(p)` gives `node_text == p`; node form routes against the gold node's whole text.
- [ ] Rates match hand-computed values; an empty denominator is `null`; Wilson bounds match a reference value
      to 1e-6 (for example 47/48).
- [ ] The error-text test passes; the `ast` import test passes.
- [ ] NOTES: the new file's median over three runs ≤ 0.4 s, and `time_offline` before; the oracle exits 0;
      `git diff <base> -- src/ config/ evals/schemas.py evals/thresholds.py uv.lock` is empty.

## Source material

- `missions/release-0.3.3/SPEC.md` §5.0, §5.1, §5.3; US-3302, US-3303, US-3313, US-3319, US-3320
- `src/hakf/curate/triage.py` (`route`, `_route_node`, `_sentences`, `softmax`), `src/hakf/curate/nli.py`
  (`LABELS`, `NLIScorer`), `src/hakf/curate/retrieval.py` (`node_text`, `HybridNodeIndex`),
  `src/hakf/curate/claims.py` (`decompose`), `src/hakf/calibrate.py` (`read_dev`, `_dedupe`),
  `evals/schemas.py` (`NLIEvalSample`), `evals/fixtures/chem_cat_opt_v1/nli_calibration_pairs.jsonl`

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- None inside the mission (first slice). Base `322acce`.
