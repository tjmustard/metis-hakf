**Context.** Socket Mode wants an ack within 3 s; a handler that resolves threads and commits through Stage A cannot promise that, and a polling backfill keyed on `latest_reply` misses non-last reply edits and deletes; a truncated read would raise false tombstones (RT-313, RT-314).

**Decision.** A pure handler maps each event to a content-free intent (ids only), which is inserted into a durable `slack_inbox` before the ack; a worker fetches the thread and commits through Stage A. Backfill tracks threads (`slack_threads`) and re-fetches replies for any thread active within the lag window. A deletion is inferred only from a complete, error-free read, or from `message_deleted`, and more than a capped number per run raises one `suspicious_mass_deletion` flag instead of tombstones.

**Consequences.** Nothing acked is lost; HOTL is not mass-blocked by a bad read.
