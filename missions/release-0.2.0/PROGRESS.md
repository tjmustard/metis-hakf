# Progress - release-0.2.0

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
| OPR.0.2.0.1 | 01-protocol-freeze | audited |  | 2026-11-25T14:18:45+00:00 audited |
| OPR.0.2.0.2 | 02-flag-attribution-templates | audited | OPR.0.2.0.1 | 2026-11-25T14:24:36+00:00 audited |
| OPR.0.2.0.3 | 03-discard-carry-forward | audit_failed | OPR.0.2.0.2 | 2026-11-25T14:31:44+00:00 audit_failed |
| OPR.0.2.0.4 | 04-bundled-runtime-licence | executed | OPR.0.2.0.1 | 2026-11-25T14:35:27+00:00 executed |
| OPR.0.2.0.5 | 05-nli-config-adapter | compiled | OPR.0.2.0.1 | 2026-11-25T14:09:20+00:00 compiled |
| OPR.0.2.0.6 | 06-calibration-harness | compiled | OPR.0.2.0.5 | 2026-11-25T14:13:48+00:00 compiled |
| OPR.0.2.0.7 | 07-judge-metering-budget | compiled | OPR.0.2.0.1 | 2026-11-25T14:13:48+00:00 compiled |
| OPR.0.2.0.8 | 08-bench-triage | compiled | OPR.0.2.0.5 | 2026-11-25T14:13:48+00:00 compiled |
| OPR.0.2.0.9 | 09-live-harness | compiled | OPR.0.2.0.5, OPR.0.2.0.6, OPR.0.2.0.7, OPR.0.2.0.8 | 2026-11-25T14:13:48+00:00 compiled |
| OPR.0.2.0.11 | 11-docs | compiled | OPR.0.2.0.9 | 2026-11-25T14:13:48+00:00 compiled |
<!-- END HACF GENERATED: slice-table -->
