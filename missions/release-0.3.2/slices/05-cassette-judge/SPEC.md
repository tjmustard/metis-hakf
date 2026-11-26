---
id: OPR.0.3.2.5
slice: 05-cassette-judge
mission: release-0.3.2
status: active
stage: wip
verified: "2026-11-26 against scaffold (hyper_scope slice create)"
created: "2026-11-26"
intent: "Add CassetteJudge at the frozen Judge protocol that replays by default, fails closed on a miss or a tampered file, refuses secret or host-path writes, keys on what DspyJudge sends with paths normalised, and proves an offline golden record-then-replay with zero misses, inner calls and scanner hits."
depends_on: [OPR.0.3.2.4]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: hakf_evals
parent: null
hacf_touches: [evals/cassette.py, tests/conftest.py, tests/unit/test_cassette.py, tests/integration/test_cassette_golden_offline.py, missions/release-0.3.2/NOTES.md]
hacf_oracle: [[nice, "-n", "10", env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: CassetteJudge record/replay (offline)

## Intent

Add `evals/cassette.py`: a `CassetteJudge` at the frozen `Judge` protocol that replays by default, fails
closed on a miss or any tampered, renamed or manifest-mismatched file, refuses any write holding a secret
or a host path, keys on exactly what `DspyJudge` sends with paths normalised, and proves offline that a
recorded golden shadow replay replays with zero misses, zero inner calls and zero scanner hits.

Context the builder needs:
- **Authority:** TJ Q1 A, Q2 A (mission §2.1); §5.0 R32-01, R32-03..R32-08, R32-10, R32-19; §5.1 D-1..D-3;
  §5.4 contract; US-334..US-339; H6 (`test_protocols_frozen.py` unchanged).
- **Ledger:** `hakf_evals`; adds `evals/cassette.py`, `tests/unit/test_cassette.py`,
  `tests/integration/test_cassette_golden_offline.py`; `tests/conftest.py` (owned by `hakf_scaffold`) gains
  only the env unset (R32-08). Imports, not changes, `hakf_gates_judge`, `hakf_connectors` (scanner),
  `hakf_live` (`hakf.live.outputs.scan_for_secrets`).
- **Offline test command:** `nice -n 10 env UV_OFFLINE=1 uv run --frozen pytest -q tests/unit/test_cassette.py
  tests/integration/test_cassette_golden_offline.py tests/unit/test_protocols_frozen.py`. Budget: ≤ 15 s wall
  alone (R32-24).

## 1. The Confidence Mandate

**Score: 9/10.** The protocol fit was checked by the red team (D-1 holds) and every integrity check is
specified. Held back: run-variant fields beyond `local_fs:` ids that the two-root test may find; each is
added to `normalise` by name, and the broad host-path refusal catches what normalising misses.

## Mini-requirements

1. **Protocol (D-1, R32-19).** `CassetteJudge(judge_id, model, prompt_id, cassette_dir, *, inner=None,
   mode=None, root=None)`; `judge_id`/`model` are instance attributes; `isinstance(cj, Judge)` (test);
   `inner` is `Callable[[], Judge]`, called only on a record-mode miss. A miss returns
   `JudgeError(kind="other", detail="cassette_miss:<id>")`.
2. **Mode (US-334, US-335, R32-08).** `mode` or `HAKF_CASSETTE_MODE`, read once; unset → `replay`; `""` or
   unknown → `CassetteConfigError`; `record` without `HAKF_LIVE=1`, without `root`, or with a `cassette_dir`
   not resolving under `tests/candidate_outputs/` (or under `tests/fixtures/`) → `CassetteConfigError`.
   Tests use a `tmp_path` dir by patching the allowed base, never by writing under the repo.
   `tests/conftest.py` unsets `HAKF_CASSETTE_MODE`, `HAKF_CASSETTE_PRIOR_RUN`, `HAKF_CASSETTE_STRICT`.
3. **Key (D-2, R32-06, R32-07).** `cassette_id` over canonical JSON of `{cassette_schema: 1, judge_id,
   model, prompt_id, candidate, parent, findings}`; `findings` built with the same functions `DspyJudge`
   uses; `normalise` replaces the resolved instance-root prefix in `local_fs:` ids with `local_fs:<root>`.
   `dspy_prompt_id(persona)` derives `prompt_id` from `PERSONA_INSTRUCTIONS[persona]`, the signature field
   names/descriptions, `JUDGE_PROVIDER_PREFIX` and `max_tokens`, importable without dspy. A Tier A test
   patches `hakf.gates.judge_dspy._import_dspy` with a fake module, captures `_predict`'s kwargs and asserts
   they equal the wrapper's pre-normalisation inputs. Key scope is DspyJudge-shaped judges (README says
   v0.3.4 extends it).
4. **Write path (D-3, R32-03..05, R32-10).** File `<dir>/<judge_slug>/<cassette_id>.json` (§5.0 R32-10
   slug); only `JudgeVerdict` outcomes; serialise to a `tempfile.mkdtemp` (0700) staging dir outside the
   repo; refuse (`refused_host_path`) if the text holds `str(root)`, the repo path, `Path.home()`,
   `tempfile.gettempdir()`, or matches `/(home|Users)/[^/"]+/` or `pytest-of-`; refuse (`refused_secret`) on
   any `scanner.scan` hit or `scan_for_secrets(staging, env)` hit, with the instance HMAC key value added to
   the scanned values when `<root>/queue/state/instance_hmac.key` exists; then `os.replace`. A refusal
   records `{cassette_id, pattern_id|reason}` only and still returns the verdict. Field names avoid scanner
   keywords before hash-like values.
5. **Load path (US-338, R32-01).** A loaded file is `invalid` (counted, fail closed) unless: file name ==
   stored `cassette_id` == recomputed id from stored `inputs`; `cassette_schema == 1`; `outcome` validates
   as `JudgeVerdict` with `judge_id`/`model` equal to the wrapper's; and, when `<dir>/MANIFEST.json` exists,
   the file's sha256 equals its manifest entry (a missing or extra file is also `invalid`). Replay returns
   the verdict as recorded and never charges the meter.
6. **Manifest CLI (R32-01, R32-09).** `python -m evals.cassette manifest <dir> --run-id <id>` writes
   `MANIFEST.json` (§5.0 R32-01 shape, `golden_inputs_digest` from `golden_inputs_digest(...)`); tested on
   `tmp_path` only. It is TJ's R2 tool; no seat runs it on `tests/fixtures/`.
7. **Unit tests** (`tests/unit/test_cassette.py`): every rule in 1-6, including an outcome edit
   (`REJECT`→`CONFIDENT_ACCEPT`) caught by the manifest, a renamed file, a `judge_id` mismatch, a planted
   home path refused, a planted `sk-ant-` value refused, replay never calling a factory that raises.
8. **Offline golden proof (US-337, US-339, R32-03).** `tests/integration/test_cassette_golden_offline.py`:
   record the golden shadow replay (the ~30 calls of `tests/live/replay.py`'s steps) with `MockJudge`
   inners in two different `tmp_path` roots (record allowed by patching the base and `HAKF_LIVE` via
   `monkeypatch`, never via the shell); the two id sets are identical; zero `refused_*`; zero scanner hits
   on every staged text (the same check as the write path, asserted, not just counted); then replay with
   inners whose factory raises, socket guard on: zero misses, zero invalid, zero inner calls; the
   ensemble's outcomes equal the recording's.
9. **Committed-cassette scan.** A Tier A test walks `tests/fixtures/cassettes/` (empty now) and applies the
   secret and host-path checks to every `*.json`; with no files it passes and says so.

## 3. Implementation Plan (Task List)

- [ ] Task 1: protocol, mode and errors (req 1, 2).
- [ ] Task 2: key, normalise, `dspy_prompt_id`, fake-dspy test (req 3).
- [ ] Task 3: write path with staging, scans, refusal (req 4).
- [ ] Task 4: load path and manifest (req 5, 6); unit tests (req 7).
- [ ] Task 5: offline golden two-root record-then-replay (req 8); committed scan (req 9).
- [ ] Task 6: run the slice command (≤ 15 s) and the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** import dspy or construct a `DspyJudge` on any offline path (the fake module test excepted).
- **DO NOT** change `Judge`, `JudgeError`, `JudgeVerdict`, `tests/unit/protocols_v0.1.0.json` or anything
  under `src/`.
- **DO NOT** write anything under `tests/fixtures/` or `tests/candidate_outputs/` from a test; `tmp_path` only.
- **DO NOT** store headers, request objects, env values, raw provider responses or host paths.
- **DO NOT** read `ANTHROPIC_API_KEY` or any key; **DO NOT** open a socket.

## Proof contract

- [ ] `isinstance(CassetteJudge(...), Judge)`; `test_protocols_frozen.py` passes unchanged.
- [ ] Replay default; miss → `JudgeError(kind="other")` counted; bad modes and record outside live refused.
- [ ] Fake-dspy test: key inputs equal what `DspyJudge` sends; `prompt_id` derived.
- [ ] Tamper: outcome edit (manifest), rename, judge mismatch, schema → `invalid` (tests).
- [ ] Host path and secret writes refused, verdict still returned (tests).
- [ ] Offline golden: identical id sets across two roots, zero scanner hits, zero misses, zero inner calls.
- [ ] `git diff <base> -- src/ uv.lock` is empty; the oracle exits 0.

## Source material

- `missions/release-0.3.2/SPEC.md` §5.0, §5.1, §5.4; US-334..US-339
- `src/hakf/gates/{judge,judge_dspy}.py`, `src/hakf/connectors/{local_fs,scanner,keyed}.py`,
  `src/hakf/live/outputs.py`, `evals/reports.py` (base-dir rule), `tests/live/replay.py`, `tests/conftest.py`,
  `tests/unit/test_protocols_frozen.py`

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 04 (serial order and the gate's headroom, R32-24); no code dependency on the mutator.
