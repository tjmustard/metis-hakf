---
id: OPR.0.3.0
mission: release-0.3.0
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope mission create)"
created: "2026-11-25"
intent: "Build HAKF (Metis) v0.3.0: Slack (Socket Mode push plus polling backfill, slack-sdk in [slack]) and GitHub (local git plus the API via gidgethub in [github]) connectors, a Stage A secret scanner, a human-only purge with tombstones, the connector domain key and an ingest-load packet bench, all testable offline against synthetic fixtures, with one TJ-granted lock-change slice and TJ-run live steps whose outputs land in tests/candidate_outputs/v0.3.0/."
depends_on: []
hacf_schema: 1
hacf_type: SuperPRD
hacf_status: compiled
node_id: null
lore_refs: [ADR-0004, ADR-0006, ADR-0007, ADR-0008, ADR-0011, ADR-0012]
hacf_source: {draft: spec/active/Draft_PRD.md}
---

# SuperPRD: HAKF (Metis) v0.3.0 — Live Engineering Loop: GitHub and Slack (Stage 1)

## Intent

Build HAKF (Metis) v0.3.0: Slack (Socket Mode push into a durable inbox, plus Web API polling backfill)
and GitHub (local `git` plus the REST API through `gidgethub.sansio`) connectors, a secret scanner at
the connector parse step and at Stage A, a journalled, resumable, human-only purge, the connector
`domain` key and an ingest-load packet bench. Everything is testable offline against synthetic
fixtures. One TJ-granted slice changes the lock. TJ-run live steps L0-L4 write their outputs to
`tests/candidate_outputs/v0.3.0/<run_id>/`.

- **Base:** `22c3b71`, the tip of v0.2.0 (mission `release-0.2.0`: 11 of 11 slices audited, mission
  closed). **Branch:** `feature/hakf-v0.3.0`. Only the lead pushes.
- **v0.2.0 is not tagged.** Its tag waits on TJ's T0-T5 in the worktree `~/PROJECTS/hakf-v0.2.0-live`
  (branch `feature/hakf-v0.2.0`). No v0.3.0 seat touches that worktree or that branch.
- **Inputs:** the Draft PRD (spec-architect) and the RedTeam report (spec-red-team: 36 Draft findings,
  6 plan findings). Copies are at `~/.hacf/metis-hakf-hacf/drafts/release-0.3.0/`. §5.0 disposes of
  every finding. Where §5.0 and the Draft disagree, §5.0 wins.

## 1. Introduction & Goals

### Problem
v0.1.0 and v0.2.0 ingest only local files (`local_fs`: Markdown, text, VTT). The plan's Stage 1 goal is
a live engineering loop: Slack threads and GitHub commits, issues and PRs become auditable staging
bundles. The code at `22c3b71` has these gaps:
1. **No live connector.** `SourceConnector` (`src/hakf/connectors/base.py`) has one implementation.
   `hakf triage`/`curate` call `_ingest` (`cli.py:365`), which builds `LocalFsConnector` only.
2. **No `domain` on chunks.** `RootConfig` (`connectors/config.py:12`) has no `domain`, so
   `synth.py:263` falls back to `DEFAULT_DOMAIN = "general"`.
3. **Nothing checks content for secrets.** `local_fs` denies paths (`DENY_PATTERNS`), not content. A
   token in a message would reach `work_items.payload`, a node and a snapshot.
4. **Nothing can remove content once ingested** (RT-M03). Snapshots are immutable, flags and
   resolutions append-only (ADR-0006), and `processed_chunks` skips a chunk for good.
5. **The packet bench cannot measure ingestion load,** and `bench packet --out` hard-codes
   `baseline_for: "v0.2.0"` (`cli.py:547`) and resolves a relative `--out` under `--root`.

### Solution overview (v0.3.0)
- **Overnight slices** (§3): no credentials, no TJ, plain `pytest` offline with the socket guard on.
  Exactly one slice, `04-connector-deps-lock`, uses the network, under TJ's one-time grant.
- **TJ-run steps L0-L4** in TJ's environment, with TJ's tokens, a TJ-chosen test channel and test
  repository. Outputs go to `tests/candidate_outputs/v0.3.0/<run_id>/`; TJ alone reviews them.
- **The 0.3.0 version bump is not a slice** (R311). It is the lead's release step before the tag,
  as v0.2.0's was, so no build slice waits on TJ.

### Audience
- **TJ:** Canon Steward, the only operator of the live run and the only actor who runs `hakf purge`.
- **The build seats:** every slice is testable offline.

## 2. Confidence Mandate

**Score: 9/10.** TJ answered v0.3.0 Q1-Q6 (§2.1), and resolve settled every red-team finding from the
artifacts except RT-306's trust counters, which TJ answered (A, §2.1). Held back from 10: the wheel
facts for `slack-sdk` and `gidgethub` (licences, transitive tree, `gidgethub.sansio` importing no HTTP
library, the built-in Socket Mode client being stdlib-only) are verified only in slice 4, under the
grant. A failure there triggers the fallback in §3.

- **Settled from the code** (read at `22c3b71` by the architect, the red team and resolve): the
  connector ABC and state store, Stage A, chunk dispatch by path suffix (`chunking.py:140-147`), the
  store layout (`.snapshots/<rev>`, a pointer file, `DEFAULT_RETAIN = 3`, `MIN_RETAIN = 2`), `_etag`
  (`git_markdown.py:102`, not in the H6 snapshot), `_cleanup_leftovers` (`.tmp-*` only), the flag and
  resolution appenders (`O_APPEND` + `flock`), the trust ledger models (`gates/trust.py:33-63`).
- **Lore:** every lore node is PROPOSED (`origin: agent`), so none binds. This mission follows
  ADR-0004, ADR-0006, ADR-0007, ADR-0008, ADR-0011 and ADR-0012 as context, and proposes amendments
  to ADR-0006 and ADR-0007 (§5.0 R301, R328).

### 2.1 Decisions log (TJ, binding)
Question row `qitem-20261125155823-93f4b087acdc0afc`; answers row
`qitem-20261125161515-f11c4daeb00bdf13`, relayed by `advisor-lead@kernel`.

| # | TJ's answer (quoted) |
|---|---|
| Q1 C, Q2 B, Q3 B | "Q1 C + Q2 B + Q3 B (NOT the recommendations): add slack-sdk (MIT) as a [slack] extra for Socket Mode push (xapp- app token, long-running process; Web API polling with the 72 h lookback stays as backfill), and gidgethub (Apache-2.0) as a [github] extra. Use one slice-scoped, one-time network grant under the R201 A rules: verify the licences from the actual wheels (yours are from memory), uv lock, the licence test must pass, new entries are marked 'pending TJ review', and stop with no lock change if anything fails. Check gidgethub's transitive tree too. Tokens come only from TJ's env; never read or print them." |
| Q4 A | "Q4 A: purge removes every citing node with all its versions, edges, bundles, flags, resolutions and chunk rows. Dry-run plan, confirmed by sha." |
| Q5 A | "Q5 A: rewrite every retained snapshot; the retention count is kept." |
| Q6 A | "Q6 A: a paired p95 test on TJ's machine in one session; the v0.2.0 baseline is recorded for reference." |
| RT-306 A | Asked by resolve in row `qitem-20261125163121-36acf401f8a3c4b4`; TJ's answer, row `qitem-20261125164727-bad39595f5477bf9` (relayed by `advisor-lead@kernel`): "RT-306 A (the recommendation). Leave the trust counters and the HITL/HOTL state as they are, and raise one advisory, non-blocking purge_affected_template flag per affected template (template id plus the count of removed bundles, no content)." |
| D30-0001 A | Asked after TJ's manual purge test (Change Log 2026-11-27); TJ's answer, row `qitem-20261127194853-8eb7d69dff16683a`: "A: fix in v0.3.0 (Recommended)": a replan slice on feature/hakf-v0.3.0 through the full sequence (light red team, resolve, execute, audit); getpass's pattern (O_RDWR | O_NOCTTY, separate read and write wrappers) with a narrowed except; a real-pty test; then a merge forward into v0.3.1 and v0.3.2; the v0.3.0 tag waits on TJ's purge re-run on a fresh scratch copy. Slice 14 (R345) |

Earlier decisions still bind: v0.1.0 Q1-Q8, v0.2.0 Q1-Q7, R201 A (its grant was one-time and does not
carry over). Hard constraints: offline CI by default; tokens only from the environment, never read
from a file, printed or logged; H6 (`tests/unit/test_protocols_frozen.py`); the licence rules.

Architect's decisions within the answers (kept): gidgethub only through `gidgethub.sansio` over
HAKF's synchronous transport; Socket Mode through slack-sdk's built-in client
(`slack_sdk.socket_mode.builtin`); polling backfill on the stdlib transport, so it works without
`[slack]`; tombstones never purge; the live steps use mock NLI and judges by default.

## 3. Scope

### In scope: overnight slices (execution order)
Plain offline command for every slice: `UV_OFFLINE=1 uv run --frozen pytest -q`, plus
`uv run --frozen ruff check .` and `uv run --frozen ruff format --check .`. From slice 4 on, also the
**extras run**: `UV_OFFLINE=1 UV_PROJECT_ENVIRONMENT=.venv-extras uv run --frozen --extra slack
--extra github pytest -q -m extras` (R310).

