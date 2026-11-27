**Replan R342-R344 (mission release-0.3.0, from the OPR.0.3.0.9 audit; row qitem-20261125193113-6ff84907, deviations 4 and 5).**

**What was planned:** purge scrubs a bundle's trust-ledger reason only when a retained snapshot proves the bundle held a target. `hakf compile` takes no lock.

**What forced the replan:**
- Once retention prunes the snapshot that proved a bundle held a target (the normal case), the scrub cannot find that bundle. Its `HistoryRow.reason`, which can quote content, survives in every retained `trust_ledger.json`, so US-314's intent fails.
- A compile racing purge step 1 can rewrite a pre-purge `graph/.compiled`.
- Separately, `purge.py` imports upward from the store layer, a layering back-edge the ledger refuses as a cycle (R344).

**What changed:**
- R342, option (a): during a purge, a `HistoryRow` whose `bundle_id` is removed or listed in no retained manifest gets `reason = purged:<purge_id>`. This over-scrubs old approval reasons, and it is disclosed as the plan count `ledger_rows_unattributable`. Rejected: a durable bundle-to-node index (new persistent state), and documentation only.
- R343: `hakf compile` takes the store lock and refuses with `PurgeInProgress` while a journal exists.
- Both went into a new slice 13 (`13-purge-ledger-scrub`, order 95), which slice 11 now depends on. Slice 09 stayed audited.
- R344: the layering clean-up is deferred to v0.4.0.

**Lesson:** a scrub that depends on state retention is allowed to drop must be designed so that dropping the state does not defeat it.
