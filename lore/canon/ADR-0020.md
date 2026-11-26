## Decision
Every checked-in example instance ships `graph/` at revision 0 exactly as `hakf init` writes it
(`.compiled/revision.json`, `.lock`, `.snapshots/0/*`), as `reaction-screening` does (R21).
`hakf validate` is read-only and fails on an uninitialised store, so tests run it on a copy and
expect `valid`. The verbs that write state (`bootstrap`, `ingest`, `compile`, `approve`, `curate`,
`publish_gold`) run only on `tmp_path` copies, never on a checked-in example.

## Why
The v0.3.1 Draft assumed `validate` initialises the store. It does not (`_verify_manifests` raises
when the pointer is missing), so an instance without revision 0 can never validate (RT31-01, MP-01).

## Source
Mission release-0.3.1 SPEC §5.0 R31-01; red team RT31-01 and MP-01.
