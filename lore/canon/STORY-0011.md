**Replan R339 (mission release-0.3.0, from the OPR.0.3.0.3 audit; row qitem-20261125171547-9d59fc25).**

**What was planned:** the connector transport honours `Retry-After` with no cap (decision D-301).

**What forced the replan:** a hostile finite `Retry-After` (99999999 s, or an HTTP-date in year 9999) stalls the connector for years, up to four times per request. Separately, slice 06's Socket Mode `.reveal()` site conflicted with slice 03's single-unwrap test.

**What changed:**
- `MAX_RETRY_AFTER_S = 300`. A larger finite value raises `ConnectorError` (id and path only) at once, without sleeping. The cursor does not move, so the next run resumes.
- Zero, negative or past-date values sleep 0 s. Non-finite or unparseable values keep the exponential fallback.
- Slice 03 was recompiled in place (status `audit_failed` kept).
- Slice 06 must widen `test_only_the_urllib_transport_unwraps_a_secret` to exactly its one `SocketModeClient` reveal site.

**Lesson:** an externally supplied wait time is an input to bound, not a value to obey.
