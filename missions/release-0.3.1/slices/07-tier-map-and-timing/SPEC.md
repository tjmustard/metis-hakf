---
id: OPR.0.3.1.7
slice: 07-tier-map-and-timing
mission: release-0.3.1
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Name Tier A, A-fast, B and C on the existing markers in README and pyproject comments, add a stdlib-only evals/time_offline.py that measures both offline tiers three times with machine facts, and record the baselines for TJ's T3 review without enforcing anything."
depends_on: [OPR.0.3.1.2, OPR.0.3.1.5, OPR.0.3.1.6]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: hakf_scaffold
parent: null
hacf_touches: [README.md, pyproject.toml, evals/time_offline.py, tests/unit/test_tier_map.py, missions/release-0.3.1/NOTES.md]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Tier map and offline timing baseline

## Intent

Name the test tiers on the existing markers, add a stdlib-only `evals/time_offline.py` that measures
Tier A and Tier A-fast three times each with the machine facts, and record both baselines in the
release record for TJ's T3 review. Nothing is enforced.

Context the builder needs:
- **Authority:** TJ, TE Q4 ("measure, then enforce"); the architect's OQ-TE4 settlement (mission §2.2);
  mission `SPEC.md` §5.0 R31-17, R31-24; §5.4 (`time_offline` contract, Tier A-fast paths); US-320.
- **Ledger:** `hakf_scaffold` (`README.md`, `pyproject.toml` comments); planned `hakf_evals`
  (`evals/time_offline.py`).
- **Offline test command:** `UV_OFFLINE=1 uv run --frozen pytest -q tests/unit/test_tier_map.py
  tests/unit/test_readme.py`; the measurement itself: `uv run python -m evals.time_offline`.

## 1. The Confidence Mandate

**Score: 9/10.** A documentation and measurement slice with no gate. Held back: machine load during
the measurement; three runs, median and minimum, and the load average are recorded so TJ can judge.

## Mini-requirements

1. **Tier map (US-320).** README gains a "Test tiers" section and `pyproject.toml` marker comments:
   Tier A → the default offline suite; Tier A-fast → the named paths of §5.4; Tier B → `live_offline`;
   Tier C → `live`; `extras` belongs to no tier (run in `.venv-extras` with `-m extras`). The section
   names no `hakf` verb that does not exist (`tests/unit/test_readme.py` passes) and gives the command
   `uv run python -m evals.time_offline`. No marker is added or renamed.
2. **`evals/time_offline.py` (R31-17).** Stdlib only. `--fast-only`, `--runs N` (default 3),
   `--print-paths`. Runs `uv run --frozen pytest -q -p no:cacheprovider [paths]` under `UV_OFFLINE=1` in a
   subprocess, N times per tier; prints `tier_a_full_s_median=… min=… pytest_s=… passed=… skipped=…`,
   the same for `tier_a_fast_s`, and `cpu=… nproc=… python=… uv=… load1=…`; exit code is the worst
   pytest exit; enforces nothing. `TIER_A_FAST_PATHS` is a module constant.
3. **Tests** (`tests/unit/test_tier_map.py`): `time_offline.py` imports only stdlib modules (`ast` vs
   `sys.stdlib_module_names`); `sys.executable -I evals/time_offline.py --print-paths` exits 0 and
   prints the paths; every Tier A-fast path exists; README's path list equals `TIER_A_FAST_PATHS`;
   output parsing of a canned pytest summary line (no recursive pytest run in the test).
4. **Measure and record.** Run `uv run python -m evals.time_offline` once (3 runs per tier). If the
   Tier A-fast median exceeds 15 s, drop the slowest file from `TIER_A_FAST_PATHS` and README (never a
   test from the suite), re-measure, and record why. Write the full output in
   `missions/release-0.3.1/NOTES.md` under `## Slice 07 timing baseline`; the lead's mission-close
   Change Log entry quotes both medians for TJ's T3.

## 3. Implementation Plan (Task List)

- [ ] Task 1: `evals/time_offline.py` (req 2).
- [ ] Task 2: README section and `pyproject.toml` comments (req 1).
- [ ] Task 3: `tests/unit/test_tier_map.py` (req 3); run the slice command.
- [ ] Task 4: measure, trim if needed, record (req 4).
- [ ] Task 5: run the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** add or rename a marker, add `pytest-xdist`, or change `uv.lock`.
- **DO NOT** enforce a time anywhere; no test asserts a duration.
- **DO NOT** import pydantic, `hakf` or any third-party module from `evals/time_offline.py`.
- **DO NOT** remove or skip a test to make a tier faster.
- **DO NOT** change anything under `src/`.

## Proof contract

- [ ] README "Test tiers" and the `pyproject.toml` comments map A, A-fast, B, C and place `extras`
  outside them; `test_readme.py` passes.
- [ ] `time_offline.py` is stdlib-only and runs under `python3 -I` for `--print-paths` (tests).
- [ ] README and module path lists are equal; every path exists (tests).
- [ ] NOTES hold both medians and minimums with counts and machine facts.
- [ ] `git diff 2178438 -- src uv.lock` is empty.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.3.1/SPEC.md` §2.2, §5.0 R31-17, R31-24, §5.4; US-320
- `pyproject.toml` `[tool.pytest.ini_options]` markers, `README.md`, `tests/unit/test_readme.py`

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slices 02, 05 and 06 (last, so the measurement includes every new test).
