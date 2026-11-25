---
id: OPR.0.3.0.13
slice: 13-purge-ledger-scrub
mission: release-0.3.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Close the slice 09 audit gaps: a purge scrubs the reason text of every trust-ledger history row whose bundle no retained manifest lists (counters and state unchanged, count disclosed in the plan), and hakf compile takes the store lock and refuses during a purge."
depends_on: [OPR.0.3.0.8, OPR.0.3.0.9]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: hakf_store
parent: null
hacf_touches: [src/hakf/store/purge.py, src/hakf/cli.py, tests/unit/test_purge.py, tests/unit/test_purge_crash.py, tests/unit/test_cli.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [env, "UV_OFFLINE=1", "UV_PROJECT_ENVIRONMENT=.venv-extras", uv, run, "--frozen", "--extra", slack, "--extra", github, pytest, "-q", "-m", extras], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Purge follow-ups: scrub unattributable trust-ledger reasons; compile honours a purge

## Intent

Close two gaps found by the slice 09 audit, without changing that audited slice's spec. First, after
retention prunes the snapshot that proved a bundle held a target, purge cannot find that bundle, so its
trust-ledger reason text (which can quote content) survives. Purge now scrubs the reason of every
history row whose bundle no retained manifest lists, and discloses the count. Second, `hakf compile`
now refuses during a purge and takes the store lock.

Context the builder needs:
- **Authority:** mission `SPEC.md` §5.0 R342, R343 (and R344, deferred); TJ, RT-306 A (counters and
  HITL/HOTL state unchanged; only reason text is scrubbed); US-314's intent (after a purge, a byte
  search of the instance root finds the content only in the original source).
- **Audit evidence:** row `qitem-20261125193113-6ff84907`, deviation 4 and probe P6: one more promote
  than the retention count prunes rev 1, and b1's `HistoryRow.reason` ("approved <canary>") stays in
  every retained `trust_ledger.json` for both a source and a node purge. Its deviation 5: `hakf compile`
  takes no lock.
- **Ledger:** `hakf_store` (`src/hakf/store/purge.py`: `_scrub_ledger` at `:1017`, the plan count at
  `:570`; `tests/unit/test_purge.py`), `hakf_surface` (`src/hakf/cli.py` `compile` at `:298`;
  `tests/unit/test_cli.py`). The journal check helper is `hakf.queue.purge_pending.assert_no_purge_pending`
  (`queue/purge_pending.py:41`); the store lock is `GitMarkdownStore._locked` (`git_markdown.py:360`).
- Slice 09 is audited (`f321d60`); its spec is not edited. Its code is.

## 1. The Confidence Mandate

**Score: 9/10.** Both changes are small and local to code read at resolve, with a probe to reproduce.
Held back: if `HistoryRow.reason` on rows **without** a `bundle_id` can also carry content (the builder
checks every writer in `gates/trust.py` and its callers); if one can, the builder reports it as a
finding instead of widening this slice.

## Mini-requirements

1. **Scrub rule (R342):** during a purge, in revision N+1's ledger and every rewritten older
   snapshot's `trust_ledger.json`, a `HistoryRow` with a `bundle_id` that is a removed bundle **or that
   appears in no retained snapshot's `manifest.json` `bundle_ids`** (an unattributable row) gets
   `reason = "purged:<purge_id>"`. A row whose `bundle_id` a retained manifest lists and that is not
   removed is untouched. Counters and HITL/HOTL state are unchanged (RT-306 A). Applies to source and
   node purges alike. It is idempotent: a row already reading `purged:<id>` is left as is.
2. **Plan disclosure:** the plan's `counts` gains `ledger_rows_unattributable` (rows scrubbed by the
   wider rule beyond `ledger_history_rows`), and purge `--help` and the printed limits say that a purge
   also scrubs the reason text of old approvals it cannot attribute. The plan sha covers the new count.
3. **Resume:** the scrub is part of the existing older-snapshot and new-revision steps, so the journal
   markers already cover it. A crash-matrix case shows a resume gives the same ledgers.
4. **Compile (R343):** `hakf compile` takes the store lock (`graph/.lock`) for the read and write, then
   calls `assert_no_purge_pending(root)` and refuses with `PurgeInProgress` (exit 1, purge id only)
   while a journal exists. Its output is otherwise unchanged.
5. **Tests:**
   - **Probe P6:** a canary in an approval reason, then one more promote than the retention count, then
     `purge source` and, separately, `purge node`: the canary is absent from every `trust_ledger.json`
     and from a byte search of the instance root outside the original source; the counters and states
     are byte-identical.
   - A row of an unrelated, still-attributable bundle keeps its reason.
   - The plan shows `ledger_rows_unattributable` and the sha changes with it.
   - `hakf compile` refuses with a journal present and writes nothing; it takes the store lock (a test
     holding the lock shows compile waits or blocks, through an injected timeout seam or a subprocess).

## 3. Implementation Plan (Task List)

- [ ] Task 1: the failing P6 test (both purge kinds) and the attributable-row test.
- [ ] Task 2: widen `_scrub_ledger` and the plan count; disclosure text.
- [ ] Task 3: the crash-matrix case.
- [ ] Task 4: failing compile tests; the lock and the journal check. Run the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** edit slice 09's spec, or change any trust counter or HITL/HOTL state (RT-306 A).
- **DO NOT** scrub a row whose bundle a retained manifest lists and which the purge did not remove.
- **DO NOT** add an index or new persistent state for bundle→node mapping (R342 chose the scrub).
- **DO NOT** move modules for the layering note (R344 is deferred to v0.4.0).
- **DO NOT** write content or a target id into the plan, the help text or errors.

## Proof contract

- [ ] P6 passes for source and node purges: no canary in any ledger or anywhere outside the source.
- [ ] Attributable unrelated rows keep their reasons; counters and states are unchanged.
- [ ] `ledger_rows_unattributable` is in the plan and covered by its sha.
- [ ] `hakf compile` holds the store lock and refuses during a purge.
- [ ] The oracle (plain and extras runs) exits 0.

## Source material

- `missions/release-0.3.0/SPEC.md` §5.0 R306, R342, R343, R344
- Audit row `qitem-20261125193113-6ff84907` (deviations 4, 5; probe P6)
- `src/hakf/store/purge.py:570, 1017-1030`, `src/hakf/cli.py:298-315`,
  `src/hakf/queue/purge_pending.py:41`, `src/hakf/store/git_markdown.py:360`, `src/hakf/gates/trust.py`

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 09 (purge) and slice 08 (the CLI). Slice 11 depends on it, so it lands before the live harness
  and L1/L2. Independent of slice 10.
