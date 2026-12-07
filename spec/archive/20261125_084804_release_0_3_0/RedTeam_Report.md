---
hacf_type: RedTeamReport
target: spec/active/Draft_PRD.md (HAKF v0.3.0 SuperPRD, hacf_status draft) and HAKF_Living_Master_Plan.md (uncommitted v0.3.0 edits)
base: 22c3b71 (branch feature/hakf-v0.3.0)
author: spec-red-team@metis-hakf-hacf (row qitem-20261125161918-0175b6df)
date: 2026-11-25
---

# Red Team Report: HAKF (Metis) v0.3.0

**What this report is for:** spec-resolve triages it into the v0.3.0 mission. Findings are numbered
`RT-3xx` (Draft) and `MP-3xx` (master plan). Each finding has a severity, the Draft section it hits,
the evidence (file:line at `22c3b71`) and a concrete recommendation. TJ's v0.3.0 Q1-Q6 answers are
binding and are not re-litigated here. Only how the Draft implements them is attacked.

**How this was checked:**
- **Read:** the Draft in full, the plan diff (`git diff HAKF_Living_Master_Plan.md`), and the code that
  the Draft's claims rest on: `connectors/{base,config,chunking}.py`, `curate/{stage_a,synth,discard,curator}.py`,
  `store/git_markdown.py`, `queue/{flags,resolutions}.py`, `gates/trust.py`, `core/models.py`,
  `mcp_server.py`, `cli.py`, `live/outputs.py`, `tests/unit/{test_protocols_frozen,test_licences,test_nli_adapter}.py`,
  `pyproject.toml`, and `missions/release-0.2.0/{SPEC,NOTES}.md`.
- **Ledger:** `hyper_ledger.py impact` reproduces the Draft's blast radius: 5 nodes touched, all 16
  nodes in the radius, none unmapped.
- **Code graph:** `hyper_codegraph.py search` returned `status: stale_index`, so call sites were found
  with grep.
- **Lore:** `hyper_lore.py list --json` shows every node PROPOSED with `origin: agent`, `binding: false`.
  No finding overrides a binding node. Where the Draft amends a PROPOSED ADR, the finding says so.
- **Offline suite:** `UV_OFFLINE=1 uv run --frozen pytest -q` at `22c3b71`; the result is at the end.

## Summary by severity

| Severity | Draft (RT) | Plan (MP) |
|---|---|---|
| Critical | 1 | 0 |
| High | 12 | 0 |
| Medium | 15 | 2 |
| Low | 8 | 4 |
| **Total** | **36** | **6** |

## Findings index

