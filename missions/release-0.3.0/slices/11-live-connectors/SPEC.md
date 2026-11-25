---
id: OPR.0.3.0.11
slice: 11-live-connectors
mission: release-0.3.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Build the TJ-run live harness for L1-L3: fail-not-skip preconditions, an instance-outside-repo guard, Slack push/backfill and GitHub checks with mock NLI and judges, content-scoped outputs under tests/candidate_outputs/v0.3.0 and a secret scan covering the configured token names."
depends_on: [OPR.0.3.0.5, OPR.0.3.0.6, OPR.0.3.0.8, OPR.0.3.0.10, OPR.0.3.0.13]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: hakf_live
parent: null
hacf_touches: [src/hakf/live/connectors.py, src/hakf/live/outputs.py, tests/unit/test_live_connectors.py, tests/live/test_slack_live.py, tests/live/test_github_live.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [env, "UV_OFFLINE=1", "UV_PROJECT_ENVIRONMENT=.venv-extras", uv, run, "--frozen", "--extra", slack, "--extra", github, pytest, "-q", "-m", extras], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Live connector harness for TJ's L1-L3

## Intent

Build the TJ-run live harness for L1-L3: tests that skip without `HAKF_LIVE=1` and, under it, fail
(never skip) on a missing input, refuse an instance root inside the repository, check the Slack push
and backfill path and the GitHub path against TJ's test channel and repository with mock NLI and
judges, and write content-scoped outputs to `tests/candidate_outputs/v0.3.0/<run_id>/` followed by a
secret scan that covers the configured token names.

Context the builder needs:
- **Authority:** mission `SPEC.md` §3 TJ-run steps, §5.0 R325, R326, §5.4 live layout; US-323.
- **Ledger:** `hakf_live` (`src/hakf/live/connectors.py` new, `src/hakf/live/outputs.py`,
  `tests/unit/test_live_connectors.py`); `hakf_scaffold` owns `tests/live/test_slack_live.py`,
  `tests/live/test_github_live.py` (the R212 rule from v0.2.0).
- **Code facts:** `live/outputs.py` has `inside_repo` and `scan_for_secrets` (env names containing
  KEY, TOKEN or SECRET, `outputs.py:30-47`); v0.2.0 slice 9's session `run_id` and fail-not-skip
  pattern are the precedent. Running `tests/live/` whole under `HAKF_LIVE=1` reaches pypi.org
  (`missions/release-0.2.0/NOTES.md`), so the runbook targets files by path.
- **No seat runs these under `HAKF_LIVE=1`.** Overnight, the harness logic is tested offline through
  `tests/unit/test_live_connectors.py` with fixtures.

## 1. The Confidence Mandate

**Score: 9/10.** It reuses the v0.2.0 harness pattern and slices 5, 6, 8 and 10. Held back: live API
shape drift, which is exactly what L1/L2 exist to catch (a mismatch is a replan, mission R-301).

## Mini-requirements

1. **`hakf.live.connectors`:** `live_preconditions(root, config) -> list[str]` returns named failures:
   `HAKF_ROOT` inside the repository (`inside_repo`); each configured `token_env`/`app_token_env`
   unset (named, never printed); `[slack]`/`[github]` extras missing; `git` absent.
   `scan_for_secrets` gains an `extra_env_names` argument, and the harness passes every configured
   token env name (R325).
2. **`tests/live/test_slack_live.py`** (`@pytest.mark.live`): asserts `live_preconditions` is empty
   (fail otherwise); reads `slack_inbox` to show that the synthetic thread's events arrived by push;
   runs one backfill and asserts nothing new is enqueued; curates with mock scorer and judges; writes
   `slack_bundle.json`, `tombstones.json` (the deleted reply's tombstone and flag ids) and
   `quarantine.json` (counts).
3. **`tests/live/test_github_live.py`:** the same preconditions; ingests the test repo through
   `github_git` and `github_api`; curates with mocks; writes `github_bundle.json`.
4. **Outputs (§5.4):** `tests/candidate_outputs/v0.3.0/<run_id>/run.json` with connector ids,
   channel and repo ids, counts and `hakf_version`; never a token, never message text outside the
   bundle files. After writing, `scan_for_secrets` runs over the run dir and fails the test on a hit
   (comparing in memory, printing nothing of the value).
   The run dir never holds a copy of `queue/state/` or a file containing the instance HMAC key's
   bytes (R340); the post-run check asserts both, comparing in memory and printing nothing of the key.
5. **L3 record:** a helper `record_bench(run_dir, bench_json_path)` copies the `--under-ingest`
   record into `bench_packet_ingest.json`, with the v0.2.0 packet p95 beside it.
6. **Offline tests** (`tests/unit/test_live_connectors.py`): each precondition failure; the extended
   secret scan catches a planted value under a freely named env var; the output layout and `run.json`
   fields with fixture connectors; `git check-ignore -q tests/candidate_outputs/x` still succeeds.

## 3. Implementation Plan (Task List)

- [ ] Task 1: failing offline tests for requirements 1, 4, 5.
- [ ] Task 2: `live/connectors.py` and the `scan_for_secrets` extension.
- [ ] Task 3: the two live test files (skipped offline; check that they skip without `HAKF_LIVE`).
  Run the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** run anything under `HAKF_LIVE=1`, or read a token value.
- **DO NOT** read `tests/candidate_outputs/`.
- **DO NOT** write message text into `run.json`, `tombstones.json` or `quarantine.json`.
- **DO NOT** let a live test skip on a missing input under `HAKF_LIVE=1`.

## Proof contract

- [ ] Preconditions fail with named reasons, never a value (tests).
- [ ] The secret scan covers configured token names (test).
- [ ] Output layout and `run.json` fields match §5.4 (test).
- [ ] Live tests skip without `HAKF_LIVE=1` in the plain run.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.3.0/SPEC.md` §3 TJ-run steps, §5.0 R325, §5.4
- `src/hakf/live/outputs.py:30-47`, `missions/release-0.2.0/slices/09-live-harness/SPEC.md`

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slices 5, 6, 8 and 10, and slice 13 (R342: purge's ledger scrub lands before any live run). Slice 12's runbook carries the commands.
