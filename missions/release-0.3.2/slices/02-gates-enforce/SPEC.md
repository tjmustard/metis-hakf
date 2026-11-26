---
id: OPR.0.3.2.2
slice: 02-gates-enforce
mission: release-0.3.2
status: active
stage: wip
verified: "2026-11-26 against scaffold (hyper_scope slice create)"
created: "2026-11-26"
intent: "Reject non-finite threshold bounds, set Tier A-fast <= 15 s and Tier A <= 120 s to enforce with the load threshold in config/evals.yaml, and add evals/time_gate.py whose breach and unknown exit codes cannot collide with pytest's, keeping evals/time_offline.py stdlib-only."
depends_on: [OPR.0.3.2.1]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: hakf_evals
parent: null
hacf_touches: [evals/thresholds.py, evals/time_offline.py, evals/time_gate.py, config/evals.yaml, tests/unit/test_time_gate.py, tests/unit/test_tier_map.py, tests/unit/test_evals_skeleton.py, README.md, missions/release-0.3.2/NOTES.md]
hacf_oracle: [[nice, "-n", "10", env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Enforced offline-time gate

## Intent

Turn TJ's Q3 A into an enforced command: `evals/thresholds.py` refuses non-finite and nonsensical
bounds, `config/evals.yaml` sets Tier A-fast ≤ 15 s and Tier A ≤ 120 s to `enforce` with the load
threshold beside them, and a new `evals/time_gate.py` exits with codes pytest never uses, applying the
host-load guard only to a breach. `evals/time_offline.py` stays stdlib-only.

Context the builder needs:
- **Authority:** TJ Q3 A (mission §2.1); §5.0 R32-20, R32-21, R32-22, R32-23, R32-29; §5.4 contracts;
  US-323, US-324, US-325. US-326 (`bench`) is removed (R32-25): do not add it.
- **Ledger:** `hakf_evals` (existing `evals/thresholds.py`, `evals/time_offline.py`, `config/evals.yaml`,
  `tests/unit/test_tier_map.py`, `tests/unit/test_evals_skeleton.py`); adds `evals/time_gate.py`,
  `tests/unit/test_time_gate.py` via `hyper_ledger.py ensure-node`.
- **Offline test command:** `nice -n 10 env UV_OFFLINE=1 uv run --frozen pytest -q tests/unit/test_time_gate.py
  tests/unit/test_tier_map.py tests/unit/test_evals_skeleton.py tests/unit/test_readme.py`; the gate itself:
  `nice -n 10 uv run python -m evals.time_gate`.

## 1. The Confidence Mandate

**Score: 9/10.** Every number and exit code is fixed in the mission. Held back: host load at the
measurement; the gate's own design makes a busy host report 11, never a false 10.

## Mini-requirements

1. **Bounds (US-323, R32-23).** In `Leaf._one_bound`: any non-finite `min`/`max` (`.nan`, `.inf`, `-.inf`,
   `1.0e+999`) raises `ThresholdError`; in the `offline` group a `min` bound or `max ≤ 0` raises. One test
   per value. `GROUPS` is unchanged.
2. **Config (Q3 A, R32-21).** `config/evals.yaml` `offline:` becomes `tier_a_fast_s: {max: 15, status:
   enforce}`, `tier_a_full_s: {max: 120, status: enforce}`, `busy_load1_per_cpu: {max: 0.75, status:
   enforce}`; `LEAVES["offline"]` gains `busy_load1_per_cpu`; the header comment says which leaves enforce
   and cites Q3 A. `test_evals_skeleton.py` is updated for the new leaf and statuses only.
3. **`time_offline.py` (R32-29).** Still stdlib-only (the `ast` test in `test_tier_map.py` passes
   unchanged). Its CLI output and exit code are v0.3.1's. Add a function returning per-run
   `{wall_s, exit, summary, load1_start, load1_end}` that `time_gate` calls.
4. **`evals/time_gate.py` (US-324, US-325, R32-20..22).** `uv run python -m evals.time_gate [--fast-only]
   [--runs N]` (N ≥ 3, else usage error 2). Loads thresholds; a `null` or missing bound on an `enforce`
   leaf, or `busy_load1_per_cpu` not `enforce` with a finite `max`, exits 12. Per tier: wall median of N
   runs vs `max`. Precedence: any non-zero pytest exit → that code, printed `pytest_exit=N`, timing not
   judged; else any breach where the worst sampled `load1 / nproc` > `busy_load1_per_cpu.max` → `unknown
   (host load)` exit 11; else any breach → exit 10 naming leaf, median, bound; an `enforce` leaf not
   measured (`--fast-only`) → unknown naming it, exit 11; else 0. `measure` leaves print only. Exit codes
   are module constants.
5. **Tests** (`tests/unit/test_time_gate.py`, no recursive pytest run): the precedence table with a stubbed
   measurement function (pass, breach quiet → 10, breach busy → 11, under bound busy → 0, pytest exit 1 →
   1, pytest exit 3 → 3, unmeasured enforce leaf → 11, bad config → 12, `--runs 2` → 2); the exit constants
   are pinned.
6. **README "Test tiers".** Names the command, the exit codes, the load rule and that unknown never
   satisfies mission close or the tag; `test_readme.py` passes.
7. **Measure.** Run `nice -n 10 uv run python -m evals.time_gate` once in a quiet window; record its full
   output in `missions/release-0.3.2/NOTES.md` `## Slice 02 gate baseline`. An 11 is recorded as unknown
   with the load, not as a pass; the slice still closes on the tests (the audit re-runs the gate).

## 3. Implementation Plan (Task List)

- [x] Task 1: bounds and tests (req 1).
- [x] Task 2: config and leaf (req 2).
- [x] Task 3: `time_offline` structured result (req 3).
- [x] Task 4: `time_gate` and its tests (req 4, 5).
- [x] Task 5: README (req 6); run the slice command.
- [ ] Task 6: measure and record (req 7); run the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** import a non-stdlib module in `evals/time_offline.py`.
- **DO NOT** assert a wall time in any pytest test, or run pytest recursively from a test.
- **DO NOT** add the `bench` group, a marker, `pytest-xdist` or a dependency.
- **DO NOT** use exit codes 1-5 for breach or unknown; **DO NOT** let unknown read as a pass.
- **DO NOT** change anything under `src/`.

## Proof contract

- [ ] Non-finite and nonsensical bounds raise `ThresholdError` (one test per value).
- [ ] `config/evals.yaml` enforces the two Q3 A leaves with the load leaf; skeleton test updated.
- [ ] `time_offline.py` is still stdlib-only (`test_tier_map.py` passes unchanged in that test).
- [ ] `time_gate` precedence table passes with exit constants 0/10/11/12 and pytest's own codes.
- [ ] README documents the command and codes; `test_readme.py` passes.
- [ ] NOTES hold the gate's first output with `load1`.
- [ ] `git diff <base> -- src/ uv.lock` is empty; the oracle exits 0.

## Source material

- `missions/release-0.3.2/SPEC.md` §2.1 Q3 A, §5.0 R32-20..23, R32-29, §5.4; US-323..US-325
- `evals/thresholds.py`, `evals/time_offline.py`, `config/evals.yaml`, `tests/unit/test_tier_map.py`,
  `tests/unit/test_evals_skeleton.py`, `missions/release-0.3.1/NOTES.md` "Slice 07 timing baseline"

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 01 (the A-fast set must be stable before it is enforced).
