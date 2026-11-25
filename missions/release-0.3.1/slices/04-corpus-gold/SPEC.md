---
id: OPR.0.3.1.4
slice: 04-corpus-gold
mission: release-0.3.1
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Turn the paper sources into the chem-cat-opt-v1 instance: hakf init revision 0, config and connectors, synthetic governance and restricted sources, a gold graph that keeps chemistry and governance apart at node level, and evals/corpus.py publishing it through the store API with every provenance entry checked."
depends_on: [OPR.0.3.1.1, OPR.0.3.1.3]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: hakf_evals
parent: null
hacf_touches: ["examples/chem-cat-opt-v1/**", evals/corpus.py, tests/unit/test_chem_cat_instance.py, tests/unit/test_corpus_gold.py, missions/release-0.3.1/NOTES.md]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Corpus gold — the `chem-cat-opt-v1` instance, governance sources, gold graph and `evals/corpus.py`

## Intent

Turn the paper sources into a working second example instance: `hakf init` revision 0, config and
connectors, synthetic governance and restricted sources, a gold graph of versioned node files and
authored edges that keeps chemistry and governance apart at node level, and `evals/corpus.py`, which
publishes the gold graph through the store API with every provenance entry really checked.

Context the builder needs:
- **Authority:** TJ, TE Q3 (chemistry in Context, governance in Kinetic; no Terray); TJ v0.1.0 Q4 B +
  Q8 A (`kinetic_sop` requires both projections, `context_projection.summary` and
  `self_cross_relations`); TJ v0.1.0 ACL rules (intersection visibility; edges need all endpoints).
  Mission `SPEC.md` §5.0 R31-01, R31-02, R31-04, R31-05, R31-06, R31-11, R31-13, R31-16, R31-18,
  R31-19, R31-24, R31-25; §5.1 (layout, sizing, the three corrected couplings); US-310..US-313.
- **Gate:** start only if `licenses/corpus_sources.toml` has no `pending-source-check` entry (R31-25).
  Papers with `mismatch` have no sources and get no nodes.
- **Seed corpus (R31-27, replan):** TJ's starting draft `~/Documents/Project-Planning/HAKF/catalyst_optimization_clean_room_seed_corpus_chem_cat_opt_v1.md` (read-only, outside the repo, never
  committed). It is draft input, not spec; this SPEC wins on any conflict.
- **Ledger:** planned node `hakf_evals` (`evals/corpus.py`); `hakf_golden_slice` (example content).
  `tests/contract/store_contract.py` is the pattern for staging and promoting through
  `GitMarkdownStore`.
- **Offline test command:** `UV_OFFLINE=1 uv run --frozen pytest -q tests/unit/test_chem_cat_instance.py
  tests/unit/test_corpus_gold.py tests/unit/test_corpus_guard.py tests/unit/test_corpus_sources.py
  tests/unit/test_scanner.py`.

## 1. The Confidence Mandate

**Score: 9/10.** Every red-team trap is designed out up front: revision 0 shipped as `hakf init`
writes it (R31-01), root-relative source ids rewritten at publish with "none skipped" asserted
(R31-02), and node-level split rules checked by tests (R31-05, R31-18, R31-19). Held back: whether every
authored node validates first time against the packaged templates; a validation failure caused by the
product (not the authoring) stops the slice under R31-07.

## Mini-requirements

1. **Instance skeleton (US-313, R31-01).** Run `hakf init` into a scratch dir and copy its `canon/`,
   `rig/metis/`, `graph/` (`.compiled/revision.json`, `.lock`, `.snapshots/0/*`) and
   `ratifications.jsonl` into `examples/chem-cat-opt-v1/`. Add `config/` modelled on
   `examples/reaction-screening/config/` (mock scorer and judges), with connector roots per mission
   §5.1: `sources/papers` (`doc`, public), `sources/policy` (`doc`, public), `sources/decisions`
   (`decision_record`, public), `sources/transcripts` (`transcript`, public), `sources/restricted`
   (`doc`, `restricted:comp-chem-leads`). `gold/` is not a root. Nothing under `graph/` beyond
   revision 0 is tracked.
2. **Synthetic governance and restricted sources.** `sources/policy/*.md` (owner roles, escalation
   rules, HITL gates for a generic screening campaign; frontmatter `synthetic: true`; generic role
   names; no DOI). Held back for slice 06: one `sources/decisions/*.md` decision record that
   contradicts a policy SOP (G4 supersession) and one `sources/transcripts/*.vtt` that contradicts a
   policy `doc` (G4 equal authority). One `sources/restricted/*.md` synthetic note (no DOI, no paper
   fact). Policy text contains the word "must" where G5 needs it.
