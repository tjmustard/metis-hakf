---
intent: 'Build HAKF (Metis) v0.3.0: Slack (Socket Mode push plus polling backfill, slack-sdk in [slack]) and GitHub (local git plus the API via gidgethub in [github]) connectors, a Stage A secret scanner, a human-only purge with tombstones, the connector domain key and an ingest-load packet bench, all testable offline against synthetic fixtures, with one TJ-granted lock-change slice and TJ-run live steps whose outputs land in tests/candidate_outputs/v0.3.0/.'
hacf_schema: 1
hacf_type: SuperPRD
hacf_status: draft
lore_refs: [ADR-0004, ADR-0006, ADR-0007, ADR-0008, ADR-0011, ADR-0012]
---

# SuperPRD: HAKF (Metis) v0.3.0 — Live Engineering Loop: GitHub and Slack (Stage 1)

## 1. Introduction & Goals

### Where this starts
- **Base:** `22c3b71`, the tip of v0.2.0 (mission `release-0.2.0`, OPR.0.2.0: 11 of 11 slices audited, 4
  replans R228-R232, mission closed). **Branch:** `feature/hakf-v0.3.0`.
- **v0.2.0 is not tagged or pushed yet.** Its tag waits on TJ's live steps T0-T5, which TJ runs in a
  separate worktree. TJ's T5 edits (`config/triage.yaml`, `benchmarks/`, the plan's Change Log) will
  merge forward into this branch. **No v0.3.0 slice edits `config/triage.yaml`,
  `benchmarks/baseline-v0.2.0.json` or the plan's v0.2.0 Change Log lines**, so that merge stays clean.
- **Offline floor at `22c3b71`:** `UV_OFFLINE=1 uv run --frozen pytest -q` gives 616 passed and 7
  skipped (run by the architect, 2026-11-25).

### Problem
v0.1.0 and v0.2.0 ingest only local files (`local_fs`: Markdown, text, VTT). The plan's Stage 1 goal
is a live engineering loop: Slack threads and GitHub commits, issues and PRs become auditable staging
bundles. The code at `22c3b71` has these gaps:
1. **No live connector.** `SourceConnector` (`src/hakf/connectors/base.py`) has one implementation.
   `hakf triage`/`curate` call `_ingest` (`cli.py:365`), which builds `LocalFsConnector` only.
2. **No `domain` on chunks.** `RootConfig` has no `domain`, so `synth.py:263` falls back to
   `DEFAULT_DOMAIN = "general"` and every id is `node:general:…` (R41 follow-up).
3. **Nothing stops a secret at the door.** `local_fs` denies paths like `*token*` and `.env*`
   (`DENY_PATTERNS`), but no check looks at *content*. A Slack message holding a token would become a
   work item (`connector_state.sqlite` stores the chunk text in `work_items.payload`), then a node
   `quote_snippet`, then a snapshot.
4. **Nothing can remove content once ingested.** Snapshots are immutable by design
   (`git_markdown.py`), flags and resolutions are append-only (ADR-0006), and `processed_chunks` makes
   Stage A skip a chunk for good. There is no erasure path (RT-M03).
5. **The packet benchmark cannot measure ingestion load,** and `bench packet --out` hard-codes
   `baseline_for: "v0.2.0"` (`cli.py:547`) and resolves a relative `--out` under `--root` (slice 08
   audit, deviations 3 and 4).

### Solution overview (v0.3.0)
- **Overnight-buildable slices** (no credentials, no TJ): §3. Exactly one slice, `04-connector-deps-lock`,
  touches the network, under TJ's one-time grant (v0.3.0 Q1 C), to add `slack-sdk` (`[slack]`) and
  `gidgethub` (`[github]`) to the lock. Every connector is built against injectable seams (an HTTP
  transport, a Socket Mode client) and tested with **synthetic fixtures shaped like the documented
  Slack and GitHub API responses and events**. No fixture is recorded from a live workspace or
  repository.
- **TJ-run steps L0-L4** in TJ's environment, with TJ's tokens and a TJ-chosen test channel and test
  repository. Outputs go to `tests/candidate_outputs/v0.3.0/<run_id>/`. TJ alone reviews them.

### Audience
- **TJ:** Canon Steward, the only operator of the live run and the only actor who can run `hakf purge`.
- **The build seats:** every slice is testable offline with the socket guard on.

## 2. Confidence Mandate

**Score: 9/10.** TJ answered Q1-Q6 (§2.1). Held back from 10: the wheel facts for `slack-sdk` and
`gidgethub` (licences, transitive tree, `gidgethub.sansio` having no HTTP dependency) are verified
only in slice 4, under the grant; a failure there triggers the fallback in §3.

- **Settled from the code** (read at `22c3b71`): the connector ABC and state store, Stage A, chunking,
  the store layout and retention (`DEFAULT_RETAIN = 3`, `MIN_RETAIN = 2`), the flag model, the id
  grammar and the `synth` domain fallback.
- **Settled from TJ's binding decisions:** v0.1.0 Q1-Q8 (licence policy, CPU torch, `[hnx]`), v0.2.0
  Q1-Q7, R201 A (its network grant was one-time for v0.2.0 slice 10 and does **not** carry over).
- **Lore:** every lore node is PROPOSED with `origin: agent`, so none is binding (`hyper_lore.py list
  --json`: `binding: false` for all). The draft cites ADR-0004 (versioned node files), ADR-0006
  (append-only flag log), ADR-0007 (human verbs need an injected confirmer), ADR-0008 (ACL scopes
  bound at launch), ADR-0011 (discard as an append-only record, curate lock) and ADR-0012 (H6
  snapshot test) as context it follows.
- **Library licence facts not verifiable offline.** No candidate wheel is in the uv cache. The
  architect's recollections, **unverified**: slack-sdk MIT with no required dependencies; gidgethub
  Apache-2.0, depending on `uritemplate` and `PyJWT[crypto]` (`PyJWT` 2.15.1 and `cryptography` 50.0.2
  are already locked; `uritemplate` is not); PyGithub LGPL-3.0; pysrt GPL-3.0. Slice 4 verifies the
  two chosen packages and gidgethub's transitive tree from the actual wheels (TJ, v0.3.0 Q1 C).
  `markdown-it-py` 4.3.0 is already in `uv.lock` as a transitive dependency.

