---
id: OPR.0.3.0.9
slice: 09-purge
mission: release-0.3.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Add the human-only hakf purge node|source: a content-free plan with a sha, an apply gated by a human outside any agent harness and an exact sha, a journal that makes every step resumable while all other writers refuse, older snapshots filtered not recompiled, logs and SQLite scrubbed, a chunk-hash denylist, trust left unchanged with an advisory flag per affected template, and one hashes-only tombstone."
depends_on: [OPR.0.3.0.2, OPR.0.3.0.5, OPR.0.3.0.8]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: audit_failed
node_id: hakf_store
parent: null
hacf_touches: [src/hakf/store/purge.py, src/hakf/store/git_markdown.py, "src/hakf/queue/**", src/hakf/curate/stage_a.py, src/hakf/connectors/base.py, src/hakf/curate/curator.py, src/hakf/curate/approve.py, src/hakf/curate/discard.py, src/hakf/curate/bootstrap.py, src/hakf/cli.py, src/hakf/mcp_server.py, src/hakf/core/models.py, tests/unit/test_purge.py, tests/unit/test_purge_crash.py, tests/unit/test_git_store.py, tests/unit/test_models.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [env, "UV_OFFLINE=1", "UV_PROJECT_ENVIRONMENT=.venv-extras", uv, run, "--frozen", "--extra", slack, "--extra", github, pytest, "-q", "-m", extras], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Human-only, journalled, resumable purge

## Intent

Add `hakf purge node|source`, the human-only erasure verb: a content-free dry-run plan with a sha; an
`--apply` that needs a human outside any agent harness, a `/dev/tty` confirmation and an exact plan
sha; a journal that makes every step resumable after a crash while every other writer refuses; a new
revision first, older snapshots filtered (never recompiled) under their own revision numbers, then
bundles, logs and SQLite scrubbed; a chunk-hash denylist; and one hashes-only tombstone line.

Context the builder needs:
- **Authority:** TJ, v0.3.0 Q4 A ("purge removes every citing node with all its versions, edges,
  bundles, flags, resolutions and chunk rows. Dry-run plan, confirmed by sha.") and Q5 A ("rewrite
  every retained snapshot; the retention count is kept."); TJ, RT-306 A (row `qitem-20261125164727-bad39595f5477bf9`, relayed by `advisor-lead@kernel`): "Leave the trust counters and the HITL/HOTL state as they are, and raise one advisory, non-blocking purge_affected_template flag per affected template (template id plus the count of removed bundles, no content).". Mission
  `SPEC.md` §5.0 R301-R306, R316, R321, R327-R329, R331, R332; §5.1 D-302; §5.4 (plan, journal,
  fault points, tombstone, tables); US-312..US-317, US-331..US-334.
- **Ledger:** `hakf_store` (new `src/hakf/store/purge.py`; `src/hakf/store/git_markdown.py`:
  `read()` consistency re-check, `_etag` with `purge_ids`, `_cleanup_leftovers`; new
  `tests/unit/test_purge.py`, `tests/unit/test_purge_crash.py`). Also edited, each by a small hook:
  `hakf_connectors` (`src/hakf/queue/flags.py`, `src/hakf/queue/resolutions.py` inode re-check and
  journal check; `src/hakf/curate/stage_a.py` and `src/hakf/connectors/base.py` journal and
  `purged_chunks` check inside `commit_chunks`, `purged_*` tables), `hakf_curator`
  (`src/hakf/curate/curator.py` wraps `stage_bundle` in the curate lock with the journal and
  denylist checks; `approve.py`, `discard.py` journal check and `purged_bundles` refusal),
  `hakf_bootstrap` (`bootstrap.py` journal check), `hakf_surface` (`cli.py` verb; `mcp_server.py`
  `flag` tool journal check), `hakf_core_models` (`GapFlag.kind` gains `purge_affected_template`).
- **Replan R338 (`HACF-Replan-Of: OPR.0.3.0.2`):** purge's identity hashes are keyed with slice 05's
  `keyed_sha256` (requirement 11).
- **Replan R341 (`HACF-Replan-Of: OPR.0.3.0.9`):** a node purge's chunk scope is narrowed
  (requirement 12; audit row `qitem-20261125190523-6ff1159f`, deviation 5, probe P2).
- **Code facts** (at `22c3b71`): snapshots are `graph/.snapshots/<rev>` behind
  `graph/compiled/revision.json` (`git_markdown.py:157-170, 376-383`); `_revisions()` lists digit
  names (`:344`); `_cleanup_leftovers` removes `.tmp-*` (`:347-356`); `_apply_retention` (`:425`);
  `_compile` uses the current canon (`:416-423`); `_etag(revision, canon_sha)` (`:102`, not in the H6
  snapshot); `_write_manifest` records `canon_sha256`, `bundle_ids`, `files` (`:358-374`); the store
  lock is `graph/.lock` (`:334-342`); the curate lock is `graph/.staging/.curate.lock` (ADR-0011);
  appenders open `O_APPEND` and `flock` (`flags.py:122-156`, `resolutions.py:26-43`); trust
  `HistoryRow(ts, event, from_state, to_state, reason, bundle_id)` (`gates/trust.py:33-41`).

## 1. The Confidence Mandate

**Score: 9/10.** Every hazard the red team found has a decided mechanism and a test, and TJ's answers
fix the scope. Held back: whether `hypergraph.json` can be filtered exactly (R332). The proof is a
test that the filter equals a compile of the filtered files under an unchanged canon; if the compiled
form has an entry that cannot be filtered exactly, the builder halts for a replan, with nothing
committed.

## Mini-requirements

1. **`Purgeable` Protocol** in `store/purge.py` (`plan`, `apply`), implemented by
   `GitMarkdownStore` through concrete methods; the `HypergraphStore` ABC and
   `test_protocols_frozen.py` are unchanged. A test asserts `mcp_server` exposes no purge.
2. **Plan (US-312, R305, R306, R327):** `hakf purge source <source_id> | node <id>` (or
   `--target-file <path>`), no `--apply`: computes the §5.4 plan over the current snapshot (a source
   purge: every node citing the source in any version, all versions; a node purge: that node),
   including `edge_unrelated_nodes`, `bundle_unrelated_nodes`, `bundle_ids`, `ledger_history_rows`,
   `manifests` and `git_tracked_paths` (paths under the instance root tracked by an enclosing git work
   tree, found with `git ls-files` as a subprocess with slice 5's env allowlist). Prints it and
   `plan_sha256`; writes nothing. Every id passes through the scanner; a hit prints
   `node:<domain>:redacted-<sha8>`.
3. **Gate (US-313, R328):** `--apply --plan-sha <sha> [--reason <text>]` refuses, with nothing
   written, when: the actor is not `human:*`; `OPENRIG_SESSION_NAME`, `CLAUDECODE` or
   `CLAUDE_CODE_ENTRYPOINT` is set; `/dev/tty` cannot be opened; the human does not type back the
   first 12 hex of the sha; `--reason` is over 200 characters or matches the scanner; `hakf watch
   slack` holds `state/.watch.lock`; or (with no journal for this sha) the recomputed plan's sha
   differs. The confirmer is injectable for tests (ADR-0007), defaulting to `/dev/tty`.
4. **Locks and journal (R301, R302):** take, in order, the curate lock, the store lock, the
   `flags.jsonl`, `resolutions.jsonl` and `discarded.jsonl` flocks, and hold them to the end. Then a
   brief `BEGIN IMMEDIATE` on the state store, during which the journal
   `queue/purge-pending/<purge_id>.json` (§5.4; tmp + fsync + rename) is published, then commit.
   A journal for this sha → resume from its markers without recomputing. A journal for another sha →
   refuse.
5. **Writers refuse (US-331):** one helper `assert_no_purge_pending(root)` raising
   `PurgeInProgress(purge_id)`, called after each writer takes its own lock: curate (around
   `stage_bundle`, now under the curate lock, which also checks `purged_chunks`), approve, discard,
   promote and auto-promote, bootstrap, Stage A (inside `commit_chunks`'s transaction), `hakf ingest`,
   `hakf watch slack`'s worker, the MCP `flag` tool, `flag dismiss`. State-store writers set
   `busy_timeout = 30000`.
6. **Appenders (US-332, R302):** `append_flag`, `append_resolution` and the discard append re-check
   after `flock` that `fstat(fd).st_ino == stat(path).st_ino`, and reopen and retry on a mismatch.
7. **Steps, each idempotent with a postcondition and a journal marker:**
   1. **New revision:** revision N+1 = the current snapshot minus the targets and the removed edges,
      published through the normal promote path (current canon), with retention applied.
   2. **Older snapshots (Q5 A, R304, R332):** for each other retained `<rev>`: build
      `.snapshots/.purge-tmp-<purge_id>-<rev>` from it minus the targets and removed edges; filter
      `hypergraph.json` deterministically (never recompile); scrub `trust_ledger.json`
      (`HistoryRow.reason` → `purged:<purge_id>` where `bundle_id` is removed); rewrite the manifest
      (keep `revision`, `base_revision`, `canon_sha256`, `created_at`; drop removed `bundle_ids`;
      recompute `files`; add `purge_ids`); fsync; rename `<rev>` → `.purge-trash-<purge_id>-<rev>`,
      tmp → `<rev>`; remove the trash. Markers `built|swapped|done` per rev.
   3. **Bundles:** delete staged bundles holding a target; record their ids.
   4. **Logs:** rewrite `flags.jsonl`, `resolutions.jsonl` and `discarded.jsonl` without lines naming a
      target node, a removed bundle or (a source purge only, R341) the source (tmp + fsync + rename,
      under the held flocks).
   5. **SQLite transaction (R303):** one `BEGIN IMMEDIATE`: delete the in-scope `work_items` and
      `processed_chunks` rows (a source purge: all of the source's; a node purge: only the matched
      chunks of requirement 12); insert `purged_chunks` (the deleted chunks), `purged_sources` (**a
      source purge only**) and `purged_bundles`; commit.
   6. **SQLite scrub:** outside a transaction, `secure_delete=ON`, `VACUUM`,
      `wal_checkpoint(TRUNCATE)`; postcondition `busy == 0` and a zero-length `-wal`, else fail
      loudly, unmarked.
   7. **Trust (RT-306 A):** leave every trust counter and every template's HITL/HOTL state unchanged (only the `reason` scrub in step 2 and in N+1's ledger touches the ledger). For each template with at least one removed bundle in its history, append one `purge_affected_template` flag: deterministic id `flag:purge-affected:<sha256(purge_id + template_id)[:16]>`, detail `{template_id, removed_bundles: <count>}`, **no `node_refs`**, so it never blocks HOTL (F1). `GapFlag.kind` gains `purge_affected_template`. A test asserts counters and state are byte-identical before and after, and that the flag does not block auto-promotion. Purge writes these flags itself, through the `flags.jsonl` lock it already holds (a second `flock` on a new descriptor in the same process would deadlock) and exempt from its own journal check; the step's marker makes the append idempotent on resume.
   8. **Tombstone (US-315):** one `queue/purges.jsonl` line per §5.4 (`flock` + one `write()` +
      fsync), then remove the journal. Every apply prints the stated limits (D-302 step 9) and any
      `git_tracked_paths`.
8. **Store hooks:** `read()` re-reads the manifest bytes after reading and retries from the pointer
   (at most 3 times) when they changed; `_etag(revision, canon_sha, purge_ids=())` folds sorted
   `purge_ids` in only when present, so existing ETags are unchanged; `_cleanup_leftovers` removes
   `.purge-tmp-*`/`.purge-trash-*` only when no journal exists (with a journal, resume restores
   `<rev>` from tmp, so the retention count holds).
9. **Denylist (US-316, R316):** Stage A refuses a chunk whose hash is in `purged_chunks`; a changed
   source's new chunks are admitted; `approve` refuses a bundle id in `purged_bundles`.
10. **Tests:**
    - **Canary (US-314):** a synthetic canary planted through `local_fs` (in text **and** in a section
      title, so it reaches a node id), curated and promoted over 3 revisions with a staged bundle,
      flags, resolutions, a discard line and work items; after purge, a byte search of the whole
      instance root (after the scrub) finds it only in the original source file; `hakf validate`
      passes; the canary is absent from the plan, journal, tombstone, refusals and captured output.
    - **Crash matrix (US-317):** a fault at each §5.4 named point, then a rerun of the same
      `--apply --plan-sha` ends byte-equal (excluding timestamps the test names) to an uninterrupted
      run; with the journal present every writer in requirement 5 refuses.
    - **Concurrency:** an appender racing the log rewrite loses no line; a reader concurrent with the
      older-snapshot swap sees one consistent revision (a barrier-driven test).
    - **Filter exactness (US-333):** the filtered `hypergraph.json` equals a compile of the filtered
      files under the unchanged canon; the rewritten snapshot keeps its `canon_sha256`; its ETag
      changes; other ETags do not.
    - **Gate:** each refusal in requirement 3, with nothing written.
    - **Re-ingest:** the unchanged source enqueues nothing; a changed source enqueues only new chunks.

11. **Keyed hashes (R338):** `target_sha256` (plan, journal, tombstone), `purged_sources.source_id_sha256`,
    `purged_chunks.chunk_hash` and every hash the tombstone records use `keyed_sha256(root, …)` from
    `hakf.connectors.keyed`; Stage A compares `keyed_sha256(chunk_hash)` against `purged_chunks`. A
    missing key with `purged_*` rows present makes Stage A and purge refuse (`MissingInstanceKey`). The
    canary test also asserts that no plain sha256 of the canary, of the target id or of the source id
    appears anywhere under the instance root.
12. **Node-purge chunk scope (R341):** TJ's Q4 A defines a **source** purge (all of the source's
    chunk rows). A **node** purge removes only the chunks the node was built from:
    - **Match:** for each provenance entry of every version of the node, the `work_items` rows whose
      payload `source_id` and `section_path` equal the entry's; if more than one row matches one
      entry, narrow to those whose payload text contains the entry's `quote_snippet`, and keep the
      wider set if narrowing leaves none (over-remove within that pair, disclosed). The matched
      `chunk_hash` values select the `processed_chunks` rows (joined by `chunk_hash`; no schema change:
      `processed_chunks` has no `section_path`, `work_items` payloads do).
    - **Removed:** the matched `work_items` (any state) and `processed_chunks` rows; `purged_chunks`
      gets their keyed hashes. **No `purged_sources` row** (the source was not purged).
    - **Kept:** every other chunk row of the cited sources, including other nodes' chunks and
      unrelated pending work items, so unchanged unrelated content is neither deleted nor denylisted.
      A `processed_chunks` row of a cited source with no `work_items` row holds no text and is kept.
    - **Plan:** counts `work_items` and `processed_chunks` are the matched rows; a new count
      `chunk_unrelated` (kept chunk rows of the cited sources) is added for both kinds (always 0 for a
      source purge), so the human sees what stays.
    - **Tests (probe P2):** a target node T and an unrelated node U citing the same source, plus a
      pending unrelated work item: after `purge node T`, U is still served, U's chunks and the pending
      item remain, `chunk_unrelated` equals the kept rows, re-ingesting the unchanged source enqueues
      nothing new for kept rows and nothing for T's chunks, and `purged_sources` is empty. A source
      purge still removes every chunk row and writes `purged_sources`.

## 3. Implementation Plan (Task List)

- [x] Task 1: failing plan tests (requirement 2, redaction) and the `Purgeable` Protocol.
- [x] Task 2: the gate (requirement 3) with an injected confirmer.
- [x] Task 3: journal, locks, `assert_no_purge_pending` and the writer hooks (requirements 4-6),
  tests first.
- [x] Task 4: steps 1-2 and the store hooks (requirement 8); the filter-exactness test first (halt
  rule).
- [x] Task 5: steps 3-8 and the denylist.
- [x] Task 6: the canary, crash matrix and concurrency tests. Run the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** add purge to the `HypergraphStore` ABC or change a frozen protocol (H6).
- **DO NOT** recompile an older snapshot, or renumber or drop a retained revision.
- **DO NOT** recompute the plan on a resume, or run a second purge while a journal exists.
- **DO NOT** write a node's text, a match or the target id in clear into the plan, journal,
  tombstone, logs or errors.
- **DO NOT** expose purge through MCP, `auto_promote` or any default; tests inject the confirmer.
- **DO NOT** shell out to `git` for anything but `ls-files` (read-only, env allowlist), and never
  rewrite git history.
- **DO NOT** touch copies outside the instance root.
- **DO NOT** delete or denylist a chunk row a node purge did not match, or write `purged_sources` for
  a node purge (R341).

## Proof contract

- [ ] The plan is content-free with redacted ids and a stable sha (tests).
- [ ] A node purge removes only its matched chunk rows, writes no `purged_sources`, and reports
  `chunk_unrelated` (R341, probe P2 test).
- [ ] Every gate refusal writes nothing (tests).
- [ ] The canary is gone from the whole instance root; `hakf validate` passes (test).
- [ ] The crash matrix resumes to the uninterrupted end state; writers refuse during a journal
  (tests).
- [ ] No appended flag is lost; a concurrent reader sees one revision (tests).
- [ ] Older snapshots are filtered exactly and keep their numbers and canon (test).
- [ ] `test_protocols_frozen.py` passes unchanged; the oracle exits 0.

## Source material

- `missions/release-0.3.0/SPEC.md` §5.0 R301-R306, R316, R327-R332; §5.1 D-302; §5.4
- RedTeam report §5.1 D-302 (`~/.hacf/metis-hakf-hacf/drafts/release-0.3.0/RedTeam_Report.md`)
- `src/hakf/store/git_markdown.py`, `src/hakf/queue/{flags,resolutions}.py`,
  `src/hakf/curate/{stage_a,curator,approve,discard,bootstrap}.py`, `src/hakf/gates/trust.py`,
  `src/hakf/mcp_server.py`, `src/hakf/confirm.py`
- Lore ADR-0014, ADR-0015 (PROPOSED)

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 2 (the scanner, for redaction and `--reason`), slice 5 (the git env allowlist), slice 8 (the
  watch lock, `hakf ingest`). Slice 12 documents it.
