## Context
v0.3.2 adds judge record/replay cassettes (mission OPR.0.3.2). The Draft's tamper check recomputed the id from the stored inputs only, so an edited outcome replayed as truth (RT-3201); path normalisation covered only `local_fs:` ids (RT-3204); scanner false positives were deterministic, so "one re-record" never cleared them (RT-3203).

## Decision
- TJ's R2 promotion writes `tests/fixtures/cassettes/MANIFEST.json` with each file's sha256, the promoting run id, the record git sha and a golden-inputs digest; replay verifies every digest and counts a mismatch, missing or extra file as `invalid` (fail closed). Every load also requires file name == stored id == recomputed id and outcome judge/model == the wrapper's.
- After normalising, any write whose text holds the instance root, the repo path, the home dir, the temp dir, `/(home|Users)/<name>/` or `pytest-of-` is refused; the Tier A committed-cassette test applies the same check. Normalising is by name; refusal is broad.
- The offline golden record in slice 05 runs the exact pre-write secret scan on the exact bytes and asserts zero hits, so a false positive is found before any spend.
- Threat model: accidental edits and unreviewed commits, not a hostile writer (an HMAC key would have to live in the repo or every seat's env).

## Consequences
Outcome edits are caught; host paths cannot reach a commit; recording cannot be blocked by a scanner hit discovered only at TJ's spend. Key scope is DspyJudge-shaped judges; v0.3.4 must extend it before the seat judge records (R32-07).
