---
id: OPR.0.3.0.6
slice: 06-slack-connector
mission: release-0.3.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Ingest Slack threads through Socket Mode push (a pure handler writes content-free intents to a durable inbox before the ack, a worker fetches and commits) and a stdlib polling backfill over tracked threads, sharing one dedup table, with deletions inferred only from complete reads, tombstones and a mass-deletion cap."
depends_on: [OPR.0.3.0.2, OPR.0.3.0.3, OPR.0.3.0.4, OPR.0.3.0.5]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: hakf_connectors
parent: null
hacf_touches: [src/hakf/connectors/slack.py, src/hakf/connectors/slack_socket.py, src/hakf/connectors/config.py, src/hakf/connectors/chunking.py, src/hakf/connectors/base.py, src/hakf/curate/stage_a.py, "src/hakf/queue/**", src/hakf/core/models.py, tests/unit/test_slack.py, tests/unit/test_slack_socket.py, tests/unit/test_models.py, "tests/fixtures/connectors/slack/**", spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [env, "UV_OFFLINE=1", "UV_PROJECT_ENVIRONMENT=.venv-extras", uv, run, "--frozen", "--extra", slack, "--extra", github, pytest, "-q", "-m", extras], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Slack connector (Socket Mode push into a durable inbox, polling backfill)

## Intent

Ingest Slack threads two ways that share one dedup table: Socket Mode push, where a pure handler turns
each event into a content-free intent that is stored and then acked, and a worker fetches and commits
the thread; and a stdlib polling backfill over tracked threads that catches edits and deletions of any
reply and infers a deletion only from a complete read, with tombstones and capped mass deletions.

Context the builder needs:
- **Authority:** TJ, v0.3.0 Q3 B (Socket Mode push via `slack-sdk`, an `xapp-` token, a long-running
  process; polling with the 72 h lookback as backfill). Mission `SPEC.md` §5.0 R308, R309, R313,
  R314, R315, R320; §5.1 D-305, D-306, D-309; §5.4 tables and envelopes; US-301, US-303, US-307,
  US-308, US-309, US-310, US-325, US-328.
- **Ledger:** `hakf_connectors` (new `src/hakf/connectors/slack.py` for config, envelopes, backfill,
  worker; new `src/hakf/connectors/slack_socket.py` for the handler and the client seam;
  `chunking.py` `chunk_slack`; `base.py` tables; `tests/unit/test_slack.py`,
  `tests/unit/test_slack_socket.py`, `tests/fixtures/connectors/slack/**`), `hakf_core_models`
  (`GapFlag.kind` gains `source_tombstoned`, `suspicious_mass_deletion`).
- **Seams:** slice 3's transport for `conversations.history`/`replies` (bot token, stdlib, works
  without `[slack]`); slice 5's `chunk_envelope` (add the `slack` branch); slice 2's scanner.
  The CLI verb `hakf watch slack` is slice 8's; this slice builds `SlackWatcher` with injectable
  client, clock and stop event.

## 1. The Confidence Mandate

**Score: 9/10.** Every path is seam-tested with synthetic events and pages. Held back: the
`slack_sdk.socket_mode.builtin.SocketModeClient` constructor and listener API, which the builder
reads from the locked wheel in `.venv-extras` and pins with an `extras` test (construction with a
fake connection, no socket); L1 checks the live behaviour.

## Mini-requirements

1. **Config (D-309):** `slack: {team_id, token_env, app_token_env, lag_window_hours: 72,
   max_inferred_deletions: 5, channels: [{id, acl_scopes, domain?}]}`; `acl_scopes` required
   (US-309); `domain` validated (slice 1).
2. **Tables (§5.4):** `slack_messages`, `slack_threads`, `slack_inbox`, `source_tombstones`, created
   if absent; no existing table changes.
3. **Envelope and chunks (R315):** one envelope per thread, `source_id = path =
   slack:<team_id>/<channel>/<thread_ts>`; text = canonical JSON lines `{ts, user, text}` sorted by
   ts; `chunk_slack` → one chunk per message, `section_path: msg <ts>`, chunk text = the message text.
   Bot messages and subtypes (`channel_join`, `channel_leave`, `bot_message`, …) are skipped.
4. **Handler (R314):** `SlackEventHandler.handle(envelope) -> Intent | None` is pure (no I/O):
   `message` → `new`, `message_changed` → `edit`, `message_deleted` → `delete`, for configured
   channels only; intents carry `channel`, `ts`, `thread_ts`, `kind` and the envelope id, never text.
   The socket listener inserts the intent into `slack_inbox` and **then** acks; ignored events are
   acked too.
