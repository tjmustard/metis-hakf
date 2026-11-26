# Progress - release-0.3.2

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
| OPR.0.3.2.1 | 01-test-hygiene | audited |  | 2026-11-26T13:37:30+00:00 audited |
| OPR.0.3.2.2 | 02-gates-enforce | audited | OPR.0.3.2.1 | 2026-11-26T18:12:32+00:00 audited |
| OPR.0.3.2.3 | 03-mutator | audited | OPR.0.3.2.2 | 2026-11-26T18:57:43+00:00 audited |
| OPR.0.3.2.4 | 04-mutation-routing | audited | OPR.0.3.2.3 | 2026-11-26T19:26:30+00:00 audited |
| OPR.0.3.2.5 | 05-cassette-judge | audited | OPR.0.3.2.4 | 2026-11-26T19:48:00+00:00 audited |
| OPR.0.3.2.6 | 06-cassette-record-and-runbook | audited | OPR.0.3.2.5 | 2026-11-26T21:03:08+00:00 audited |
| OPR.0.3.2.7 | 07-kinetic-body-and-watch-stop | executed | OPR.0.3.2.6 | 2026-11-26T21:12:50+00:00 executed |
<!-- END HACF GENERATED: slice-table -->

## Open decisions

- RT-3209 (stale cassette manifest after the tag, mission §2.3): asked on `qitem-20261126034918-4f873953e24f30bb`
  (question-for-tj, advisor-lead@kernel). **Answered: TJ C** on `qitem-20261126035055-f11439f0c8f21b2d`; written into §2.3 and slice 06.
- D32-0401 / D32-0402 (product defects found by slices 04 and 01): **TJ: scoped ADR-0023 exception** on
  `qitem-20261126195134-c24c136be114e911`; replanned as slice 07 (mission §2.1, R32-30..R32-32).