| # | Sev | Section | Finding (one line) |
|---|---|---|---|
| RT-301 | **Critical** | D-302 steps 3, 8; US-317 | A crashed purge cannot be resumed: the rerun's recomputed plan sha differs, so guard 3 refuses. No durable record exists until the last step |
| RT-302 | High | D-302 step 4 | The lock order misses the real writers: curate staging, Stage A, MCP `flag`, `flag dismiss`. A tmp+rename rewrite of `flags.jsonl` silently loses concurrent appends |
| RT-303 | High | D-302 steps 4, 7, 8 | `VACUUM` cannot run inside the held `BEGIN IMMEDIATE`. Committing first opens a re-ingest window before the denylist exists, and the watcher hits "database is locked" |
| RT-304 | High | D-302 step 6; US-317 | Rewriting older snapshots in place races lock-free readers, and the rewritten snapshot keeps its ETag |
| RT-305 | High | §5.4 purge plan; US-312 | Node ids are derived from content (`node:<domain>:<slug(title)>`), so the "never content" plan prints the secret it exists to remove |
| RT-306 | High | D-302; Q4 A scope | Undefined: the trust ledger built from purged nodes, hyperedges shared with unrelated nodes, and the snapshot manifests' `bundle_ids` |
| RT-307 | High | §5.4 scanner patterns | False negatives on common shapes (`sk-proj-`, `xoxe-`, `ASIA`, PGP keys, URL credentials). The hex entropy rule can never fire |
| RT-308 | High | D-303; US-303 | The scanner runs after connector parsing: pydantic errors, parser exceptions and slack_sdk DEBUG logs leak the text first |
| RT-309 | High | D-307; US-310 | `gidgethub.sansio.create_headers` takes the raw token, and the header dict travels through the transport Protocol, so "unwrapped only in UrllibTransport" is false |
| RT-310 | High | §5.8 extras run | `uv lock` does not guarantee wheels in the cache. The extras run also installs into the repo `.venv`, which breaks the premise of the plain run |
| RT-311 | High | §3 slices 10, 12; "What closes what" | Slice 12 waits on the v0.2.0 release commit, which waits on TJ, so the mission close is TJ-gated. Slice 10 stamps `baseline_for: "0.1.0"` |
| RT-312 | Medium | US-319 | The sha pin on `baseline-v0.2.0.json` collides with v0.2.0 T5, which promotes a baseline into `benchmarks/` |
| RT-313 | High | D-305 backfill; US-308 | Backfill misses edits and deletes of non-last replies, and new replies on threads older than 72 h. A truncated window raises false tombstones |
| RT-314 | Medium | D-305; US-325 | The "pure" handler makes a `conversations.replies` network call. Ack-after-commit conflicts with Slack's 3 s ack deadline |
| RT-315 | Medium | US-307; Stage A | No chunker dispatch for Slack or GitHub: `chunk_source` routes on the path suffix, so a Slack ts suffix gets the plain-text chunker |
| RT-316 | Medium | US-316; §5.4 denylists | A denylist keyed by `source_id` blocks a purged thread's future replies forever, and a cleaned local file. This contradicts "unchanged source" |
| RT-317 | Medium | D-304 `github_git` | `git log` inherits TJ's token env, and repo config (`diff.external`, textconv, fsmonitor) can run programs |
| RT-318 | Medium | D-304, D-306 | No mechanism detects a deleted issue comment. PR review comments are not covered. The per-issue comment fetch has an N+1 cost |
| RT-319 | Low | US-305; D-309 | The "configured window" for a rewritten branch is not in the config schema. Missing or gc'd cursor and shallow clones are undefined |
| RT-320 | Medium | §2.1; US-324 | "sansio only" has no enforcing test. The Python 3.10+ universal lock needs a per-Python import check. `test_licences.EXTRAS` is hard-coded |
| RT-321 | Medium | §6 vs §5.4 | "Not its hash either" contradicts `quarantined_chunks.chunk_hash` and `slack_messages.content_sha256` |
| RT-322 | Medium | R-302; US-304 | The "allow rule" that would re-admit quarantined content does not exist anywhere in the Draft |
| RT-323 | Low | D-303 | No bound on scanner input size or worst-case time over adversarial Slack text or large diffs |
| RT-324 | Low | D-303; slice 12 docs | README placeholders like `xoxb-your-bot-token` match the Slack pattern |
| RT-325 | Medium | §5.8 live; US-323 | The post-run secret scan only sees env vars whose names contain KEY, TOKEN or SECRET, but the config names the token vars freely |
| RT-326 | Low | §3 TJ-run text | Stale numbering: "slice 10 refuses one inside it" is slice 11. `live/outputs.py:inside_repo` already exists |
| RT-327 | Medium | D-302 steps 6, 7; US-316 | Purge debris (`.purge-trash-*`) is not cleaned, the retention count drops mid-crash, removed bundle ids go unrecorded, and whole bundles are deleted |
| RT-328 | Medium | D-302 step 2; US-313 | A TTY is not evidence of a human on this rig: seats run in PTYs and `rig send` types into them |
| RT-329 | Low | US-315; §5.4 | `target_sha256` and `source_id_sha256` are unsalted hashes of guessable ids, so they are pseudonymous, not secret |
| RT-331 | Low | US-315 | A free-text `--reason` can restate the purged content, and the scanner will not catch prose |
| RT-332 | High | D-302 step 6 | Older snapshots are recompiled with today's canon (`_registry()`), so the compile can fail mid-purge or contradict the manifest's `canon_sha256` |
| RT-333 | Medium | US-318; L3 | The ingest load barely touches the packet read path. The load, order and iteration counts are unspecified |
| RT-334 | Low | US-319 | A relative `--out` changes CLI behaviour, and v0.2.0 runbook commands depend on the old resolution |
| RT-335 | Medium | US-324 | "Other resolutions unchanged" is undefined. US-324..326 have no priority |
| RT-336 | Low | §4 | US ordering: US-323 comes after US-326, and US-324..326 have no priority column |
| RT-337 | Medium | §1; R-310 | The merge-forward will conflict on `uv.lock`, `pyproject.toml`, README and CHANGELOG, not only the three files the Draft protects |
| MP-301 | Medium | Change Log | "Follow-ups placed" cites slices 1/9/11 and "11 overnight slices". The Draft is 1/10/12 of 12 |
| MP-302 | Medium | v0.3.0 Done-when | "The mission can close on the overnight slices" is false while slice 12 waits on the v0.2.0 release (RT-311) |
| MP-303 | Low | v0.3.0 Done-when | The purge Done-when lists fewer locations than US-314's whole-root byte search |
| MP-304 | Low | v0.3.0 | The plan said "local git diff first", but the Draft defaults to no diffs and the narrowing is not recorded |
| MP-305 | Low | v0.2.0 record | Honest, with one wording nit: "4 replans R228-R232" names five ids |
| MP-306 | Low | TJ-run split | The L3 load is undefined under Socket Mode (it does not poll). L0 omits inviting the bot to the channel |

(RT-330 is not a finding: the H6 claim was checked and holds. See "Verified claims".)

---

## 1. Introduction & Goals Analysis

* **Clarifying Questions:**
  - Problem item 4 says "nothing can remove content". Does v0.3.0 intend purge to cover
    `trust_ledger.json` history rows and the snapshot `manifest.json` `bundle_ids`? Both live inside
    every snapshot (`git_markdown.py:351-366`, `gates/trust.py:62`). See RT-306.
  - Problem item 5: is `baseline-v0.3.0.json` meant to be written before the version bump? See RT-311.
* **What-If Scenarios:**
  - **v0.2.0 T5 edits `benchmarks/`.** v0.2.0 T5 "promotes the live triage baseline into `benchmarks/`"
    (`missions/release-0.2.0/SPEC.md:130`). If it rewrites `baseline-v0.2.0.json`, US-319's sha pin
    fails at the merge-forward (RT-312).
* **Points for Improvement:**
  - Name every file the v0.2.0 release commit and T5 touch, not just three (RT-337).

## 2. Confidence Mandate / Decisions Analysis

* **Clarifying Questions:**
  - §2.1 says `slack_sdk.socket_mode.builtin` is stdlib-based. Does slice 4 also check that slack_sdk's
    DEBUG logging does not emit request headers or the `wss://` connection URL? That URL carries a
    connection ticket. See RT-308 and RT-309.
  - Is "`gidgethub.sansio` imports no HTTP library" checked on every Python the universal lock
    covers (`requires-python = ">=3.10"`, `pyproject.toml:13`), including 3.13+, where stdlib `cgi` is
    gone? Whether any gidgethub release imports `cgi` is unverified: check it from the wheel (RT-320).
