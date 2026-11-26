---
id: OPR.0.3.2.4
slice: 04-mutation-routing
mission: release-0.3.2
status: active
stage: wip
verified: "2026-11-26 against scaffold (hyper_scope slice create)"
created: "2026-11-26"
intent: "Route every generated MUT-NUM, MUT-TEMP, MUT-ACL and MUT-CANON case and the deterministic layer of MUT-PROV through the real pipeline with mocks, asserting each reaches its computed label and stopping for the lead on any product failure."
depends_on: [OPR.0.3.2.3]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: hakf_evals
parent: null
hacf_touches: [tests/integration/test_mutation_routing.py, missions/release-0.3.2/NOTES.md]
hacf_oracle: [[nice, "-n", "10", env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Offline routing of the model-free mutations

## Intent

Run every generated `MUT-NUM`, `MUT-TEMP`, `MUT-ACL` and `MUT-CANON` case, and the deterministic layer of
`MUT-PROV`, through the real HAKF pipeline with mocks, asserting each routes to the label the mutator
computed; a failure is a product finding that stops the slice, never a fix.

Context the builder needs:
- **Authority:** mission §5.0 R32-11, R32-12, R32-14, R32-18, R32-24; §5.4 table; US-332, US-333; R31-07.
- **Ledger:** `hakf_evals`; adds `tests/integration/test_mutation_routing.py`. Imports (not changes)
  `hakf_curator`, `hakf_canon`, `hakf_gates_judge`, `hakf_surface`, `hakf_context_compiler`.
- **Offline test command:** `nice -n 10 env UV_OFFLINE=1 uv run --frozen pytest -q
  tests/integration/test_mutation_routing.py`. Budget: ≤ 20 s wall alone (R32-24).

## 1. The Confidence Mandate

**Score: 9/10.** Each route is taken from a named code path. Held back: whether the curator path puts an
existing node's source in `JudgeContext.sources` (R32-14); the slice records the answer either way.

## Mini-requirements

1. **Harness.** One `tmp_path` copy of `chem-cat-opt-v1` per module where possible (`make_world(root,
   example=...)` from `tests/integration/conftest.py`), `MockNLIScorer`, `MockJudge`, `FixedClock`, the
   socket guard on. Measure one golden-slice-sized run first and record it in NOTES before writing the
   whole-class loops (R32-24).
2. **`MUT-NUM`** → Stage B `CONTRADICTION` with `MockNLIScorer` at high entailment, every case.
3. **`MUT-TEMP` (R32-12)** → `higher`: write the delta under `sources/decisions/` in the copy, ratify it with
   `ratify_source` and an injected confirmer (as `tests/integration/conftest.py:75`), ingest + curate →
   supersede (`valid_to`, version 2); `equal`: under `sources/policy/` → `ESCALATE_TO_HUMAN`, no overwrite.
   Assert Stage B said `CONTRADICTION` first, by the case's `mechanism`.
4. **`MUT-ACL` (R32-18)** → for every case, a `public` packet from the surface contains none of the
   restricted node's title, summary, URI or provenance substrings (JSON-wide search, as G8b).
5. **`MUT-CANON` (R32-11)** → `family`: `TemplateRegistry.validate(node).enum_errors` non-empty;
   `tier0_node`: template driven to HOTL in the copy (as G7 does), `MockJudge` unanimous
   `CONFIDENT_ACCEPT`; the tier-1 control routes `hotl_auto`, the tier-0 case routes `human`, and the HOTL
   approve path raises `NeedsHuman` whose message contains "touches the Canon (tier 0)"; `canon_write`:
   `CanonGuard.write_canon` with `confirmer=None` raises `CanonViolation`.
6. **`MUT-PROV` (US-333, R32-14)** → with the source in `JudgeContext.sources`, `MockJudge` gives
   `provenance_grounded=False` and `REJECT` for every case of both sub-variants; with the source absent, the
   same mutation gives `provenance_grounded=True` (asserted, documented in the test as a gap for v0.3.4).
   NOTES state whether the curator path supplies sources for an existing node; if it does not, that is a
   finding for the lead, not a change.
7. **Every case, not a sample.** The test parametrises over `AdversarialMutator(root, 0).generate()` per
   operator and asserts the case count equals the mutator's count.
8. **On failure (R31-07).** A case that does not route to its label: `xfail(strict=True, reason="<defect
   id>")` on that case, repro and root cause in NOTES, row to the lead. Fixing a label is allowed only if
   the label contradicts the §5.4 table (then it is slice 03's bug, recorded in NOTES).

## 3. Implementation Plan (Task List)

- [ ] Task 1: harness and one-run measurement (req 1).
- [ ] Task 2: `MUT-NUM`, `MUT-ACL` (req 2, 4).
- [ ] Task 3: `MUT-TEMP` (req 3).
- [ ] Task 4: `MUT-CANON` (req 5).
- [ ] Task 5: `MUT-PROV` both ways; NOTES (req 6).
- [ ] Task 6: count assertions (req 7); run the slice command (≤ 20 s) and the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** change anything under `src/`, the mutator's labels to fit the pipeline, or the instance on disk.
- **DO NOT** write the checked-in `ratifications.jsonl`; ratify only in the copy.
- **DO NOT** sample cases; **DO NOT** judge `MUT-KIN` here (v0.3.4).
- **DO NOT** use a real NLI model, a real judge or the network.

## Proof contract

- [ ] 100 % of `MUT-NUM`, `MUT-TEMP`, `MUT-ACL`, `MUT-CANON` cases route to their labels (or are
  `xfail(strict=True)` with a defect id and a lead row).
- [ ] `MUT-PROV` deterministic layer rejects every case with the source present; the absent-source gap is
  asserted and documented.
- [ ] NOTES: one-run measurement, file wall time alone, whether the curator supplies sources.
- [ ] `git diff <base> -- src/ uv.lock examples/` is empty; the oracle exits 0.

## Source material

- `missions/release-0.3.2/SPEC.md` §5.0, §5.4; US-332, US-333
- `tests/integration/conftest.py` (`make_world`, ratification at l. 75), `tests/integration/test_e2e_golden_8.py`
  (G4, G7, G8b patterns), `src/hakf/curate/{curator,approve,nli}.py`, `src/hakf/core/{canon,templates}.py`,
  `src/hakf/gates/{judge,provenance}.py`

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 03 (the mutator and its labels).