5. **Worker:** drains `slack_inbox`: `new`/`edit` fetch the thread with `conversations.replies`, scan
   in the parse step, and commit through Stage A per thread batch; `delete` records a tombstone
   directly. `processed_at` is set in the same transaction as the commit, so a kill loses nothing
   acked.
6. **Backfill (R313):** `conversations.history` with `oldest = cursor − lag_window`, fully paginated;
   then `conversations.replies` for every thread whose parent is in the window or whose
   `last_activity` (from history, push or a previous fetch) is within the window. It runs on start,
   on every reconnect and from `hakf ingest`. `slack_messages` dedups against push: a message seen
   both ways is enqueued once; an edit (new content sha) yields a new chunk; the old chunk stays
   processed.
7. **Deletions (D-306, R313):** explicit `message_deleted`, or a message present in `slack_messages`
   and absent from a **complete, error-free** read of its thread (every page fetched, no
   `not_in_channel`, no error, no retry exhaustion). Each yields one `source_tombstones` row and one
   `source_tombstoned` flag, `node_refs` = the current nodes whose provenance cites that message's
   source. More than `max_inferred_deletions` inferred in one run → one `suspicious_mass_deletion`
   flag and no tombstones from that run. Explicit `message_deleted` events are not capped.
   Tombstones never purge.
8. **Credentials and logs (R308, R309):** the bot token goes only as `auth=` to the transport; the
   app token is unwrapped once, at `SocketModeClient(app_token=…)`; the `wss://` URL is never logged
   (`quiet_http_loggers()` before connecting; a test with `caplog` at DEBUG). Adding the
   `SocketModeClient` `.reveal()` site means updating
   `tests/unit/test_transport.py::test_only_the_urllib_transport_unwraps_a_secret` to allow exactly
   that one new site and no other (R339).
9. **Watcher:** `SlackWatcher(config, client_factory, clock, stop_event)` connects, runs a backfill on
   connect and on every reconnect, runs the worker, and closes the client on stop. `MissingExtra`
   without `[slack]`; `MissingCredential(app_token_env)` without the app token.
10. **Import test (R320),** `extras`-marked: importing `hakf.connectors.slack_socket` in a subprocess
    loads none of the forbidden modules.
11. **Tests:** synthetic `events_api` envelopes and API pages; a fake client and fake clock; a
    reconnect triggers one backfill; one message via push and backfill is enqueued once; a non-last
    reply edit and delete found by backfill; a truncated read infers no deletion; the cap; the
    no-leak fixture with a planted token in a message and in a malformed event.

## 3. Implementation Plan (Task List)

- [ ] Task 1: failing config, table and `chunk_slack` tests; implement.
- [ ] Task 2: failing handler and inbox tests; implement the pure handler and the ack order.
- [ ] Task 3: failing worker and backfill tests (fixture pages); implement.
- [ ] Task 4: deletions, tombstones and the cap; tests first.
- [ ] Task 5: `SlackWatcher` with the fake client; the import and no-leak tests. Run the oracle
  (plain and extras runs).

## 4. The Negative Space (Constraints)

- **DO NOT** store message text in `slack_inbox`, or anything before the scanner has run.
- **DO NOT** do I/O in `SlackEventHandler.handle`.
- **DO NOT** infer a deletion from an incomplete or errored read.
- **DO NOT** let a tombstone purge anything.
- **DO NOT** import `aiohttp`, `websockets` or `websocket`, or open a socket in a test.
- **DO NOT** record real Slack content in fixtures.

## Proof contract

- [ ] Push events become inbox intents before the ack; the worker commits them; nothing acked is
  lost on a kill (tests).
- [ ] Backfill catches non-last reply edits and deletes; push and backfill dedup (tests).
- [ ] Deletion inference only on complete reads; the mass-deletion cap (tests).
- [ ] No token or `wss://` URL in any output; no forbidden import (tests).
- [ ] The oracle (plain and extras runs) exits 0.

## Source material

- `missions/release-0.3.0/SPEC.md` §5.0 R313, R314, R315; §5.1 D-305, D-306; §5.4
- RedTeam report RT-313, RT-314
- Slack API docs (`conversations.history`, `conversations.replies`, Socket Mode `events_api`
  envelopes, the 3 s ack), read for shapes only

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slices 2, 3, 4 and 5 (`chunk_envelope`). Slice 8 adds `hakf watch slack` and `hakf ingest`;
  slice 11 runs it live.
