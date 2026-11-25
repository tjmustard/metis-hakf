---
id: OPR.0.3.1.5
slice: 05-nli-calibration-pairs
mission: release-0.3.1
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Write at least 90 NLI calibration pairs whose premises are gold-node sentences, labelled and grounded in allowlisted DOIs, with every hypothesis marked synthetic and a fixture NOTICE saying hypotheses are not the cited authors' claims."
depends_on: [OPR.0.3.1.1, OPR.0.3.1.4]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: hakf_evals
parent: null
hacf_touches: ["evals/fixtures/chem_cat_opt_v1/**", tests/unit/test_nli_calibration_pairs.py]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: NLI calibration pairs grounded in the gold graph

## Intent

Write `evals/fixtures/chem_cat_opt_v1/nli_calibration_pairs.jsonl`: at least 90 premise/hypothesis
pairs whose premises are sentences of gold nodes, labelled entailment, neutral or contradiction, every
hypothesis marked synthetic so no false statement reads as a claim of the cited authors.

Context the builder needs:
- **Authority:** TJ, TE Q3 (corpus from the 10 CC BY papers only; attribution); mission `SPEC.md`
  §5.0 R31-13, R31-14; US-314 (fixture NOTICE), US-315. v0.3.3 consumes these pairs; v0.3.1 only
  validates them.
- **Ledger:** planned node `hakf_evals`.
- **Offline test command:** `UV_OFFLINE=1 uv run --frozen pytest -q tests/unit/test_nli_calibration_pairs.py
  tests/unit/test_corpus_guard.py`.

## 1. The Confidence Mandate

**Score: 9/10.** The schema exists (slice 01) and the premises come from the audited gold graph
(slice 04). Held back: label quality, which is a human-reviewed property; v0.3.3's eval measures it,
and nothing here enforces a metric.

## Mini-requirements

1. **Rows (US-315).** Each line validates as `evals.schemas.NLIEvalSample` (`kind: "nli"`,
   `schema_version: 1`, `premise_node_id`, `premise_text`, `hypothesis`, `label`, `source_doi`,
   `mutation` or null, `hypothesis_origin: "synthetic"`). ≥ 90 rows; ≥ 30 per label; ≥ 15
   contradictions are numeric (a changed number or unit value, `mutation: "numeric"`).
2. **Grounding.** Every `premise_node_id` is a gold node; every `premise_text` is a sentence of that
   node's Context text (exact substring); every `source_doi` is in `licenses/corpus_sources.toml` and
   is the DOI the premise node cites. Premises come only from Context-only paper nodes.
3. **NOTICE (R31-14, US-314).** `evals/fixtures/chem_cat_opt_v1/NOTICE` points to
   `examples/chem-cat-opt-v1/ATTRIBUTION.md`, states the third-party portions are under their CC BY
   licences (not MIT), no endorsement is implied, and that **hypotheses are written by the HAKF authors
   and are not claims of the cited authors**.
4. **Tests** (`tests/unit/test_nli_calibration_pairs.py`): reqs 1-3 (counts, schema, grounding, NOTICE
   statements); hypotheses ≤ 40 words; no `mol−1`/`mol-1`; the corpus guard passes on `evals/`.

## 3. Implementation Plan (Task List)

- [ ] Task 1: list gold Context-only nodes and their sentences on a `tmp_path` load (no publish on
  the repo copy).
- [ ] Task 2: author entailment, neutral and contradiction rows (≥ 15 numeric) (req 1, 2).
- [ ] Task 3: NOTICE (req 3).
- [ ] Task 4: tests; run the slice command and the oracle (req 4).

## 4. The Negative Space (Constraints)

- **DO NOT** copy paper text beyond the gold premises; hypotheses are written fresh.
- **DO NOT** add a DOI outside the allowlist, or a pair for a `mismatch` paper.
- **DO NOT** change anything under `src/`, `uv.lock` or `examples/`.
- **DO NOT** compute or enforce any metric.

## Proof contract

- [ ] The jsonl has ≥ 90 valid rows, ≥ 30 per label, ≥ 15 numeric contradictions, all `synthetic`
  (tests).
- [ ] Every row is grounded in a gold node sentence and an allowlisted DOI (tests).
- [ ] The fixture NOTICE carries all four statements (test).
- [ ] `git diff 2178438 -- src uv.lock` is empty.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.3.1/SPEC.md` §5.0 R31-13, R31-14; US-315
- `evals/schemas.py` (slice 01), `examples/chem-cat-opt-v1/gold/` (slice 04)

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 01 (schemas) and slice 04 (gold graph). Audit runs the R31-13 overlap check on the jsonl.
