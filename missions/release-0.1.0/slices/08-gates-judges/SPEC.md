---
id: OPR.0.1.0.8
slice: 08-gates-judges
mission: release-0.1.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Implement the provenance gate, deterministic invariants, the fail-closed Judge protocol with MockJudge, JudgeEnsemble aggregation and Parent-vs-Candidate, configurable judge models and a [judge] DSPy adapter."
depends_on: [OPR.0.1.0.2, OPR.0.1.0.3]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: hakf_gates_judge
parent: null
hacf_touches: [src/hakf/gates/__init__.py, src/hakf/gates/provenance.py, src/hakf/gates/judge.py, src/hakf/gates/judge_config.py, src/hakf/gates/judge_dspy.py, src/hakf/defaults.py, tests/unit/test_judges.py, tests/unit/test_provenance.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, tests/unit], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Provenance gate, deterministic invariants and JudgeEnsemble

## Intent

Implement Stage C:
- the provenance gate and the two deterministic invariants;
- the `Judge` protocol with a fail-closed `JudgeError`, and a deterministic `MockJudge`;
- `JudgeEnsemble` aggregation and Parent-vs-Candidate;
- judge configuration with env overrides, and cost metering;
- a DSPy judge adapter behind `[judge]`.

Context the builder needs:
- **Authority:** mission `missions/release-0.1.0/SPEC.md`: §5.0 R6, R19; §5.4 "Judge config"; US-011,
  US-012.
- **Ledger:** node `hakf_gates_judge` (depends on `hakf_core_models`, `hakf_canon`). Register it with
  `python3 .agents/scripts/hyper_ledger.py ensure-node --from-spec missions/release-0.1.0/slices/08-gates-judges/SPEC.md --dimension Module`.
- **Push:** never.

## 1. The Confidence Mandate

**Score: 9/10.** The aggregation table, the pass rule and the env-name rule are fixed by R19, and
the protocol by R6. The DSPy adapter is written against `dspy>=3.4.1`'s public `dspy.Signature` /
`dspy.Predict` API, but no test imports dspy. Its only test asserts `MissingExtra("judge")` when
dspy is absent. A live check is v0.2.0.

## Mini-requirements

1. **Provenance gate (`hakf.gates.provenance.check(node, sources)`):**
   - The template is registered.
   - Each provenance entry has a non-empty `quote_snippet`, and
     `snippet_hash == "sha256:" + sha256(quote_snippet)`.
   - When `sources[source_id]` is given, the snippet appears verbatim in that source text and
     `source_hash` matches.
   - `valid_from <= valid_to`.
   - There are at least `min_provenance_refs` entries.

   It returns a `ProvenanceResult(ok, problems[])`.
2. **R6, deterministic invariants, computed in code for every backend:**
   - `template_complete` = `TemplateRegistry.validate(node).ok` (slice 03);
   - `provenance_grounded` = `check(...).ok`.

   A judge may report these, but the ensemble ANDs the judge's value with the deterministic one,
   so a judge can never turn a deterministic `false` into `true`.
3. **Protocol (`hakf.gates.judge`):** `Judge.evaluate(candidate: Node, parent: Node | None,
   context: JudgeContext) -> JudgeVerdict | JudgeError`. `JudgeContext` carries:
   - `canon` (registry);
   - `triage_routes` (the claim routes from Stage B);
   - `sources`.
4. **`MockJudge(judge_id, model, overrides=None)`** is deterministic:
   - `canon_compliant` = every Canon-enum field is valid (registry);
   - `no_contradiction` = no route in `triage_routes` is an unresolved `CONTRADICTION` (one with no
     `supersedes_version` on the candidate);
   - the other two come from item 2;
   - verdict: `CONFIDENT_ACCEPT` iff all four are true, else `REJECT`;
   - cost 0.0, tokens 0, `latency_ms` 0;
   - `overrides: dict[version_ref, JudgeVerdict | JudgeError]` lets tests force outcomes.
5. **R19, aggregation (`JudgeEnsemble.run(candidate, parent, context) -> EnsembleResult`):**
   - any `REJECT` → `REJECT`;
   - else any `ESCALATE_TO_HUMAN` **or any `JudgeError`** → `ESCALATE_TO_HUMAN`;
   - else `CONFIDENT_ACCEPT`.

   `unanimous` = every judge returned `CONFIDENT_ACCEPT`. The result records each verdict or error,
   plus totals for tokens, `cost_usd` and `latency_ms`.
