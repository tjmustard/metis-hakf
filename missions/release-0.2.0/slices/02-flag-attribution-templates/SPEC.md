---
id: OPR.0.2.0.2
slice: 02-flag-attribution-templates
mission: release-0.2.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Make any flag with node_refs block its templates until resolved (one kind-free predicate shared by the count and the resolving subtraction) and require min_provenance_refs >= 1 on every template."
depends_on: [OPR.0.2.0.1]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: hakf_gates_trust
parent: null
hacf_touches: [src/hakf/queue/resolutions.py, src/hakf/curate/approve.py, src/hakf/core/templates.py, tests/unit/test_trust.py, tests/unit/test_canon.py, tests/unit/test_curator.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Flag attribution follows R1 (any kind blocks), and templates need ≥ 1 provenance ref

## Intent

Two v0.1.0 audit follow-ups:
- **F1:** a flag of **any** kind with non-empty `node_refs` blocks HOTL promotion of those nodes'
  templates until it is resolved. This is the v0.1.0 mission R1 rule, fail closed. Slice 09's
  kind allowlist is removed.
- **F4:** `Template.min_provenance_refs` must be an `int >= 1`.

Context the builder needs:
- **Authority:** mission `missions/release-0.2.0/SPEC.md` §5.0 R211, D-208, US-212, US-216, R-8.
- **Ledger:** node `hakf_gates_trust` (slice node). The edits land in files owned by:
  - `hakf_connectors`: `src/hakf/queue/resolutions.py`;
  - `hakf_curator`: `src/hakf/curate/approve.py`;
  - `hakf_canon`: `src/hakf/core/templates.py`;
  - `hakf_gates_trust`: `tests/unit/test_trust.py`.
- **The single edit point (R211):** `BLOCKING_KINDS` in `queue/resolutions.py` is read by
  `unresolved_flags` (the count) and by `approve._attributed_resolving` (the subtraction for flags
  the bundle resolves). Both must move together, or the ledger arithmetic goes unbalanced.
- **No regression today:** `stage_a._flag_unratified` emits `ratification_missing` with **no**
  `node_refs`, and the MCP `_flag` accepts only `gap|patch`. So no current producer's behaviour
  changes (R-8).

## 1. The Confidence Mandate

**Score: 9/10.** Both edits are small and were read at resolve. One test line flips by design
(`tests/unit/test_trust.py:150`, which says "does not block"). The point held back: some other test
may rely on a non-blocking kind with refs. The constraint below makes any such test a finding to
report, not something to weaken.

## Mini-requirements

1. **US-212:** `queue/resolutions.py` exports `blocks(flag: Mapping[str, Any], resolved: set[str])
   -> bool`. It is `True` iff `flag["flag_id"] not in resolved` and `flag.get("node_refs")` is
   non-empty. `BLOCKING_KINDS` is deleted.
2. `unresolved_flags` and `approve._attributed_resolving` both use the kind-free rule. In
   `_attributed_resolving`, drop the `rec.get("kind") in BLOCKING_KINDS` condition and keep the
   `resolving`/`done`/owner checks. Nothing else imports `BLOCKING_KINDS`; confirm with `grep -rn`.
3. `tests/unit/test_trust.py:150`: a `ratification_missing` flag with `node_refs=["n1"]` now
   **blocks**. Change the comment and the expected count. A flag with no `node_refs` still blocks
   nothing.
4. A new test: a bundle that resolves an attributed `ratification_missing` flag subtracts it in
   `_attributed_resolving`, so `count_unresolved - _attributed_resolving == 0` for that template.
5. **US-216:** `TemplateRegistry` load rejects `min_provenance_refs` < 1 (or a non-int) with the
   registry's existing error type, naming the template file. All three starter templates (value 1)
   still load. Test with a temp Canon copy whose template sets 0.

## 3. Implementation Plan (Task List)

- [x] Task 1: write the failing tests first (requirements 3, 4 and 5). Run them on the unchanged code
  and record that they fail.
- [x] Task 2: `queue/resolutions.py`: add `blocks`, rewrite the `unresolved_flags` filter with it,
  remove `BLOCKING_KINDS`, and update the docstring ("any attributed flag").
- [x] Task 3: `curate/approve.py`: update the import and `_attributed_resolving`.
- [x] Task 4: `core/templates.py`: the `>= 1` validation at the point where `min_provenance_refs` is
  parsed.
- [x] Task 5: the oracle (the full suite: the golden slice is in the blast radius).

## 4. The Negative Space (Constraints)

- **DO NOT** change any Canon file under `src/hakf/_data/canon/`. They already have 1.
- **DO NOT** weaken or delete any existing assertion other than the one at
  `test_trust.py:150`. Any other test that breaks is a finding for the report.
- **DO NOT** change `trust.py`'s promotion arithmetic. Only the flag count's input changes.
- **DO NOT** touch the `HypergraphStore` ABC or `core/models.py` (H6; slice 1's test guards it).

## Proof contract

- [ ] Requirements 3-5 fail on `6c63702` and pass after the change (the failing run is recorded).
- [ ] `grep -rn BLOCKING_KINDS src tests` returns nothing.
- [ ] `tests/unit/test_protocols_frozen.py` still passes.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.2.0/SPEC.md` §5.0 R211
- `src/hakf/queue/resolutions.py:18,62-82`, `src/hakf/curate/approve.py:177-193`,
  `src/hakf/core/templates.py`, `tests/unit/test_trust.py:150`
- `missions/release-0.1.0/SPEC.md` §5.0 R1

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 1 (the protocol snapshot exists before code changes).
- Slice 3 depends on it, because both edit `curate/approve.py`.
