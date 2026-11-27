**Decision (R206/R207, mission release-0.2.0):** `hakf discard` is a human-only, append-only record (`queue/bundles/discarded.jsonl`), not a deletion.
- It refuses any bundle carrying R4 demotion events, including carried-forward bundles: a demotion can never be discarded.
- Discarding escalations needs a recorded reason.
- Carry-forward, discard and approve's discard re-check serialise on a curate-owned sidecar lock (`graph/.staging/.curate.lock`).
- Carried bundles are deduplicated by a sha256 `carry_key` of their events and escalations.

**Why:** the store's writer lock is private to `GitMarkdownStore` and not on the `HypergraphStore` ABC. Using it, or adding a discard method, would bind curate to one store or widen a frozen protocol (H6).
