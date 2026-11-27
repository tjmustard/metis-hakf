---
mission: OPR.0.3.0
name: release-0.3.0
created: "2026-11-25"
---

# Notes - release-0.3.0

Context and observations that help the mission but do not change its `SPEC.md` contract or its
`PROGRESS.md` acceptance checklist belong here. `hyper_lore.py note --mission <dir>` appends them.

## Notes

- 2026-11-25 - mission scaffolded.
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.0.1) ensure-node skipped core/models.py (owned by hakf_core_models) and architecture.yml (hakf_scaffold); hakf_connectors gained config.py and local_fs.py as exact files. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.0.2) Scanner entropy rule: the run must not start at "=" (key=VALUE), or a hex run reads as base64 and its 3.0 hex floor never applies; the run class excludes a leading "=". anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.0.3) Transport: bearer is added with Request.add_unredirected_header so urllib never forwards it on a redirect; a plain 403 is not retried (only 429, or 403 with Retry-After or X-RateLimit-Remaining: 0); a Retry-After wait is not capped at 60 s, only the exponential schedule is. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.0.3) ensure-node --from-spec skips the glob tests/fixtures/connectors/**; set on hakf_connectors with --files (comma-separated, full list plus the glob). src/hakf/connectors/** already owned the new src files. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.0.4) slack-sdk 3.48.0 (MIT), gidgethub 6.0.1 (Apache-2.0 AND MIT), uritemplate 4.2.0 (BSD-3-Clause OR Apache-2.0) locked; gidgethub wheel ships licenses/LICENSE (Apache-2.0) and licenses/Third-Party-Notices.md (MIT text for code from actions/toolkit), both in RECORD; httpx2 (not httpx) was already locked. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.0.5) FixtureTransport names files from the URL path and params only, so a Link next-page URL is split into path plus params before it is requested; the same split lets _next refuse any host or path but api.github.com and the endpoint itself, so the bearer cannot be sent elsewhere. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.0.5) bench.py copytree()s a whole instance root including queue/state, so a bench copy would hold a copy of instance_hmac.key; R338 says never copied into snapshots or candidate outputs, so slice 09/11 should exclude it there. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.0.5) git 2.53 marks a partial clone with remote.<n>.promisor only (no extensions.partialClone), so detection checks both keys; GIT_NO_LAZY_FETCH=1 is the second layer. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.0.6) slack_messages gains a thread_ts column beyond §5.4: deletion inference needs each message's thread, and (channel, ts) alone cannot give it. A tombstone key is "<thread source id>#<ts>". The worker passes a test-only fault hook to Stage A so processed_at and the chunks commit atomically. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.0.6) Slack drain: a delete must never share fate with its group thread read; permanent codes (thread_not_found, not_in_channel...) close intents unread, auth codes keep them pending, other errors retry max_read_attempts then close. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.0.7) SRT parser walks lines (no whitespace-spanning regex) so hostile input stays linear; a block with no text counts as malformed; speaker is a bounded Name: prefix. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.0.8) The watch lock lives at queue/state/.watch.lock (WATCH_LOCK_RELPATH in cli.py), beside connector_state.sqlite, not a bare state/ dir; slice 9 purge must flock that path. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.0.8) A read-only sqlite open of the WAL state file creates -shm/-wal side files; scan-secrets and quarantine list use mode=ro (not immutable=1, which would miss un-checkpointed WAL rows). anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.0.9) purge: node ids in the plan, journal and tombstone are always shown as node:<domain>:redacted-<keyed sha8>, not only on a scanner hit; a canary in a title reaches the id, so only always-redact keeps it out of the plan (RT-305). anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.0.9) purge: the journal holds keyed hashes only (node, chunk and source keys), so a resume matches files by keyed id and never needs the target in clear; the flag ids to drop are fixed when the journal is written. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.0.9) purge: a crash between a snapshot's two renames leaves that revision out of _revisions(), so step 2 takes its revision list from the journal as well as the directory, or the retention count breaks. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.0.9) purge: the plan creates the instance key on first use (R338) because target_sha256 is keyed and apply must recompute the same sha; a plan on a fresh instance writes exactly that one file. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.0.9) purge: hakf compile leaves graph/.compiled/hypergraph.json, a copy of the pre-purge graph with node ids in it; step 1 refreshes it when it exists. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.0.9) A promote prunes the oldest snapshot (retention 3), so purge cannot tell that bundle held a target; its trust-ledger HistoryRow.reason (free text) is not scrubbed. Pre-existing limit, not fixed in round 2. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.0.10) bench --out is now cwd-relative (R334): any test or script passing a relative --out with --root writes into the cwd; tests/unit/test_cli.py clobbered benchmarks/baseline-v0.2.0.json until it passed an absolute path. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.0.13) Unattributable-row set is fixed at plan time (journal bundle_ids_retained, union of all manifests minus removed) so a resume agrees; rows without a bundle_id carry only fixed text ("human edit by <actor>"), so none are scrubbed. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.0.11) Under HAKF_LIVE=1 a module-level live mark lifts the socket guard for every test in the file, so the github_git leg (local clone) is marked live_offline per test and only the github_api test carries live. anchors: none
- 2026-11-25 [errata] (agent:desk-scribe, mission close) Mission §5 gates the tag on "Secret scan clean over every L1-L3 output", but L3's `bench_packet_ingest.json` (timings only) is not covered by the automatic post-run scan. The lead ruled this acceptable as documented in the README (a manual check); SPEC not edited. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.0.12) No CLI path writes bench_packet_ingest.json beside run.json: live.connectors.record_bench is tested but unwired, so the README tells TJ to point bench packet --out at that filename inside the run directory. anchors: none
- 2026-11-27 [field-note] (agent:hyper-execute, slice OPR.0.3.0.14) A pty child needs TIOCSCTTY before os.open(/dev/tty, O_NOCTTY) works, including the CLI end-to-end child. ensure-node skipped tests/conftest.py and README.md (hakf_scaffold) and added tests/unit/test_purge_tty.py and the mission NOTES.md to hakf_store. anchors: none

## Slice 14

**TJ's decision** (advisor row `qitem-20261127194853-8eb7d69dff16683a`): "A: fix in v0.3.0
(Recommended)".

**Root cause (D30-0001).** `tty_confirm` opened `/dev/tty` with text-mode `r+`. That builds a
`BufferedRandom`, which needs a seekable stream; a tty is not, so `io.UnsupportedOperation` (an
`OSError`) was raised and `except OSError` turned it into `NotInteractive`. Every real `--apply`
refused. The tests replaced the confirmer or patched `builtins.open`.

**Layout chosen (RT-1402).** getpass's actual code: `os.open(O_RDWR | O_NOCTTY)`, one owning
`io.FileIO(fd, "w+")` and one `io.TextIOWrapper` over it, with no buffered layer to seek. Both are
closed explicitly on every path; when an exception is in flight a close-time `OSError` is suppressed so
it cannot replace that exception. The prompt is flushed before the read.

**Exception map (req 4).** Only the open failure is `NotInteractive`. After the open, `OSError` from a
write or read (`EIO`, `BrokenPipeError`), `UnicodeDecodeError` and `KeyboardInterrupt` propagate; EOF
is an empty answer (`False`). The CLI's `_run` does not map them, so the user sees the exception and
exit 1: surfaced, not hidden. The confirmer still runs before every lock and write.

**Old code on a real pty.** Case `right` against `e847776`'s `purge.py`:
`AssertionError: assert {'exc': 'NotInteractive'} == {'ok': True}` (proof `14-guard.md`).

**End to end (req 9): added,** `test_the_cli_applies_a_purge_confirmed_on_a_real_terminal`. Its child
runs the `TIOCSCTTY` line before `from hakf.cli import app; app()`, because the open uses `O_NOCTTY`
and a new session has no controlling terminal otherwise. Stripping the harness variables is test-only:
R328 is a stated limit, not proof of a human (README "Stated limits").

**TJ's command (req 10, proof `14-binary.md`),** from the worktree:
`uv run --frozen --extra slack --extra github hakf purge source "$SOURCE_ID" --root "$ROOT" --apply
--plan-sha "$PLAN_SHA"`.

**Merge forward** into v0.3.1 and v0.3.2 is the lead's next step and out of scope.

## Lore capture

- replans: 6
- stories: STORY-0010, STORY-0011, STORY-0012, STORY-0013, STORY-0014, STORY-0018

STORY-0018 (the slice 14 replan) is proposed on feature/hakf-v0.3.2, because lore ids are minted per branch and the v0.3.0 branch's next STORY id (0015) is taken on v0.3.1. It reaches main with v0.3.2.
