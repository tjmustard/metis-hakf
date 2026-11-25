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
| OPR.0.3.1.1 | 01-evals-skeleton | executed |  | 2026-11-25T21:11:34+00:00 executed |
| OPR.0.3.1.2 | 02-corpus-guard | compiled |  | 2026-11-25T20:58:56+00:00 compiled |
| OPR.0.3.1.3 | 03-corpus-sources | compiled | OPR.0.3.1.2 | 2026-11-25T20:59:30+00:00 compiled |
| OPR.0.3.1.4 | 04-corpus-gold | compiled | OPR.0.3.1.1, OPR.0.3.1.3 | 2026-11-25T20:59:30+00:00 compiled |
| OPR.0.3.1.5 | 05-nli-calibration-pairs | compiled | OPR.0.3.1.1, OPR.0.3.1.4 | 2026-11-25T20:59:30+00:00 compiled |
| OPR.0.3.1.6 | 06-golden-8 | compiled | OPR.0.3.1.4 | 2026-11-25T20:59:31+00:00 compiled |
| OPR.0.3.1.7 | 07-tier-map-and-timing | compiled | OPR.0.3.1.2, OPR.0.3.1.5, OPR.0.3.1.6 | 2026-11-25T20:59:31+00:00 compiled |
<!-- END HACF GENERATED: slice-table -->