* **What-If Scenarios:**
  - **The wheels fail the check, so the §3 fallback fires.** Slice 6 then ships polling only, and
    RT-313's backfill gaps become the *only* path: edits and deletes of non-last replies are never
    seen.
* **Points for Improvement:**
  - Write the slice 4 import facts as executable assertions (RT-320), not as a reading of the wheel.

## 3. Scope Analysis

* **Clarifying Questions:**
  - **Slice 12 and the mission close.** Slice 12 bumps the version "after the v0.2.0 release commit
    ... has merged forward". That commit waits on TJ's T0-T5, so how can "No TJ-run step gates the
    mission close" hold? (RT-311, MP-302)
  - **"Slice 10 refuses one inside it".** The live harness is slice 11 (RT-326).
* **What-If Scenarios:**
  - **The overnight build finishes slices 1-11 while TJ has not run T0-T5.** Slice 12 cannot start, and
    the mission stalls with no TJ question open.
* **Points for Improvement:**
  - **RT-311 (High).**
    - **Evidence:** `pyproject.toml:7` and `src/hakf/__init__.py:3` read `0.1.0` at `22c3b71`. Slice 10
      writes `benchmarks/baseline-v0.3.0.json` with `baseline_for` taken from `hakf.__version__`, so the
      v0.3.0 baseline says `"0.1.0"`.
    - **Recommendation, part 1:** move the version bump to the slice before slice 10, setting `0.3.0`
      directly. The merge-forward of the v0.2.0 release commit then conflicts on one line, resolved in
      favour of `0.3.0` plus `uv lock --offline`.
    - **Recommendation, part 2:** slice 12 keeps only docs, so no TJ step gates the mission close.

## 4. User Stories Analysis

* **Clarifying Questions:**
  - **US-307.** Which code turns a Slack envelope into one chunk per message? `chunk_source` routes
    on the path suffix (`chunking.py:140-147`). A Slack path `slack:T/C/1732550000.123456` has the
    suffix `123456`, so it gets `chunk_text`, which splits by paragraph and leaves an empty
    `section_path` (RT-315).
  - **US-316.** Is a source re-admitted after its content changes, for example once the secret is
    removed from a local file? The denylist key is `sha256(source_id)`, so it never is (RT-316).
  - **US-324..326** have no priority column. **US-323** is listed after them (RT-336).
* **What-If Scenarios:**
  - **US-308.** The bot is removed from the channel (`not_in_channel`), or a page fetch fails
    mid-window. Every message "seen before and now absent" is tombstoned, and each tombstone's flag
    blocks HOTL for its templates (RT-313).
  - **US-313.** An agent seat runs in a PTY, sets `HAKF_ACTOR=human:…`, and types the target id back
    (RT-328).
* **Points for Improvement:**
  - **US-303.** Extend the harness to the connector parse path: malformed fixtures carrying a planted
    token, and `caplog` covering the `slack_sdk` and `urllib` loggers at DEBUG (RT-308).

## 5. Technical Specifications Analysis

### 5.1 D-302 purge

* **Clarifying Questions:**
  - **Which plan does a rerun compare against after a crash?** The plan holds `revision`, `nodes` and
    `counts`, and steps 5-7 change all three.
  - **Which processes are quiesced?** `hakf serve` (MCP) and `hakf watch slack` are long-running and
    take none of the three locks.
  - **Which canon do older snapshots recompile under?**
