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
| OPR.0.2.0.3 | 03-discard-carry-forward | audited | OPR.0.2.0.2 | 2026-11-25T14:43:54+00:00 audited |
| OPR.0.2.0.4 | 04-bundled-runtime-licence | audited | OPR.0.2.0.1 | 2026-11-25T14:38:01+00:00 audited |
| OPR.0.2.0.5 | 05-nli-config-adapter | audited | OPR.0.2.0.1 | 2026-11-25T14:52:31+00:00 audited |
| OPR.0.2.0.6 | 06-calibration-harness | audited | OPR.0.2.0.5 | 2026-11-25T15:09:30+00:00 audited |
| OPR.0.2.0.7 | 07-judge-metering-budget | audited | OPR.0.2.0.1 | 2026-11-25T14:58:53+00:00 audited |
| OPR.0.2.0.8 | 08-bench-triage | audited | OPR.0.2.0.5, OPR.0.2.0.7 | 2026-11-25T15:15:32+00:00 audited |
| OPR.0.2.0.9 | 09-live-harness | audited | OPR.0.2.0.5, OPR.0.2.0.6, OPR.0.2.0.7, OPR.0.2.0.8 | 2026-11-25T15:29:05+00:00 audited |
| OPR.0.2.0.10 | 10-judge-provider-lock | audited | OPR.0.2.0.4, OPR.0.2.0.7, OPR.0.2.0.9 | 2026-11-25T15:37:49+00:00 audited |
| OPR.0.2.0.11 | 11-docs | audited | OPR.0.2.0.9, OPR.0.2.0.10 | 2026-11-25T15:44:21+00:00 audited |
| OPR.0.2.0.12 | 12-release-test-fix | executed | OPR.0.2.0.11 | 2026-11-26T03:07:18+00:00 executed |
<!-- END HACF GENERATED: slice-table -->
