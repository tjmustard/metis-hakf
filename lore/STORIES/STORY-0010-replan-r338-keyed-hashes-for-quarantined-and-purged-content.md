**Replan R338 (mission release-0.3.0, from the OPR.0.3.0.2 audit; row qitem-20261125170753-38cbc562).**

**What was planned:** slice 02 stores `quarantined_chunks.source_id_sha256` and `section_path_sha256` as plain sha256, and derives the `secret_quarantined` flag id from `source_id_sha256`.

**What forced the replan:** when the source id or section path is itself the secret (for example a URL with credentials as a Slack or GitHub source id), a plain hash of it is a confirmation oracle. The audit reproduced this in all 21 source-id cases. The code followed the spec; the spec was wrong.

**What changed:**
- Every identity hash HAKF stores about quarantined or purged content is now `HMAC-SHA256(instance key, value)`, with a per-instance random 32-byte key at `queue/state/instance_hmac.key` (mode 0600, never logged, printed, copied or snapshotted).
- Applied uniformly, so a row never reveals which field held the secret.
- Fail closed: a missing key with any `purged_*` or `quarantined_chunks` row raises `MissingInstanceKey`.
- Migration: pre-live rows are dropped once and re-derived on the next ingest.
- Placed in slice 05 and slice 09. Slice 02 stayed audited and unchanged.
- Amendment (R338 a): the key file was not git-ignored, so `**/queue/state/` was added to `.gitignore` with a `git check-ignore` test.

**Lesson:** a hash of a low-entropy or secret-bearing field is an oracle. Key identity hashes of sensitive content from the start.