* **What-If Scenarios:**
  - **RT-301 (Critical): crash after step 5.**
    - **What happens:** a crash after step 5 (revision N+1 published) and before step 8. The operator
      reruns the same `--apply --plan-sha <sha>`.
    - **Why it refuses:** step 3 recomputes the plan. The revision is now N+1, the target nodes are
      gone from it, and the counts are lower, so the sha differs and purge refuses "with nothing
      written".
    - **The resulting state:** the instance is half-purged. Older snapshots, flags, SQLite and staged
      bundles still hold the content. There is no denylist, so the next ingest re-enqueues it. There
      is no tombstone, so no record says a purge started.
    - **Conclusion:** US-317 cannot pass as specified.
  - **RT-302 (High): concurrent writers.**
    - **Who is not locked out:** `hakf curate` stages bundles with no lock. `stage_bundle`
      (`git_markdown.py:265-312`) is lock-free, and only approve and discard take `curate_lock`
      (`approve.py:341,403`, `discard.py:111`). Flags are appended by the MCP `flag` tool
      (`mcp_server.py:421`), by Stage A (`stage_a.py:73`) and by the curator (`curator.py:307`).
      Resolutions are appended by `flag dismiss` (`cli.py:350`). Each takes only its own `flock` on the
      file.
    - **What goes wrong:**
      - An appender that opened the old `flags.jsonl` before purge's tmp+rename writes into the
        unlinked inode, so the flag is lost silently.
      - A curator that read work items before the purge stages a bundle holding the purged text after
        purge's step 7 scan.
    - **Conclusion:** "No curate, approve, promote or ingest runs during a purge" is false.
  - **RT-303 (High): SQLite.**
    - **The impossible step:** `VACUUM` inside the step-4 `BEGIN IMMEDIATE` raises "cannot VACUUM from
      within a transaction".
    - **The workaround opens a window:** committing in order to VACUUM releases the write lock before
      step 8 inserts `purged_sources`/`purged_chunks`. `hakf watch slack` can re-enqueue the source in
      that window.
    - **The watcher during the purge:** holding `BEGIN IMMEDIATE` for the whole snapshot rewrite makes
      the watcher's commits fail with "database is locked" (the sqlite3 default timeout is 5 s). What
      the watcher does then is unspecified.
    - **Readers:** `wal_checkpoint(TRUNCATE)` cannot truncate while another connection holds a read
      snapshot.
  - **RT-304 (High): readers during the rewrite.**
    - **Readers are lock-free:** `read()` resolves the pointer once, then lists `nodes/` and reads
      `hypergraph.json` with no lock (`git_markdown.py:217-260`).
    - **The mixed view:** a reader that resolved revision N before step 5 can list the old `nodes/` and
      then read the rewritten `hypergraph.json` after step 6's `old → trash, tmp → old`. That is a
      mixed view, against US-317.
    - **The ETag:** `_etag(revision, canon_sha)` (`git_markdown.py:98`) is the same for the rewritten
      N, so any cache keyed by that ETag keeps the content.
  - **RT-332 (High): recompiling with today's canon.** `_compile` uses `self._registry()`, the
    **current** `canon/` (`git_markdown.py:189, 430-437`). Recompiling N-2 under today's canon can fail
    if a template was removed or tightened, and the purge then aborts mid-step-6. Or it succeeds with a
    `hypergraph.json` that no longer matches the manifest's `canon_sha256`.
  - **RT-306 (High): unspecified side effects.**
    - **Trust ledger:** `trust_ledger.json` sits inside every snapshot. Its per-template counters and
      `HistoryRow(reason, bundle_id)` rows (`trust.py:32-58`) were earned partly from the purged nodes,
      and a template's HOTL state may rest on them.
    - **Hyperedges:** a hyperedge with endpoints in both the purged set and unrelated nodes is removed
      whole, changing unrelated nodes' neighbourhoods.
    - **Manifests:** `manifest.json` lists `bundle_ids` and per-file hashes.
    - **Coverage:** TJ's Q4 A list does not cover any of these, and the Draft is silent.
  - **RT-305 (High): ids leak content.**
    - **Ids are derived from content:** `node:{domain}:{_slug(title)}` (`synth.py:263-265`), with the
      title taken from the section path or text.
    - **When it bites:** in the case purge is built for (R-303: a scanner false negative), the secret
      can reach the title, then the id. From there it is printed in the plan, typed back by the human,
      and sits in shell history as `hakf purge node <id>`.
  - **RT-327 (Medium): crash debris and bundles.**
    - **Debris:** `_cleanup_leftovers` removes only `.tmp-*` and revisions above the pointer
      (`git_markdown.py:325-335`), so `.purge-trash-<id>` survives a crash holding the content.
    - **Retention:** a crash between `old → trash` and `tmp → old` leaves a retained revision missing,
      and the retention count drops, against Q5 A.
    - **Approve:** US-316's "approve refuses a removed bundle id" needs the removed ids recorded
      somewhere, and the tombstone schema has no field for them.
    - **Whole bundles:** bundles holding the target and unrelated nodes are deleted whole, and the plan
      does not list those unrelated nodes.
  - **RT-328 (Medium): "human only".** The ADR-0007 TTY confirmer is satisfied by any process in a
    PTY. Every seat on this rig runs in a PTY, and `rig send` types into it. Approve and discard share
    this limit, but purge is the only irreversible verb.