### 2.1 Decisions log (TJ, binding)
Question row `qitem-20261125155823-93f4b087acdc0afc`; answers row
`qitem-20261125161515-f11c4daeb00bdf13`, relayed by `advisor-lead@kernel`.

| # | TJ's answer (quoted) |
|---|---|
| Q1 C, Q2 B, Q3 B | "(NOT the recommendations): add slack-sdk (MIT) as a [slack] extra for Socket Mode push (xapp- app token, long-running process; Web API polling with the 72 h lookback stays as backfill), and gidgethub (Apache-2.0) as a [github] extra." "Use one slice-scoped, one-time network grant under the R201 A rules: verify the licences from the actual wheels (yours are from memory), uv lock, the licence test must pass, new entries are marked 'pending TJ review', and stop with no lock change if anything fails. Check gidgethub's transitive tree too." "Tokens come only from TJ's env; never read or print them." |
| Q4 A | "purge removes every citing node with all its versions, edges, bundles, flags, resolutions and chunk rows. Dry-run plan, confirmed by sha." |
| Q5 A | "rewrite every retained snapshot; the retention count is kept." |
| Q6 A | "a paired p95 test on TJ's machine in one session; the v0.2.0 baseline is recorded for reference." |

Earlier decisions still bind: v0.1.0 Q1-Q8, v0.2.0 Q1-Q7, R201 A (its grant does not carry over;
v0.3.0's grant is the new, separate one above, for slice 4 only).

### 2.2 The questions as asked (for the record)
| # | Question | Options | Recommended |
|---|---|---|---|
| Q1 | **Lock change and network grant for v0.3.0's new dependencies** | **A:** no new dependency and no lock change. Slack and GitHub REST go through stdlib `urllib.request` behind an injectable transport; local git through the `git` executable as a subprocess; an in-house SRT parser beside the existing VTT chunker; `markdown-it-py` is not adopted, because swapping the Markdown chunker would change every existing chunk hash. No network grant is needed. **B:** as A, plus a one-time network grant scoped like R201 A for one lock-change slice that adds `slack-sdk` in a new `[slack]` extra (licence-checked first, new entries pending TJ review, any failure means no lock change). **C:** as B, plus a GitHub client extra (see Q2) | **A** |
| Q2 | **GitHub API client (OQ-6)** | **A:** none; a ~200-line stdlib REST client (Link-header pagination, ETag conditional GETs, `Retry-After` and secondary-rate-limit backoff). **B:** `gidgethub` (Apache-2.0, needs an HTTP library) under `[github]`. **C:** `dlt` (Apache-2.0; large transitive tree to audit). `PyGithub` is LGPL-3.0, so it is out under H5 whatever is picked | **A** |
| Q3 | **Slack ingestion mode** | **A:** Web API polling (`conversations.history` + `conversations.replies`) with a lag-window lookback that catches edits and deletions; one bot token; a configured channel allowlist. **B:** Socket Mode push (needs an app-level `xapp-` token, a long-running process and `slack-sdk`, so Q1 B) with polling as backfill | **A**. The plan line names Socket Mode, but the Done-when needs only a live thread to reach a bundle, and polling needs no new dependency or second token |
| Q4 | **What `hakf purge source <source_id>` removes** | **A:** every node that cites the source in **any** version is removed with **all** its versions, plus its edges, staged bundles, flags, resolutions and processed-chunk rows. Over-removes, never under-removes; the dry-run plan lists each node first. **B:** only the versions that cite the source; later clean versions stay. **C:** strip the provenance entries only (leaves text derived from the source in place) | **A** |
| Q5 | **What purge does to older retained snapshots** | **A:** rewrite every retained snapshot (tmp copy, recompile, swap) so that no rollback target holds the content; the retention count is kept. **B:** publish the purged revision N+1 and delete every older snapshot, so rollback history restarts at N+1 | **A** |
| Q6 | **How "packet p95 within ±10% while ingestion runs" is measured** | **A:** paired on one machine in one session: idle p95 vs p95 with a concurrent ingest loop; the gate is `p95_ingest ≤ 1.10 × p95_idle`. The committed v0.2.0 baseline is recorded beside it for reference only. **B:** literal: `p95_ingest` against `benchmarks/baseline-v0.2.0.json`, which was measured on the build machine, not TJ's | **A** |

Decisions taken here within TJ's answers (from the artifacts, not asked):
- **gidgethub is used through `gidgethub.sansio` only** (request headers, response deciphering,
  `Link` pagination, rate-limit parsing) over HAKF's own synchronous transport. Its async clients
  need `aiohttp`/`httpx`/`tornado`, none of which is locked, so none is imported or added. Slice 4
  confirms from the wheel that `sansio` imports no HTTP library; if it does, that is a finding and
  the lock change stops.
- **Socket Mode uses slack-sdk's built-in client** (`slack_sdk.socket_mode.builtin`), which is
  stdlib-based, so no `aiohttp`/`websockets` is added. Slice 4 confirms that from the wheel.
- **Polling backfill keeps the stdlib transport**, so it works without the `[slack]` extra, and it
  runs on every Socket Mode (re)connect to cover events missed while disconnected.

Derived here, not asked (from the plan, H5/H6 and the code):
- Purge is human-only (plan, RT-M03), so a deleted Slack message never purges anything by itself: it
  records a tombstone and raises a flag for the steward (§5.1 D-306).
- The live steps use the mock NLI scorer and mock judges by default, so they spend nothing. A
  real-judge run is an optional TJ variant under the existing `HAKF_LIVE_MAX_USD` cap.
- Credentials: env-var **names** are configuration; values are read only at run time (§5.7).

## 3. Scope

### In scope: overnight slices (suggested order; resolve compiles the final set)
| # | Slice | Node(s) | What |
|---|---|---|---|
| 1 | `01-domain-key` | `hakf_connectors` | `domain` on every connector config entry; Stage A puts it on the work item; the `synth` default stays `general`, so existing ids do not change |
| 2 | `02-secret-scanner` | `hakf_connectors`, `hakf_core_models` | The Stage A content scanner and quarantine (D-303), for every connector including `local_fs` |
| 3 | `03-connector-transport` | `hakf_connectors` | The injectable `HttpTransport`, the stdlib transport, the fixture transport, backoff, the credential reader and redaction (D-301, D-307) |
| 4 | `04-connector-deps-lock` | `hakf_scaffold` | **The only networked slice** (TJ, Q1 C, one-time grant). It downloads the `slack-sdk` and `gidgethub` wheels to a scratch dir, reads their licence files and metadata and those of gidgethub's transitive tree, checks each against `licenses/allowlist.toml`, then adds `[slack] = ["slack-sdk>=…"]` and `[github] = ["gidgethub>=…"]`, runs `uv lock`, and adds allowlist entries marked pending TJ review. It also confirms the two import facts in §2.1. Any failure means a full revert and no lock change. The repo `.venv` is never synced over the network |
| 5 | `05-github-connector` | `hakf_connectors` | `github_git` (local `git log` via subprocess) and `github_api` (issues, PRs and comments via `gidgethub.sansio` over the HAKF transport; `MissingExtra` without `[github]`), with cursors (D-304) |
| 6 | `06-slack-connector` | `hakf_connectors` | Socket Mode push behind `[slack]` (an event handler that is a pure function, plus a client seam) and Web API polling backfill with the 72 h lookback (stdlib). Edits become new chunks, deletions become tombstones, and cursors are kept (D-305, D-306) |
| 7 | `07-transcript-srt` | `hakf_connectors` | An in-house SRT chunker beside `chunk_vtt`; `.srt` added to `local_fs`'s default include (`pysrt` is not adopted) |
| 8 | `08-ingest-surface` | `hakf_surface` | `hakf ingest [--connector <id>]` and `_ingest` iterating every configured connector; `hakf watch slack` (the long-running Socket Mode process); `hakf quarantine list`; `hakf scan-secrets` over an existing instance (counts and locations, never content) |
| 9 | `09-purge` | `hakf_store`, `hakf_curator`, `hakf_connectors`, `hakf_surface` | Human-only `hakf purge node|source` with a dry-run plan, a plan-sha confirmation, a tombstone, a re-ingest denylist and SQLite scrubbing (D-302; TJ Q4 A, Q5 A) |
| 10 | `10-bench-ingest` | `hakf_surface`, `hakf_golden_slice` | `bench packet --under-ingest` (paired, TJ Q6 A), `baseline_for` from `hakf.__version__`, a relative `--out` against the working directory, `benchmarks/baseline-v0.3.0.json` |
| 11 | `11-live-connectors` | `hakf_live`, `hakf_scaffold` | The TJ-run live harness for L1-L3 (`@pytest.mark.live`), outputs under `tests/candidate_outputs/v0.3.0/<run_id>/`, an instance-outside-repo guard, the post-run secret scan |
| 12 | `12-docs-version` | `hakf_scaffold` | Version `0.3.0` in `pyproject.toml`, `hakf/__init__.py` and the `uv.lock` self-entry (`uv lock --offline`, after the v0.2.0 release commit, which bumps to 0.2.0, has merged forward); README connector and Slack-app setup and the L0-L4 runbook; CHANGELOG |

**Fallback if slice 4 stops with no lock change** (a licence or import fact fails): slice 5's API
half uses a stdlib REST client over the same transport (the Q2 A design), and slice 6 ships polling
only. Socket Mode then goes back to TJ as a question. The lead decides whether to replan or to stop.

### TJ-run steps (no seat runs or promotes these)
Each output goes to `tests/candidate_outputs/v0.3.0/<run_id>/`. The runbook (slice 12) carries the
exact commands. The live instance root must be **outside** the repository (slice 10 refuses one
inside it).

| Step | What | Gates the v0.3.0 tag |
|---|---|---|
| **L0** | TJ creates a Slack app for one **test** channel. It has Socket Mode enabled, an app-level token (`xapp-`, scope `connections:write`), event subscriptions `message.channels` (plus `message.groups` only for a private channel), and a bot token with read scopes only (`channels:history`, `channels:read`, plus `groups:history` only if private). TJ also creates a read-only fine-grained GitHub PAT for one **test** repository. TJ sets the tokens in env vars whose names the instance config holds. No seat sees the values | yes (setup for L1-L3) |
| **L1** | Live Slack: TJ starts `hakf watch slack`, then posts a known synthetic thread (a decision plus replies, one reply edited and one deleted) in the test channel. `HAKF_LIVE=1 … pytest tests/live/test_slack_live.py` checks that the events arrived by push, that a restart's backfill finds nothing new, and curates with mock NLI and judges. It records the staging bundle, the tombstone and the tombstone flag | yes |
| **L2** | Live GitHub: a known synthetic commit and one issue with a comment in the test repository; `… pytest tests/live/test_github_live.py` ingests both (local `git` and the API) and records the staging bundle | yes |
| **L3** | `hakf bench packet --under-ingest` against the live instance while the live connectors poll; writes `bench_packet_ingest.json` | yes |
| **L4** | TJ reviews the outputs: both bundles auditable (each node's provenance resolves to a Slack ts or a commit sha), the scanner's live record empty or explained, the p95 gate met; TJ records the result in the plan's Change Log and promotes the baseline if wanted | yes |

**What closes what:**
- **Mission close:** slices 1-12 audited. No TJ-run step gates the mission close.
- **The v0.3.0 tag:** waits for L0-L4, **and** for v0.2.0 to be tagged first (the lead merges
  v0.2.0 forward before tagging v0.3.0).

### Out of scope (v0.3.0), each in a named version
- **v0.4.0:** docling documents; multi-paragraph chunks; the model-backed `NodeSynthesizer` (TJ, v0.2.0
  Q7 A); a real `Embedder`; drive connectors; the external-instance guard in general form (slice 10's
  live-only guard is narrower); authenticated scopes (RT-M01).
- **v0.5.0:** routing-threshold retuning; ONNX and GPU NLI.
- **v0.7.0:** signing ratification and purge records; a network-served MCP.
- **v0.8.0 gate:** TJ's review of the allowlist entries pending review (TJ, v0.2.0 Q5 B).
- **Not adopted** (TJ's Q1 C named only slack-sdk and gidgethub): `webvtt-py` (the in-house VTT
  chunker is tested and its hashes are stable), `pysrt` (GPL-3.0, unverified), `markdown-it-py` as the
  chunker (hash churn), `dlt`, `PyGithub` (LGPL-3.0, unverified), and any async HTTP client.
- **Never:** purging git history of an instance the operator committed to git (HAKF never shells out
  to `git` for the store; purge warns and names the paths, D-302 step 9); deleting the original
  source (a Slack message, a commit, a local file) — that is the owner's act.

## 4. User Stories (Atomic)

| ID | User Story | Acceptance Criteria | Priority |
|---|---|---|---|
| US-301 | Domain on ids | A `local_fs` root, Slack channel or GitHub repo with `domain: chem` yields `node:chem:…` ids. No `domain` yields `node:general:…`, so the golden slice and both committed baselines are byte-identical. A `domain` that is not one id segment (`^[a-z0-9][a-z0-9-]*$`) fails config load | P0 |
| US-302 | A secret never passes Stage A | A chunk whose text, `section_path` or any string meta value matches a scanner pattern (§5.4) is not enqueued: no `work_items` row, no `processed_chunks` text, no flag text, no log line holding it. A `quarantined_chunks` row records `{chunk_hash, connector_id, source_id_sha256, section_path_sha256, pattern_id, ts}` | P0 |
| US-303 | The scanner never writes the match | A test plants one synthetic token per pattern (built at run time from pieces, so no full token literal sits in the test file), runs Stage A with `caplog` at DEBUG, and asserts that no byte sequence of the planted token appears in: `caplog` text, `flags.jsonl`, the SQLite file (raw bytes, after a WAL checkpoint), the staging dir, stdout/stderr, or the raised exception messages | P0 |
| US-304 | Quarantine is visible to the steward | One `secret_quarantined` flag per source (detail holds `pattern_id` and counts only). `hakf quarantine list` prints counts by connector and `pattern_id`, never text | P1 |
| US-305 | GitHub commits ingested from local git | `github_git` on a temp repo built in the test (`git init`, commits with fixed dates) yields one envelope per commit after the cursor sha, `source_type: github`, `source_id: github:<owner>/<repo>@<sha>`; a second ingest yields nothing new; a rewritten branch (cursor sha not an ancestor) rescans the configured window and logs it | P0 |
| US-306 | GitHub issues and PRs ingested from the API | Through `gidgethub.sansio` (stubbed in the plain run, real in the extras run, §5.8) and the fixture transport: issues, PRs and their comments updated since the cursor (`since=`), paginated by `Link`; an edited comment yields a new chunk; a 304 on ETag yields nothing; a 403/429 with `Retry-After` backs off (fake clock) and resumes | P0 |
| US-307 | A Slack thread ingested | With fixtures: root plus replies form one envelope per thread (`source_id: slack:<team>/<channel>/<thread_ts>`), chunked one message per chunk with `section_path: msg <ts>`; bot/join/system subtypes skipped; the cursor advances to the newest ts | P0 |
| US-308 | Slack edits and deletions | Within the lag window, an edited message yields a new chunk (the old chunk stays processed); a message seen before and now absent (or `subtype: message_deleted`) yields one tombstone row and one `source_tombstoned` flag whose `node_refs` are the current nodes citing it, so F1's predicate blocks those templates' HOTL promotion until a human resolves it. A message older than the window is never re-checked | P0 |
| US-309 | Live ACL fails closed | A Slack channel or GitHub repo entry with no `acl_scopes` fails config load (no `instance` default for live connectors). Scopes come only from config (R14), never from the source | P0 |
| US-310 | No token in any output | The credential reader returns a value object whose `repr`/`str` is `***`; transport errors carry the URL path and status only, never headers; a test with a planted env token asserts it is absent from every log, exception and output | P0 |
| US-311 | No network in plain pytest | Every new test passes under `UV_OFFLINE=1 uv run --frozen pytest -q` with the socket guard on. The stdlib transport is tested against a fake opener, never a socket | P0 |
| US-312 | Purge is a plan first | `hakf purge source <id>` (or `node <id>`) with no `--apply` prints the plan: counts per location and the node ids to be removed, never content, plus `plan_sha256`. It writes nothing | P0 |
| US-313 | Purge is human-only and exact | `--apply --plan-sha <sha>` needs a `human:*` actor, a TTY confirmer (ADR-0007), the target id typed back, and a recomputed plan whose sha equals `<sha>`; any mismatch (the graph moved) refuses with nothing written. An agent actor, a missing TTY or a declined confirm refuses | P0 |
| US-314 | Purge removes the content everywhere | A synthetic canary planted through `local_fs`, curated and promoted over 3 revisions (so retained snapshots, a staged bundle, flags, resolutions and work items all hold it): after purge, a byte search for the canary over the whole instance root (after the SQLite scrub) finds nothing outside the original source file, and `hakf validate` passes | P0 |
| US-315 | Purge leaves an auditable tombstone | One line in `queue/purges.jsonl`: `{purge_id, kind, target_sha256, actor, ts, reason, plan_sha256, counts, revision_before, revision_after}`. No target id or content in clear. A reason matching a scanner pattern is refused | P0 |
| US-316 | Purged content does not come back | After purge, re-ingesting the unchanged source enqueues nothing (`purged_sources` and `purged_chunks` denylists hold sha256 values); `approve` refuses a bundle id the purge removed | P0 |
| US-317 | Purge is crash-safe | Fault injection at each named point (after plan, after new revision, mid-snapshot rewrite, before SQLite scrub, before tombstone) then a rerun of the same `--apply` completes, and the end state equals an uninterrupted run. Readers see either the pre-purge or the post-purge revision, never a half-written one | P0 |
| US-318 | Packet p95 under ingestion | `hakf bench packet --under-ingest` runs the packet timing while a second process ingests the synthetic fixtures through the fixture transport in a loop; it writes idle and under-ingest p50/p95 and `ratio_p95`. Overnight it records; the gate `p95_ingest ≤ 1.10 × p95_idle` is checked at L3 (TJ, Q6 A) | P1 |
| US-319 | Bench follow-ups | `baseline_for` comes from `hakf.__version__`; a relative `--out` resolves against the working directory (an absolute one is used as is); `baseline-v0.1.0.json` and `baseline-v0.2.0.json` stay byte-identical (sha256 pinned) | P1 |
| US-320 | SRT transcripts | `chunk_srt` splits per cue with `section_path: cue <start>-<end>`, merging consecutive cues of one `Name:` speaker like `chunk_vtt`; malformed blocks are skipped and counted, never raised | P2 |
| US-321 | Version reports 0.3.0 | `hakf version`, `pyproject.toml` and `hakf.__version__` agree at `0.3.0` | P1 |
| US-322 | H6 holds | `tests/unit/test_protocols_frozen.py` passes unchanged; no frozen protocol or `JudgeError`/`JudgeVerdict` schema changes | P0 |
| US-324 | The lock change is exact (TJ, Q1 C) | After slice 4, `uv.lock` adds exactly `slack-sdk`, `gidgethub` and gidgethub's transitive packages that were not already locked. Each new package has an allowlist entry whose SPDX comes from the wheel (`evidence` names the file), marked `reviewed_by = "agent:build-execute (pending TJ review)"`. The licence test passes. Core and the other extras' resolutions are unchanged (a lock diff check). On any failure, `git diff` shows no change to `pyproject.toml`, `uv.lock` or the allowlist |
| US-325 | Socket Mode push (TJ, Q3 B) | `SlackEventHandler.handle(envelope)` is pure: `message`, `message_changed` and `message_deleted` events for configured channels become envelopes, edits or tombstones; other channels, bot messages and subtypes such as `channel_join` are ignored; every envelope is acked. With a fake client: a reconnect triggers one polling backfill over the lookback; the handler and the backfill share `slack_messages`, so one message seen both ways is enqueued once |
| US-326 | `hakf watch slack` stays safe while long-running | It refuses to start without `[slack]` (`MissingExtra`) or without the app token env var (named, never printed); it commits per thread batch, so a kill mid-run loses only unacked events, which the next backfill recovers; SIGINT/SIGTERM close the socket and exit 0. Tested with the fake client and a fake clock |
| US-323 | Live run lands outside the repo | The live harness fails (not skips) under `HAKF_LIVE=1` when `HAKF_ROOT` resolves inside the repository, or when a needed token env var is unset (named, value never printed) | P0 |

## 5. Technical Specifications

### 5.1 Architecture and trade-offs
- **D-301, transport behind a seam.** `hakf.connectors.http.HttpTransport` is a Protocol:
  `request(method, url, headers, params) -> HttpResponse(status, headers, body_bytes)`.
  `UrllibTransport` (stdlib, TLS verification on, a timeout, `User-Agent: hakf/<version>`) is the
  only class that opens a socket. `FixtureTransport` maps `(method, path, sorted params)` to files
  under `tests/fixtures/connectors/{slack,github}/`. Backoff: honour `Retry-After` (seconds or
  HTTP-date), else exponential from 1 s capped at 60 s, at most 5 tries, through the injected
  `Clock`/sleeper so tests run in zero time.
- **D-302, purge (RT-M03) — human-only, auditable, safe by construction.** `hakf purge node <id>` |
  `source <source_id>` [`--reason <text>`] [`--apply --plan-sha <sha>`]. **Scope (TJ, Q4 A):** a
  source purge removes every node that cites the source in any version, with all its versions, and
  everything below for those nodes; a node purge removes that node the same way. Guards, in order:
  1. **Plan first.** Without `--apply` it computes and prints the plan (§5.4) and writes nothing.
  2. **Human only.** `require_human` with a `human:*` actor and a TTY confirmer (ADR-0007); the human
     types the target id back. No MCP tool, no `auto_promote` path and no seat role can reach purge;
     a test asserts `mcp_server` exposes no purge.
  3. **Exact.** The plan is recomputed under the locks; its sha must equal `--plan-sha`. A changed
     graph refuses with nothing written.
  4. **Locks.** It takes the curate sidecar lock (ADR-0011), then the store writer lock, then a
     `BEGIN IMMEDIATE` on the state store, in that fixed order, so no curate, approve, promote or
     ingest runs during a purge.
  5. **New revision first.** It publishes revision N+1 = the current snapshot minus the target, by
     the same tmp-copy, compile, fsync, rename and pointer-swap path `promote` uses. The ETag changes,
     so every packet cache keyed by `graph_revision` drops the content.
  6. **Older snapshots (TJ, Q5 A).** Each other retained snapshot is rewritten into a tmp dir, compiled,
     and swapped (`old → .purge-trash-<id>`, `tmp → old`, remove trash). No pointer ever names a
     snapshot being rewritten.
  7. **Everything else:** staged bundles holding the target are deleted; matching `flags.jsonl`,
     resolutions and `discarded.jsonl` lines are removed by rewrite (tmp + fsync + rename);
     `work_items` and `processed_chunks` rows for the source are deleted; `PRAGMA secure_delete=ON`,
     then `VACUUM` and `wal_checkpoint(TRUNCATE)`, so freed pages do not keep the text.
  8. **Denylist and tombstone.** `sha256(source_id)` and each removed `chunk_hash` go into
     `purged_sources`/`purged_chunks` (Stage A checks both before enqueueing); then one line is
     appended to `queue/purges.jsonl`. Re-running the same `--apply` after a crash finishes the
     remaining steps (each step is idempotent and checks its own postcondition).
  9. **Stated limits, printed on every apply:** HAKF cannot reach copies outside the instance root
     (backups, an operator's git commits of the instance, `tests/candidate_outputs/`, the original
     source). If the instance root is inside a git work tree with tracked graph files, purge names
     them and tells the human to rewrite that history.

  **H6:** purge is **not** added to the `HypergraphStore` ABC. It is a separate `Purgeable` Protocol
  that `GitMarkdownStore` implements with concrete methods; v0.6.0's store implements it too, and the
  v0.6.0 contract suite gains a purge case. That keeps `test_protocols_frozen.py` unchanged.
- **D-303, the Stage A secret scanner.** A pure function `scan(text) -> list[Hit(pattern_id, start,
  end)]` over a fixed, versioned pattern table (§5.4) plus a high-entropy rule for long
  base64/hex runs next to a key-like word. Stage A calls it on each chunk's text, `section_path` and
  every string meta value **before** `has_chunk` and before anything is written. A hit means:
  quarantine row, flag, and the chunk never enters `work_items` or `processed_chunks`. The `Hit`
  carries offsets, never the matched text; callers never slice the text with them. Applies to
  `local_fs` too. The golden slice and example sources must scan clean (a test).
- **D-304, GitHub.** Two connector ids, both `source_type: github` (authority 3):
  - `github_git`: `git -C <path> log --format=<NUL-separated fields> <cursor>..HEAD` through
    `subprocess.run` with an argument list (never a shell), `GIT_TERMINAL_PROMPT=0`, no network
    (it never fetches; the operator keeps the clone current). Envelope text = subject + body +
    changed paths; diffs only for files matching the entry's `include` globs (default: none).
  - `github_api` (`[github]`, TJ Q2 B): issues and PRs (`/repos/{o}/{r}/issues?state=all&since=…`,
    which returns both) and their comments. Built from `gidgethub.sansio` (`create_headers`,
    `decipher_response`, `Link` paging, `RateLimit`) over the HAKF `HttpTransport`, synchronously;
    gidgethub's async clients are never imported. The token goes only into the `Authorization`
    header. Cursor = max `updated_at` seen, with a 5-minute overlap.
- **D-305, Slack (TJ, Q3 B).** Two paths that feed one `slack_messages` state table
  (`(channel, ts) → content sha256, last_seen`, kept for the lookback window and then pruned), so a
  message seen by both is enqueued once:
  - **Push (`[slack]`):** `hakf watch slack` runs slack-sdk's built-in `SocketModeClient` with the app
    token. A pure `SlackEventHandler` maps `events_api` envelopes (`message`, `message_changed`,
    `message_deleted`) for configured channels to new chunks, edits or tombstones, and acks each one.
    It commits through Stage A per thread batch (scanner first). Replies resolve to their thread's
    envelope through `conversations.replies` (bot token).
  - **Backfill (stdlib):** poll `conversations.history` with `oldest = cursor − lag_window`
    (default 72 h), then `conversations.replies` for each thread whose `latest_reply` moved. It runs
    on start, on every reconnect, and from `hakf ingest`. A message seen before and absent now is a
    deletion.
- **D-306, tombstones never purge.** A deleted source message or a deleted issue comment records a
  `source_tombstones` row and a `source_tombstoned` flag with `node_refs` = the current nodes whose
  provenance cites it. The flag blocks HOTL promotion of those nodes' templates (F1, any flag with
  `node_refs`) until the steward resolves it, by purging or by dismissing. Only a human purges.
- **D-307, credentials.** `config/connectors.yaml` names the env var (`token_env: HAKF_SLACK_TOKEN`);
  `read_token(name)` returns a `Secret` whose `repr`/`str` is `***` and whose value is unwrapped only
  inside `UrllibTransport` and at the one call that constructs `SocketModeClient(app_token=…)`. Missing → `MissingCredential(name)` naming the variable only. Tokens are never
  cached to disk, never put in a URL, never logged. HAKF never reads a token file.
- **D-308, domain key.** `domain` lands on `RootConfig` and on the Slack/GitHub entries, and Stage A
  copies it into the work item meta, where `synth.py:263` already reads it. The default stays
  `general`.
- **D-309, connector config shape.** `config/connectors.yaml` keeps `roots:` (the v0.1.0 shape loads
  unchanged) and gains optional `slack: {token_env, app_token_env, lag_window_hours, channels: [{id,
  acl_scopes, domain}]}` and `github: {token_env, repos: [{owner, repo, path?, acl_scopes, domain, include?}]}`.
  `extra="forbid"` stays.
- **D-310, H6 audit.** No change to `NLIScorer`, `Judge`/`JudgeError`/`JudgeVerdict`, `Embedder`,
  `NodeSynthesizer` or the `HypergraphStore` ABC is needed. `SourceConnector` is not a frozen
  protocol; it is unchanged anyway. `GapFlag.kind` gains `secret_quarantined` and
  `source_tombstoned` (a model change, not a frozen protocol). **No H6 finding.**

### 5.2 Blast radius
- **Measured:** `python3 .agents/scripts/hyper_ledger.py impact --files
  src/hakf/connectors/base.py,src/hakf/connectors/config.py,src/hakf/curate/stage_a.py,src/hakf/store/git_markdown.py,src/hakf/queue/flags.py,src/hakf/core/models.py,src/hakf/bench.py,src/hakf/cli.py,pyproject.toml`
  touches `hakf_connectors`, `hakf_core_models`, `hakf_scaffold`, `hakf_store` and `hakf_surface`;
  the radius covers all 16 nodes (`hakf_live` included).
- **Floor:** every slice reruns the full offline suite; 616 passed, 7 skipped is the floor.
- **New files by node (proposed; resolve settles ownership):**
  - `hakf_connectors`: `src/hakf/connectors/{http.py,secrets.py,scanner.py,github.py,slack.py,
    slack_socket.py}`, `tests/fixtures/connectors/**`,
    `tests/unit/test_{scanner,github,slack,slack_socket,transport}.py`.
  - `hakf_scaffold` (slice 4): `pyproject.toml` (`[slack]`, `[github]`), `uv.lock`,
    `licenses/allowlist.toml`.
  - `hakf_store`: `src/hakf/store/purge.py`, `tests/unit/test_purge*.py`.
  - `hakf_surface`: CLI verbs `ingest`, `quarantine list`, `scan-secrets`, `purge`.
  - `hakf_live`: `src/hakf/live/connectors.py`; `tests/live/test_{slack,github}_live.py` stay with
    `hakf_scaffold` (R212 rule).

### 5.3 Execution order
1 → 2 → 3 → 4 → (5, 6, 7 in any order, one at a time) → 8 → 9 → 10 → 11 → 12. Dependencies: 2
needs 1 (both edit Stage A meta); 5 and 6 need 3 and 4; 8 needs 2, 5 and 6; 9 needs 2 and 8; 10
needs 3 and 8; 11 needs 5, 6, 9 and 10; 12 needs 11. Slice 4 runs early, so a failed lock change
triggers the §3 fallback before any connector is built on the extras.

### 5.4 Contracts
- **Scanner patterns (v1; `pattern_id` in brackets):** Slack `xox[abpors]-[A-Za-z0-9-]{10,}`
  [`slack_token`], `xapp-[0-9]-[A-Za-z0-9-]{10,}` [`slack_app_token`], `https://hooks.slack.com/services/…`
  [`slack_webhook`]; GitHub `gh[pousr]_[A-Za-z0-9]{36,}` [`github_token`], `github_pat_[A-Za-z0-9_]{22,}`
  [`github_pat`]; Anthropic `sk-ant-[A-Za-z0-9_-]{20,}` [`anthropic_key`]; OpenAI-style `sk-[A-Za-z0-9]{20,}`
  [`sk_key`]; HF `hf_[A-Za-z0-9]{30,}` [`hf_token`]; AWS `AKIA[0-9A-Z]{16}` [`aws_access_key`]; PEM
  `-----BEGIN [A-Z ]*PRIVATE KEY-----` [`private_key`]; JWT `eyJ[\w-]{10,}\.eyJ[\w-]{10,}\.[\w-]{10,}`
  [`jwt`]; entropy rule [`high_entropy`]: a ≥ 32-character base64/hex run with Shannon entropy ≥ 4.0
  within 20 characters after `key|token|secret|password|passwd|bearer` (case-insensitive). The table
  carries `scanner_version: 1`; a pattern change bumps it.
- **State store additions** (`connector_state.sqlite`, created if absent; no existing table changes):
  `quarantined_chunks(chunk_hash PK, connector_id, source_id_sha256, section_path_sha256, pattern_id,
  scanner_version, ts)`, `source_tombstones(source_id, connector_id, ts, PK(source_id))`,
  `slack_messages(channel, ts, content_sha256, last_seen, PK(channel, ts))`,
  `purged_sources(source_id_sha256 PK, purge_id)`, `purged_chunks(chunk_hash PK, purge_id)`.
- **Purge plan** (printed and hashed): `{kind, target_sha256, revision, nodes: [ids], counts:
  {node_files, edge_files, snapshots, staged_bundles, flag_lines, resolution_lines, discard_lines,
  work_items, processed_chunks}, git_tracked_paths: [..]}`; `plan_sha256` = sha256 of its canonical
  JSON. The plan prints node ids (the human must see what goes) but never node text.
- **Purge tombstone:** `queue/purges.jsonl` as in US-315, written with `flock` + one `write()` +
  fsync.
- **Envelopes:** Slack `source_id = slack:<team_id>/<channel_id>/<thread_ts>`, `path` = the same
  string, `source_type: slack`. GitHub `github:<owner>/<repo>@<sha>`,
  `github:<owner>/<repo>#<number>`, `github:<owner>/<repo>#<number>/c<comment_id>`, `source_type:
  github`. `sha256` = sha256 of the envelope text.
- **Live layout:** `tests/candidate_outputs/v0.3.0/<run_id>/{run.json, slack_bundle.json,
  github_bundle.json, tombstones.json, quarantine.json, bench_packet_ingest.json}`; `run.json` names
  the connector ids, channel and repo ids (not names), counts and `hakf_version`; never a token, never
  message text outside the bundle files.

### 5.5 Dependencies
- **Two new optional extras (TJ, Q1 C):** `[slack] = slack-sdk` and `[github] = gidgethub`, added
  only by slice 4 under a one-time network grant for that slice alone, with R201 A's rules: licences
  verified from the actual wheels (and gidgethub's transitive tree), `uv lock`, the licence test
  passes, new entries pending TJ review, and any failure means no lock change. The network may be
  used only to download those wheels and their dependencies into a scratch dir and the uv cache, and
  to run `uv lock`. The repo `.venv` is never synced over the network.
- **Core stays unchanged.** Everything else new is stdlib (`urllib.request`, `ssl`, `subprocess`,
  `sqlite3`, `re`, `math`). `git` is an external executable invoked as a process; it is not a Python
  dependency and is not bundled.
- Licence rules unchanged: MIT core, the allowlist test fails closed, CPU torch, no `nvidia-*`,
  `[hnx]` only for hypernetx, MPL only unmodified.

### 5.6 Licence verification
- Slice 4 verifies `slack-sdk`, `gidgethub` and every package new to the lock from the wheel's
  licence file and metadata (`evidence` names which). The licences in §2 are unverified recollections
  until then.
- Fixtures are synthetic, written by the builder from the public API docs' response shapes, with
  invented ids and text. No content from any real workspace or repository.

### 5.7 Configuration and secrets
- Tokens are TJ's, read only from the environment at run time, through `read_token`.
- No seat reads, prints or stores a token; no test needs one; no code reads a token file
  (`~/.cache/huggingface/token` included). The v0.2.0 grep test extends to `xoxb-`, `ghp_` literals
  in `src/`.
- Test tokens are assembled at run time from fragments, so a full token-shaped literal never sits in
  the repo (it would trip GitHub's own push protection and the scanner's self-test).

### 5.8 Offline CI
- `UV_OFFLINE=1 uv run --frozen pytest -q`, socket guard on, no extras needed.
- `live` tests skip without `HAKF_LIVE=1`; under it, missing inputs fail with a named reason (R217
  rule carried).
- **Two offline runs.** The plain run installs no extras and stubs `slack_sdk` and
  `gidgethub` through `sys.modules`. The **extras run**,
  `UV_OFFLINE=1 uv run --frozen --extra slack --extra github pytest -q -m extras`, exercises the real
  `gidgethub.sansio` and the real `SocketModeClient` construction (a fake connection, no socket)
  from the uv cache that slice 4 filled. Builders and auditors run both from slice 5 on.
- `git` must be on `PATH` for slice 5's tests; if absent they **fail** with a named reason (they do
  not skip silently).

## 6. Negative Constraints
- **DO NOT** touch the network outside slice 4. **DO NOT** add any package to `uv.lock` or
  `pyproject.toml` other than slice 4's `[slack]`/`[github]` extras and their verified transitive
  packages; slice 12's `hakf` self-entry version bump is the only other permitted `uv.lock` change.
- **DO NOT** add `aiohttp`, `httpx`, `tornado`, `websockets` or `websocket-client`, or import
  gidgethub's async clients.
- **DO NOT** sync the repo `.venv` over the network.
- **DO NOT** read, print, log, store or put in a URL any token or env value; never read a token file.
- **DO NOT** write a scanner match anywhere: logs, flags, SQLite, staging, exceptions, test output,
  candidate outputs. Not its hash either.
- **DO NOT** let any agent, MCP tool, auto-promote path or test default reach `purge --apply`.
- **DO NOT** add purge to the `HypergraphStore` ABC or change any frozen protocol (H6).
- **DO NOT** let a tombstone or a scanner hit purge anything automatically.
- **DO NOT** record real Slack or GitHub content into `tests/fixtures/`; fixtures are synthetic.
- **DO NOT** edit `config/triage.yaml`, `benchmarks/baseline-v0.1.0.json`,
  `benchmarks/baseline-v0.2.0.json` or the plan's v0.2.0 Change Log lines.
- **DO NOT** change the Markdown, text or VTT chunkers' output (chunk hashes of existing instances
  must not churn).
