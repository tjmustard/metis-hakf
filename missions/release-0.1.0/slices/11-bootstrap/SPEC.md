---
id: OPR.0.1.0.11
slice: 11-bootstrap
mission: release-0.1.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Implement hakf bootstrap: a deterministic corpus census that ranks passages and a capped seed bundle built by the same synthesizer and gates, staged and not promoted."
depends_on: [OPR.0.1.0.6, OPR.0.1.0.10]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: hakf_bootstrap
parent: null
hacf_touches: [src/hakf/curate/bootstrap.py, tests/unit/test_bootstrap.py, "tests/fixtures/bootstrap/**", spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, tests/unit], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: hakf bootstrap: corpus census and a capped Day-0 seed bundle

## Intent

Implement `hakf bootstrap`'s engine. A deterministic corpus-frequency census ranks source passages
by term frequency × source spread, and the same `NodeSynthesizer` and gates as the curator turn the
top passages into one capped seed bundle. The bundle is staged, not promoted.

Context the builder needs:
- **Authority:** mission `missions/release-0.1.0/SPEC.md`: §5.0 R2 (the census selects passages and the
  synthesizer builds nodes); US-015; §5.9 step 2.
- **Ledger:** node `hakf_bootstrap` (depends on `hakf_curator`, `hakf_connectors`). Register it with
  `python3 .agents/scripts/hyper_ledger.py ensure-node --from-spec missions/release-0.1.0/slices/11-bootstrap/SPEC.md --dimension Module`.
- **Push:** never.

## 1. The Confidence Mandate

**Score: 9/10.** The ranking formula, the cap and the template choice rule are fixed below, so
nothing needs a model. A census picks *passages*. It does not write nodes, so the hard part (node
authoring) is slice 10's synthesizer, already specified.

## Mini-requirements

1. **Census** (`hakf.curate.bootstrap.census(chunks, stopwords) -> list[Candidate]`):
   - **Terms:** lowercase `[a-z0-9-]{3,}` tokens minus a built-in English stopword list (a constant
     in the module).
   - **Per term:** `tf` is the total count. `spread` is the number of distinct `source_id`s
     containing it.
   - **Passage score:** the sum over its distinct terms of `tf * spread`, divided by
     `sqrt(len(terms))`.
   - **Ties:** ties are broken by `(source_id, section_path)` ascending. The whole thing is
     deterministic.
2. **Template choice per passage:**
   - `kinetic_sop` when the passage has an `Owner:` and a `Decision authority:` line and at least
     one numbered step;
   - `decision_record` when it comes from a ratified `decision_record` source;
   - else `domain_concept`.
3. **`bootstrap(root, cap=None) -> BundleReport`:**
   - The cap comes from `config/bootstrap.yaml` `cap` (default 25). The CLI `--cap` overrides it.
   - It scans all configured roots through Stage A, takes the top-ranked passages, and synthesizes
     each through `TemplateFillSynthesizer`. A passage that raises `SynthesisIncomplete` is skipped
     and counted.
   - It runs the judge ensemble and stages **one** bundle of ≤ cap nodes.
   - It refuses to run when the current revision is > 0 (`AlreadySeeded`).
4. **Nothing is promoted here.** Approval goes through slice 10's `approve`, so it passes the same
   gates.

## 3. Implementation Plan (Task List)

- [x] Task 1: `curate/bootstrap.py`: tokenizer, stopwords, `census`, template choice, `bootstrap`.
- [x] Task 2: `config/bootstrap.yaml` loading (Pydantic, `cap` ≥ 1).
- [x] Task 3: `tests/unit/test_bootstrap.py`, over a synthetic 6-file corpus you write under
  `tests/fixtures/bootstrap/`. Assert:
  - the cap holds (cap=2 → 2 nodes);
  - the ranking order matches a hand-computed expectation for a 3-passage toy corpus;
  - the template choice;
  - `AlreadySeeded`;
  - the bundle is staged, not promoted (revision unchanged).
- [x] Task 4: the oracle, then `ensure-node`.

## 4. The Negative Space (Constraints)

- **DO NOT** promote the seed bundle here.
- **DO NOT** use a model, embedding or network for the census.
- **DO NOT** bypass the judges or the template validator for seed nodes.

## Proof contract

- [x] cap=2 → a bundle of exactly 2 nodes. The default cap is 25 when there is no config.
- [x] The toy corpus ranks in the hand-computed order, and two runs give identical bundles (ids and
  bytes).
- [x] A passage with `Owner:`, `Decision authority:` and numbered steps → `kinetic_sop`. A plain
  definition → `domain_concept`.
- [x] Revision > 0 → `AlreadySeeded`. After bootstrap the revision is unchanged and one bundle is
  staged.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.1.0/SPEC.md`: §5.0 R2; US-015; §5.9.
- Seed `HAKF_SPEC.md` §1.7 (reference only).

## Intent visual

N/A: a non-visual slice.

## Status

- compiled

## Dependencies

- Slice 10 (curator, synthesizer, approve), slice 06 (Stage A).
