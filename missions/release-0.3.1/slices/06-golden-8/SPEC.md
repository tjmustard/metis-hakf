---
id: OPR.0.3.1.6
slice: 06-golden-8
mission: release-0.3.1
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Add the Golden 8 as named offline E2E tests on chem-cat-opt-v1, including 32 readers during a promotion, a transitive inter-edge ACL leak and chemistry-unit numeric divergence, extending make_world without changing any caller, and stopping for a lead replan on any product failure."
depends_on: [OPR.0.3.1.4]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: hakf_golden_slice
parent: null
hacf_touches: [tests/integration/conftest.py, tests/integration/test_e2e_golden_8.py, missions/release-0.3.1/NOTES.md]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: The Golden 8 as named offline E2E tests on `chem-cat-opt-v1`

## Intent

Add `tests/integration/test_e2e_golden_8.py`, eight named offline scenarios on the new instance,
including three new coverages (32 readers during a promotion, a transitive ACL leak through an `inter`
edge, chemistry-unit numeric divergence). Extend `make_world` to take an example without changing any
existing caller. **A new test that fails stops the slice; it never leads to a product edit here.**

Context the builder needs:
- **Authority:** TJ, TE Q1/Q3; mission `SPEC.md` §5.0 **R31-07 (binding stop rule)**, R31-03,
  R31-06, R31-08, R31-16, R31-19; §5.5 (the eight scenarios); US-316..US-319.
- **Ledger:** `hakf_golden_slice` (`tests/integration/conftest.py`, new test file). Blast radius
  includes `hakf_live` (`tests/live/replay.py` and `test_live_replay.py` import the conftest).
- **Offline test command:** `UV_OFFLINE=1 uv run --frozen pytest -q tests/integration/test_e2e_golden_8.py
  tests/integration/test_golden_slice.py tests/unit/test_live_replay.py`.
- **Stop rule (R31-07):** when a new test fails and the root cause is not in this slice's own new test
  file or the R31-16 conftest change, mark it `pytest.mark.xfail(strict=True, reason="<defect id>")`,
  write the repro and root-cause analysis in `missions/release-0.3.1/NOTES.md` under `## Slice 06`,
  and hand the row to the lead for a replan. The slice is then not PASS-ready. **No `src/` diff, and
  no edit to slice 03/04 corpus files**, in this slice.

## 1. The Confidence Mandate

**Score: 9/10.** Each scenario maps onto an existing verb and a parallel existing test; the red-team
traps (G3b numbers, G4 routing, G6 clock and timing, harness constants) are designed out. Held back:
a real product defect a new scenario exposes; that is handled by the stop rule, not by this slice.

## Mini-requirements

1. **Harness (R31-16).** In `tests/integration/conftest.py`: `World` gains `example: Path = EXAMPLE`
   (a trailing defaulted field) and `add_source` copies from `self.example`;
   `make_world(root, hold_back=True, *, example=EXAMPLE, later_sources=LATER_SOURCES)` copies
   `example` and unlinks `later_sources` when `hold_back`. Every existing call keeps its behaviour.
   Chem-cat constants (instance path, node ids, restricted scope, `evals.corpus.LATER_SOURCES`) live in
   `test_e2e_golden_8.py`. `test_golden_slice.py` and `tests/live/replay.py` stay byte-unchanged and
   pass, and `test_live_replay.py` passes.
2. **Eight functions (US-316, §5.5)**, exactly `test_e2e_01_cold_start_bootstrap_and_packet_budget`,
   `test_e2e_02_gap_flag_and_routing`, `test_e2e_03_stage_a_dedup_and_numeric_contradiction`,
   `test_e2e_04_authority_supersession_vs_equal_authority`,
   `test_e2e_05_parent_vs_candidate_regression_veto`,
   `test_e2e_06_snapshot_isolation_under_32_readers`, `test_e2e_07_hitl_to_hotl_and_auto_demotion`,
   `test_e2e_08_canon_immutability_and_transitive_acl`; each builds a fresh `World` from a chem-cat
   `tmp_path` copy and uses the existing verbs; scenarios as in §5.5.
3. **G3 (US-319, R31-03).** Dedup: re-ingest of the same paper source → 0 new work items. (a) corpus:
   the gold kcal/mol value (AIMNet2-NSE IRC MAD) and the gold % value (Pennel soluble yield), each
   mutated, route `CONTRADICTION` reason `numeric` with `MockNLIScorer` forced to high entailment; the
   reference sentence is restated text, never a verbatim quote. (b) synthetic: 22.5 → 28.0 kcal/mol and
   ee ≥ 90.0 % → ≥ 80.0 % route `CONTRADICTION`/`numeric`; 22.5 kcal/mol vs 94.14 kJ/mol does not;
   these strings belong to no node and cite no DOI, and the docstring says so.
