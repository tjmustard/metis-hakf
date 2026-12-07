# Progress - release-0.3.3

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
| OPR.0.3.3.1 | 01-nli-eval-core | audited |  | 2026-12-04T19:22:44+00:00 audited |
| OPR.0.3.3.2 | 02-nli-eval-calibration-latency-mutations | audited | OPR.0.3.3.1 | 2026-12-04T21:39:32+00:00 audited |
| OPR.0.3.3.3 | 03-nli-eval-report-and-live | audited | OPR.0.3.3.2 | 2026-12-04T22:48:59+00:00 audited |
| OPR.0.3.3.4 | 04-purge-tty-dev-fd | audited | OPR.0.3.3.3 | 2026-12-05T01:37:48+00:00 audited |
<!-- END HACF GENERATED: slice-table -->
