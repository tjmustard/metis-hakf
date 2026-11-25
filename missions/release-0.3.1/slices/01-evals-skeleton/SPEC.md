---
id: OPR.0.3.1.1
slice: 01-evals-skeleton
mission: release-0.3.1
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Add the top-level evals/ package with versioned pydantic sample and report schemas, config/evals.yaml thresholds (all measure) behind a loader with no numeric defaults, and a report writer that lands only in tests/candidate_outputs/, without touching the offline import path or src/."
depends_on: []
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: hakf_evals
parent: null
hacf_touches: [evals/__init__.py, evals/schemas.py, evals/thresholds.py, evals/reports.py, config/evals.yaml, tests/unit/test_evals_skeleton.py, pyproject.toml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: The `evals/` skeleton — schemas, thresholds config, report writer

## Intent

Add the top-level `evals/` package that v0.3.2-v0.4.1 build on: versioned pydantic sample and report
schemas, `config/evals.yaml` with a loader that has no numeric defaults, and a report writer that lands
only in `tests/candidate_outputs/`, all without touching the offline import path or `src/`.

Context the builder needs:
- **Authority:** TJ, TE Q4 ("measure, then enforce": thresholds in config, every status `measure`);
  mission `SPEC.md` §5.0 R31-17, R31-20, R31-22; §5.1 (`evals/` is not in the wheel); §5.4
  (`config/evals.yaml`, verbatim); US-301..US-304.
- **Ledger:** planned node `hakf_evals` (new; ledger entry added through `hyper_ledger.py` at audit).
  No existing node's code changes.
- **Offline test command:** `UV_OFFLINE=1 uv run --frozen pytest -q tests/unit/test_evals_skeleton.py`.

## 1. The Confidence Mandate

**Score: 9/10.** Pure new code over locked dependencies, with patterns already in the repo
(`hakf.live.outputs.write_json`, the subprocess `sys.modules` test in `tests/unit/test_judges.py`).
Held back: whether pytest imports the top-level `evals` package without a `pythonpath` setting; task 1
proves it before anything else.

## Mini-requirements

1. **US-304 package shape:** `evals/__init__.py` is empty (no imports). A test proves `import evals`,
   `evals.schemas`, `evals.thresholds`, `evals.reports` work under pytest from the repo root. If they
   do not, add `pythonpath = ["."]` to `[tool.pytest.ini_options]` (the only allowed `pyproject.toml`
   change) and record why in NOTES; `uv.lock` stays byte-identical.
2. **US-301 schemas** (`evals/schemas.py`): every model `ConfigDict(extra="forbid")` and
   `schema_version: Literal[1] = 1`. Samples are a discriminated union on `kind`; this slice defines
   `NLIEvalSample` (`kind: Literal["nli"]`, `premise_node_id`, `premise_text`, `hypothesis`,
   `label: Literal["entailment","neutral","contradiction"]`, `source_doi`, `mutation: str | None`,
   `hypothesis_origin: Literal["synthetic"]`) and the alias `EvalSample` for the union. Also
   `MutationRecord`, `NLIEvalReport`, `JudgeEvalReport`, `UXEvalReport`; each report carries `version`,
   `run_id`, `created_at` (tz-aware), `thresholds`, `metrics`, `gate_status` (`pass`/`fail`/`measure`).
   One JSON round-trip test per model; one test that an unknown field and a wrong `schema_version` are
   rejected.
3. **US-302 thresholds:** `config/evals.yaml` exactly as mission §5.4 (incl. `canon_leak_rate`, the
   header comment that stretch targets are omitted). `evals/thresholds.py::load_thresholds(path) ->
   Thresholds` validates: `schema == 1`; groups `nli`, `judges`, `ux`, `offline` only; each leaf has
   exactly one of `min`/`max` (number or null) and `status ∈ {measure, enforce}`; unknown keys raise.
   **No numeric defaults anywhere in `evals/`**: tests prove a missing leaf, a missing group, an unknown
   key and `status: block` each raise, and that every leaf in the shipped file is `measure`.
4. **US-303 report writer:** `evals/reports.py::write_report(report, version, run_id, *, base=None)
   -> Path` writes `<base or repo>/tests/candidate_outputs/<version>/<run_id>/<name>.json` through
   `hakf.live.outputs.write_json` (and its secret scan); `<name>` comes from the report class. It refuses
   (raises) when the resolved target is under `tests/fixtures/` or outside `tests/candidate_outputs/`.
   Tests use `tmp_path` as `base`; nothing is written into the repo's `tests/candidate_outputs/`.
5. **US-304 import hygiene:** a subprocess test (`sys.executable -c`, as `test_judges.py` does)
   imports `evals`, `evals.schemas`, `evals.thresholds`, `evals.reports` and asserts none of `dspy`,
   `torch`, `transformers`, `sentence_transformers`, `hypernetx` (or any name in the licence test's
   forbidden list) is in `sys.modules`. A test asserts no file under `src/hakf` imports `evals` (grep
   or `ast`).

## 3. Implementation Plan (Task List)

- [x] Task 1: create empty `evals/__init__.py` and a one-line import test; run it; decide on
  `pythonpath` (req 1).
- [x] Task 2: `evals/schemas.py` + round-trip tests (req 2).
- [x] Task 3: `config/evals.yaml` + `evals/thresholds.py` + loader tests (req 3).
- [x] Task 4: `evals/reports.py` + tests on `tmp_path` (req 4).
- [x] Task 5: import-hygiene subprocess test and the `src/hakf` no-`evals` test (req 5).
- [x] Task 6: run the oracle; record the test count delta and `git diff --stat 2178438 -- src uv.lock`
  (empty) in PROGRESS.

## 4. The Negative Space (Constraints)

- **DO NOT** change anything under `src/` (mission R31-07) or `uv.lock`.
- **DO NOT** import pydantic or `hakf` from `evals/__init__.py`.
- **DO NOT** put a numeric threshold default in code; the YAML is the only source.
- **DO NOT** write under `tests/fixtures/` or the repo's real `tests/candidate_outputs/` in tests.
- **DO NOT** add a marker or a dependency; do not set any status to `enforce`.

## Proof contract

- [ ] `evals/schemas.py` models round-trip and reject unknown fields and wrong `schema_version` (tests).
- [ ] `config/evals.yaml` matches mission §5.4; the loader rejects missing/unknown keys and bad statuses,
  and has no numeric defaults (tests).
- [ ] `write_report` writes only under `tests/candidate_outputs/<version>/<run_id>/` and refuses
  `tests/fixtures/` (tests).
- [ ] Importing `evals.*` loads no forbidden heavy module; `src/hakf` imports nothing from `evals`
  (tests).
- [ ] `git diff 2178438 -- src uv.lock` is empty.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.3.1/SPEC.md` §5.0 R31-17, R31-20, R31-22; §5.1; §5.4; US-301..US-304
- `src/hakf/live/outputs.py` (`write_json`, `scan_for_secrets`), `tests/unit/test_judges.py`
  (subprocess import test), `tests/unit/test_licences.py` (forbidden names)

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- None. Slices 04 and 05 import `evals.schemas`; slice 07 adds `evals/time_offline.py`.
