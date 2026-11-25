---
id: OPR.0.1.0.3
slice: 03-canon
mission: release-0.1.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Ship the starter Canon as package data with TJ's Q4 B and Q8 A changes and a ratification record, and implement TemplateRegistry, CanonGuard and the core of hakf init."
depends_on: [OPR.0.1.0.2]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: hakf_canon
parent: null
hacf_touches: ["src/hakf/_data/canon/**", src/hakf/core/templates.py, src/hakf/core/canon.py, src/hakf/instance.py, tests/unit/test_canon.py, tests/unit/test_canon_data.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, tests/unit], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Tier 0 Canon: starter canon, TemplateRegistry, CanonGuard and hakf init

## Intent

Ship the starter Canon (the constitution and 3 templates) once, as package data, with TJ's
authorised changes Q4 B and Q8 A and their ratification record. Then implement:
- `TemplateRegistry`, which enforces closed enums, required fields and sections, and the
  per-dimension projection rule;
- `CanonGuard`, which covers human-only writes through a confirmer, ratification records, the
  Canon hash with drift detection, authority precedence and the bootstrap-only init write;
- the core of `hakf init`.

Context the builder needs:
- **Authority:** mission `missions/release-0.1.0/SPEC.md`:
  - §2 (Q4, Q8);
  - §5.0 R12, R14, R21, R32, R33, R34;
  - §5.4;
  - US-001, US-002, US-003.
- **Seed canon (reference only):** `incoming/handoff-v0.1.3/canon/` (untracked). Re-create the files
  under `src/hakf/_data/canon/`, applying exactly the two authorised changes below, and nothing
  else.
- **Ledger:** node `hakf_canon` (depends on `hakf_core_models`). Register it with
  `python3 .agents/scripts/hyper_ledger.py ensure-node --from-spec missions/release-0.1.0/slices/03-canon/SPEC.md --dimension Module`.
- **Push:** never.

## 1. The Confidence Mandate

**Score: 9/10.** The Canon content is the seed plus two TJ-authorised edits:
- Q4 B, row `qitem-20261125060700-dea7d8e2835f7167`;
- Q8 A, row `qitem-20261125062651-7897551fa5c439fd`.

The guard's threat model and its confirmer-only rule are fixed by R12. `CanonGuard` is a policy
check plus detection, not a sandbox; say so in its docstring.

## Mini-requirements

1. **Package data, `src/hakf/_data/canon/`:**
   - `constitution.yaml`, identical in content to the seed;
   - `templates/domain_concept.yaml` and `templates/decision_record.yaml`, identical to the seed;
   - `templates/kinetic_sop.yaml` = the seed with:
     - `required_dimensions: ["context", "kinetic"]` (Q4 B);
     - `context_projection.summary` inserted after `valid_from`, and `self_cross_relations` inserted
       after `kinetic_projection.decision_authority`, in `required_frontmatter_fields` (Q8 A);
     - `required_markdown_sections` unchanged ("Context Projection", "Kinetic Projection");
     - `template_id` stays `tpl:kinetic_sop:v1` (R33).
2. **R33, `src/hakf/_data/canon/RATIFICATION.json`:**
   `{constitution_version: "1.0.0", date: "2026-11-25", authorised_by: "TJ (Thomas J. L. Mustard Ph.D.)", changes: [{file: "templates/kinetic_sop.yaml", decision: "Q4 B", row: "qitem-20261125060700-dea7d8e2835f7167"}, {file: "templates/kinetic_sop.yaml", decision: "Q8 A", row: "qitem-20261125062651-7897551fa5c439fd"}], written_by: "agent build seat under TJ's recorded authorisation", files: {<relpath>: <sha256>}}`.
   A test recomputes every sha256.
3. **`TemplateRegistry` (`hakf.core.templates`):**
   - `TemplateRegistry.load(canon_dir)` validates the constitution and templates with Pydantic
     models.
   - `validate(node) -> ValidationResult(ok, missing_fields, missing_sections, enum_errors, dimension_errors)`:
     - required fields use dotted paths, and a field is missing when it is absent, `None`, `""` or
       `[]`;
     - Canon enums are checked (`node_family`, `dimensions`, `decay_rate`, `trust_state`, each
       provenance `source_type` ∈ precedence keys, and each self-cross dimension ∈ `dimensions`);
     - `template_id` must be registered.
   - **R32, the code rule:** `set(node.dimensions) ⊇ required_dimensions`, and for each declared
     dimension `d`, `<d>_projection` is present and non-empty and the section "Context Projection"
     or "Kinetic Projection" is non-empty.
   - `validate_edge(edge, authored=True)`:
     - `projection_scope` ∈ the enum;
     - when authored, `self_cross` and relation `supersedes` are refused;
     - endpoint dimensions are consistent (`intra_context` → all `context`; `intra_kinetic` → all
       `kinetic`; `inter` → both present).
