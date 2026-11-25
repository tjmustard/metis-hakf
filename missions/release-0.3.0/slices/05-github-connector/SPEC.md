---
id: OPR.0.3.0.5
slice: 05-github-connector
mission: release-0.3.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Ingest GitHub commits through a locked-down local git subprocess and issues, PRs and comments through gidgethub.sansio over the HAKF transport, with cursors, fail-closed ACLs and source-type chunk dispatch that leaves existing chunk hashes unchanged."
depends_on: [OPR.0.3.0.2, OPR.0.3.0.3, OPR.0.3.0.4]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: hakf_connectors
parent: null
hacf_touches: [.gitignore, src/hakf/connectors/keyed.py, src/hakf/connectors/base.py, "src/hakf/queue/**", tests/unit/test_stage_a.py, tests/unit/test_keyed.py, src/hakf/connectors/github.py, src/hakf/connectors/config.py, src/hakf/connectors/chunking.py, src/hakf/curate/stage_a.py, tests/unit/test_github.py, tests/unit/test_connectors.py, "tests/fixtures/connectors/github/**", spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [env, "UV_OFFLINE=1", "UV_PROJECT_ENVIRONMENT=.venv-extras", uv, run, "--frozen", "--extra", slack, "--extra", github, pytest, "-q", "-m", extras], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: GitHub connectors (local git and the REST API through gidgethub.sansio)

## Intent

Ingest GitHub commits from a local clone through a locked-down `git` subprocess and issues, PRs,
issue comments and PR review comments through `gidgethub.sansio` over the HAKF transport, with
cursors, fail-closed ACLs, per-source-type chunking that leaves existing chunk hashes unchanged, and
no token or match ever leaving the parse step.

Context the builder needs:
- **Authority:** mission `SPEC.md` §5.0 R308, R309, R315, R317, R318, R319, R320; §5.1 D-304, D-309;
  §5.4 envelopes; US-301, US-303, US-305, US-306, US-309, US-310, US-327, US-328.
- **Ledger:** `hakf_connectors`. New `src/hakf/connectors/github.py`,
  `tests/unit/test_github.py`, `tests/fixtures/connectors/github/**`; edits
  `src/hakf/connectors/config.py` (the `github:` section), `src/hakf/connectors/chunking.py`
  (`chunk_envelope`, `chunk_github`), `src/hakf/curate/stage_a.py` (calls `chunk_envelope`).
- **Replan R338 (`HACF-Replan-Of: OPR.0.3.0.2`):** this slice also makes the quarantine's stored
  hashes and the `secret_quarantined` flag id keyed (requirement 8). Slice 02 is audited and its spec
  is unchanged; its code is edited here.
- **Code facts:** `chunk_source` dispatches on the path suffix (`chunking.py:140-147`); chunk hashes
  include `source_id` and `section_path` (`chunking.py:36-39`). Slice 3 gives `HttpTransport`,
  `FixtureTransport`, `with_backoff`, `read_token`, `ConnectorError`; slice 2 gives `scan` and the
  no-leak fixture; slice 4 locked `gidgethub` in `[github]`.

## 1. The Confidence Mandate

**Score: 9/10.** The API shapes are the public docs'; the fixtures are synthetic. Held back: the exact
`gidgethub.sansio` function signatures, which the builder reads from the locked wheel in
`.venv-extras` (no network) and pins with an `extras` test; L2 checks the live shapes.

## Mini-requirements

1. **Config (D-309):** `github: {token_env, repos: [{owner, repo, path?, acl_scopes, domain?,
   include?, rescan_days: 30}]}`, `extra="forbid"`; `acl_scopes` required and non-empty (US-309);
   `domain` through slice 1's validator.
2. **`github_git`:** `git -C <path> log --format=<NUL-separated fields> <cursor>..HEAD` via
   `subprocess.run([...], env=<allowlist>, shell=False)`; env allowlist `PATH`, `HOME`, `LANG`,
   `GIT_TERMINAL_PROMPT=0`, `GIT_CONFIG_NOSYSTEM=1`; flags `--no-ext-diff --no-textconv -c
   core.fsmonitor=false -c core.hooksPath=/dev/null`. Envelope text = subject + body + changed paths;
   a diff only for files matching the entry's `include` (default none), scanned per file.
   - Cursor = last sha. Not an ancestor (`git merge-base --is-ancestor`) or a missing object →
     rescan the last `rescan_days` and log the event (ids only). A shallow clone fails with a named
     reason. `git` absent from `PATH` fails the tests with a named reason.
   - Never `fetch`, `pull`, `clone` or any networked verb.
3. **`github_api`** (`[github]`; `MissingExtra` without it): `GET /repos/{o}/{r}/issues?state=all&since=`,
   `/issues/comments?since=` and `/pulls/comments?since=`, each one paginated sequence by `Link`,
   through `gidgethub.sansio` (`create_headers(requester)` **without** a token, `decipher_response`,
   rate-limit parsing) over `with_backoff(transport)`, with `auth=read_token(token_env)`. ETag
   conditional GETs: a 304 yields nothing. Cursor = max `updated_at` seen, minus a 5-minute overlap.
   An edited comment yields a new chunk. Comment deletions are not detected (v0.4.0, R318).
4. **Envelopes (§5.4):** `github:<o>/<r>@<sha>`, `#<n>`, `#<n>/c<id>`, `#<n>/r<id>`, `source_type:
   github`, `domain` from the entry. Parsed models set `hide_input_in_errors=True`; parse errors raise
   `ConnectorError` with ids only; each text field is scanned in the parse step and a hit is passed
   to Stage A for quarantine (never logged).
5. **Chunking (R315):** `chunk_envelope(env)` dispatches `github` → `chunk_github` (a commit is one
   chunk, `section_path: commit <sha12>`; an issue/PR body `issue #<n>`; a comment `comment <id>`;
   a review comment `review <id>`), `slack` → reserved for slice 6, else the unchanged
   `chunk_source`. Stage A calls `chunk_envelope`. A test pins existing `local_fs` chunk hashes.
6. **Import test (R320, US-328),** `extras`-marked: in a subprocess, importing
   `hakf.connectors.github` loads none of the forbidden modules.
7. **Tests:** a temp repo built in the test (`git init`, commits with fixed dates); fixture-transport
   pages, 304, 403/429 with `Retry-After` (fake clock); no `token_env` variable in the child env; the
   no-leak fixture with a planted token in a commit message and in a malformed API fixture.

8. **Keyed quarantine hashes (R338):** new `hakf.connectors.keyed`: `instance_key(root)` (creates
   `queue/state/instance_hmac.key`, 32 random bytes, mode 0600, on first use; reads it otherwise; never
   logs it) and `keyed_sha256(root, value: str) -> str` (HMAC-SHA256 hex). Stage A writes
   `quarantined_chunks.chunk_hash`, `source_id_sha256` and `section_path_sha256` as keyed hashes for
   every quarantined chunk (not only when that field matched), and the `secret_quarantined` flag id is
   `flag:secret-quarantined:<keyed_sha256(source_id + str(scanner_version))[:16]>`. A `state_meta`
   table holds `keyed_hash=1`; when it is absent on open, existing `quarantined_chunks` rows are deleted
   and the marker is set. If the key file is missing while `quarantined_chunks` (or, later, `purged_*`)
   rows exist, Stage A raises `MissingInstanceKey`. **Tests:** a source id and a section path that are
   themselves a planted token (21 shapes, reuse slice 02's fixture): neither the plain sha256 of the
   token, nor of the source id or section path, nor its first 16 hex, appears in the SQLite file,
   `-wal` or `flags.jsonl`; two instances give different stored values for the same chunk; the flag is
   still deduplicated within one instance; the migration deletes old rows once; the key file is 0600
   and never appears in captured output; the missing-key refusal.
   **Never committed (R338 amendment):** add `**/queue/state/` to `.gitignore` (nothing tracked lives
   under any `queue/state/`; confirm with `git ls-files`, and stop and report if that changed). A test
   asserts that `git check-ignore -q examples/reaction-screening/queue/state/instance_hmac.key` and
   `git check-ignore -q <tmp-instance-inside-repo>/queue/state/instance_hmac.key` both exit 0.

## 3. Implementation Plan (Task List)

- [x] Task 1: failing config and `chunk_envelope` tests (hash pin first).
- [x] Task 2: config section and `chunk_envelope`/`chunk_github`; Stage A switch.
- [x] Task 3: failing `github_git` tests; implement.
- [x] Task 4: synthetic API fixtures; failing `github_api` tests; implement over `sansio`.
- [x] Task 5: the import test and the no-leak cases.
- [x] Task 6 (R338): failing keyed-hash tests, then `keyed.py`, the Stage A and flag-id change, the
  migration and the `.gitignore` entry with its test. Run the oracle (plain and extras runs).

## 4. The Negative Space (Constraints)

- **DO NOT** pass the process env to `git`, use `shell=True`, or run a networked git verb.
- **DO NOT** pass a token to `create_headers`, or put one in a header dict, URL or fixture.
- **DO NOT** import `gidgethub.aiohttp`/`httpx`/`tornado` or any async client.
- **DO NOT** record real GitHub content into fixtures; ids and text are invented.
- **DO NOT** give a repo entry a default `acl_scopes`.
- **DO NOT** change the Markdown, text or VTT chunkers' output.
- **DO NOT** commit, log, print, copy or snapshot the instance key, or store any unkeyed hash of a
  quarantined field (R338).

## Proof contract

- [x] Commits ingest once with cursor, rewrite rescan and shallow-clone refusal (tests).
- [x] Issues, PRs and both comment kinds ingest through `sansio` and the fixture transport, with
  pagination, 304 and backoff (tests).
- [x] The child env holds no token variable; no forbidden module is imported (tests).
- [x] Existing `local_fs` chunk hashes are unchanged (test).
- [x] No plain hash of a quarantined field or its flag-id derivation is stored; the key is per
  instance and 0600 (R338 tests).
- [x] `git check-ignore` covers the key at the example path and at any depth (test).
- [x] The oracle (plain and extras runs) exits 0.

## Source material

- `missions/release-0.3.0/SPEC.md` §5.0 R315, R317-R320; §5.1 D-304; §5.4
- `src/hakf/connectors/chunking.py:36-39, 140-147`, `src/hakf/curate/stage_a.py:39-64`
- GitHub REST docs (issues, issue comments, pull review comments; `Link` and rate-limit headers),
  read for shapes only

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 3 (transport, credentials), slice 4 (`gidgethub` locked), slice 2 (scanner, through Stage A).
  Slice 8 wires it into `hakf ingest`; slice 11 runs it live.
