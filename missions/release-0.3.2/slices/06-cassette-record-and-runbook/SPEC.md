---
id: OPR.0.3.2.6
slice: 06-cassette-record-and-runbook
mission: release-0.3.2
status: active
stage: wip
verified: "2026-11-26 against scaffold (hyper_scope slice create)"
created: "2026-11-26"
intent: "Give TJ a preflighted, spend-bounded recording test with prior-run reuse, a replay test over TJ-promoted cassettes whose stale-manifest behaviour follows TJ's RT-3209 C (skip when stale, fail under `HAKF_CASSETTE_STRICT=1`), and the README runbook for R0-R2, with no seat ever recording, promoting or reading a key."
depends_on: [OPR.0.3.2.5]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: hakf_live
parent: null
hacf_touches: [tests/live/test_record_cassettes.py, tests/live/conftest.py, tests/integration/test_cassette_replay.py, tests/unit/test_record_helpers.py, tests/fixtures/cassettes/README.md, README.md, missions/release-0.3.2/NOTES.md]
hacf_oracle: [[nice, "-n", "10", env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Cassette recording test, replay over promoted fixtures, and TJ's runbook

## Intent

Give TJ a one-command, preflighted, spend-bounded recording step (R1) with prior-run reuse, a Tier A
replay test over the cassettes TJ promotes (R2) whose stale-manifest behaviour follows TJ's RT-3209
answer, and the README runbook for R0-R2, without any seat ever recording, promoting or reading a key.

Context the builder needs:
- **Authority:** TJ Q1 A, Q2 A, Q4 A (mission §2.1); TJ's RT-3209 C (§2.3); §5.0 R32-02, R32-08, R32-09, R32-28; §3 TJ-run steps; US-339, US-340.
- **Ledger:** `hakf_live` (`tests/live/**`); adds `tests/live/test_record_cassettes.py`; `tests/live/conftest.py`
  gains a `v0.3.2` fixture; `hakf_evals` adds `tests/integration/test_cassette_replay.py`,
  `tests/fixtures/cassettes/README.md`; README "Judge cassettes" (`hakf_scaffold`).
- **Offline test command:** `nice -n 10 env UV_OFFLINE=1 uv run --frozen pytest -q
  tests/integration/test_cassette_replay.py tests/live/ tests/unit/test_readme.py` (the live test is
  deselected/skipped without `HAKF_LIVE=1`; no seat sets it).

## 1. The Confidence Mandate

**Score: 9/10.** The record path reuses the existing preflights and the slice-05 wrapper. Held back:
the record test is never executed by a seat; its logic is proven by unit-testing its pure helpers
(plan, chain spend, completeness check) offline.

## Mini-requirements

1. **Live conftest (R32-28).** `CANDIDATES` (v0.2.0) stays the default for T3/T4; a new `candidates_v032`
   fixture gives `tests/candidate_outputs/v0.3.2/<run_id>/`.
2. **Record test (US-340, R32-02, R32-08).** `tests/live/test_record_cassettes.py`, marker `live`, skipped
   unless `HAKF_LIVE=1`: asserts the wrapper's mode is `record`; preflights with the existing
   `check_dspy`/`check_prices` and the cap before any call; uses the mock scorer (no weights); if
   `HAKF_CASSETTE_PRIOR_RUN` names a run under `tests/candidate_outputs/v0.3.2/`, copies its cassettes that
   pass every slice-05 load check and counts them as hits; prints the planned call count, hits, the per-run
   ceiling and `chain_usd` before the first call; records misses only; writes `cassettes/`, `run.json`,
   `cost.json` (`run_usd`, `chain_usd`) and `record_report.json` (errors, refusals, ids); fails unless
   `recorded + hits == calls`, `misses == 0` and no error or refusal is reported.
3. **Pure helpers tested offline.** The plan, prior-run copy, chain-spend sum and completeness check live
   in functions a Tier A unit test exercises on `tmp_path` (no dspy, no key, no network).
4. **Replay over promoted fixtures (US-339, R32-09).** `tests/integration/test_cassette_replay.py`:
   - no `tests/fixtures/cassettes/MANIFEST.json` → skip with a reason naming R1/R2;
   - manifest present and its `golden_inputs_digest` equals the offline-computed digest → replay the golden
     shadow replay against the fixtures with raising inner factories, socket guard on; assert zero misses,
     zero invalid, zero inner calls; this branch always fails on any miss or digest mismatch;
   - manifest present but stale (digest differs) → **TJ, RT-3209 C** (`qitem-20261126035055-f11439f0c8f21b2d`):
     skip with the reason "stale manifest: re-record (TJ R1)", unless `HAKF_CASSETTE_STRICT=1` (set by the
     mission-close and tag checklists), then fail with the same text.
5. **`tests/fixtures/cassettes/README.md`**: what may be committed (TJ-promoted cassettes and
   `MANIFEST.json` only), the threat model (R32-01), the host-path and secret checks, that a seat never
   writes here.
6. **README "Judge cassettes" + runbook (R0-R2).** The exact commands from mission §3 (R0 precondition and
   why; R1 with `HAKF_LIVE=1 HAKF_CASSETTE_MODE=record uv run --extra judge pytest
   tests/live/test_record_cassettes.py`; re-run with `HAKF_CASSETTE_PRIOR_RUN`; cap per run; R2 copy,
   `python -m evals.cassette manifest`, commit), env var names and never values, where outputs land, that
   a dspy upgrade or a golden-slice edit is a re-record decision, the v0.3.4 key extension (R32-07), and the
   tag check (`HAKF_CASSETTE_STRICT=1 ... test_cassette_replay.py` passes, not skips). `test_readme.py`
   passes. The lead routes this section to TJ with the v0.2.0/v0.3.0 live steps.

## 3. Implementation Plan (Task List)

- [x] Task 1: live conftest fixture (req 1).
- [x] Task 2: record test and its pure helpers with unit tests (req 2, 3).
- [x] Task 3: replay-over-fixtures test with TJ's chosen stale branch (req 4).
- [x] Task 4: fixtures README and README runbook (req 5, 6).
- [x] Task 5: run the slice command and the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** run the record test, set `HAKF_LIVE=1`, read any key, or open a socket.
- **DO NOT** write or promote any file under `tests/fixtures/cassettes/` other than `README.md`.
- **DO NOT** change the T3/T4 tests' candidate dir or anything under `src/`.
- **DO NOT** implement any stale-manifest behaviour other than RT-3209 C.

## Proof contract

- [ ] Record test preflights before any call, reuses a prior run, writes the four outputs and fails on an
  incomplete recording (its helpers proven offline).
- [ ] Replay test skips without a manifest, enforces zero misses/invalid with a fresh one, skips on a stale one and
  fails on a stale one under `HAKF_CASSETTE_STRICT=1` (each branch tested on `tmp_path` fixtures).
- [ ] README runbook gives R0-R2 exactly, with no secret values; `test_readme.py` passes.
- [ ] `git diff <base> -- src/ uv.lock` is empty; `tests/fixtures/cassettes/` holds only `README.md`; the
  oracle exits 0.

## Source material

- `missions/release-0.3.2/SPEC.md` §2.3, §3, §5.0; US-339, US-340
- `tests/live/{conftest,replay,test_golden_live}.py`, `evals/cassette.py` (slice 05),
  `config/prices.yaml`, `README.md`

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 05 (`CassetteJudge`). TJ answered RT-3209 (C).