- **DO NOT** give live connectors a default `acl_scopes`.
- **DO NOT** run `git fetch`/`pull` or any networked git command from `github_git`; never use
  `shell=True`.
- **DO NOT** read `tests/candidate_outputs/` or `spec/archive/`; no seat runs L0-L4 or promotes their
  output.
- **DO NOT** add a `Co-Authored-By` trailer to any commit.

## 7. Risks & Mitigation
| ID | Risk | Mitigation |
|---|---|---|
| R-301 | Synthetic fixtures drift from the real API shapes | L1/L2 run the same code paths live; a shape mismatch fails there and becomes a replan. Parsers ignore unknown fields and fail loudly on missing required ones |
| R-302 | Scanner false positives quarantine real knowledge | Quarantine is recoverable by the steward (the source is untouched; a later scanner version or an allow rule re-admits it); false negatives are the worse error, so the table errs wide |
| R-303 | Scanner false negatives let a token into the graph | Purge exists for exactly this; `hakf scan-secrets` finds what is already there |
| R-304 | Purge corrupts the store | Plan-sha exactness, fixed lock order, tmp-and-swap writes, per-step idempotent postconditions, the crash-injection matrix (US-317), and `hakf validate` after every test purge |
| R-305 | Purge over-removes under Q4 A | The plan lists every node first and the human must confirm the plan sha |
| R-306 | Content survives outside HAKF's reach | Stated and printed (D-302 step 9) |
| R-307 | Slack/GitHub rate limits stall ingestion | `Retry-After`-honouring backoff; cursors move only after a committed batch, so a stall loses nothing |
| R-308 | A rewritten git branch loses the cursor | Detected (cursor not an ancestor) and rescanned over the window; `processed_chunks` dedups |
| R-309 | Paired p95 is noisy on a laptop | Fixed iteration counts, warm-up runs, and the ratio recorded with both distributions; L4 is TJ's judgement |
| R-310 | v0.2.0's T5 merge-forward conflicts | No v0.3.0 slice edits those files (§6) |
| R-311 | `git` missing on a build machine | Slice 5 tests fail with a named reason; the runbook names `git` as a prerequisite |
| R-312 | A wheel fact fails in slice 4 (licence, transitive tree, `sansio` importing an HTTP library, Socket Mode needing a non-stdlib websocket) | No lock change; the §3 fallback; the lead decides on a replan or on stopping, and Socket Mode returns to TJ |
| R-313 | Socket Mode drops events while disconnected | Backfill runs on every reconnect over the 72 h lookback; `slack_messages` dedups |
| R-314 | A long-running watcher holds tokens in memory for hours | The `Secret` wrapper; no core dumps written by HAKF; L0 tokens are read-only and scoped to one test channel and repository |
| R-315 | The stubbed plain run hides library drift | The extras run against the real wheels (§5.8); L1/L2 live |

