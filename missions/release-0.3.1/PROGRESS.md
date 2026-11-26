# Progress - release-0.3.1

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
| OPR.0.3.1.1 | 01-evals-skeleton | audited |  | 2026-11-25T21:14:30+00:00 audited |
| OPR.0.3.1.2 | 02-corpus-guard | audited |  | 2026-11-25T21:26:50+00:00 audited |
| OPR.0.3.1.3 | 03-corpus-sources | audited | OPR.0.3.1.2 | 2026-11-25T21:45:33+00:00 audited |
| OPR.0.3.1.4 | 04-corpus-gold | audited | OPR.0.3.1.1, OPR.0.3.1.3 | 2026-11-25T22:01:19+00:00 audited |
| OPR.0.3.1.5 | 05-nli-calibration-pairs | audited | OPR.0.3.1.1, OPR.0.3.1.4 | 2026-11-25T22:10:55+00:00 audited |
| OPR.0.3.1.6 | 06-golden-8 | audited | OPR.0.3.1.4 | 2026-11-25T22:54:53+00:00 audited |
| OPR.0.3.1.7 | 07-tier-map-and-timing | audited | OPR.0.3.1.2, OPR.0.3.1.5, OPR.0.3.1.6 | 2026-11-26T01:03:37+00:00 audited |
| OPR.0.3.1.8 | 08-g6-hang-detection | compiled | OPR.0.3.1.6 | 2026-11-26T03:23:10+00:00 compiled |
<!-- END HACF GENERATED: slice-table -->
