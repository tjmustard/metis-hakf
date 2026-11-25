---
id: OPR.0.1.0.16
slice: 16-triage-novel-ref
mission: release-0.1.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Make a Stage B NOVEL_EXTENSION route carry the first retrieved node with an aligned sentence as matched_ref, so the curator extends that node instead of always building a new one."
depends_on: [OPR.0.1.0.7, OPR.0.1.0.10]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: hakf_triage
parent: null
hacf_touches: [src/hakf/curate/triage.py, tests/unit/test_triage.py, tests/unit/test_curator.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, tests/unit], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Stage B NOVEL_EXTENSION carries the aligned node as `matched_ref`

## Intent

Make Stage B's NOVEL_EXTENSION route name the existing node it extends. Today a neutral route
always has `matched_ref = None`, so the curator always builds a new node, and §5.9 step 5 ("the
synthesizer builds the SOP's next version") cannot happen. After this slice a neutral claim that
aligns with a sentence of a retrieved node carries that node's version ref, and the curator (slice
10, unchanged) extends it. A neutral claim that aligns with nothing still builds a new node.

This is a replan of slice 07 (R41). Slice 07 is audited and is not edited: this slice changes its
code in place.

Context the builder needs:
- **Authority:** mission `missions/release-0.1.0/SPEC.md`: §5.0 R41 (this change), R18 (the
  alignment rule reused here), R2; US-009; §5.9 steps 5 and 11.
- **Why not the literal audit fix ("keep the top retrieved ref when retrieval scored above
  `min_retrieval`"):** `HybridNodeIndex.search` fuses ranks by RRF, and the hashing embedder gives
  almost every node a positive cosine, so almost every node scores above `min_retrieval` (0.0). With
  the top ref kept unconditionally, every NOVEL claim would extend some existing node once the graph
  is non-empty, and §5.9 step 11 (each synthetic source becomes a *new* node) would fail. The R18
  sentence alignment (token Jaccard ≥ 0.3) is the deterministic relatedness test the engine already
  computes, so it gates the ref.
- **Ledger:** node `hakf_triage` (already registered by slice 07). Run
  `python3 .agents/scripts/hyper_ledger.py ensure-node --from-spec missions/release-0.1.0/slices/16-triage-novel-ref/SPEC.md --dimension Module`
  only if the auditor's reconciliation needs it; do not create a new node.
- **Push:** never.

## 1. The Confidence Mandate

**Score: 9/10.** The rule is a few lines in `StageBTriageEngine.route` and `_route_node`, it reuses
an alignment the engine already computes, and the curator already groups NOVEL claims by
`matched_ref` (`Curator._classify`). The one judgement left is fixture wording in slice 15, which
R41 constrains there.

## Mini-requirements

1. **The NOVEL ref rule (`StageBTriageEngine.route`):**
   - The per-node rules (numeric, contradiction, entailment with veto) and the cross-node precedence
     (CONTRADICTION > SKIP > NOVEL_EXTENSION) are unchanged.
   - When the final label is NOVEL_EXTENSION with `reason: "neutral"`, `matched_ref` is the **first
     candidate in retrieval order** (the RRF order `route` already iterates, best first, after the
     `min_retrieval` filter) whose node has an aligned sentence: the highest token-Jaccard sentence
     of that node with Jaccard ≥ 0.3, exactly as in R18. `section` is that sentence's section and
     `probs` are that candidate's forward probabilities.
   - When no candidate has an aligned sentence, `matched_ref` is `None`, `section` is `None`, and
     `probs` are the top candidate's (today's behaviour).
   - `reason: "no_retrieval"` (no candidate above `min_retrieval`) keeps `matched_ref = None`.
   - SKIP and CONTRADICTION routes keep their `matched_ref` exactly as today.
2. **The curator is unchanged.** `Curator._classify` already sends a NOVEL claim whose
   `matched_ref` is in `engine.index.nodes` to that node's group (outcome `extend`) and others to
   `NEW` (outcome `new`). Do not edit `curator.py`; prove the end-to-end effect in a test.
3. **Determinism:** the same index, claim and scorer give the same `Route`, field for field.

## 3. Implementation Plan (Task List)

- [ ] Task 1: `src/hakf/curate/triage.py`: carry the aligned ref through a neutral per-node route,
  and pick the first aligned NOVEL candidate in `route` (a NOVEL with a ref must not lose to an
  earlier NOVEL without one; the precedence between labels is unchanged).
- [ ] Task 2: `tests/unit/test_triage.py`:
  - a two-node index where the top-ranked node has no aligned sentence and the second does → the
    neutral route's `matched_ref` is the second node, `section` its sentence's section;
  - a neutral claim aligned with no node but with retrieval hits → `matched_ref is None`,
    `reason == "neutral"`;
  - `no_retrieval` still has `matched_ref is None`;
  - the existing SKIP/CONTRADICTION assertions still hold unchanged.
- [ ] Task 3: `tests/unit/test_curator.py`: one `Curator.run` over a work item whose claim is
  neutral to and aligned with an existing node → the report route has outcome `extend` with that
  `matched_ref`, and the staged node is that node's next version; one whose claim aligns with no
  node → outcome `new`.
- [ ] Task 4: the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** edit any file outside `hacf_touches`; in particular not `curator.py`, `retrieval.py` or
  slice 07's spec.
- **DO NOT** change thresholds, defaults, the precedence order or the `Route` fields.
- **DO NOT** take the top retrieved ref unconditionally (see Intent: it breaks §5.9 step 11).
- **DO NOT** delete or weaken an existing slice-07 or slice-10 test; add tests.

## Proof contract

- [ ] A neutral claim aligned (Jaccard ≥ 0.3) with a retrieved node → NOVEL_EXTENSION with
  `matched_ref` = the first aligned candidate in retrieval order, and that sentence's `section`.
- [ ] A neutral claim aligned with no retrieved node → NOVEL_EXTENSION, `matched_ref is None`.
- [ ] `no_retrieval` → `matched_ref is None`. SKIP and CONTRADICTION routes are unchanged.
- [ ] `Curator.run`: the aligned claim gives outcome `extend` and the matched node's next version;
  the unaligned one gives outcome `new`.
- [ ] Every pre-existing test in `tests/unit/test_triage.py` and `tests/unit/test_curator.py` passes
  unedited.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.1.0/SPEC.md`: §5.0 R41, R18, R2; US-009; §5.9.
- Audit of slice 10 (row `qitem-20261125075430-c19fb84f`): the finding this slice fixes.

## Intent visual

N/A: a non-visual slice.

## Status

- compiled

## Dependencies

- Slice 07 (Stage B, the code it changes) and slice 10 (the curator whose `extend` path it feeds).
- Order: after slice 10 and before slice 11 (mission order 105). Slice 15 depends on it.
