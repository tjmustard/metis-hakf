**Context.** v0.3.0 adds `hakf purge` (RT-M03). The red team showed a crashed purge could not resume (RT-301), that tmp+rename rewrites of append-only logs lose concurrent appends (RT-302), and that ADR-0006 calls flags and resolutions append-only.

**Decision.** Purge is journalled: under every lock, after the plan sha is verified, `queue/purge-pending/<purge_id>.json` (ids and hashes only) records the plan and per-step markers; a rerun with the same `--plan-sha` resumes from it; every writer refuses while a journal exists. One lock order covers every writer (curate lock, store lock, flags, resolutions, discarded flocks, state store). Appenders re-check inode identity after taking the flock. **Amends ADR-0006:** the logs stay append-only except for a human purge, which is journalled and recorded in `queue/purges.jsonl`.

**Consequences.** Crash-safe, auditable erasure; writers gain one journal check; ADR-0006 needs this amendment when TJ approves it.