| # | Slice | Node | What |
|---|---|---|---|
| 1 | `01-domain-key` | `hakf_connectors` | `domain` on `RootConfig`, validated as one id segment; Stage A copies it into work-item meta; default `general`, so no id changes (US-301) |
| 2 | `02-secret-scanner` | `hakf_connectors` | The pure scanner (pattern table v1, §5.4; R307, R323), the Stage A quarantine and flag (R321, R322), the no-leak harness (US-302..304) |
| 3 | `03-connector-transport` | `hakf_connectors` | `HttpTransport` with an `auth: Secret` argument (R309), `UrllibTransport`, `FixtureTransport`, backoff, `read_token`/`Secret`, redaction, `ConnectorError` carrying ids only (R308) |
| 4 | `04-connector-deps-lock` | `hakf_scaffold` | **The only networked slice** (TJ, Q1 C). Verify the `slack-sdk` and `gidgethub` wheels and gidgethub's transitive tree, add `[slack]`/`[github]`, `uv lock` (additions only, R335), allowlist entries pending TJ review, fill the uv cache and prove an offline scratch sync (R310), the `extras` marker, `.venv-extras/` ignored, `EXTRAS` in the licence test (R320). Any failure: full revert, no lock change |
| 5 | `05-github-connector` | `hakf_connectors` | `github_git` (subprocess, env allowlist, no external programs; R317, R319) and `github_api` (issues, PRs, issue and PR review comments through `gidgethub.sansio`; R318), source-type chunk dispatch (R315), import test (R320) |
| 6 | `06-slack-connector` | `hakf_connectors` | The pure `SlackEventHandler`, the durable `slack_inbox` and its worker (R314), the polling backfill with thread tracking and safe deletion inference (R313), edits, tombstones, `slack_messages` dedup, `slack_sdk` log levels (R308) |
| 7 | `07-transcript-srt` | `hakf_connectors` | An in-house `chunk_srt` beside `chunk_vtt`; `.srt` in `local_fs`'s default include |
| 8 | `08-ingest-surface` | `hakf_surface` | `hakf ingest [--connector <id>]`, `_ingest` over every configured connector, `hakf watch slack` (watch lock, signals), `hakf quarantine list`, `hakf scan-secrets` |
| 9 | `09-purge` | `hakf_store` | Human-only, journalled, resumable `hakf purge node|source` (R301-R306, R316, R321, R327-R329, R331, R332); trust left unchanged with an advisory flag per template (TJ, RT-306 A) |
| 10 | `10-bench-ingest` | `hakf_surface` | `bench packet --under-ingest` with a defined load and ABAB blocks (R333), `--baseline-for` (R311), relative `--out` against the working directory (R334), `benchmarks/baseline-v0.3.0.json` (R312) |
| 10b | `13-purge-ledger-scrub` | `hakf_store` | Runs after slice 10, before 11 (order 95): purge scrubs unattributable trust-ledger reasons and discloses the count (R342); `hakf compile` takes the store lock and refuses during a purge (R343) |
| 11 | `11-live-connectors` | `hakf_live` | The TJ-run live harness for L1-L3: outputs, the instance-outside-repo guard, fail-not-skip, the post-run scan over the configured token names (R325, R326) |
| 12 | `12-docs` | `hakf_scaffold` | README (connectors, Slack app and PAT setup, scanner, quarantine, purge and its stated limits), the L0-L4 runbook, CHANGELOG. No version bump (R311) |
| 12b | `14-purge-tty-confirm` | `hakf_store` | Replan (D30-0001, R345): `tty_confirm` opens `/dev/tty` with `os.open(O_RDWR | O_NOCTTY)` and separate read and write wrappers; only the open failure is `NotInteractive`; real-pty tests; README purge note. Touches `src/hakf/store/purge.py` (`tty_confirm` only, plus `import io`), `tests/conftest.py` (the `/dev/tty` guard), `tests/unit/test_purge.py`, `tests/unit/test_purge_tty.py`, `README.md`, `missions/release-0.3.0/NOTES.md`. The merge forward is the lead's step (R346) |

**Fallback if slice 4 stops with no lock change** (a licence, transitive or import fact fails): the
lead decides between a replan and a stop. The designed replan: slice 5's API half uses a stdlib REST
client over the same transport (the Q2 A design), and slice 6 ships polling only; Socket Mode goes
back to TJ as a question. Slices 1-3 and 7 are unaffected.

