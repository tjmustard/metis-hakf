---
id: OPR.0.2.0.11
slice: 11-docs
mission: release-0.2.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Document v0.2.0: restore the README source-authority list from the Canon (tested), add the TJ live-run runbook T0-T5 with sourced estimates and the new verbs, and write the CHANGELOG entry."
depends_on: [OPR.0.2.0.9, OPR.0.2.0.10]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: hakf_scaffold
parent: null
hacf_touches: [README.md, CHANGELOG.md, tests/unit/test_readme.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Docs: README authority list, the TJ live-run runbook, and the v0.2.0 CHANGELOG

## Intent

Document v0.2.0 for its two readers:
- **TJ**, who runs T0-T5 from the runbook with exact commands, inputs, outputs and cost and time
  estimates;
- **any user**, who needs the restored source-authority precedence list, the new verbs (`calibrate
  nli`, `bench triage`, `discard`) and the CHANGELOG entry.

Context the builder needs:
- **Authority:** mission `missions/release-0.2.0/SPEC.md` §3 "TJ-run steps", §5.0 R201 (as
  answered by TJ), R209, R221, R225, R226, R230; §5.4 "Live env" and "Live layout"; §8.
- **Ledger:** node `hakf_scaffold` (`README.md`). `CHANGELOG.md` is registered on `hakf_scaffold`
  if the ledger does not already map it.
- **Facts:**
  - the precedence list lives in the Canon (`src/hakf/_data/canon/constitution.yaml:
    source_authority_precedence`, read by `core/canon.py authority()`);
  - the T4 call count comes from slice 9's recorded shadow judge call count;
  - the T3 pair count is ~9.8k MNLI `dev_mismatched` plus ~9.8k SNLI `dev`, × 2 models.

## 1. The Confidence Mandate

**Score: 9/10.** Docs only, with every fact sourced from the mission, the Canon file, or slices 7-9
as built. The point held back: the R201 outcome decides whether T4 is on the tag gate and which
`--extra judge` command works. The builder reads R201's final row in the mission §5.0 and writes the
runbook to match. A still-pending R201 is a stop-and-report, not a guess.

## Mini-requirements

1. **The README "Source authority" section** lists the precedence exactly as
   `constitution.yaml: source_authority_precedence` orders it, and names that file as the source of
   truth. A test reads both and asserts the README list matches, in order.
2. **README "Live run (TJ only)" runbook**, one subsection each for T0-T5. Each subsection gives:
   - the exact command (from mission §3, with `HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1`);
   - the inputs, and where they must live (dev files outside the repo);
   - the outputs (`tests/candidate_outputs/v0.2.0/<run_id>/…`);
   - what TJ reviews and applies.

   The runbook also states:
   - **Estimates (R225):**
     - T3: pairs × models, and the CPU time per 1k pairs as measured by the mock-free unit
       benchmark if one exists. Otherwise say "not measured; expect hours for `-large` on CPU".
     - T4: shadow judge calls = the slice 9 recorded count; the worst-case spend = calls × the
       per-call ceiling at TJ's T0 prices, which must sit under the $5 default cap (TJ, Q6 A).
   - The `HAKF_LIVE_MAX_USD` and `HAKF_ACCEPT_UNVERIFIED_PRICES` semantics. Per R230, T0 requires
     real positive prices; the override only waives the missing citation, and `0.0` placeholders
     are always refused before spend.
   - That candidate outputs are git-ignored and never committed.
   - That the preflight fails before spend on a library mismatch, and what to send back if it does.
   - The T5 divergence triage line format (mission §8).
3. **README CLI reference:** `hakf calibrate nli`, `hakf bench triage`, `hakf bench packet --out`,
   `hakf discard`, and the `--scorer` default `mock` (TJ, Q3 A).
4. **CHANGELOG `## v0.2.0 (unreleased)` entry:**
   - added, changed and fixed items per slice;
   - the H6 statement ("no frozen protocol changed; `tests/unit/test_protocols_frozen.py`");
   - the TJ-run steps still owed before the tag.

## 3. Implementation Plan (Task List)

- [ ] Task 1: the README authority-list test (failing first), then the list.
- [ ] Task 2: the runbook and CLI reference, from the built slices' code and reports (read the
  code, not the conversations).
- [ ] Task 3: the CHANGELOG entry.
- [ ] Task 4: the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** invent prices, timings or call counts. Cite the source, or write "not measured".
- **DO NOT** write any credential value, or an example that looks like a real key. Use
  `ANTHROPIC_API_KEY=…`.
- **DO NOT** describe T4 as gating the tag unless R201's recorded answer says so.
- **DO NOT** edit code.

## Proof contract

- [ ] The README authority list matches the Canon order (test).
- [ ] The runbook covers T0-T5 with commands, inputs, outputs and estimates, each sourced.
- [ ] The CHANGELOG v0.2.0 entry exists.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.2.0/SPEC.md` §3, §5.0, §5.4, §8
- `src/hakf/_data/canon/constitution.yaml`, `README.md`, `CHANGELOG.md`
- slices 05-09 `PROOF.md` and their code

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 9 (the recorded shadow judge call count and the live test names).
- Slice 10 (R232: no new extra; T4 uses the existing `--extra judge`, and the runbook notes that the preflight checks dspy's native `anthropic/` route). T4 is on the tag gate.