3. **Gold graph (US-312, §5.1 sizing).** `gold/nodes/*.md` in the HAKF node-file format and
   `gold/edges/*.yaml` in the `Hyperedge` schema: 18-30 nodes; per DOI ≥ 1 Context-only
   `domain_concept` (authority 2); 4-6 `kinetic_sop` (both projections, non-empty
   `self_cross_relations` on ≥ 1); 1-2 `decision_record`; 1 restricted Context node; ≥ 3 `inter` edges,
   exactly the three corrected couplings of §5.1 (plus optional others); one `inter` edge from a
   `public` `kinetic_sop` to the restricted node. Every provenance `source_id` is
   `local_fs:<root-relative path>`; every `quote_snippet` is a verbatim substring of its source, ≤ 40
   words; `source_hash` is that file's sha256. Gold Context nodes carry the G3b(a) values
   (1.17 kcal/mol; 20 %) in product unit spelling.
3a. **From the seed (R31-29..R31-32).** Start from the seed's nodes and edges, then:
   - split each public seed node into a Context-only `domain_concept` (its `context_projection`, paper
     provenance from slice 03's sources) and a `kinetic_sop` (owner, authority, triggers, steps; policy
     provenance), joined by `inter`; merge seed SOPs to stay within 4-6 `kinetic_sop`;
   - Context thresholds are keys of an extra `thresholds` mapping on the Context projection, with **no
     digit in a key name**; Kinetic text names the key ("at or below the Context threshold
     `soluble_yield_floor_percent`") and never repeats the number;
   - schema fit: node-file sections and anchors as existing node files do; `snippet_hash` on every
     provenance entry; `local_fs:<root-relative>` ids; `node_family` kept; `tier: 1`; seed `immutable`
     decay → `low`;
   - **every gold node `trust_state: HITL`** (the seed's HOTL is not kept);
   - restricted node `node:chem:restricted-negative-results-ledger` ("Restricted negative-results ledger
     (synthetic)", `example-org`, `s3://example-restricted/campaigns/negative-results-ledger-v1/`,
     synthetic restricted provenance); the JACS negative-results fact is a separate public Context node;
     `edge:chem:003` keeps its `inter` shape and `restricted:comp-chem-leads` ACL (restricted Context →
     public BO SOP); `edge:chem:001` takes policy provenance; `edge:chem:002` may keep paper provenance
     with the corrected quote;
   - Gee's "Z > 36 / charged → high-LOT" and the instance sign-off gate for Sims & Harvey are policy;
     the papers' facts stay Context.
4. **`evals/corpus.py` (US-311, R31-02).** `LATER_SOURCES` (the three held-back paths, relative);
   `publish_gold(root, *, store=None, clock=None) -> int` loads the gold files, rewrites each
   `local_fs:<rel>` to `local_fs:{(root/rel).resolve()}`, stages and promotes through
   `GitMarkdownStore` (as `tests/contract/store_contract.py` does) and returns the new revision. It
   raises on an absolute or unknown source path. It writes only under `root`.
5. **Instance and gold tests** (`tests/unit/test_chem_cat_instance.py`, `tests/unit/test_corpus_gold.py`),
   all on `tmp_path` copies:
   - validate on a copy → exit 0, `valid` (`CliRunner`); `git ls-files` shows no `graph/.snapshots/1`
     and no `graph/.staging`; canon and `rig/metis` byte-identical to package data (as
     `test_example_instance.py` does);
   - `publish_gold` on a copy → revision 1; compile succeeds; every node validates against the
     packaged templates;
   - `gates.provenance.check` against the connector's own envelopes for the copy is `ok`, and the set
     of provenance source ids ⊆ the envelope id set (**zero skipped**, asserted) (R31-02);
   - no file under `gold/` contains an absolute path (`/home/`, `/Users/`, `/tmp/`, a drive letter)
     (R31-02);
   - **US-310 node-level split (R31-05):** (1) provenance directories by dimension (kinetic-bearing →
     `sources/policy|decisions|transcripts` only; Context-only → `sources/papers|restricted` only);
     (2) no DOI in governance or restricted sources; (3) no digit in any Kinetic projection field
     except node-id/version tokens; (4) no digit in a kinetic-bearing node's `context_projection.summary`;
   - **US-312 structure (R31-18, R31-19):** each `inter` endpoint's dimension is in its node's
     `dimensions`; context ends Context-only, kinetic ends `kinetic_sop`/`decision_record`; ≥ 1
     `self_cross_relations`; the restricted node is reached from a public SOP by `inter`; no `public`
     node file contains the restricted node id or `sources/restricted/`;
   - **R31-04:** no `mol−1`/`mol-1` in gold nodes; `extract_quantities` finds the G3b(a) values with a
     dimension;
   - quote budget on gold `quote_snippet`s (≤ 40 words);
   - **seed fit (R31-29..R31-31):** every gold node is `HITL`; none is `decay_rate: immutable`; every
     provenance entry's `snippet_hash` equals `"sha256:" + sha256(quote_snippet)`; no `thresholds` key
     contains a digit; every threshold key a `kinetic_sop` names exists on a Context node joined to it by
     an `inter` edge; the restricted node's id, title, organisation and URI are the synthetic ones.
   `tests/unit/test_scanner.py`, `test_corpus_guard.py` and `test_corpus_sources.py` pass (R31-24).
6. **NOTES.** One line per coupling, "paper says / policy says" (R31-11); the node/edge counts; any
   node the templates rejected and why.

## 3. Implementation Plan (Task List)

- [ ] Task 1: check the R31-25 gate; `hakf init` into scratch; copy the skeleton; write `config/` (req 1).
- [ ] Task 2: policy, held-back decision and transcript, restricted sources (req 2).
- [ ] Task 3: Context-only paper nodes, starting from the seed's Context content (req 3, 3a).
- [ ] Task 4: `kinetic_sop`/`decision_record`/restricted nodes and the edges, from the seed's governance
  content and edges 001-003 (req 3, 3a).
- [ ] Task 5: `evals/corpus.py` (req 4).
- [ ] Task 6: instance and gold tests; run the slice command (req 5).
- [ ] Task 7: NOTES; run the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** change anything under `src/` or `uv.lock`; a product failure stops the slice (R31-07).
- **DO NOT** run `bootstrap`, `ingest`, `compile`, `approve` or `publish_gold` on the checked-in
  instance; copies only.
- **DO NOT** write a ratification into the checked-in `ratifications.jsonl`.
- **DO NOT** cite a paper from a kinetic-bearing node, or a governance source from a Context-only
  node; no digit in Kinetic fields; the chemistry→governance link is only an `inter` edge.
- **DO NOT** state a policy as "the paper requires"; use the corrected couplings only.
- **DO NOT** add new paper facts here; paper facts come from slice 03's sources.
- **DO NOT** put absolute paths, Terray content or real person names in any file.

## Proof contract

- [ ] The instance validates on a copy (`valid`, exit 0) and tracks only revision 0 (tests).
- [ ] `publish_gold` promotes revision 1 on a copy; every node validates; provenance `ok` with zero
  skipped ids (tests).
- [ ] The four node-level split checks, the coupling structure checks and the seed-fit checks pass
  (tests).
- [ ] No absolute path in `gold/`; no restricted leak in public node files (tests).
- [ ] Scanner, corpus guard and corpus sources tests pass.
- [ ] NOTES hold the coupling lines and counts.
- [ ] `git diff 2178438 -- src uv.lock examples/reaction-screening` is empty.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.3.1/SPEC.md` §5.0 (incl. R31-27, R31-29..R31-32), §5.1; US-310..US-313
- The seed corpus `~/Documents/Project-Planning/HAKF/catalyst_optimization_clean_room_seed_corpus_chem_cat_opt_v1.md` and the amendment copy `~/.hacf/metis-hakf-hacf/drafts/release-0.3.1/Seed_Corpus_Amendment.md` (A3-A8)
- `src/hakf/cli.py` (`init`, `validate`, `_verify_manifests`), `src/hakf/connectors/local_fs.py:168-180`,
  `src/hakf/gates/provenance.py:55-66`, `src/hakf/core/templates.py` (`validate_edge`),
  `src/hakf/_data/canon/templates/*.yaml`, `tests/contract/store_contract.py`,
  `tests/unit/test_example_instance.py`, `examples/reaction-screening/config/`

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 01 (`evals/` package), slice 03 (paper sources, no `pending-source-check`). Slices 05 and 06
  use the gold graph and `LATER_SOURCES`.
