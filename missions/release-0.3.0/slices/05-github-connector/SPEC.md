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
hacf_status: compiled
node_id: hakf_connectors
parent: null
hacf_touches: [src/hakf/connectors/github.py, src/hakf/connectors/config.py, src/hakf/connectors/chunking.py, src/hakf/curate/stage_a.py, tests/unit/test_github.py, tests/unit/test_connectors.py, "tests/fixtures/connectors/github/**", spec/compiled/architecture.yml]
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

## 3. Implementation Plan (Task List)

- [ ] Task 1: failing config and `chunk_envelope` tests (hash pin first).
- [ ] Task 2: config section and `chunk_envelope`/`chunk_github`; Stage A switch.
- [ ] Task 3: failing `github_git` tests; implement.
- [ ] Task 4: synthetic API fixtures; failing `github_api` tests; implement over `sansio`.
- [ ] Task 5: the import test and the no-leak cases. Run the oracle (plain and extras runs).

## 4. The Negative Space (Constraints)

- **DO NOT** pass the process env to `git`, use `shell=True`, or run a networked git verb.
- **DO NOT** pass a token to `create_headers`, or put one in a header dict, URL or fixture.
- **DO NOT** import `gidgethub.aiohttp`/`httpx`/`tornado` or any async client.
- **DO NOT** record real GitHub content into fixtures; ids and text are invented.
- **DO NOT** give a repo entry a default `acl_scopes`.
- **DO NOT** change the Markdown, text or VTT chunkers' output.

## Proof contract

- [ ] Commits ingest once with cursor, rewrite rescan and shallow-clone refusal (tests).
- [ ] Issues, PRs and both comment kinds ingest through `sansio` and the fixture transport, with
  pagination, 304 and backoff (tests).
- [ ] The child env holds no token variable; no forbidden module is imported (tests).
- [ ] Existing `local_fs` chunk hashes are unchanged (test).
- [ ] The oracle (plain and extras runs) exits 0.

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
