---
id: OPR.0.3.0.8
slice: 08-ingest-surface
mission: release-0.3.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Expose the connectors through hakf ingest over every configured connector, a lock-holding signal-safe hakf watch slack, hakf quarantine list and hakf scan-secrets, all printing ids, counts and locations only."
depends_on: [OPR.0.3.0.2, OPR.0.3.0.5, OPR.0.3.0.6, OPR.0.3.0.7]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: hakf_surface
parent: null
hacf_touches: [src/hakf/cli.py, tests/unit/test_cli.py, tests/unit/test_surface.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [env, "UV_OFFLINE=1", "UV_PROJECT_ENVIRONMENT=.venv-extras", uv, run, "--frozen", "--extra", slack, "--extra", github, pytest, "-q", "-m", extras], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Ingest surface (hakf ingest, hakf watch slack, quarantine list, scan-secrets)

## Intent

Expose the connectors to the operator: `hakf ingest` over every configured connector (or one), the
same path behind `hakf triage`/`curate`, a long-running `hakf watch slack` that holds a watch lock and
exits cleanly on signals, `hakf quarantine list` (counts only) and `hakf scan-secrets` over an existing
instance (counts and locations, never content).

Context the builder needs:
- **Authority:** mission `SPEC.md` §3 slice 8; §5.0 R303 (the watch lock), R308; US-304, US-326,
  US-303 (CLI output part).
- **Ledger:** `hakf_surface` (`src/hakf/cli.py`, `tests/unit/test_cli.py`, `tests/unit/test_surface.py`).
  It calls `hakf_connectors` code from slices 2, 5, 6 and 7 without changing its behaviour.
- **Code facts:** `_ingest` (`cli.py:364-377`) builds `LocalFsConnector` only; `triage` and
  `curate` call it. Sub-apps are registered at `cli.py:37-47`.

## 1. The Confidence Mandate

**Score: 9/10.** Wiring over tested connectors, with seams for the transport and the Socket Mode
client. Held back: signal handling under pytest; the tests drive `SlackWatcher`'s stop event and send
`SIGTERM` to a subprocess running a fake-client watcher, and record which.

## Mini-requirements

1. **`_build_connectors(root, only=None, transport=None, clock=None)`** returns `local_fs` plus every
   configured `github_git`, `github_api` and Slack backfill connector; connectors whose extra is
   missing are skipped with one named warning line (never an error for `ingest`); `only` selects by
   connector id and fails on an unknown id. `_ingest` iterates them in a fixed order; `triage` and
   `curate` keep calling `_ingest`.
2. **`hakf ingest [--connector <id>]`** prints per-connector counts (`new`, `quarantined`,
   `tombstoned`), never text, and exits 0; a `ConnectorError` exits 1 with its id-only message.
3. **`hakf watch slack`:** refuses without `[slack]` (`MissingExtra`, exit 2) or without the app token
   env var (named, exit 2); takes an exclusive `flock` on `state/.watch.lock` (a second watcher
   refuses; slice 9's purge refuses while it is held); runs `SlackWatcher`; on SIGINT/SIGTERM sets
   the stop event, closes the client and exits 0.
4. **`hakf quarantine list`:** counts by `connector_id` and `pattern_id` from `quarantined_chunks`
   (and `--json`), never text or hashes.
5. **`hakf scan-secrets [--root]`:** runs the scanner over node files in every retained snapshot,
   staged bundles, `flags.jsonl`, `resolutions.jsonl`, `discarded.jsonl` and `work_items.payload`;
   prints per location (`path` or `table:rowid`) the `pattern_id` counts only; exit 0 when clean, 3
   when anything matched. It never prints, logs or hashes a match.
6. **Tests:** fixture-transport ingest of GitHub and Slack fixtures through the CLI; the missing-extra
   skip line; the watch refusals; the watch lock; a planted token in an instance found by
   `scan-secrets` with no byte of it in stdout/stderr (the no-leak fixture).

## 3. Implementation Plan (Task List)

- [ ] Task 1: failing tests for `_build_connectors` and `hakf ingest`.
- [ ] Task 2: implement; keep `triage`/`curate` green.
- [ ] Task 3: failing tests for `watch slack` (fake client factory injected through an env-free test
  seam), then implement with the lock and signals.
- [ ] Task 4: `quarantine list` and `scan-secrets`, tests first. Run the oracle (plain and extras).

## 4. The Negative Space (Constraints)

- **DO NOT** print or log message text, a match or a token; output is ids, counts and paths.
- **DO NOT** make `ingest` fail because an optional extra is missing.
- **DO NOT** expose any of these verbs through the MCP server.
- **DO NOT** change connector behaviour here; a defect found is a note to the lead.

## Proof contract

- [ ] `hakf ingest` runs every configured connector through fixtures and prints counts (tests).
- [ ] `hakf watch slack` refuses correctly, holds its lock, and exits 0 on SIGINT/SIGTERM (tests).
- [ ] `quarantine list` and `scan-secrets` print counts and locations only (no-leak test).
- [ ] The oracle (plain and extras runs) exits 0.

## Source material

- `missions/release-0.3.0/SPEC.md` §3 slice 8, §5.0 R303, R308
- `src/hakf/cli.py:37-47, 364-377`

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slices 2, 5, 6 and 7. Slice 9 uses the watch lock; slices 10 and 11 use `hakf ingest`.
