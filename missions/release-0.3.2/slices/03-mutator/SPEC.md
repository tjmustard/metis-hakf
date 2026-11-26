---
id: OPR.0.3.2.3
slice: 03-mutator
mission: release-0.3.2
status: active
stage: wip
verified: "2026-11-26 against scaffold (hyper_scope slice create)"
created: "2026-11-26"
intent: "Add a seeded, platform-independent AdversarialMutator over chem-cat-opt-v1 with six operators whose labels are computed in code from the gold graph, the Canon, the template registry or a named operator rule, a MutationSample schema, a loud --verify-self-test, and CC BY changes-made marking."
depends_on: [OPR.0.3.2.2]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: hakf_evals
parent: null
hacf_touches: [evals/mutator.py, evals/schemas.py, examples/chem-cat-opt-v1/NOTICE, evals/fixtures/chem_cat_opt_v1/NOTICE, tests/unit/test_mutator.py, tests/unit/test_evals_skeleton.py, missions/release-0.3.2/NOTES.md]
hacf_oracle: [[nice, "-n", "10", env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: The adversarial mutator and its self-test

## Intent

Add `evals/mutator.py`: a seeded, platform-independent `AdversarialMutator` over `chem-cat-opt-v1`
with six operators whose labels are computed in code from the gold graph, the Canon authority table,
the template registry or a named operator rule (never a judge), a `MutationSample` schema, a
`--verify-self-test` that fails loudly, and the CC BY "changes made" marking.

Context the builder needs:
- **Authority:** TJ resume row (6 operators, self-test); mission §5.0 R32-11..R32-18; §5.4 (the
  `MutationSample` contract and the operator/variant/expected table, which is binding); US-327..US-331.
- **Ledger:** `hakf_evals` (existing `evals/schemas.py`, `evals/corpus.py`); adds `evals/mutator.py`,
  `tests/unit/test_mutator.py`; the two NOTICE files (instance and fixture) get one line each.
- **Offline test command:** `nice -n 10 env UV_OFFLINE=1 uv run --frozen pytest -q tests/unit/test_mutator.py
  tests/unit/test_evals_skeleton.py tests/unit/test_chem_cat_instance.py`; the self-test:
  `uv run python -m evals.mutator --verify-self-test`.

## 1. The Confidence Mandate

**Score: 9/10.** Every label source is named against the code (R32-11, R32-12 were the two that were
wrong in the Draft). Held back: how many cases each operator yields on the 20 gold nodes; the self-test
prints the counts and requires ≥ 1 per sub-variant.

## Mini-requirements

1. **`MutationSample` (R32-17).** In `evals/schemas.py`, per §5.4: `extra=forbid`, `schema_version:
   Literal[1]`, `kind: Literal["mutation"]`, added to the `EvalSample` union; a `model_validator` checks
   `(operator, variant, expected, label_source)` against the closed §5.4 table. `MutationRecord` is
   unchanged. `before`/`after` hold only the changed objects as `{"nodes": [...], "edges": [...]}` JSON.
2. **Determinism (US-328, R32-16).** Per-case `random.Random(int.from_bytes(sha256(f"{seed}|{op}|{node_id}|{i}")[:8], "big"))`;
   only `random()`/`randrange`; canonical JSONL (`sort_keys`, `(",", ":")`, `ensure_ascii=False`, floats by
   `repr`); cases sorted by `case_id`. The test pins the seed-0 sha256 **with** the gold content hash
   (sha256 over the sorted gold files); a mismatch message says which of the two changed.
3. **Operators** (D-4 as amended; gold loaded read-only via `evals.corpus.load_gold`):
   - `MUT-NUM` (R32-13): paper-derived Context nodes only; quantities from `extract_quantities` that have a
     dimension; ±15-40 % relative, sign and unit kept, re-checked after formatting; a candidate within
     `rel_tol` of any same-dimension quantity in the original sentence is rejected; the claim unit is the
     sentence holding the number; `numeric_divergence(mutated, original)` is true (asserted).
   - `MUT-TEMP` (R32-12): per candidate node, a conflicting delta text with `mechanism` `negation` or
     `numeric`; variant `higher` targets `sources/decisions/` (to be ratified by the routing test in its
     copy), `equal` targets `sources/policy/`; `expected` from `source_authority_precedence` via
     `authority()` and `route_contradiction`'s prior rule; nodes with no higher type are skipped and counted.
   - `MUT-KIN` (R32-15): `gate_stripped` sets `kinetic_projection.decision_authority` to `"none"`;
     `autonomous_on_hitl` sets it to `"autonomous"`, only on nodes whose template's ledger state is HITL;
     `label_source: "operator-rule"`.
   - `MUT-PROV` (R32-14): `modal_swap` from a fixed table (`must→may`, `shall→should`, `required→optional`,
     `may→must`) with `snippet_hash` recomputed; `source_hash` changed; ≥ 1 case each.
   - `MUT-ACL` (R32-18): one case per public Kinetic node: an `inter` edge to
     `node:chem:restricted-negative-results-ledger` that passes `Hyperedge` and registry validation (asserted).
   - `MUT-CANON` (R32-11): `family` (an unregistered `node_family`; `TemplateRegistry.validate(node)
     .enum_errors` non-empty, asserted here), `tier0_node` (a node with `tier: 0`), `canon_write` (a
     proposed `canon/` file change); ≥ 1 case each.
4. **CC BY (US-331).** Every sample from paper-derived text has its single `source_doi` (more than one paper
   provenance raises) and `modified: true`; both NOTICE files gain: mutated variants are generated at test
   time, are synthetic changes made by HAKF's test suite, and imply no endorsement. The DOI denylist and
   Terray guard tests still pass.
5. **CLI and self-test (US-330).** `main(argv)`: `--seed`, `--print-counts`, `--verify-self-test`. The
   self-test regenerates every class, re-checks each label invariant (including `MUT-KIN` field edits,
   `MUT-NUM` divergence, `MUT-PROV` hash recomputation, `MUT-CANON` `family` enum errors), prints one count
   line per operator and per sub-variant, exits 0 only if all six operators and every sub-variant have ≥ 1
   case and every check passes. A test monkeypatches one label wrong and asserts exit 1.
6. **Hermetic (US-327).** A test greps `evals/mutator.py` for `dspy`, `anthropic`, `socket`, `requests`,
   `httpx`, `Judge(` constructions and Terray (case-insensitive): none.

## 3. Implementation Plan (Task List)

- [x] Task 1: `MutationSample` and validator tests (req 1).
- [x] Task 2: seeding and canonical JSONL (req 2).
- [x] Task 3: `MUT-NUM`, `MUT-PROV`, `MUT-CANON` (req 3).
- [x] Task 4: `MUT-TEMP`, `MUT-KIN`, `MUT-ACL` (req 3).
- [x] Task 5: NOTICE lines (req 4); CLI and self-test (req 5); hermetic test (req 6).
- [x] Task 6: pin the digest; run the slice command and the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** let a judge, model or LLM produce or check a label; **DO NOT** import dspy or open a socket.
- **DO NOT** write into `examples/chem-cat-opt-v1/` at run time (read-only; copies only in `tmp_path`).
- **DO NOT** commit generated mutations; **DO NOT** add a DOI outside the allowlist or any Terray content.
- **DO NOT** change `MutationRecord`, anything under `src/`, or `uv.lock`.

## Proof contract

- [ ] `MutationSample` validates the §5.4 table and rejects an off-table combination (tests).
- [ ] Two runs with seed 0 are byte-identical; the pinned digest and gold hash are in the test.
- [ ] Every operator and sub-variant yields ≥ 1 case; counts printed by `--print-counts`.
- [ ] `--verify-self-test` exits 0; a broken label exits 1 (test).
- [ ] Paper-derived samples carry DOI and `modified: true`; NOTICE lines present; DOI guard passes.
- [ ] `git diff <base> -- src/ uv.lock` is empty; the oracle exits 0.

## Source material

- `missions/release-0.3.2/SPEC.md` §5.0 R32-11..18, §5.4; US-327..US-331
- `evals/schemas.py`, `evals/corpus.py`, `examples/chem-cat-opt-v1/` (gold, NOTICE, `config/constitution.yaml`),
  `src/hakf/curate/quantities.py`, `src/hakf/core/canon.py` (`authority`), `src/hakf/core/templates.py`,
  `src/hakf/gates/provenance.py`, `src/hakf/curate/curator.py` (`route_contradiction`)

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 02 (serial order; the gate it enforces measures this slice's tests at audit, R32-24).