## 8. Success Metrics
- **Offline suite:** `UV_OFFLINE=1 uv run --frozen pytest -q` exits 0 with ≥ 616 passed; `ruff check`
  and `ruff format --check` clean; the licence test reports 0 forbidden or unknown; the extras run
  (§5.8) exits 0; `uv.lock` changes only by slice 4's verified `[slack]`/`[github]` packages
  (US-324) and slice 12's `hakf` self-entry version.
- **H6:** `tests/unit/test_protocols_frozen.py` passes at mission close, unchanged.
- **Purge and scanner tested (plan Done-when):** US-302/303 and US-312..317 pass.
- **Plan Done-when, gating the tag (each a record from L1-L4):**
  - **Live Slack thread → bundle (L1):** one staging bundle whose every node's provenance resolves to
    a `slack:` source id and ts in the test channel; the deleted reply has a tombstone and a flag.
  - **GitHub commit → bundle (L2):** one staging bundle whose nodes cite the commit sha (and the
    issue comment); every bundle passes `hakf judge`'s audit view.
  - **p95 under ingestion (L3; TJ, Q6 A):** `p95_ingest ≤ 1.10 × p95_idle` on TJ's machine in one
    session, with the v0.2.0 baseline recorded beside it.
  - **Secret scan clean:** the post-run scan of every L1-L3 output finds no env token value.
  - **Recorded (L4):** TJ's Change Log line names the run id and the result.
- **Placement:** the v0.3.0 tag follows the v0.2.0 tag.
