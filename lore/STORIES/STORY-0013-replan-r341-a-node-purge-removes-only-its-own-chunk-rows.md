**Replan R341 (mission release-0.3.0, from the OPR.0.3.0.9 audit; row qitem-20261125190523-6ff1159f, deviation 5, probe P2).**

**What was planned:** a node purge removes "that node". The build deleted and denylisted every chunk of every source the node cites.

**What forced the replan:** the purge destroyed unrelated nodes' chunks and pending work items, wrote `purged_sources`, so unchanged unrelated content could never be re-ingested, and did not disclose any of it in the plan.

**What changed:**
- A node purge removes only the chunk rows the node was built from: the `work_items` whose payload `(source_id, section_path)` matches the node's provenance (narrowed by `quote_snippet`), and the `processed_chunks` joined to them by `chunk_hash`.
- A node purge writes no `purged_sources` row. A source purge is unchanged.
- The plan gains `chunk_unrelated`, which is 0 for a source purge.
- No schema change. Slice 09 was recompiled in place (`audit_failed` kept).

**Lesson:** "remove that node" must say which rows it touches. A destructive scope needs a disclosed count before it runs.
