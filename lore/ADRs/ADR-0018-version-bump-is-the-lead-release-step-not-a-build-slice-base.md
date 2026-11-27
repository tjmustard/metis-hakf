**Context.** v0.3.0's Draft bumped the version in its last slice, after the v0.2.0 release commit merged forward, which waits on TJ's live steps; the mission close would have waited on TJ (RT-311).

**Decision.** The version bump is not a build slice. The lead's release step before the tag (a scribe release commit after the merge-forward and the live steps) sets the version and runs `uv lock --offline` for the self-entry. Benchmarks stamp `baseline_for` from an explicit `--baseline-for` and record the measured `hakf_version`. `uv.lock` is never merged textually; it is regenerated offline.

**Consequences.** Mission close depends only on audited slices; the tag carries the TJ gates.