6. **Parent-vs-Candidate:** when a parent is given, the pairwise check passes iff no invariant that
   is true on the parent (judged on the parent with the same judges) is false on the candidate. A
   failure makes the aggregate `ESCALATE_TO_HUMAN`, unless it is already `REJECT`.
7. **Config (`hakf.gates.judge_config`):**
   - Loads `<root>/config/judges.yaml` (Pydantic: `backend` ∈ {mock, dspy}; `judges` with unique
     `id` matching `^judge:[a-z0-9-]+$`; known `persona` ∈ {SchemaProvenanceAuditor,
     ContradictionCritic, KineticCompletenessReviewer}).
   - Defaults come from `hakf/defaults.py`, the **only** file with model-id literals:
     `claude-sonnet-5-5`, `claude-opus-5-5`, `claude-haiku-5-5`.
   - Env override: `HAKF_JUDGE_MODEL__<NAME>`, where `<NAME>` = `id.removeprefix("judge:").upper().replace("-", "_")`.
   - `build_ensemble(config)` returns mock judges for `mock`, and `DspyJudge`s for `dspy`.
8. **`DspyJudge`** (`hakf.gates.judge_dspy`):
   - It imports `dspy` lazily, else raises `MissingExtra("judge")`.
   - It has one `dspy.Signature` per persona that outputs the four booleans plus a verdict.
   - Any exception, timeout or parse failure → `JudgeError` (fail closed).

## 3. Implementation Plan (Task List)

- [ ] Task 1: `gates/__init__.py`, `provenance.py`, and tests (good node; bad `snippet_hash`;
  snippet absent from the source; `valid_to < valid_from`; too few refs).
- [ ] Task 2: `judge.py`: protocol, `JudgeContext`, `MockJudge`, `JudgeEnsemble`,
  `EnsembleResult`.
- [ ] Task 3: `defaults.py` and `judge_config.py`, plus tests for the env override and for config
  validation (duplicate id, unknown persona, bad backend).
- [ ] Task 4: `judge_dspy.py`, plus the `MissingExtra` test.
- [ ] Task 5: `tests/unit/test_judges.py`. Cover these cases:
  - each aggregation row (REJECT wins; one JudgeError → ESCALATE; all accept → ACCEPT);
  - a judge claiming `template_complete: true` on an incomplete node still yields `REJECT`;
  - Parent-vs-Candidate regression (`provenance_grounded` true on the parent, false on the
    candidate → not ACCEPT);
  - the recorded `model` follows config and env;
  - a grep test: no `claude-` literal in `src/hakf` outside `defaults.py`.
- [ ] Task 6: the oracle, then `ensure-node`.

## 4. The Negative Space (Constraints)

- **DO NOT** map a `JudgeError` or exception to `CONFIDENT_ACCEPT`.
- **DO NOT** import `dspy` at module import time, or in any module the core suite imports.
- **DO NOT** write a model id outside `hakf/defaults.py`.
- **DO NOT** call any network or model in tests.

## Proof contract

- [ ] The aggregation table holds for all 3 rows. A single `JudgeError` → `ESCALATE_TO_HUMAN`.
- [ ] A judge cannot override a deterministic `false` (test).
- [ ] Parent-vs-Candidate regression → not `CONFIDENT_ACCEPT`.
- [ ] `HAKF_JUDGE_MODEL__SCHEMA_AUDITOR=x` → the schema auditor's verdict records `model == "x"`.
  Editing `judges.yaml` changes it with no code change.
- [ ] No `claude-` literal in `src/hakf` outside `defaults.py` (grep test).
- [ ] `build_ensemble` with `backend: dspy` and dspy absent raises `MissingExtra("judge")`.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.1.0/SPEC.md`: §5.0 R6, R19; §5.4; US-011, US-012.
- Seed `HAKF_SPEC.md` §1.5, §5.3 (reference only).

## Intent visual

N/A: a non-visual slice.

## Status

- compiled

## Dependencies

- Slice 02 (models), slice 03 (`TemplateRegistry`).
