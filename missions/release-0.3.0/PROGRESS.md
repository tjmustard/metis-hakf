# Progress - release-0.3.0

> Durable acceptance state for this mission. `hyper_spec.py progress` regenerates the slice
> table below; in-process steps belong in the working agent's todo tool.

## Acceptance

- [ ] Scope complete
- [ ] Implementation in progress
- [ ] QA / review pass
- [ ] Merge / ship

<!-- BEGIN HACF GENERATED: slice-table -->
| id | slice | hacf_status | depends_on | last event |
|---|---|---|---|---|
| OPR.0.3.0.1 | 01-domain-key | audited |  | 2026-11-25T16:48:25+00:00 audited |
| OPR.0.3.0.2 | 02-secret-scanner | audited | OPR.0.3.0.1 | 2026-11-25T17:07:25+00:00 audited |
| OPR.0.3.0.3 | 03-connector-transport | audited | OPR.0.3.0.2 | 2026-11-25T17:21:12+00:00 audited |
| OPR.0.3.0.4 | 04-connector-deps-lock | audited |  | 2026-11-25T17:29:37+00:00 audited |
| OPR.0.3.0.5 | 05-github-connector | audited | OPR.0.3.0.2, OPR.0.3.0.3, OPR.0.3.0.4 | 2026-11-25T17:56:01+00:00 audited |
| OPR.0.3.0.6 | 06-slack-connector | audited | OPR.0.3.0.2, OPR.0.3.0.3, OPR.0.3.0.4, OPR.0.3.0.5 | 2026-11-25T18:18:41+00:00 audited |
| OPR.0.3.0.7 | 07-transcript-srt | audited |  | 2026-11-25T18:25:27+00:00 audited |
| OPR.0.3.0.8 | 08-ingest-surface | audited | OPR.0.3.0.2, OPR.0.3.0.5, OPR.0.3.0.6, OPR.0.3.0.7 | 2026-11-25T18:40:43+00:00 audited |
| OPR.0.3.0.9 | 09-purge | audited | OPR.0.3.0.2, OPR.0.3.0.5, OPR.0.3.0.8 | 2026-11-25T19:30:40+00:00 audited |
| OPR.0.3.0.10 | 10-bench-ingest | audited | OPR.0.3.0.3, OPR.0.3.0.8 | 2026-11-25T19:51:38+00:00 audited |
| OPR.0.3.0.11 | 11-live-connectors | audited | OPR.0.3.0.5, OPR.0.3.0.6, OPR.0.3.0.8, OPR.0.3.0.10, OPR.0.3.0.13 | 2026-11-25T20:10:40+00:00 audited |
| OPR.0.3.0.12 | 12-docs | audited | OPR.0.3.0.9, OPR.0.3.0.11 | 2026-11-25T20:27:34+00:00 audited |
| OPR.0.3.0.13 | 13-purge-ledger-scrub | audited | OPR.0.3.0.8, OPR.0.3.0.9 | 2026-11-25T20:00:28+00:00 audited |
| OPR.0.3.0.14 | 14-purge-tty-confirm | executed | OPR.0.3.0.12 | 2026-11-27T20:02:37+00:00 executed |
<!-- END HACF GENERATED: slice-table -->

## Open decisions

- D30-0001 (purge `--apply` refused on a real tty, TJ's manual test 2026-11-27): **TJ A**, fix in v0.3.0 (`qitem-20261127194853-8eb7d69dff16683a`);
  replanned as slice 14 (R345). The v0.3.0 tag also waits on TJ's purge re-run on a fresh scratch copy.