* **Points for Improvement:**
  1. **RT-301: add a purge journal.**
     - **Write it:** under the locks and before step 5, write
       `queue/purge-pending/<purge_id>.json` holding the plan, `plan_sha256`, `revision_before`, the
       removed bundle ids, and per-step done markers. It holds ids and hashes only, never content.
     - **Resume from it:** a rerun with the same `--plan-sha` resumes from the journal. It does **not**
       recompute the plan.
     - **Block other commands:** while a journal exists, curate, approve, promote, ingest, watch and the
       MCP `flag` tool refuse, naming the purge.
     - **Finish:** the tombstone is written, and then the journal is removed.
     - **Test:** US-317's fault matrix includes "crash after journal, before step 5".
  2. **RT-302: one documented lock order covering every writer.**
     - **The order:** curate lock → store lock → `flags.jsonl` flock → `resolutions.jsonl` flock →
       `discarded.jsonl` flock → state-store write.
     - **The JSONL rewrites:** done under the held flock, either as an in-place truncate and write, or
       with appenders re-checking `fstat` inode identity after acquiring the flock and reopening on a
       mismatch.
     - **Curate:** `curate` wraps `stage_bundle` in `curate_lock` and checks the denylists under it.
     - **Test:** a concurrent appender racing a purge loses no flag.
  3. **RT-303: one transaction for the SQLite changes.**
     - **The transaction:** row deletions plus the denylist inserts, in one transaction, committed.
     - **After it:** `PRAGMA secure_delete=ON`, `VACUUM` and `wal_checkpoint(TRUNCATE)`, with a raw-byte
       postcondition check that fails loudly when a reader blocks truncation.
     - **The watcher:** either purge refuses while a watcher is running (a pid or lock file the watcher
       holds), or the watcher sets `busy_timeout` and retries.
     - **Stage A:** checks the denylists inside the `commit_chunks` transaction, not before it.
  4. **RT-304, RT-332: rewrite older snapshots without recompiling or reusing names.**
     - **No recompile:** filter the purged nodes and edges out of the snapshot's `hypergraph.json`
       deterministically, and keep that snapshot's `canon_sha256`.
     - **Or a recorded canon:** recompile against a canon recorded per snapshot.
     - **New names:** publish each rewrite under a new directory name, and have the retained-revision
       index point at it.
     - **ETag:** put the manifest sha into the ETag (`_etag` is not in the H6 snapshot; verified).
     - **Readers:** add a test that a reader concurrent with step 6 sees one consistent view.
  5. **RT-305: redact ids in the plan.** Print node ids through the scanner and redact hits as
     `node:<domain>:<redacted sha8>`. Accept the target as a sha256 or from `--target-file`, and add a
     test that the plan, the tombstone and the refusal messages hold no planted canary.
  6. **RT-306: add the missing locations to the plan.**
     - **Counts:** `edge_files_affecting_unrelated` with those nodes' ids, `ledger_history_rows`, and
       the manifests.
     - **Ledger reasons:** scrub the reason text of ledger rows naming removed bundles.
     - **Counters:** whether to recompute the trust counters or leave them is a gap in TJ's Q4 A
       answer. Resolve should send it to TJ through `advisor-lead@kernel`, with a recommendation:
       leave the counters and raise a `purge_affected_template` flag per template.
  7. **RT-327:**
     - Add `.purge-trash-*` to the leftover cleanup and to the purge postconditions.
     - Record the removed bundle ids in the journal and in a `purged_bundles` table (ids are not
       content).
     - List the unrelated nodes inside deleted bundles in the plan.
  8. **RT-328: say it plainly.**
     - **State the limit:** in the README and the purge help, say that the TTY confirmer is not proof
       of a human.
     - **Defence in depth:** refuse `--apply` when `OPENRIG_SESSION_NAME` or another known agent-harness
       variable is set, and read the confirmation from `/dev/tty`, not stdin.
     - **Lore:** ADR-0007 (PROPOSED) should get this amendment.
  9. **Lore, ADR-0006.** Purge rewrites `flags.jsonl` and `resolutions.jsonl`, which ADR-0006 calls
     append-only. Resolve should record a proposed amendment to ADR-0006 ("append-only except a
     human purge, journalled in `purges.jsonl`") rather than override it silently. It is not binding
     today (PROPOSED, `origin: agent`).

### 5.1 D-303 scanner

* **Clarifying Questions:**
  - Is the scanner applied to `SourceEnvelope.path` and `source_id`? Both are stored in clear in
    `processed_chunks.source_id` and in the work item meta.
  - How is a quarantined chunk re-admitted? R-302 names an "allow rule" that is specified nowhere
    (RT-322).
* **What-If Scenarios:**
  - **RT-307 (High): false negatives.** None of these match:
    - OpenAI `sk-proj-…` and `sk-svcacct-…`: `sk-[A-Za-z0-9]{20,}` stops at the hyphen.
    - Slack rotating and refresh tokens, `xoxe-…` and `xoxe.xoxp-…`: `xox[abpors]` has no `e`.
    - AWS STS `ASIA…` keys: only `AKIA` is listed.
    - `-----BEGIN PGP PRIVATE KEY BLOCK-----`: the pattern needs `KEY-----`.
    - Credentials in URLs (`postgres://u:p@host`), Google `AIza…`, GitLab `glpat-`, Stripe
      `sk_live_`/`rk_live_`, npm `npm_`, PyPI `pypi-AgE…`.
    - The `slack_webhook` pattern is elided ("…"), so it is unspecified.
    - **The entropy rule:** hex has 16 symbols, so its Shannon entropy is at most log2(16) = **4.0**
      bits per character, and a real 32-64-character hex run measures about 3.5-3.9. "≥ 4.0" therefore
      never fires for hex secrets.
  - **A PEM body split from its header.** A chunk boundary separates the `-----BEGIN` line from the
    body. The body lines have no keyword nearby, so the entropy rule does not fire either.
  - **RT-308 (High): leaks before the scanner runs.**
    - **pydantic:** a fixture-shape mismatch (R-301: "fail loudly on missing required ones") raises a
      pydantic `ValidationError` inside the connector, before Stage A. Its message embeds
      `input_value=` with the message text.
    - **slack_sdk:** the same holds for slack_sdk DEBUG logs.
    - **Scope:** US-303 tests only Stage A.
  - **RT-323 (Low): adversarial input.** A Slack message of about 40 KB built to make the JWT pattern or
    the entropy window backtrack. This is unbounded today.
* **Points for Improvement:**
  - **RT-307:**
    - Widen the table to the shapes above.
    - Use per-alphabet entropy thresholds (for example, hex ≥ 3.0 over ≥ 32 characters, base64 ≥ 4.3).
    - Add a keyword-free rule for 64-character base64 lines in runs of 3 or more (PEM bodies).
    - Add one positive and one near-miss negative test per `pattern_id`.
    - Bump `scanner_version`.
  - **RT-308:**
    - Set `hide_input_in_errors=True` on every model a connector builds from remote data.
    - Connector exceptions carry ids and paths only.
    - Scan in the connector's parse step too (scan early, quarantine in Stage A).
    - US-303 covers the parse path and the `slack_sdk` loggers.
  - **RT-321 (Medium): the hash rule.** §6 says "not its hash either". Yet `quarantined_chunks.chunk_hash`
    and `slack_messages.content_sha256` are sha256 over text containing the match (`chunking.py:36-39`).
    Either state the carve-out (a hash over the match *plus context* is allowed), or use an HMAC with an
    instance-local key.
  - **RT-322:** specify a human-only `hakf quarantine allow <chunk_hash>`, or state that re-admission
    needs a new `scanner_version` and say how. Add an idempotent flag id per source, as
    `ratification_missing` does (`stage_a.py:66-70`).
  - **RT-323:** cap the scanned length per field, test the worst-case time, and scan diffs in windows.
  - **RT-324 (Low):** README and runbook placeholders must not match. `xoxb-your-bot-token` matches
    `xox[abpors]-[A-Za-z0-9-]{10,}`, so use `<xoxb token>`.

### 5.1 D-304 GitHub

* **Clarifying Questions:**
  - How is a deleted issue comment detected (D-306)? `since=` never returns deleted comments, and there
    is no deletion feed (RT-318).
  - Are PR review comments (`/pulls/comments`) and commit comments in scope? The Done-when says "PRs".
  - What is the "configured window" for a rewritten branch (US-305)? D-309 has no such field (RT-319).
* **What-If Scenarios:**
  - **RT-317 (Medium): `git` runs with TJ's env.**
    - **The env:** `subprocess.run(["git", …])` inherits the environment, which holds TJ's Slack and
      GitHub tokens.
    - **The repo's programs:** `git log -p` (diffs for `include` globs) runs a repo-configured
      `diff.external` or textconv driver, and repo config can set `core.fsmonitor`.
  - **RT-319:** the cursor sha is gc'd, or the clone is shallow, so `<cursor>..HEAD` errors.
* **Points for Improvement:**
  - **RT-317:**
    - Pass an env allowlist: `PATH`, `HOME`, `LANG`, `GIT_TERMINAL_PROMPT=0`, `GIT_CONFIG_NOSYSTEM=1`.
    - Pass `--no-ext-diff --no-textconv -c core.fsmonitor=false -c core.hooksPath=/dev/null`.
    - Add a test that the child env holds no `token_env` variable.
  - **RT-318:**
    - Use `/repos/{o}/{r}/issues/comments?since=` (one paginated call, not one per issue).
    - Drop comment-deletion tombstones from v0.3.0, or define a re-list within the overlap.
  - **RT-319:**
    - Add `rescan_days` to the repo entry.
    - Check ancestry with `git merge-base --is-ancestor`.
    - A missing cursor object triggers the rescan.
    - A shallow clone fails with a named reason.

### 5.1 D-305 / D-306 Slack

* **Clarifying Questions:**
  - Is the envelope acked before or after the Stage A commit? US-326 implies after ("a kill loses only
    unacked events"), but Socket Mode wants the ack within 3 s.
  - Where does `team_id` for `source_id` come from? It is not in the D-309 config.
* **What-If Scenarios:**
  - **RT-313 (High): backfill gaps.**
    - **Reply edits and deletions:** backfill fetches replies only "for each thread whose
      `latest_reply` moved". Editing or deleting a non-last reply does not move `latest_reply`, so both
      are missed during a disconnect.
    - **Old threads:** a new reply on a thread whose parent `ts` is older than `cursor − 72 h` is not
      returned by `conversations.history`, which filters on the parent's ts.
    - **False deletions:** "seen before and absent now" over a window read that was truncated by rate
      limiting, `not_in_channel`, workspace retention or a failed page raises mass false tombstones.
  - **RT-314 (Medium): the handler.**
    - **Purity:** the handler is called "pure", yet D-305 has it resolve replies through
      `conversations.replies`, a network call.
    - **The ack deadline:** an ack after Stage A, the scanner and SQLite can exceed 3 s, especially
      while a purge holds the DB (RT-303), so Slack redelivers.
* **Points for Improvement:**
  - **RT-313:**
    - Track `reply_count` and the per-thread last fetch.
    - Re-fetch replies for every thread with any activity in the window, plus threads seen by push
      within the window.
    - Infer a deletion only from a complete, fully paginated, error-free window read, or from an
      explicit `message_deleted` event.
    - Cap inferred deletions per run, and raise one `suspicious_mass_deletion` flag instead of N
      tombstones.
  - **RT-314:**
    - **The handler:** a pure function from event to intent.
    - **The ack:** write the intent to a durable `slack_inbox` SQLite table, then ack (fast).
    - **A worker:** resolves threads and commits through Stage A.
    - **After a kill:** nothing acked is lost.
  - **RT-315 (Medium):** Stage A dispatches on `source_type` (`slack`, then `github`) before the suffix,
    with a test that the existing `local_fs` chunk hashes are unchanged.
  - **RT-316 (Medium): denylist semantics.**
    - **The key:** use `(source_id, chunk_hash)` or the source's `sha256`, not `source_id` alone.
    - **Re-admission:** add a human-only re-admit verb.
    - **Slack threads:** say what a purged thread means for its future replies.

### 5.1 D-307 credentials

* **What-If Scenarios:**
  - **RT-309 (High): more unwrap sites than D-307 allows.**
    - **gidgethub:** the API path builds headers with `gidgethub.sansio.create_headers(requester,
      oauth_token=…)`. That is a third unwrap site, and its `headers` dict, which holds
      `Authorization: token …`, then passes through `HttpTransport.request(method, url, headers,
      params)`, including `FixtureTransport` and any error path that formats the request.
    - **Socket Mode:** `apps.connections.open` returns a `wss://` URL with a ticket, which is
      credential-like.
* **Points for Improvement:**
  - **RT-309:**
    - Change the transport signature to `request(method, url, headers, params, auth: Secret | None)`.
    - Call `create_headers` with no token, and let `UrllibTransport` alone add `Authorization`.
    - `HttpResponse`/request `repr` redacts.
    - Add a test that `FixtureTransport` never receives a raw token, and that the wss URL is never
      logged.

### 5.2-5.3 Blast radius / order

* **Verified:** `hyper_ledger.py impact` gives the 5 touched nodes and a 16-node radius, as the Draft
  says.
* **RT-311 and RT-337** affect the order: the version bump must precede slice 10, and the
  merge-forward needs a named owner and time.
* **RT-337 (Medium): the merge-forward.**
  - **The conflicts:** the v0.2.0 release commit bumps `pyproject.toml` and the `uv.lock` self-entry,
    and v0.2.0 slice 11 and its fix-ups edited the README and CHANGELOG. Slices 4 and 12 edit the same
    files, so `uv.lock` will conflict textually.
  - **Recommendation:** the lead merges forward *before* slice 4 if the v0.2.0 tag exists by then, or
    else resolves `uv.lock` by re-running `uv lock --offline` after the merge, never by textual merge.
    Name it in the mission.

### 5.5-5.6 Dependencies and licences

* **Clarifying Questions:**
  - Does US-324's "core and the other extras' resolutions are unchanged" mean *no existing
    `[[package]]` version changes*? uv's universal resolver can move a shared transitive (for example
    `cryptography` or `typing-extensions`) when a new extra is added (RT-335).
* **Points for Improvement:**
  - **RT-320 (Medium): make "sansio only" enforceable.**
    - **Import test:** in a subprocess, import `hakf.connectors.github` and `hakf.connectors.slack_socket`,
      then assert that none of `aiohttp`, `httpx`, `tornado`, `websockets`, `websocket`,
      `gidgethub.aiohttp`, `gidgethub.httpx` or `gidgethub.tornado` is in `sys.modules`.
    - **Lock test:** those distributions are absent from `uv.lock`.
    - **Licence test:** add `slack` and `github` to `EXTRAS` in `tests/unit/test_licences.py:26`,
      which hard-codes the five existing extras.
    - **Slice 4:** run the import test on the lowest and highest Python it can reach offline, and
      record which.
  - **RT-335:**
    - Run `uv lock` with no upgrade flags.
    - The diff check is "only added packages, plus the new extras' markers. Any existing version change
      means stop" (TJ: "stop … if anything fails").
    - Give US-324..326 priorities (RT-336).

### 5.8 Offline CI

* **What-If Scenarios:**
  - **RT-310 (High): the extras run may not be offline-capable.**
    - **The cache may be empty:** `uv lock` can resolve from metadata alone, without putting full
      wheels in the cache. v0.2.0 already hit this: "scipy … were not in the uv archive cache"
      (`missions/release-0.2.0/NOTES.md:19`). Slice 4 downloads wheels to a *scratch dir*, not the
      cache, so `UV_OFFLINE=1 uv run --frozen --extra slack --extra github` can fail. That invites a
      networked sync outside slice 4.
    - **It changes the repo `.venv`:** that command installs the extras into the repo `.venv`, because
      `uv run` syncs inexactly. Later "plain" runs then have the real `slack_sdk` and `gidgethub`
      installed, and the tests for `MissingExtra` without `[slack]` become order-dependent across
      seats.
* **Points for Improvement:**
  - **RT-310:**
    - **Fill the cache:** under the grant, slice 4 runs
      `uv sync --frozen --extra slack --extra github` into a scratch `UV_PROJECT_ENVIRONMENT`.
    - **Exit criterion:** a second scratch sync with `UV_OFFLINE=1` succeeds.
    - **A separate env:** the extras run uses its own `UV_PROJECT_ENVIRONMENT` (`.venv-extras`,
      gitignored).
    - **Absent extras:** plain-run tests simulate them with `sys.modules[name] = None`, so they pass
      whatever is installed.
  - **RT-325 (Medium): the post-run scan.**
    - **The gap:** `scan_for_secrets` selects env vars whose names contain KEY, TOKEN or SECRET
      (`live/outputs.py:30-47`). `token_env` and `app_token_env` are free names.
    - **Fix:** the live harness adds the configured names explicitly.
    - **The runbook:** carry the v0.2.0 lesson that `tests/live/` run whole under `HAKF_LIVE=1` reaches
      pypi.org (`NOTES.md:27`). Target files by path.

## 6. Negative Constraints Analysis

* **Contradictions:**
  - §6's "not its hash either" contradicts §5.4's tables (RT-321).
  - "DO NOT sync the repo `.venv` over the network" holds, but §5.8's extras run mutates the repo
    `.venv` offline (RT-310).
* **Missing constraints:**
  - **DO NOT** run purge while a `purge-pending` journal exists, except as its resume (RT-301).
  - **DO NOT** pass the process env to `git` (RT-317).
  - **DO NOT** recompile an older snapshot under the current canon (RT-332).

## 7. Risks & Mitigation Analysis

* **R-303's mitigation is "purge exists"**, and that purge prints the content-derived id (RT-305). See
  also RT-307 on the false negatives the table misses.
* **R-304's mitigations do not cover the gaps found here:** the crash-resume deadlock (RT-301), the
  unlocked writers (RT-302) and the canon recompile (RT-332).
* **R-313** assumes the backfill catches what push missed. It does not for reply edits and deletes,
  or for old threads (RT-313).
* **Missing risks:**
  - The Socket Mode ack deadline (RT-314).
  - Mass false tombstones (RT-313).
  - Version-stamp ordering (RT-311).

## 8. Success Metrics Analysis

* **"`uv.lock` changes only by …"** needs RT-335's exact definition.
* **"The extras run exits 0"** needs RT-310's cache step.
* **"Secret scan clean … finds no env token value"** needs RT-325's configured names.
* **Mission close vs tag:** see RT-311 and MP-302.

---

## Master plan findings (`HAKF_Living_Master_Plan.md`, uncommitted)

- **MP-301 (Medium), Change Log 2026-11-25 "v0.3.0 architected".**
  - **The error:** "Follow-ups placed: … (slice 1); … `baseline_for` … (slice 9); the package version …
    (slice 11)", and "11 overnight slices". The answered Draft has 12 slices: bench is slice 10 and
    docs/version is slice 12. The next entry says "Draft updated: 12 slices" but does not correct the
    numbers.
  - **Recommendation:** correct the numbers, or add "(renumbered 10 and 12 after slice 4 was
    inserted)".
