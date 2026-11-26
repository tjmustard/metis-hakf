## Decision
Authored gold-graph files carry root-relative provenance source ids (`local_fs:<path under the
instance root>`). The loader (`evals/corpus.py::publish_gold`) rewrites each to the connector's form,
`local_fs:{(root/rel).resolve()}`, before staging. Tests assert that the provenance gate, run against
the connector's own envelopes, finds **every** source id (none skipped), and that no committed file
under `gold/` holds an absolute path.

## Why
`LocalFsConnector` builds absolute source ids, and the provenance gate silently skips an id it does not
know, so mismatched gold ids would pass unchecked and committed files would leak a home path (RT31-02).
The product's silent skip is not changed in v0.3.1 (no `src/` diff); it is a v0.7.0 hardening candidate.

## Source
Mission release-0.3.1 SPEC §5.0 R31-02; red team RT31-02.