### TJ-run steps (no seat runs or promotes these)
Every output goes to `tests/candidate_outputs/v0.3.0/<run_id>/`. The runbook (slice 12) carries the
exact commands. The live instance root must be outside the repository (slice 11's guard).

| Step | What | Gates |
|---|---|---|
| **L0** | TJ creates a Slack app for one **test** channel: Socket Mode on; an app-level token (`xapp-`, scope `connections:write`); event subscriptions `message.channels` (plus `message.groups` only for a private channel); a bot token with read scopes only (`channels:history`, `channels:read`, plus `groups:history` only if private). TJ **invites the bot to the test channel** (MP-306). TJ creates a read-only fine-grained GitHub PAT for one **test** repository and clones it locally. Tokens go in env vars whose names the instance config holds; no seat sees the values | v0.3.0 tag (setup for L1-L3) |
| **L1** | Live Slack: TJ starts `hakf watch slack`, posts a known synthetic thread (a decision plus replies; one reply edited, one deleted), stops the watcher, then runs `HAKF_LIVE=1 … pytest tests/live/test_slack_live.py`. It checks that the events arrived by push (`slack_inbox`), that a backfill finds nothing new, curates with mock NLI and judges, and records the bundle, the tombstone and its flag | v0.3.0 tag |
| **L2** | Live GitHub: a known synthetic commit and one issue with a comment in the test repository; `HAKF_LIVE=1 … pytest tests/live/test_github_live.py` ingests both (local `git` and the API) and records the bundle | v0.3.0 tag |
| **L3** | `hakf bench packet --under-ingest --load instance` against the live instance (the load runs `hakf ingest` over the configured connectors each loop, so it does not depend on the watcher; MP-306); writes `bench_packet_ingest.json` with the v0.2.0 baseline beside it | v0.3.0 tag |
| **L4** | TJ reviews the outputs: both bundles auditable (each node's provenance resolves to a Slack ts or a commit sha), the quarantine record empty or explained, the post-run secret scan clean, `p95_ingest ≤ 1.10 × p95_idle`. TJ records the run id and result in the plan's Change Log and promotes the baseline if wanted | v0.3.0 tag |

**What closes what:**
- **Mission close:** slices 1-14 audited. No TJ-run step and no v0.2.0 event gates the mission close.
- **The v0.3.0 tag** waits for: (1) the v0.2.0 tag (TJ's T0-T5, then the v0.2.0 release commit);
  (2) the lead's merge-forward of `feature/hakf-v0.2.0` into `feature/hakf-v0.3.0` (§5.3); (3) L0-L4;
  (4) the lead's 0.3.0 release step (§5.3); (5) TJ's manual purge re-run passes (D30-0001, R345, R346):
  - **at** slice 14's audited commit on `feature/hakf-v0.3.0` (the sha goes in the Change Log line);
  - **with** `uv run --frozen --extra slack --extra github hakf` from the worktree (or `.venv-extras/bin/hakf`
    after a `uv sync --frozen --extra slack --extra github` at that sha), the command slice 14 verified on
    a pty (`proof/14-binary.md`);
  - **in** TJ's own terminal, outside any seat, tmux pane or Claude Code session (no `OPENRIG_SESSION_NAME`,
    `CLAUDECODE` or `CLAUDE_CODE_ENTRYPOINT`, or R328 refuses first);
  - **on** a fresh `cp -a` copy of a scratch instance outside the repository: `hakf purge … ` (plan), then
    `--apply --plan-sha <sha>`, typing the first 12 hex characters;
  - **passing when** the exit is 0, the `purge … done` line prints, and a second plan shows the target gone;
  - **recorded** as one Change Log line with the sha and the result.
  The lead holds it. The lead also merges OPR.0.3.0.14 forward into v0.3.1 and v0.3.2 and scopes their
  `src/` gates (RT-1406, R346); that is not a slice.

### Out of scope (v0.3.0), each in a named version
- **v0.4.0:** the purge layering clean-up (R344); docling documents; multi-paragraph chunks; the model-backed `NodeSynthesizer` (TJ, v0.2.0
  Q7 A); a real `Embedder`; drive connectors; the general external-instance guard; authenticated
  scopes (RT-M01); **GitHub comment-deletion tombstones** (R318: the API has no deletion feed).
- **v0.5.0:** routing-threshold retuning; ONNX and GPU NLI.
- **v0.7.0:** signing ratification and purge records; a network-served MCP; an HMAC-keyed form of the
  purge and quarantine hashes (R329).
- **v0.8.0 gate:** TJ's review of the allowlist entries pending review (TJ, v0.2.0 Q5 B), now including
  slice 4's.
- **Not adopted:** `webvtt-py`, `pysrt`, `markdown-it-py` as the chunker, `dlt`, `PyGithub`, any async
  HTTP or websocket client, a `hakf quarantine allow` verb (R322).
- **Never:** rewriting git history of an instance the operator committed (purge names the paths and
  says so); deleting the original source (a Slack message, a commit, a file).

## 4. User Stories (Atomic)

The Draft's US-301..US-326 stand, amended where §5.0 says so. US-321 (version 0.3.0) moves to the
lead's release step (R311). US-327..US-334 are new.

| ID | User Story | Acceptance Criteria | P | Slice |
|---|---|---|---|---|
| US-301 | Domain on ids | `domain: chem` on a `local_fs` root, Slack channel or GitHub repo yields `node:chem:…`. No `domain` yields `node:general:…`, so the golden slice and both committed baselines are byte-identical. A `domain` not matching `^[a-z0-9][a-z0-9-]*$` fails config load | P0 | 1, 5, 6 |
| US-302 | A secret never passes Stage A | A chunk whose text, `section_path`, `path`, `source_id` or any string meta value matches a pattern (§5.4) is not enqueued: no `work_items` row, no `processed_chunks` row, no flag text, no log line holding it. A `quarantined_chunks` row records `{chunk_hash, connector_id, source_id_sha256, section_path_sha256, pattern_id, scanner_version, ts}` | P0 | 2 |
| US-303 | The match is never written | One synthetic token per `pattern_id` (assembled at run time from fragments), through Stage A **and** each connector's parse path (malformed fixtures included; R308), with `caplog` at DEBUG on the root, `slack_sdk`, `urllib3` and `http.client` loggers: no byte sequence of the token appears in `caplog`, `flags.jsonl`, the SQLite file and its `-wal` (after a checkpoint), the staging dir, stdout/stderr or any raised exception's `str`/`repr` | P0 | 2, 3, 5, 6 |
| US-304 | Quarantine visible to the steward | One `secret_quarantined` flag per source, with a deterministic flag id (as `ratification_missing` does, `stage_a.py:66-70`), detail = `pattern_id` and counts only. `hakf quarantine list` prints counts by connector and `pattern_id`, never text | P1 | 2, 8 |
| US-305 | GitHub commits from local git | `github_git` on a temp repo built in the test yields one envelope per commit after the cursor sha (`source_id: github:<owner>/<repo>@<sha>`); a second ingest yields nothing new; a cursor that is not an ancestor, or a missing object, rescans `rescan_days` and logs it; a shallow clone fails with a named reason (R319) | P0 | 5 |
| US-306 | GitHub issues, PRs and comments from the API | Through `gidgethub.sansio` and `FixtureTransport`: issues and PRs (`/issues?state=all&since=`), issue comments (`/issues/comments?since=`), PR review comments (`/pulls/comments?since=`), each one paginated call by `Link` (R318); an edited comment yields a new chunk; a 304 yields nothing; 403/429 with `Retry-After` backs off (fake clock) and resumes | P0 | 5 |
| US-307 | A Slack thread ingested | Root plus replies form one envelope per thread (`source_id: slack:<team_id>/<channel>/<thread_ts>`); `chunk_slack` gives one chunk per message, `section_path: msg <ts>` (R315); bot, join and system subtypes skipped; the cursor advances to the newest ts | P0 | 6 |
| US-308 | Slack edits and deletions | An edited message (any reply, not only the last) yields a new chunk; an explicit `message_deleted`, or a message absent from a **complete** window read, yields one `source_tombstones` row and one `source_tombstoned` flag whose `node_refs` are the current citing nodes. Inferred deletions above `max_inferred_deletions` (default 5) in one run raise one `suspicious_mass_deletion` flag and no tombstones (R313) | P0 | 6 |
| US-309 | Live ACL fails closed | A Slack channel or GitHub repo entry with no `acl_scopes` fails config load; scopes come only from config (R14) | P0 | 5, 6 |
| US-310 | No token in any output | `Secret` `repr`/`str` is `***`; the raw value is read only inside `UrllibTransport` and at the one `SocketModeClient(app_token=…)` construction; `create_headers` is called without a token (R309); a planted env token is absent from every log, exception, fixture-transport call and output | P0 | 3, 5, 6 |
| US-311 | No network in plain pytest | Every new test passes under the plain command with the socket guard on; the stdlib transport is tested against a fake opener | P0 | all |
| US-312 | Purge is a plan first | Without `--apply`: prints the plan (§5.4) and `plan_sha256`, writes nothing; node ids pass through the scanner and hits print redacted (R305) | P0 | 9 |
| US-313 | Purge is human-only and exact | `--apply --plan-sha <sha>` needs a `human:*` actor, no agent-harness env (R328), a `/dev/tty` confirmer, the first 12 hex of the plan sha typed back, and an equal recomputed plan, or a matching journal (R301); any mismatch refuses with nothing written | P0 | 9 |
| US-314 | Purge removes the content everywhere | A canary planted through `local_fs` and promoted over 3 revisions: after purge, a byte search of the whole instance root finds it nowhere outside the original source file, and `hakf validate` passes | P0 | 9 |
| US-315 | Auditable tombstone | One line in `queue/purges.jsonl`: `{purge_id, kind, target_sha256, actor, ts, reason, plan_sha256, counts, revision_before, revision_after, bundle_ids_removed}`; no target id or content in clear; a reason over 200 characters or matching a pattern is refused (R331) | P0 | 9 |
| US-316 | Purged content does not come back | Re-ingesting the unchanged source enqueues nothing (`purged_chunks`); a changed source is admitted for its new chunks only; `approve` refuses a bundle id in `purged_bundles` (R316, R327) | P0 | 9 |
| US-317 | Purge is crash-safe | Fault injection at each named point (§5.4) then a rerun of the same `--apply --plan-sha` resumes from the journal and ends byte-equal to an uninterrupted run; every writer refuses while a journal exists; a concurrent reader sees one consistent revision | P0 | 9 |
| US-318 | Packet p95 under ingestion | `bench packet --under-ingest` runs ABAB idle and load blocks against a second-process load (R333) and writes both distributions and `ratio_p95`. Overnight it records; the gate is checked at L3 | P1 | 10 |
| US-319 | Bench follow-ups | `baseline_for` from `--baseline-for` (default `v` + `hakf.__version__`) and a `hakf_version` field; relative `--out` against the working directory; `baseline-v0.1.0.json` sha256-pinned; `baseline-v0.2.0.json` unchanged in the diff (R312) | P1 | 10 |
| US-320 | SRT transcripts | `chunk_srt` splits per cue with `section_path: cue <start>-<end>`, merging consecutive cues of one `Name:` speaker like `chunk_vtt`; malformed blocks are skipped and counted | P2 | 7 |
| US-322 | H6 holds | `tests/unit/test_protocols_frozen.py` passes unchanged | P0 | all |
| US-323 | Live run lands outside the repo | Under `HAKF_LIVE=1` the harness fails (not skips) when `HAKF_ROOT` resolves inside the repository or a configured token env var is unset (named, value never printed) | P0 | 11 |
| US-324 | The lock change is exact | After slice 4 `uv.lock` only **adds** packages (`slack-sdk`, `gidgethub`, new transitive packages) plus the `hakf` entry's new extras; no existing package's version changes (R335). Each new package has an allowlist entry whose SPDX comes from the wheel (`evidence` names the file), `reviewed_by = "agent:build-execute (pending TJ review)"`. On failure `git diff` shows no change to `pyproject.toml`, `uv.lock` or the allowlist | P0 | 4 |
| US-325 | Socket Mode push | `SlackEventHandler.handle(envelope)` is pure: event → intent or nothing. Intents (ids only) go to `slack_inbox`, then the envelope is acked; the worker fetches and commits. Other channels, bot messages and subtypes such as `channel_join` are ignored but acked. A reconnect triggers one backfill; one message seen both ways is enqueued once | P0 | 6 |
| US-326 | `hakf watch slack` is safe long-running | Refuses without `[slack]` (`MissingExtra`) or the app-token env var (named only); holds the watch lock; a kill loses nothing acked (the inbox persists); SIGINT/SIGTERM close the socket and exit 0 | P0 | 8 |
| US-327 | No external programs from `git` | The child env holds only the allowlist (R317), never a `token_env` variable; `git` runs with `--no-ext-diff --no-textconv -c core.fsmonitor=false -c core.hooksPath=/dev/null`; never `shell=True` or a networked verb | P0 | 5 |
| US-328 | Extras imports stay sync | In a subprocess, importing `hakf.connectors.github` and `hakf.connectors.slack_socket` loads none of `aiohttp`, `httpx`, `tornado`, `websockets`, `websocket`, `gidgethub.aiohttp`, `gidgethub.httpx`, `gidgethub.tornado`; none of those is in `uv.lock` (R320) | P0 | 4, 5, 6 |
| US-329 | Scanner is bounded | Every pattern has a bounded quantifier; a 40 KB adversarial message scans in under 0.5 s; a field over 1 MiB is quarantined as `oversize` without scanning (R323) | P1 | 2 |
| US-330 | Placeholders never trip the scanner | The scanner over `README.md`, `CHANGELOG.md`, `examples/**` and the golden slice finds nothing (R324) | P1 | 2, 12 |
| US-331 | Every writer refuses during a purge | While `queue/purge-pending/*.json` exists: curate, approve, discard, promote, auto-promote, bootstrap, Stage A commit, ingest, watch, the MCP `flag` tool and `flag dismiss` refuse with `PurgeInProgress(<purge_id>)` (R301, R302) | P0 | 9 |
| US-332 | No flag lost to a purge rewrite | A concurrent `append_flag` racing a purge's `flags.jsonl` rewrite loses no line (inode re-check, R302) | P0 | 9 |
| US-333 | Older snapshots are filtered, not recompiled | A rewritten older snapshot keeps its revision number and `canon_sha256`; its `hypergraph.json` is filtered deterministically and equals a compile of the filtered files when the canon is unchanged; its ETag changes (R304, R332) | P0 | 9 |
| US-334 | Docs state purge's limits | README and `hakf purge --help` say: the TTY confirmer is not proof of a human; the hashes are pseudonymous; HAKF cannot reach copies outside the instance root | P1 | 9, 12 |

## 5. Technical Specifications

### 5.0 Trade-off log (resolve; every red-team finding)
"Accept" means the red team's recommendation is adopted as written in the RedTeam report (copy at
`~/.hacf/metis-hakf-hacf/drafts/release-0.3.0/RedTeam_Report.md`), refined by the text here. R-ids
mirror RT-ids. Slices cite R-ids.

| R | Finding (sev) | Decision |
|---|---|---|
| R301 | RT-301 (Crit) a crashed purge cannot resume | Accept the **purge journal**. After the plan is recomputed and found equal to `--plan-sha`, and while every lock (R302) is held, purge writes `queue/purge-pending/<purge_id>.json` (`purge_id` = the first 16 hex of `plan_sha256`) with the plan, `plan_sha256`, `revision_before`, `bundle_ids_removed`, the per-snapshot state and one done-marker per step; ids and hashes only, written tmp + fsync + rename. A rerun with the same `--plan-sha` and a journal for it **resumes** from the journal without recomputing the plan (the human gate still applies). Any purge with a different sha refuses while a journal exists. Each step checks its own postcondition and is idempotent. Order: journal → new revision → older snapshots → bundles → JSONL rewrites → SQLite transaction → SQLite scrub → tombstone → journal removed. The fault matrix adds "after journal, before new revision". ADR-0006 gets a PROPOSED amendment: append-only except a human purge, journalled in `purges.jsonl` |
| R302 | RT-302 (High) lock order misses writers | Accept. One documented order: curate lock (`graph/.staging/.curate.lock`) → store lock (`graph/.lock`) → `flags.jsonl` flock → `resolutions.jsonl` flock → `discarded.jsonl` flock → state store `BEGIN IMMEDIATE` (briefly, to publish the journal; §5.4). Purge holds the file locks for its whole run. Every writer checks for a journal **after** taking its own lock (`assert_no_purge_pending(root)`, one helper). JSONL rewrites are tmp + fsync + rename under the held flock; every appender (`append_flag`, `append_resolution`, the discard append) re-checks after `flock` that `fstat(fd).st_ino == stat(path).st_ino` and reopens on a mismatch. The curator wraps `stage_bundle` in the curate lock and checks the journal and the denylists under it |
| R303 | RT-303 (High) VACUUM inside a transaction | Accept. Step "SQLite transaction": one `BEGIN IMMEDIATE` that deletes the target's `work_items` and `processed_chunks` rows and inserts `purged_chunks`, `purged_sources` and `purged_bundles`, then commits. Step "SQLite scrub", outside any transaction: `PRAGMA secure_delete=ON`, `VACUUM`, `PRAGMA wal_checkpoint(TRUNCATE)`; postcondition `busy == 0` and a zero-length `-wal`, else the step fails loudly, unmarked, and a rerun retries. Purge refuses to start while `hakf watch slack` holds its watch lock (`state/.watch.lock`). State-store writers set `busy_timeout = 30000`. Stage A checks the journal and the denylists **inside** its `commit_chunks` transaction |
| R304 | RT-304 (High) readers race the rewrite; same ETag | Accept, adapted. Older snapshots keep their revision number (so `_revisions()` and the retention count hold, Q5 A) and are replaced by rename: build `.snapshots/.purge-tmp-<purge_id>-<rev>`, rename `<rev>` → `.purge-trash-<purge_id>-<rev>`, rename tmp → `<rev>`, remove the trash. `read()` re-reads the manifest bytes after reading and retries from the pointer (at most 3 times) if they changed, so a concurrent reader sees one consistent view (test). The rewritten manifest gains `purge_ids`; `_etag` folds sorted `purge_ids` in when present and is unchanged otherwise, so existing ETags do not churn |
| R305 | RT-305 (High) ids leak content | Accept. The plan, the refusal messages and the tombstone pass every node id through the scanner; a hit prints `node:<domain>:redacted-<sha8>`. The target may be given as `--target-file <path>` (kept out of shell history). The human types back the first 12 hex of `plan_sha256`, not the target id. A test plants a canary in a node title and asserts it is absent from the plan, the tombstone, the journal and every refusal |
| R306 | RT-306 (High) trust ledger, shared edges, manifests | **Shared edges:** a hyperedge with any purged endpoint is removed whole (Q4 A over-removes); the plan lists the unrelated endpoint ids (`edge_unrelated_nodes`). **Manifests:** each rewritten manifest drops the removed `bundle_ids` and recomputes `files`. **Ledger text:** every `HistoryRow.reason` whose `bundle_id` is removed becomes `purged:<purge_id>`, in every snapshot's `trust_ledger.json`; the plan counts `ledger_history_rows`. **Trust counters and HITL/HOTL state: TJ, RT-306 A** (row `qitem-20261125164727-bad39595f5477bf9`): left unchanged; one advisory, non-blocking `purge_affected_template` flag per affected template (template id and removed-bundle count, no `node_refs`, no content), written by purge through its held `flags.jsonl` lock |
| R307 | RT-307 (High) false negatives; hex rule never fires | Accept. Table v1 in §5.4 widened to the red team's shapes; per-alphabet entropy (hex ≥ 3.0 over ≥ 32 chars, base64 ≥ 4.3 over ≥ 32 chars) near a key-like word; a keyword-free PEM-body rule; one positive and one near-miss negative test per `pattern_id` |
| R308 | RT-308 (High) leaks before the scanner | Accept. Every pydantic model a connector builds from remote data sets `hide_input_in_errors=True`. Connector exceptions (`ConnectorError`) carry ids, paths and HTTP status only. Each connector scans in its parse step too (scan early, quarantine in Stage A). HAKF sets the `slack_sdk`, `urllib3` and `http.client` loggers to WARNING whenever a connector or the watcher runs, and never enables `http.client` debug output. US-303 covers the parse path |
| R309 | RT-309 (High) gidgethub takes the raw token | Accept. `HttpTransport.request(method, url, *, headers, params, auth: Secret | None)`. `create_headers(requester)` is called without a token; only `UrllibTransport` adds `Authorization: Bearer <unwrapped>`. Request and response `repr` redact. `FixtureTransport` asserts it never sees an `Authorization` header and records `auth` only as `***`. The Socket Mode `wss://` URL is never logged (R308 log levels; a test) |
| R310 | RT-310 (High) extras run not offline; mutates `.venv` | Accept. Slice 4, under the grant, runs `uv sync --frozen --extra slack --extra github` into a scratch `UV_PROJECT_ENVIRONMENT` to fill the uv cache, then proves a second scratch sync with `UV_OFFLINE=1` succeeds (the exit criterion). The extras run uses `UV_PROJECT_ENVIRONMENT=.venv-extras` (git-ignored); the repo `.venv` never gets the extras. Plain-run tests simulate an absent extra with `sys.modules[name] = None`. `extras`-marked tests skip in the plain run when the real package is absent and **fail** when `-m extras` is selected and it is absent |
| R311 | RT-311 (High) version gate; slice 10's stamp | **The 0.3.0 bump leaves the build slices** (the lead's preference, v0.2.0's pattern). After L4 and the merge-forward, the lead's release step (a scribe release commit before the tag) sets `0.3.0` in `pyproject.toml` and `src/hakf/__init__.py`, runs `uv lock --offline` for the `hakf` self-entry, and checks `hakf version` (US-321 moves there). Slice 12 is docs only, so nothing in the mission waits on TJ. **Slice 10's stamp:** `bench packet` gains `--baseline-for` (default `"v" + hakf.__version__`), and the record gains `hakf_version` (the package version measured); slice 10 commits `benchmarks/baseline-v0.3.0.json` with `--baseline-for v0.3.0`, so it is honest before the bump |
| R312 | RT-312 (Med) sha pin collides with T5 | Accept: pin only `baseline-v0.1.0.json` by sha256. `baseline-v0.2.0.json` is checked by `git diff --exit-code 22c3b71 -- benchmarks/baseline-v0.2.0.json` in slice 10's proof, not by a committed pin, so T5 may legitimately change it after the merge-forward |
| R313 | RT-313 (High) backfill gaps; false tombstones | Accept. A `slack_threads(channel, thread_ts, latest_reply, reply_count, last_activity, last_fetched)` table. Backfill re-fetches `conversations.replies` for every thread whose parent is in the window **or** whose `last_activity` (from history, push or a previous fetch) is within the lag window, so non-last reply edits and deletes and new replies on old threads seen by push are covered. A deletion is inferred only from a complete, fully paginated, error-free read of that thread or window, or from `message_deleted`. More than `max_inferred_deletions` (default 5) per run raises one `suspicious_mass_deletion` flag instead. Limit, stated in the README: in polling-only operation, a new reply on a thread older than the lag window that push never saw is missed |
| R314 | RT-314 (Med) "pure" handler; 3 s ack | Accept. `SlackEventHandler.handle` is a pure function from envelope to intent (`new`, `edit`, `delete`, or none) carrying ids only (`channel`, `ts`, `thread_ts`, `kind`). The socket callback inserts the intent into `slack_inbox` (content-free) and then acks. A worker drains the inbox: it fetches the thread through `conversations.replies` (bot token, stdlib transport), scans, and commits through Stage A per thread batch. Nothing acked is lost on a kill |
| R315 | RT-315 (Med) chunk dispatch by suffix | Accept. `chunk_envelope(envelope)` dispatches on `source_type` (`slack` → `chunk_slack`, `github` → `chunk_github`) before the existing suffix dispatch, which is unchanged; a test pins existing `local_fs` chunk hashes. Slack envelope text is canonical JSON lines, one `{ts, user, text}` per message sorted by ts; a chunk's text is the message text |
| R316 | RT-316 (Med) source-keyed denylist too wide | Accept. Stage A's gate is `purged_chunks` (chunk hashes, which already include `source_id` and `section_path`), so an unchanged source enqueues nothing, a cleaned file's new chunks are admitted, and a purged Slack thread's later replies are admitted. `purged_sources` is kept as a record only. No re-admit verb is needed |
| R317 | RT-317 (Med) `git` env and repo programs | Accept as written (env allowlist `PATH`, `HOME`, `LANG`, `GIT_TERMINAL_PROMPT=0`, `GIT_CONFIG_NOSYSTEM=1`; the four flags; a test that no `token_env` variable reaches the child) |
| R318 | RT-318 (Med) comment deletions; PR review comments; N+1 | Accept. One paginated `/repos/{o}/{r}/issues/comments?since=` and one `/repos/{o}/{r}/pulls/comments?since=`. GitHub comment-deletion tombstones move to v0.4.0 (stated); D-306 applies to Slack in v0.3.0 |
| R319 | RT-319 (Low) rewrite window undefined | Accept: `rescan_days` on the repo entry (default 30); `git merge-base --is-ancestor`; a missing cursor object rescans; a shallow clone fails with a named reason |
| R320 | RT-320 (Med) "sansio only" unenforced | Accept as written: the subprocess import test (slices 5, 6), the lock test and `EXTRAS += ["slack", "github"]` in `tests/unit/test_licences.py` (slice 4), and slice 4 runs the `gidgethub.sansio` import check on the lowest and highest Python available offline (`uv python list --only-installed`), recording which |
| R321 | RT-321 (Med) "not its hash either" vs tables | Carve-out stated in §6: a hash of the match alone is forbidden; a sha256 over a chunk (its text with `source_id` and `section_path`) or over a whole message is allowed, because it is not a practical oracle for the match. Docs call these hashes pseudonymous (R329) |
| R322 | RT-322 (Med) "allow rule" does not exist | No allow verb in v0.3.0 (one that admits a real secret is worse than a false positive). A quarantined chunk is never processed, so each ingest re-scans it; re-admission is a scanner-table change with a `scanner_version` bump. R-302's text is corrected. The flag id is deterministic per source |
| R323 | RT-323 (Low) scanner unbounded | Accept: bounded quantifiers (upper bound 512) in every pattern; a 40 KB adversarial-input timing test; fields over 1 MiB quarantined as `oversize` unscanned; diffs scanned per file |
| R324 | RT-324 (Low) README placeholders match | Accept: placeholders are `<xoxb token>` style; US-330's test scans the docs |
| R325 | RT-325 (Med) post-run scan misses free env names | Accept: the live harness adds every configured `token_env`/`app_token_env` name to `scan_for_secrets`; the runbook targets live files by path, never `tests/live/` whole (it reaches pypi.org) |
| R326 | RT-326 (Low) stale numbering | Fixed (the guard is slice 11 and reuses `live/outputs.py:inside_repo`) |
| R327 | RT-327 (Med) debris, retention, bundle ids, whole bundles | Accept. `_cleanup_leftovers` removes `.purge-tmp-*`/`.purge-trash-*` only when no journal exists; with a journal, the resume finishes them (restoring `<rev>` from tmp, so the retention count holds). `purged_bundles(bundle_id PK, purge_id)` and the journal record removed bundle ids; `approve` refuses them. Bundles holding the target and unrelated nodes are deleted whole; the plan lists those unrelated node ids (`bundle_unrelated_nodes`) |
| R328 | RT-328 (Med) a TTY is not a human | Accept. `--apply` refuses when `OPENRIG_SESSION_NAME`, `CLAUDECODE` or `CLAUDE_CODE_ENTRYPOINT` is set; the confirmation is read from `/dev/tty`, not stdin; the README and `--help` say the TTY confirmer is not proof of a human. ADR-0007 gets a PROPOSED amendment |
| R329 | RT-329 (Low) unsalted hashes | Accept: docs call them pseudonymous; an HMAC form is a v0.7.0 item |
| R331 | RT-331 (Low) reason may restate content | Accept: `--reason` ≤ 200 characters, scanned, with a warning in `--help` |
| R332 | RT-332 (High) recompiling with today's canon | Accept: older snapshots are **never recompiled**. Their `hypergraph.json` is filtered deterministically (purged nodes, removed edges and every entry derived only from them) and their `canon_sha256` kept. Revision N+1 is built by the normal promote path under the current canon. A test proves the filter equals a compile of the filtered files under an unchanged canon. If the compiled form cannot be filtered exactly, the builder halts for a replan |
| R333 | RT-333 (Med) ingest load undefined | Accept. Load per loop: `--load fixture` (default) ingests fresh synthetic sources through `FixtureTransport` and `local_fs`, curates with mock scorer and judges, stages a bundle, and promotes every 5th loop on its temp instance; `--load instance` (L3) runs `hakf ingest` over the configured connectors, curates and stages, and never promotes. Measurement: ABAB, 4 idle and 4 load blocks, 20 warm-up and 200 timed packets per block (flags), both distributions recorded |
| R334 | RT-334 (Low) `--out` behaviour change | Accept: CHANGELOG and README call it out. The v0.2.0 runbook is unaffected (TJ runs it in the v0.2.0 worktree with v0.2.0 code) |
| R335 | RT-335 (Med) "resolutions unchanged" undefined | Accept: `uv lock` with no upgrade flag; the diff may only add `[[package]]` entries and the `hakf` entry's new extras; any existing version change means revert and stop |
| R336 | RT-336 (Low) US order and priorities | Fixed in §4 |
| R337 | RT-337 (Med) merge-forward conflicts | Accept. The lead owns the merge-forward (§5.3): `uv.lock` is never merged textually (take this branch's `pyproject.toml` with v0.2.0's version line, then `uv lock --offline`); README and CHANGELOG keep both versions' sections. If the v0.2.0 tag exists before slice 4 runs, the lead may merge forward first |
| R338 | Replan from the OPR.0.3.0.2 audit (row `qitem-20261125170753-38cbc562`, spec-level note; lead's row `qitem-20261125170824-2b0a95b33e05e005`): slice 02's Req 2 stores `quarantined_chunks.source_id_sha256`/`section_path_sha256` as plain sha256, and Req 3 derives the flag id from `source_id_sha256`. When the source id or section path **is** the secret (for example a URL with credentials as a Slack or GitHub source id), each is a plain hash of the matched text, a confirmation oracle (reproduced in all 21 source-id cases). The code follows the spec; the spec was wrong | Resolve decision from the artifacts; no TJ question (it tightens the no-hash rule, it does not relax it). **Every identity hash HAKF stores about quarantined or purged content becomes a keyed hash:** `keyed_sha256(root, value) = HMAC-SHA256(instance key, value)` hex, with a per-instance random 32-byte key at `queue/state/instance_hmac.key` (created with `os.urandom` on first use, mode 0600, never logged, printed, copied into snapshots or candidate outputs). Applied **uniformly, not only when a field matched**, so a row never reveals which field held the secret. Covered: `quarantined_chunks.chunk_hash`, `source_id_sha256`, `section_path_sha256` (column names kept, documented as keyed); the `secret_quarantined` flag id (`keyed_sha256(source_id + scanner_version)[:16]`); slice 09's `target_sha256`, `purged_sources`, `purged_chunks` (Stage A compares the keyed form of a chunk's hash) and the tombstone. This supersedes R329's v0.7.0 deferral for these fields and tightens R321: a plain sha256 over a chunk with context stays allowed only for content that passed the scanner (`processed_chunks`, `slack_messages`). **Fail closed:** if the key is missing while any `purged_*` or `quarantined_chunks` row exists, Stage A and purge refuse with `MissingInstanceKey` (a lost key would silently re-admit purged content). **Migration:** v0.3.0 is pre-live and only test instances hold rows; on first open after the change, a `state_meta` marker `keyed_hash=1` is absent, so `quarantined_chunks` rows are deleted (each ingest re-scans a quarantined chunk, R322, so they are re-derived keyed) and the marker set; an old-format `secret_quarantined` flag already in a dev instance's `flags.jsonl` is not rewritten (stated; recreate dev instances). Placed in **slice 05** (unfinished, not in flight, edits Stage A, lands before L1/L2 and slice 11; slice 03 is in flight) and **slice 09** (purge's fields). Slice 02 stays audited and unchanged. **Amendment** (lead's row `qitem-20261125171017-c2d245f1854abd21`): `git check-ignore` did not cover `examples/reaction-screening/queue/state/instance_hmac.key`, and `examples/reaction-screening/queue/` is tracked. Slice 05 adds `**/queue/state/` to `.gitignore` (checked at resolve: `git ls-files` lists nothing under any `queue/state/`, so nothing tracked is hidden; it also keeps the content-bearing `connector_state.sqlite` out of git) with a `git check-ignore` test, and the key is never committed, logged or snapshotted. Commit trailer `HACF-Replan-Of: OPR.0.3.0.2` |
| R339 | Replan OPR.0.3.0.3 (audit row `qitem-20261125171547-9d59fc25`, deviations 2 and 9; lead's row `qitem-20261125171611-cbd0904087342644`): D-301 said "honour `Retry-After`" with no cap, so a hostile finite value (99999999 s, or an HTTP-date in year 9999) sleeps for years, up to 4 times; separately, slice 06's Socket Mode `.reveal()` site must be reconciled with slice 03's single-unwrap test | Resolve decision (the artifacts settle it). **`MAX_RETRY_AFTER_S = 300`**: five times the 60 s exponential cap, longer than Slack's and GitHub's documented rate-limit windows usually ask, short enough that one stalled request costs at most 4 × 300 s. A larger finite value raises `ConnectorError` (id and path only) at once, without sleeping; the cursor does not move, so the next run resumes. Zero, negative or past-date values sleep 0 s; non-finite or unparseable values keep the exponential fallback. Slice 03 is recompiled in place (unfinished, audit_failed). Slice 06 gains one line: when it adds the `SocketModeClient` `.reveal()` site, it updates `test_only_the_urllib_transport_unwraps_a_secret` to allow exactly that site. Commit trailer `HACF-Replan-Of: OPR.0.3.0.3` |
| R340 | Replan from the OPR.0.3.0.5 build (mission NOTES.md; lead's row `qitem-20261125174305-20a022110c3b1177`): `bench.py:128` copytrees a whole instance root, so a bench copy carries `queue/state/instance_hmac.key`, against R338 (the key is never copied) | Resolve decision (the artifacts settle it). Checked at resolve: `bench.py:128` is the only whole-instance copy in `src/`; `git_markdown.py:392, 476` copy snapshot files under `graph/` and `instance.py:68, 74` copy packaged canon and rig data, none of which holds the key. **Every instance copy excludes all of `queue/state/`**, not only the key: a copy keeping quarantine rows without the key would trip R338's fail-closed `MissingInstanceKey`, and no copy needs connector state. One helper `copy_instance` in `bench.py`, used by the seed copy and slice 10's `--load fixture` instance, with tests and a grep guard. Placed in **slice 10** (unfinished, not in flight). Slice 11 adds a post-run check that the run dir holds no `queue/state/` and no file containing the key's bytes. Slice 05 (in audit) is unchanged. Commit trailer `HACF-Replan-Of: OPR.0.3.0.5` |
| R341 | Replan OPR.0.3.0.9 (audit row `qitem-20261125190523-6ff1159f`, deviation 5, probe P2; lead's row `qitem-20261125190547-97751c67c4d9571c`): a node purge deleted and denylisted every chunk of every source the node cites and wrote `purged_sources`, so an unrelated node's chunks and a pending unrelated work item were destroyed, unchanged unrelated content could never be re-ingested, and the plan did not disclose it. That restores the source-keyed denylist R316 rejected | Resolve decision; no TJ question: Q4 A defines a **source** purge, slice 09's text for a node purge says only "that node", and R316 already chose chunk-level scope. **A node purge removes only the chunk rows the node was built from**: `work_items` whose payload `(source_id, section_path)` matches one of the node's provenance entries (narrowed by `quote_snippet` when a pair matches several chunks, wider set kept if narrowing empties it), and the `processed_chunks` rows joined to them by `chunk_hash`. Their keyed hashes go to `purged_chunks`; **no `purged_sources` row**. Everything else of the cited sources stays. The plan gains `chunk_unrelated` for both kinds (0 for a source purge). **No schema change** (`processed_chunks` lacks `section_path`; `work_items` payloads carry it; a processed row without a work item holds no text and is kept). A source purge is unchanged. Slice 09 is recompiled in place (requirement 12; `audit_failed` kept). Commit trailer `HACF-Replan-Of: OPR.0.3.0.9` |
| R342 | Replan OPR.0.3.0.9 (audit row `qitem-20261125193113-6ff84907`, deviation 4, probe P6; lead's row `qitem-20261125193136-2d0ae3a44086d8ce`): once retention prunes the snapshot that proved a bundle held a target (the normal case, more promotes than `retain_snapshots`), purge's reason scrub cannot find that bundle, so its `HistoryRow.reason` (which can quote content) survives in every retained `trust_ledger.json`, for source and node purges; US-314's intent fails | Resolve decision; the lead agrees. **Option (a): scrub every unattributable row.** During a purge, a `HistoryRow` whose `bundle_id` is removed **or listed in no retained manifest** gets `reason = purged:<purge_id>`, in N+1 and every rewritten snapshot. Over-scrubs old approval reasons, content-free, no new state; disclosed as the plan count `ledger_rows_unattributable` and in the printed limits. Counters and HITL/HOTL state unchanged (RT-306 A). Rejected: (b) a durable bundle→node index (new persistent state to secure and migrate); (c) documenting only (not acceptable before live ingest). Placed in **new slice 13** (`13-purge-ledger-scrub`, order 95, after 10, before 11); slice 11 now depends on it. Slice 09 stays audited. Commit trailer `HACF-Replan-Of: OPR.0.3.0.9` |
| R343 | Same audit, deviation 5: `hakf compile` takes no lock, so a compile racing purge step 1 can rewrite a pre-purge `graph/.compiled` | Accept: `hakf compile` takes the store lock and refuses with `PurgeInProgress` while a journal exists. Slice 13 |
| R344 | Same audit, layering note: `purge.py` imports `hakf.curate.discard`, `hakf.confirm` and `hakf.cli.WATCH_LOCK_RELPATH` (store→curator and store→surface back-edges the ledger refuses as a cycle) | **Deferred to v0.4.0.** No functional risk; moving lock constants and confirmer types to a lower module touches several audited slices' code for graph hygiene only. Recorded in §3 Out of scope |
| R345 | Replan OPR.0.3.0.9 (D30-0001, TJ's manual purge test, Change Log 2026-11-27; TJ's row `qitem-20261127194853-8eb7d69dff16683a`): `tty_confirm` opens `/dev/tty` with text-mode `r+`, which needs a seekable stream; a tty is not, so `io.UnsupportedOperation` (an `OSError`) is raised and `except OSError` makes it `NotInteractive`. `--apply` always refuses on a real terminal; the tests only replaced the confirmer or patched `builtins.open` | TJ, quoted: "A: fix in v0.3.0 (Recommended)": a replan slice on feature/hakf-v0.3.0 through the full sequence (light red team, resolve, execute, audit); getpass's pattern (O_RDWR | O_NOCTTY, separate read and write wrappers) with a narrowed except; a real-pty test; then a merge forward into v0.3.1 and v0.3.2; the v0.3.0 tag waits on TJ's purge re-run on a fresh scratch copy. New slice 14 (`OPR.0.3.0.14`), anchored on OPR.0.3.0.9, which wrote `tty_confirm` (`abe32de`); slice 13 changed the ledger scrub and the compile lock, not the confirmer. It depends on OPR.0.3.0.12, the last audited slice, which owns the README purge text. `os.open("/dev/tty", O_RDWR | O_NOCTTY)`; only that `OSError` is `NotInteractive`. Separate unbuffered write and read UTF-8 wrappers, no seeking, every fd closed on every path. Read or write `OSError`, `UnicodeDecodeError` and `KeyboardInterrupt` surface unchanged; EOF is an empty answer (`False`). The confirmer runs before any lock or write, so none of them changes the instance. The prompt, `compare_digest`, the 12-character rule, R328 and R303 are unchanged. The tests run a real pty child (controlling terminal, result on a separate pipe, a 10 s deadline, no sleeps): right, case-folded, wrong and EOF answers, invalid UTF-8, and no controlling terminal; the right-answer case fails on the old code. The two tests that patched `builtins.open` move to `os.open`, so none can reach the real `/dev/tty`. An end-to-end CLI run on the pty is added if deterministic. ADR-0023 binds v0.3.1 on, not v0.3.0: no exception is needed |
| R346 | Slice 14 light red team (RT-1401..RT-1409, 0 High, 6 Medium, 3 Low; copy at `~/.hacf/metis-hakf-hacf/drafts/release-0.3.0/slice14/RedTeam_Report.md`) | **RT-1401..1405 and RT-1407..1409 accepted** into slice 14. **RT-1401:** an explicit flush after the prompt, before the read; the order is in the unchanged list. **RT-1402:** the layout is getpass's actual code, one owning `io.FileIO(fd, "w+")` plus one `TextIOWrapper`, because CPython's getpass does not use two wrappers and that code is the pattern TJ named. Two wrappers are allowed only with every property kept. Nothing is left to GC: both are closed explicitly on every path, and `os.close(fd)` is called only when `FileIO` construction fails. A close-time flush error propagates only when no exception is in flight; otherwise it is suppressed and the original propagates. A masking test pins this. **RT-1403:** `import io` / `import errno` in the import block are allowed by the hunk check. **RT-1404:** the `/dev/tty` guard is in `tests/conftest.py`, autouse and suite-wide, pinned by a test that expects its `AssertionError`. **RT-1405:** the parent closes the slave; master `EIO` means end of output; `TIOCSCTTY` is the snippet's first line, with no `preexec_fn`; the module is skipped when `openpty()` raises; the result pipe is read after `wait(timeout)`; the `finally` closes everything. **RT-1407:** a `socketpair`, not a pipe. **RT-1408:** the child runs `from hakf.cli import app; app()`, with the env stripped of `AGENT_ENV_VARS`, `HAKF_*` and token-named vars, root under `tmp_path`, plus a NOTES line on R328. **RT-1409:** tag condition (5) names the sha, the binary (verified by the builder on a pty, `proof/14-binary.md`), TJ's own terminal, a fresh `cp -a` copy, the success checks and a Change Log line. **RT-1406 is the lead's, not the slice's** (lead row `qitem-20261127195716-6828a914`): at the merge forward, the lead adds a replan line to v0.3.1 and v0.3.2 that scopes their `src/` checks to their own slice commits, as with the R337 merges. Slice 14 records only that the merge forward is out of its scope |
| RMP | MP-301..MP-306 | Applied to `HAKF_Living_Master_Plan.md` (Change Log, 2026-11-25 resolve entry): MP-301 renumbering noted; MP-302 Done-when corrected (the mission closes on slices 1-12; the bump is a release step); MP-303 purge Done-when states the whole-root byte search; MP-304 records the diff narrowing as a decision; MP-305 notes R230/R231 is one replan; MP-306 L0 invites the bot and L3's load is defined |

(RT-330 was withdrawn by the red team: H6 holds.)

### 5.1 Architecture and trade-offs (the Draft's, amended)
- **D-301, transport behind a seam** (amended by R309): `request(method, url, *, headers, params,
  auth)`. `UrllibTransport` (TLS verification on, a timeout, `User-Agent: hakf/<version>`) is the only
  class that opens a socket. `FixtureTransport` maps `(method, path, sorted params)` to files under
  `tests/fixtures/connectors/{slack,github}/`. Backoff: `Retry-After` (seconds or HTTP-date), else
  exponential from 1 s capped at 60 s, at most 5 tries, through the injected clock and sleeper. A
  `Retry-After` above 300 s raises `ConnectorError` instead of sleeping (R339).
- **D-302, purge**: as the Draft (plan first; human only; exact; locks; new revision first; older
  snapshots; everything else; denylist and tombstone; stated limits), amended by R301-R306, R316,
  R321, R327-R329, R331, R332. Purge is a separate `Purgeable` Protocol that `GitMarkdownStore`
  implements; it is not added to the `HypergraphStore` ABC (H6). No MCP tool, `auto_promote` path or
  seat role can reach purge; a test asserts `mcp_server` exposes none.
- **D-303, the scanner**: a pure `scan(text) -> list[Hit(pattern_id, start, end)]`; `Hit` never holds
  the text. Called in each connector's parse step and in Stage A on text, `section_path`, `path`,
  `source_id` and every string meta value, before `has_chunk` and before anything is written. Applies
  to `local_fs` too.
- **D-304, GitHub**: as the Draft, amended by R317-R319. `github_api` uses `gidgethub.sansio`
  (`create_headers` without a token, `decipher_response`, `Link` paging, `RateLimit`) over the HAKF
  transport; its async clients are never imported. Cursor = max `updated_at` seen, 5-minute overlap.
- **D-305, Slack**: push → inbox → worker (R314); backfill over `slack_threads` (R313); both paths
  share `slack_messages` (`(channel, ts) → content_sha256, last_seen`), so one message is enqueued
  once. `team_id` comes from config.
- **D-306, tombstones never purge.** Slack deletions record a tombstone and a `source_tombstoned` flag
  with `node_refs`, which blocks HOTL for those templates (F1) until the steward resolves it.
- **D-307, credentials**: `read_token(name) -> Secret`; missing → `MissingCredential(name)`; never
  cached, never in a URL, never logged; no token file is read.
- **D-308, domain key**: on `RootConfig` and the Slack/GitHub entries; Stage A copies it into
  work-item meta, where `synth.py:263` reads it.
- **D-309, connector config**: `config/connectors.yaml` keeps `roots:` and gains optional
  `slack: {team_id, token_env, app_token_env, lag_window_hours: 72, max_inferred_deletions: 5,
  channels: [{id, acl_scopes, domain}]}` and `github: {token_env, repos: [{owner, repo, path?,
  acl_scopes, domain, include?, rescan_days: 30}]}`; `extra="forbid"` stays; live entries have no
  default `acl_scopes`.
- **D-310, H6 audit**: no frozen protocol changes; `GapFlag.kind` gains `secret_quarantined`,
  `source_tombstoned`, `suspicious_mass_deletion`, `purge_affected_template` (R306). No H6 finding.

### 5.2 Blast radius
- **Measured** (`hyper_ledger.py impact`, by the architect and re-checked by the red team): touches
  `hakf_connectors`, `hakf_core_models`, `hakf_scaffold`, `hakf_store`, `hakf_surface`; the radius
  covers all 16 nodes.
- **Floor:** every slice reruns the full offline suite; 616 passed, 7 skipped at `22c3b71` is the
  floor.
- **File ownership** (the audit reconciles the ledger):
  - `hakf_connectors`: `src/hakf/connectors/**` (new `http.py`, `secrets.py`, `scanner.py`,
    `github.py`, `slack.py`, `slack_socket.py`), `src/hakf/curate/stage_a.py`, `src/hakf/queue/**`,
    `tests/fixtures/connectors/**`, `tests/unit/test_{scanner,transport,github,slack,slack_socket,srt}.py`.
  - `hakf_core_models`: `src/hakf/core/models.py` (`GapFlag.kind`).
  - `hakf_scaffold`: `pyproject.toml`, `uv.lock`, `licenses/allowlist.toml`, `.gitignore`,
    `README.md`, `CHANGELOG.md`, `tests/unit/test_licences.py`, `tests/unit/test_extras_imports.py`,
    `tests/live/**`.
  - `hakf_store`: `src/hakf/store/purge.py`, `src/hakf/store/git_markdown.py`, `tests/unit/test_purge*.py`.
  - `hakf_surface`: `src/hakf/cli.py`, `src/hakf/bench.py`, `src/hakf/mcp_server.py`.
  - `hakf_golden_slice`: `benchmarks/baseline-v0.3.0.json`.
  - `hakf_live`: `src/hakf/live/**`.

### 5.3 Execution order and the lead's steps
1 → 2 → 3 → 4 → 5 → 6 → 7 → 8 → 9 → 10 → 11 → 12, one at a time. Dependencies: 2 on 1; 5 on 3, 4;
6 on 2, 3, 4; 8 on 2, 5, 6, 7; 9 on 2, 8; 10 on 3, 8; 13 on 8, 9 (runs after 10, before 11); 11 on 5, 6, 8, 10, 13; 12 on 9, 11. Slice 4 runs
early so a failed lock change triggers the fallback before any connector is built on the extras.

**The lead's steps (not slices):**
- **Merge-forward** of `feature/hakf-v0.2.0` after the v0.2.0 tag (R337): take this branch's
  `pyproject.toml` with v0.2.0's version line, run `uv lock --offline` (never a textual `uv.lock`
  merge), keep both versions' README and CHANGELOG sections, rerun the plain and extras runs.
- **Release step** after L4 (R311): a scribe release commit sets `0.3.0` in `pyproject.toml` and
  `src/hakf/__init__.py`, runs `uv lock --offline` (the `hakf` self-entry only), checks that
  `hakf version` prints `0.3.0` (US-321), and turns the CHANGELOG's unreleased heading into 0.3.0.

### 5.4 Contracts
- **Scanner table v1** (`scanner_version: 1`; `pattern_id` in brackets; every `{n,}` is bounded at
  512): Slack `xox[abeoprs]-[A-Za-z0-9-]{10,}` and `xoxe\.xox[bp]-[A-Za-z0-9-]{10,}` [`slack_token`],
  `xapp-[0-9]-[A-Za-z0-9-]{10,}` [`slack_app_token`], `https://hooks\.slack\.com/(services|workflows)/[A-Za-z0-9/_-]{20,}`
  [`slack_webhook`]; GitHub `gh[pousr]_[A-Za-z0-9]{36,}` [`github_token`], `github_pat_[A-Za-z0-9_]{22,}`
  [`github_pat`]; GitLab `glpat-[A-Za-z0-9_-]{20,}` [`gitlab_pat`]; Anthropic `sk-ant-[A-Za-z0-9_-]{20,}`
  [`anthropic_key`]; OpenAI-style `sk-(proj-|svcacct-|admin-)?[A-Za-z0-9_-]{20,}` [`sk_key`]; Stripe
  `(sk|rk)_live_[A-Za-z0-9]{20,}` [`stripe_key`]; HF `hf_[A-Za-z0-9]{30,}` [`hf_token`]; AWS
  `(AKIA|ASIA)[0-9A-Z]{16}` [`aws_access_key`]; Google `AIza[0-9A-Za-z_-]{35}` [`google_api_key`];
  npm `npm_[A-Za-z0-9]{36}` [`npm_token`]; PyPI `pypi-AgE[A-Za-z0-9_-]{50,}` [`pypi_token`]; PEM
  `-----BEGIN [A-Z ]*PRIVATE KEY( BLOCK)?-----` [`private_key`]; PEM body: 3 or more consecutive lines
  of 60-76 base64 characters [`pem_body`]; JWT `eyJ[\w-]{10,}\.eyJ[\w-]{10,}\.[\w-]{10,}` [`jwt`]; URL
  credentials `[a-z][a-z0-9+.-]{1,20}://[^\s/:@]{1,128}:[^\s/@]{1,256}@` [`url_credentials`];
  entropy [`high_entropy`]: within 20 characters after `key|token|secret|password|passwd|bearer`
  (case-insensitive), a hex run ≥ 32 chars with Shannon entropy ≥ 3.0, or a base64 run ≥ 32 chars
  with entropy ≥ 4.3; [`oversize`]: a field over 1 MiB, unscanned. A pattern change bumps
  `scanner_version`.
- **Keyed hashes (R338):** every `*_sha256`/hash column of `quarantined_chunks` and `purged_*`, the
  `secret_quarantined` flag id and the purge `target_sha256` are `HMAC-SHA256(queue/state/instance_hmac.key, value)`.
- **State store additions** (`connector_state.sqlite`, created if absent; no existing table changes):
  `quarantined_chunks(chunk_hash PK, connector_id, source_id_sha256, section_path_sha256, pattern_id,
  scanner_version, ts)`, `source_tombstones(source_id PK, connector_id, ts)`,
  `slack_messages(channel, ts, content_sha256, last_seen, PK(channel, ts))`,
  `slack_threads(channel, thread_ts, latest_reply, reply_count, last_activity, last_fetched,
  PK(channel, thread_ts))`, `slack_inbox(envelope_id PK, kind, channel, ts, thread_ts, received_at,
  processed_at)`, `purged_sources(source_id_sha256 PK, purge_id)`, `purged_chunks(chunk_hash PK,
  purge_id)`, `purged_bundles(bundle_id PK, purge_id)`.
- **Purge plan** (printed and hashed): `{kind, target_sha256, revision, nodes: [ids, redacted per
  R305], counts: {node_files, edge_files, snapshots, staged_bundles, flag_lines, resolution_lines,
  discard_lines, work_items, processed_chunks, chunk_unrelated, ledger_history_rows, ledger_rows_unattributable, manifests}, edge_unrelated_nodes,
  bundle_unrelated_nodes, bundle_ids, git_tracked_paths}`; `plan_sha256` = sha256 of its canonical
  JSON.
- **Purge journal** `queue/purge-pending/<purge_id>.json`: `{purge_id, plan, plan_sha256,
  revision_before, revision_after, bundle_ids_removed, snapshots: {<rev>: built|swapped|done},
  steps: {<step>: done}}`. **Named fault points:** after-journal, after-new-revision,
  mid-snapshot (between the two renames), after-bundles, after-jsonl, after-sqlite-tx,
  before-scrub, before-tombstone, before-journal-remove.
- **Purge tombstone:** `queue/purges.jsonl` per US-315, `flock` + one `write()` + fsync.
- **Envelopes:** Slack `source_id = path = slack:<team_id>/<channel>/<thread_ts>`, `source_type:
  slack`. GitHub `github:<owner>/<repo>@<sha>`, `github:<owner>/<repo>#<n>`,
  `github:<owner>/<repo>#<n>/c<comment_id>`, `github:<owner>/<repo>#<n>/r<review_comment_id>`,
  `source_type: github`. `sha256` = sha256 of the envelope text.
- **Live layout:** `tests/candidate_outputs/v0.3.0/<run_id>/{run.json, slack_bundle.json,
  github_bundle.json, tombstones.json, quarantine.json, bench_packet_ingest.json}`; `run.json` names
  connector ids, channel and repo ids, counts and `hakf_version`; never a token, never message text
  outside the bundle files.

### 5.5 Dependencies
- Two new optional extras (TJ, Q1 C): `[slack] = slack-sdk`, `[github] = gidgethub`, added only by
  slice 4 under its one-time grant: download into a scratch dir and the uv cache, `uv lock`, a scratch
  `uv sync` to fill the cache. The repo `.venv` is never synced over the network.
- Core unchanged. Everything else is stdlib. `git` is an external executable, not a dependency.
- Licence rules unchanged: MIT core, the allowlist test fails closed, CPU torch, no `nvidia-*`,
  `[hnx]` only for hypernetx, MPL only unmodified.

### 5.6 Licence verification
- Slice 4 verifies `slack-sdk`, `gidgethub` and every package new to the lock from the wheel's licence
  file and metadata (`evidence` names which). The licences in the Draft are recollections until then.
- Fixtures are synthetic, written from the public API docs' response shapes, with invented ids and
  text.

### 5.7 Configuration and secrets
- Tokens are TJ's, read only from the environment at run time, through `read_token`.
- No seat reads, prints or stores a token; no test needs one; no code reads a token file. The v0.2.0
  grep test extends to `xoxb-`, `xapp-`, `ghp_` and `github_pat_` literals in `src/`.
- Test tokens are assembled at run time from fragments; no full token-shaped literal is committed.

### 5.8 Offline CI
- Plain run: `UV_OFFLINE=1 uv run --frozen pytest -q`, socket guard on, no extras installed.
- Extras run (from slice 4): `UV_OFFLINE=1 UV_PROJECT_ENVIRONMENT=.venv-extras uv run --frozen
  --extra slack --extra github pytest -q -m extras`, socket guard on (R310).
- `live` tests skip without `HAKF_LIVE=1`; under it, missing inputs fail with a named reason.
- `git` must be on `PATH` for slice 5's tests; if absent they fail with a named reason.

## 6. Negative Constraints
- **DO NOT** touch the network outside slice 4. **DO NOT** add any package to `uv.lock` or
  `pyproject.toml` other than slice 4's verified `[slack]`/`[github]` packages.
- **DO NOT** bump the package version in any slice (R311; it is the lead's release step).
- **DO NOT** add `aiohttp`, `httpx`, `tornado`, `websockets` or `websocket-client`, or import
  gidgethub's async clients.
- **DO NOT** sync or install extras into the repo `.venv`; the extras run uses `.venv-extras`.
- **DO NOT** read, print, log, store or put in a URL any token or env value; never read a token file.
- **DO NOT** store a plain (unkeyed) hash of any field of quarantined or purged content; use
  `keyed_sha256` (R338).
- **DO NOT** commit, log, print or snapshot the instance key (`queue/state/instance_hmac.key`); `**/queue/state/`
  is git-ignored (R338).
- **DO NOT** copy an instance's `queue/state/` into a bench copy, snapshot or candidate output (R340).
- **DO NOT** write a scanner match anywhere (logs, flags, SQLite, staging, exceptions, test output,
  candidate outputs), nor a hash of the match alone. A sha256 over a whole chunk or message, which
  includes its context, is allowed (R321).
- **DO NOT** let any agent, MCP tool, auto-promote path or test default reach `purge --apply`.
- **DO NOT** add purge to the `HypergraphStore` ABC or change any frozen protocol (H6).
- **DO NOT** recompile an older snapshot under the current canon (R332).
- **DO NOT** run purge while a `purge-pending` journal exists, except as its resume (R301).
- **DO NOT** let a tombstone or a scanner hit purge anything automatically.
- **DO NOT** pass the process env to `git`, run a networked `git` verb, or use `shell=True` (R317).
- **DO NOT** record real Slack or GitHub content into `tests/fixtures/`.
- **DO NOT** edit `config/triage.yaml`, `benchmarks/baseline-v0.1.0.json`,
  `benchmarks/baseline-v0.2.0.json` or the plan's v0.2.0 Change Log lines.
- **DO NOT** change the Markdown, text or VTT chunkers' output.
- **DO NOT** give live connectors a default `acl_scopes`.
- **DO NOT** read `tests/candidate_outputs/` or `spec/archive/`; no seat runs L0-L4 or promotes their
  output.
- **DO NOT** add a `Co-Authored-By` trailer to any commit.

## 7. Risks & Mitigation
| ID | Risk | Mitigation |
|---|---|---|
| R-301 | Synthetic fixtures drift from the real API shapes | L1/L2 run the same code live; parsers ignore unknown fields and fail on missing required ones, with ids only in the error (R308) |
| R-302 | Scanner false positives quarantine real knowledge | The source is untouched; a later `scanner_version` re-admits it on the next ingest (R322); false negatives are the worse error |
| R-303 | Scanner false negatives let a token in | `hakf scan-secrets` finds what is there; purge removes it, with ids redacted (R305) |
| R-304 | Purge corrupts the store | Plan-sha exactness, the journal and resume (R301), one lock order (R302), rename swaps, the fault matrix, `hakf validate` after every test purge |
| R-305 | Purge over-removes under Q4 A | The plan lists every node, unrelated edge endpoint and bundle co-tenant first; the human confirms the sha |
| R-306 | Content survives outside HAKF's reach | Stated on every apply and in the README |
| R-307 | Rate limits stall ingestion | `Retry-After` backoff; cursors move only after a committed batch |
| R-308 | A rewritten branch loses the cursor | `merge-base --is-ancestor`, `rescan_days`, `processed_chunks` dedup |
| R-309 | Paired p95 is noisy | ABAB blocks, fixed warm-up and counts, both distributions recorded; L4 is TJ's judgement |
| R-310 | The merge-forward conflicts | The lead's procedure in §5.3 (R337) |
| R-311 | `git` missing on a build machine | Slice 5 tests fail with a named reason |
| R-312 | A wheel fact fails in slice 4 | No lock change; the §3 fallback; the lead decides |
| R-313 | Socket Mode drops events while disconnected | The inbox (R314) and the backfill on every reconnect (R313) |
| R-314 | A long-running watcher holds tokens | The `Secret` wrapper; read-only, single-channel tokens (L0) |
| R-315 | The stubbed plain run hides library drift | The extras run against the real wheels; L1/L2 |
| R-316 | Mass false tombstones block HOTL | Deletions inferred only from complete reads, capped per run (R313) |
| R-317 | The ack deadline is missed | Ack right after the content-free inbox insert (R314) |

## 8. Success Metrics
- **Offline:** the plain run exits 0 with ≥ 616 passed; `ruff check` and `ruff format --check` clean;
  the licence test reports 0 forbidden or unknown; the extras run exits 0; `uv.lock` changes only by
  slice 4's additions (US-324).
- **H6:** `tests/unit/test_protocols_frozen.py` passes at mission close, unchanged.
- **Scanner and purge (plan Done-when):** US-302/303 and US-312..317, US-331..333 pass; the purge
  test is a byte search over the whole instance root (MP-303).
- **Gating the tag (records from L1-L4):**
  - **L1:** one staging bundle whose every node's provenance resolves to a `slack:` source id and ts in
    the test channel; the deleted reply has a tombstone and a flag.
  - **L2:** one staging bundle whose nodes cite the commit sha and the issue comment; every bundle
    passes `hakf judge`'s audit view.
  - **L3:** `p95_ingest ≤ 1.10 × p95_idle` on TJ's machine in one session, the v0.2.0 baseline beside
    it (TJ, Q6 A).
  - **Secret scan clean** over every L1-L3 output, including the configured token names.
  - **L4:** TJ's Change Log line names the run id and the result.
- **Placement:** the v0.3.0 tag follows the v0.2.0 tag, the merge-forward and the release step.

## Slices

<!-- BEGIN HACF GENERATED: slices -->
| id | slice | intent |
|---|---|---|
| OPR.0.3.0.1 | slices/01-domain-key | Add an optional, validated domain to every connector source and carry it into the work-item meta only when set, so domain: chem yields node:chem ids while existing ids, chunk hashes and baselines stay byte-identical. |
| OPR.0.3.0.2 | slices/02-secret-scanner | Add a pure, bounded, versioned secret scanner and call it in Stage A on every chunk field before anything is written, quarantining a hit by hash with one content-free flag per source so the match never reaches a log, flag, SQLite page, staging file or exception. |
| OPR.0.3.0.3 | slices/03-connector-transport | Add one injectable HTTP transport whose stdlib implementation alone opens sockets and unwraps the token, a fixture transport for tests, Retry-After backoff on an injected clock, an env-only Secret credential reader and an id-only ConnectorError. |
| OPR.0.3.0.4 | slices/04-connector-deps-lock | Under TJ one-time network grant, verify the slack-sdk and gidgethub wheels and transitive tree, add the [slack] and [github] extras with an additions-only uv lock and pending-review allowlist entries, and make the extras run work offline in .venv-extras, reverting everything on any failure. |
| OPR.0.3.0.5 | slices/05-github-connector | Ingest GitHub commits through a locked-down local git subprocess and issues, PRs and comments through gidgethub.sansio over the HAKF transport, with cursors, fail-closed ACLs and source-type chunk dispatch that leaves existing chunk hashes unchanged. |
| OPR.0.3.0.6 | slices/06-slack-connector | Ingest Slack threads through Socket Mode push (a pure handler writes content-free intents to a durable inbox before the ack, a worker fetches and commits) and a stdlib polling backfill over tracked threads, sharing one dedup table, with deletions inferred only from complete reads, tombstones and a mass-deletion cap. |
| OPR.0.3.0.7 | slices/07-transcript-srt | Add an in-house SRT chunker beside the VTT one (per cue, speaker merges, malformed blocks counted not raised) and .srt in the local_fs default include, leaving every existing chunker output unchanged. |
| OPR.0.3.0.8 | slices/08-ingest-surface | Expose the connectors through hakf ingest over every configured connector, a lock-holding signal-safe hakf watch slack, hakf quarantine list and hakf scan-secrets, all printing ids, counts and locations only. |
| OPR.0.3.0.9 | slices/09-purge | Add the human-only hakf purge node\|source: a content-free plan with a sha, an apply gated by a human outside any agent harness and an exact sha, a journal that makes every step resumable while all other writers refuse, older snapshots filtered not recompiled, logs and SQLite scrubbed, a chunk-hash denylist, trust left unchanged with an advisory flag per affected template, and one hashes-only tombstone. |
| OPR.0.3.0.10 | slices/10-bench-ingest | Add hakf bench packet --under-ingest with a defined second-process load and ABAB idle/load blocks, an explicit --baseline-for stamp with the measured hakf_version, relative --out against the working directory, and commit benchmarks/baseline-v0.3.0.json. |
| OPR.0.3.0.11 | slices/11-live-connectors | Build the TJ-run live harness for L1-L3: fail-not-skip preconditions, an instance-outside-repo guard, Slack push/backfill and GitHub checks with mock NLI and judges, content-scoped outputs under tests/candidate_outputs/v0.3.0 and a secret scan covering the configured token names. |
| OPR.0.3.0.12 | slices/12-docs | Document v0.3.0: connector configuration, Slack app and GitHub PAT setup, the scanner and quarantine, purge and its stated limits, the L0-L4 runbook targeting live files by path, and an unreleased CHANGELOG entry, all scanner-clean and with no version bump. |
| OPR.0.3.0.13 | slices/13-purge-ledger-scrub | Close the slice 09 audit gaps: a purge scrubs the reason text of every trust-ledger history row whose bundle no retained manifest lists (counters and state unchanged, count disclosed in the plan), and hakf compile takes the store lock and refuses during a purge. |
| OPR.0.3.0.14 | slices/14-purge-tty-confirm | Make hakf purge --apply's confirmation work on a real terminal (D30-0001): tty_confirm opens /dev/tty with os.open(O_RDWR \| O_NOCTTY) in getpass's layout, flushes the prompt before reading, maps only the open failure to NotInteractive, and is proven on a real pseudo-terminal. |
<!-- END HACF GENERATED: slices -->

## Status

- compiled