- **MP-302 (Medium), v0.3.0 Done-when.** "The mission can close on the overnight slices" is false
  while slice 12 waits on the v0.2.0 release commit, which waits on TJ's T0-T5 (RT-311). Fix it there
  and keep this line.
- **MP-303 (Low), v0.3.0 Done-when (purge).** The plan lists "node version, snapshot, bundle, flag and
  processed-chunk record". US-314 is stronger: a byte search over the whole instance root, including
  work items, resolutions, `discarded.jsonl` and SQLite pages. State it as the whole-root byte search,
  so the plan does not under-promise the test.
- **MP-304 (Low), v0.3.0 GitHub line.** The old plan said "local `git` diff first". The Draft ingests
  subject, body and paths, with diffs only for `include` globs (default none). That is a reasonable
  narrowing (diffs are where secrets live), but record it in the plan as a decision.
- **MP-305 (Low), v0.2.0 record.**
  - **Checked against the repo:**
    - 11 slice dirs under `missions/release-0.2.0/slices/`.
    - `22c3b71` is the tip (`git log`).
    - The version still reads `0.1.0` (`pyproject.toml:7`, `__init__.py:3`).
    - "Not tagged or pushed".
  - **Verdict:** honest.
  - **Nit:** "4 replans R228-R232" names five ids. Say "(R230/R231 is one replan)".