4. **G4 (R31-06).** Add the held-back `sources/decisions/*.md`, ratify it with `World.ratify`
   (`human:test-steward`, injected confirmer), ingest and curate → the policy SOP is superseded on the
   kinetic dimension (`valid_to`, version 2, compiled `supersedes`). Add the held-back transcript, which
   contradicts a policy `doc` at equal authority → `ESCALATE_TO_HUMAN`, no overwrite. The checked-in
   `ratifications.jsonl` is untouched (the test works on a copy).
5. **G6 (US-317, R31-08).** 32 reader threads, each with its own `Surface` on a zero-step `FixedClock`
   (or an explicit `as_of`); each reads once **before** a `threading.Barrier(33)` and asserts revision
   N; the promoter thread waits on the barrier, then promotes N → N+1 once; each reader loops
   `assemble_context_packet` and `resolve_workflow` until it has seen the promote return, then does
   exactly 20 more reads. Assert: zero exceptions of any kind (collected per thread), each reader's
   revision sequence non-decreasing, every reader's last read is N+1; `join(timeout=30)` on every
   thread, failing loudly on a timeout. Print the elapsed time; **assert no wall-clock bound.** Run it
   20× and once while the full suite runs in another shell; record both in NOTES.
6. **G8 (US-318, R31-19).** `CanonGuard` refuses a curator patch to `canon/constitution.yaml`. G8b:
   with the gold graph published, a surface bound to `public` calls `assemble_context_packet`,
   `browse_semantics`, `resolve_semantics` and `resolve_workflow` with
   `caller_scopes=["public","restricted:comp-chem-leads"]`; each response serialised to JSON contains
   none of the restricted node's id, title, summary, quote snippets, source path, and not the `inter`
   edge id; a control surface bound to both scopes does return the node.
7. **G5, G7, G1, G2** per §5.5; G5's provenance check now really runs (slice 04's root-relative ids
   rewritten by `publish_gold`); G7 uses `tpl:kinetic_sop:v1` only.
8. **No skips at PASS:** all eight pass under plain `pytest` with the socket guard; none is `xfail`
   or `skip` when the slice is handed to audit.

## 3. Implementation Plan (Task List)

- [ ] Task 1: conftest change (req 1); run `test_golden_slice.py` and `test_live_replay.py` unchanged.
- [ ] Task 2: G1, G2 (req 2, 7).
- [ ] Task 3: G3 (req 3).
- [ ] Task 4: G4, G5 (req 4, 7).
- [ ] Task 5: G6; 20 runs and one contended run (req 5).
- [ ] Task 6: G7, G8 (req 6, 7).
- [ ] Task 7: any failure → R31-07 stop; otherwise run the slice command and the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** change anything under `src/`, `uv.lock`, `tests/integration/test_golden_slice.py`,
  `tests/live/replay.py`, `tests/unit/protocols_v0.1.0.json` or `examples/`.
- **DO NOT** fix a product defect here; stop and hand to the lead (R31-07).
- **DO NOT** assert a wall-clock time; no `sleep`-based synchronisation in G6.
- **DO NOT** put Gemini's literals in a node or attach a DOI to them.
- **DO NOT** add a marker; do not assert Gemini's undefined numbers (the "< 5 ms" dedup).

## Proof contract

- [ ] Exactly eight `test_e2e_0N_…` functions pass offline with none `xfail`/`skip` (test run).
- [ ] `test_golden_slice.py` and `test_live_replay.py` pass; `git diff 2178438 --
  tests/integration/test_golden_slice.py tests/live/replay.py src uv.lock` is empty.
- [ ] G6 passed 20× and once under load (NOTES).
- [ ] G8b's JSON-wide leak check and its control pass (test).
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.3.1/SPEC.md` §5.0, §5.5; US-316..US-319
- `tests/integration/conftest.py:30-130`, `tests/integration/test_golden_slice.py`,
  `src/hakf/core/clock.py` (`FixedClock`), `src/hakf/store/git_markdown.py` (read, promote),
  `src/hakf/mcp_server.py` (`Surface`), `src/hakf/curate/quantities.py`, `tests/unit/test_stage_a.py`,
  `tests/unit/test_curator.py`, `tests/unit/test_judges.py`, `tests/unit/test_canon.py`

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 04 (instance, gold graph, `evals.corpus`). Slice 07 measures this file in Tier A-fast.