4. **R12 / R34, `CanonGuard` (`hakf.core.canon`):**
   - `canon_sha256(root)` = sha256 over the sorted lines `"<relpath>\t<file sha256>\n"` for
     `canon/constitution.yaml` and `canon/templates/*.yaml`.
   - `<root>/ratifications.jsonl` is append-only, written under flock, one write per line:
     `{ts, kind: init|canon|source, actor, path, sha256, canon_sha256, reason}`.
   - `load_ratifications(root)`.
   - `write_canon(root, relpath, content, actor, confirmer, reason)`:
     - It refuses `agent:*` actors, a non-`human:` actor, and `confirmer is None`; each raises
       `CanonViolation`.
     - It calls `confirmer(summary) -> bool`. False → `CanonViolation`.
     - It writes through `resolve_inside(root/"canon", relpath)` and appends a `canon` record with
       the new `canon_sha256`.
   - `ratify_source(root, path, actor, confirmer, reason)` appends a `source` record (sha256 of the
     file).
   - `verify_drift(root)` raises `CanonDrift` when `canon_sha256(root)` differs from the latest
     record's `canon_sha256`.
   - `authority(source_type)` comes from the constitution's precedence, and an unknown type raises.
5. **R34, `hakf.instance.init_instance(root, actor, confirmer)`:**
   - It refuses when `root/canon` exists (`AlreadyInitialised`).
   - It copies `_data/canon/*` (except `RATIFICATION.json`) into `root/canon/`.
   - It creates `graph/`, `queue/flags/`, `queue/state/` and `config/`, and writes default configs:
     - `judges.yaml` (backend mock, the 3 judges, models from `hakf.defaults`, which slice 08
       creates; here write the ids with a `model: null` placeholder that slice 08's loader fills from
       the defaults);
     - `connectors.yaml` (no roots);
     - `store.yaml`, `packet.yaml`, `flags.yaml` and `bootstrap.yaml` with the mission defaults.
   - It appends one `init` ratification record, with `reason` naming `RATIFICATION.json`'s sha256.
   - This is the **only** write to `canon/` that is not `write_canon`. Slices 05 and 14 extend
     `init_instance` (revision 0, the rig copy).

## 3. Implementation Plan (Task List)

- [ ] Task 1: re-type the 4 Canon YAML files under `_data/canon/`, with the two edits.
  `diff <(python3 -c 'import yaml,sys;print(yaml.safe_load(open(sys.argv[1])))' seed) <(… new)`
  shows only the Q4 B and Q8 A changes for `kinetic_sop` and nothing for the other three.
- [ ] Task 2: `RATIFICATION.json`.
- [ ] Task 3: `core/templates.py`.
- [ ] Task 4: `core/canon.py`.
- [ ] Task 5: `instance.py` (`init_instance`).
- [ ] Task 6: tests:
  - `tests/unit/test_canon.py`:
    - closed enums: an unknown `node_family` fails;
    - each template: a complete node passes, and a node missing each required field fails, naming
      it;
    - a `kinetic_sop` node missing `context_projection`, or with an empty "Kinetic Projection",
      fails;
    - an authored `self_cross` or `supersedes` edge fails;
    - `CanonGuard` refuses `agent:x`, a missing confirmer and a confirmer returning False;
    - a `human:tj` actor with a confirmer that returns True writes the file and records it;
    - a direct file edit → `verify_drift` raises `CanonDrift`;
    - `init` twice → `AlreadyInitialised`;
    - the `RATIFICATION.json` hashes match.
  - The data test lives in `tests/unit/test_canon_data.py`.
- [ ] Task 7: the oracle, then `ensure-node`.

## 4. The Negative Space (Constraints)

- **DO NOT** change any Canon content beyond Q4 B and Q8 A. Do not bump template ids.
- **DO NOT** provide any bypass of the confirmer (env var, flag, default actor).
- **DO NOT** write anywhere under `canon/` except through `write_canon` or `init_instance`.
- **DO NOT** keep a second copy of the Canon in the repository (R21). `examples/` is generated in
  slice 15.

## Proof contract

- [ ] The packaged `kinetic_sop.yaml` has `required_dimensions: ["context", "kinetic"]` and requires
  `context_projection.summary` and `self_cross_relations`. The other 3 files equal the seed (parsed
  YAML compared).
- [ ] The `RATIFICATION.json` sha256s match the packaged files.
- [ ] A `kinetic_sop` node missing either projection fails validation, naming the problem.
- [ ] `CanonGuard` refuses `agent:*`, a missing confirmer and a declining confirmer. A human with a
  confirmer succeeds and appends a record. Drift → `CanonDrift`.
- [ ] `init_instance` on a fresh tmp root → the Canon loads and 1 `init` record exists. A second call
  → `AlreadyInitialised`.
- [ ] Authored `self_cross` or `supersedes` edges are refused.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.1.0/SPEC.md`: §2, §5.0 R12, R14, R21, R32-R34; §5.4; US-001-003.
- `incoming/handoff-v0.1.3/canon/` (reference only).

## Intent visual

N/A: a non-visual slice.

## Status

- compiled

## Dependencies

- Slice 02 (models, `resolve_inside`, clock).