- **MP-306 (Low), overnight vs TJ-run split.** The split is clean, since no overnight slice needs a
  credential. Two gaps:
  - L3 says "while the live connectors poll", but under Socket Mode nothing polls except on
    (re)connect, so the L3 load is undefined (RT-333).
  - L0 omits inviting the bot to the test channel; without it, `conversations.history` returns
    `not_in_channel` (see RT-313's false-deletion risk).

## Remaining items, Medium and Low (detail)

- **RT-312 (Medium):** pin only `baseline-v0.1.0.json` by sha. For v0.2.0, assert that the bench code
  never writes it, not its sha. Or pin it after the merge-forward.
- **RT-329 (Low):** an unsalted `sha256("slack:T/C/ts")` can be enumerated. Call these hashes
  pseudonymous in the docs, or HMAC them with an instance key.
- **RT-331 (Low):** limit `--reason` to 200 characters, scan it (already in the Draft), and warn that
  the reason must not restate the content.
- **RT-333 (Medium):**
  - **Why it matters:** packet reads touch only snapshots, and Stage A touches only SQLite and the
    flags. Ingest alone barely contends, so the ratio is near 1 by construction.
  - **Define the load:** ingest + curate + `stage_bundle` per loop, plus one promote per N.
  - **Define the measurement:** ABAB interleaving of idle and load blocks, fixed warm-up and
    iteration counts, and both distributions in the record. This is TJ's Q6 A measure, implemented
    so that it measures something.
- **RT-334 (Low):** CHANGELOG and README must call out the change in how a relative `--out` resolves.
- **RT-336 (Low):** order the user stories, and give US-324..326 their P-levels.

## Verified claims (no finding)

| Draft claim | Evidence at `22c3b71` |
|---|---|
| `_ingest` builds `LocalFsConnector` only | `cli.py:365-377` |
| `synth.py:263` falls back to `general` | `synth.py:263` |
| `bench packet --out` hard-codes `baseline_for: "v0.2.0"` | `cli.py:547` |
| `DEFAULT_RETAIN = 3`, `MIN_RETAIN = 2` | `git_markdown.py:56-57` |
| `work_items.payload` stores the chunk text | `base.py:147-157` |
| Blast radius of 16 nodes | `hyper_ledger.py impact` |
| **H6 (RT-330 withdrawn):** a separate `Purgeable` Protocol cannot trip `test_protocols_frozen.py` | It renders only `HypergraphStore.__abstractmethods__`, `NLIScorer.score`, `Judge.evaluate`, `Embedder.embed`, the `NodeSynthesizer` public methods and the `JudgeVerdict`/`JudgeError` schemas. `GapFlag` is not in the snapshot, so new `kind` literals do not touch H6 |
| Chunk hashes include `source_id` and `section_path`, so a Slack edit under `msg <ts>` gets a new hash | `chunking.py:36-39` |

## Offline suite at 22c3b71

`UV_OFFLINE=1 uv run --frozen pytest -q -p no:cacheprovider`: 616 passed, 7 skipped in 23.33s, exit 0 (run 2026-11-25 by spec-red-team). This matches the Draft's floor.

---

**Next:** run `/hyper-resolve` to triage these findings into the v0.3.0 mission. RT-301 must be
resolved before slice 9 (purge) is compiled. RT-310 and RT-320 must be resolved before slice 4 runs
under the grant.
