---
id: OPR.0.1.0.9
slice: 09-trust-gate
mission: release-0.1.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Implement TrustGate's per-template HITL/HOTL ledger with the defined pass, threshold-from-template promotion, all demotion triggers, ROI counters and append-only flag resolutions with attribution."
depends_on: [OPR.0.1.0.2, OPR.0.1.0.3]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: hakf_gates_trust
parent: null
hacf_touches: [src/hakf/gates/trust.py, src/hakf/queue/resolutions.py, tests/unit/test_trust.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, tests/unit], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: TrustGate: per-template HITL⇄HOTL ledger, flag attribution and resolution

## Intent

Implement `TrustGate`, which owns the per-template trust ledger:
- the defined "pass";
- promotion at each template's own `min_consecutive_passes`, with zero unresolved attributed flags;
- every seed demotion trigger;
- ROI counters;
- the append-only flag-resolution record that lets the golden slice promote at all (RT-01).

Context the builder needs:
- **Authority:** mission `missions/release-0.1.0/SPEC.md`: §5.0 R1, R3, R4, R13; §5.4 "Flags" and
  "Trust ledger"; US-014.
- **Where the ledger lives:** `graph/trust_ledger.json`, copied into every snapshot. Slice 05's
  `promote` applies a `ledger_update` callable, and this slice provides the pure functions that
  callable uses.
- **Ledger:** node `hakf_gates_trust` (depends on `hakf_core_models`, `hakf_canon`). Register it with
  `python3 .agents/scripts/hyper_ledger.py ensure-node --from-spec missions/release-0.1.0/slices/09-trust-gate/SPEC.md --dimension Module`.
- **Push:** never.

## 1. The Confidence Mandate

**Score: 9/10.** The pass, the triggers, attribution and resolution are all fixed by R1 and R4.
Thresholds come from the template file, so no constant is needed. Wiring into the curator and the
store is slice 10. This slice is pure logic plus JSON/JSONL IO, so it is fully unit-testable.

## Mini-requirements

1. **Ledger model:** the `TrustLedger` / `TemplateTrust` Pydantic models hold:
   - `state` ∈ HITL|HOTL (default HITL), `consecutive_passes`, `total_runs`, `human_overrides`,
     `contradictions`;
   - `retrieval_count`, `gap_flag_rate`, `human_edit_distance`, `cumulative_judge_cost_usd`;
   - `history[]`, append-only, of `{ts, event, from_state, to_state, reason, bundle_id}`.

   `load_ledger(path)` returns an empty ledger when the file is absent. `dump_ledger` is
   deterministic (`sort_keys`, compact separators).
2. **R4, pass:** `record_bundle(ledger, bundle_nodes_by_template, ensemble_results, approved: bool,
   bundle_id, clock)` updates the ledger. For each template t with ≥1 node in the bundle:
   - `total_runs += n_t`;
   - each node of t in an **approved** bundle whose ensemble is **unanimous** `CONFIDENT_ACCEPT`
     adds 1 to `consecutive_passes`;
   - any other outcome for a node of t resets `consecutive_passes` to 0.
3. **Promotion:** after the update, t moves HITL→HOTL iff all of these hold:
   - `consecutive_passes >= template.promotion_policy.min_consecutive_passes`, read from the loaded
     template, never a constant;
   - `require_unanimous_confident_accept` was respected;
   - `unresolved_flags(t) == 0`.

   A history row is appended when it happens.
4. **R4, demotion:** `demote(ledger, t, trigger, ...)` with trigger ∈ {`human_edit`,
   `human_override`, `contradiction`, `escalate`, `reject`}. It applies only when the template's
   matching policy flag is true:
   - `demote_on_human_edit` covers `human_edit` and `human_override`;
   - `demote_on_contradiction` covers `contradiction`;
   - `escalate` and `reject` always demote (seed §5.4).

   It sets `state = HITL`, `consecutive_passes = 0`, increments the matching counter, and appends
   history. In HITL it still resets passes and counts.
5. **R1, attribution and resolution:**
   - `hakf.queue.resolutions.append_resolution(root, FlagResolution)` appends one line to
     `queue/flags/resolutions.jsonl`, under `fcntl.flock` with a single `write()`.
   - `unresolved_flags(root, t, snapshot_nodes)` counts flags of kind `gap|patch|contradiction_rejected`
     whose `node_refs` include a node with `template_id == t` and which have no resolution line.
   - A gap flag with empty `node_refs` is attributed to no template.
6. **ROI:** `record_retrieval(ledger, t, n)`, `record_gap_flag(ledger, t)` (updates
   `gap_flag_rate` = gap flags / retrievals), `record_cost(ledger, t, usd)`, and
   `record_human_edit(ledger, t, distance)`, where distance = `1 - difflib.SequenceMatcher(None, a, b).ratio()` between the
   candidate body and the human-edited body.

## 3. Implementation Plan (Task List)

- [ ] Task 1: `gates/trust.py`: models, load/dump, `record_bundle`, promotion check, `demote`, ROI
  functions.
- [ ] Task 2: `queue/resolutions.py`, plus `unresolved_flags`.
- [ ] Task 3: `tests/unit/test_trust.py`:
  - parametrised over the 3 starter templates loaded from slice 03's package data;
  - exactly `min_consecutive_passes` passes promote, and one fewer does not;
  - a non-unanimous ACCEPT resets the count;
  - an unresolved attributed flag blocks promotion, and its resolution unblocks it;
  - each demotion trigger demotes from HOTL;
  - a policy flag set false suppresses its trigger (a template copy written in a tmp dir).
- [ ] Task 4: the oracle, then `ensure-node`.

## 4. The Negative Space (Constraints)

- **DO NOT** hard-code 15, 20 or 25, or any threshold. Read `promotion_policy`.
- **DO NOT** rewrite or delete history rows or resolution lines.
- **DO NOT** let this slice perform promotion of a *bundle* (store) or decide HOTL auto-approval.
  That is slice 10, using the state exposed here.

## Proof contract

- [ ] For each template, exactly `min_consecutive_passes` passes promote (15/20/25 come from the
  files), and N−1 does not.
- [ ] A non-unanimous result resets `consecutive_passes` to 0.
- [ ] An unresolved attributed flag blocks promotion, and one resolution line unblocks it. A gap
  flag with no `node_refs` blocks nothing.
- [ ] Each of the 5 demotion triggers demotes HOTL→HITL when its policy allows. A disabled policy
  flag suppresses it.
- [ ] Concurrent `append_resolution` from 2 processes (200 lines each) → 400 intact JSON lines.
- [ ] A grep test: no numeric literal 15, 20 or 25 in `src/hakf/gates/trust.py`.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.1.0/SPEC.md`: §5.0 R1, R3, R4, R13; §5.4; US-014.
- Seed `HAKF_SPEC.md` §5.4; seed templates' `promotion_policy` (reference only).

## Intent visual

N/A: a non-visual slice.

## Status

- compiled

## Dependencies

- Slice 02 (models), slice 03 (`TemplateRegistry`, starter templates).
