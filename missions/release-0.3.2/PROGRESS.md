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
| OPR.0.3.2.1 | 01-test-hygiene | compiled |  | 2026-11-26T03:48:01+00:00 compiled |
| OPR.0.3.2.2 | 02-gates-enforce | compiled | OPR.0.3.2.1 | 2026-11-26T03:48:01+00:00 compiled |
| OPR.0.3.2.3 | 03-mutator | compiled | OPR.0.3.2.2 | 2026-11-26T03:48:02+00:00 compiled |
| OPR.0.3.2.4 | 04-mutation-routing | compiled | OPR.0.3.2.3 | 2026-11-26T03:48:02+00:00 compiled |
| OPR.0.3.2.5 | 05-cassette-judge | compiled | OPR.0.3.2.4 | 2026-11-26T03:48:02+00:00 compiled |
| OPR.0.3.2.6 | 06-cassette-record-and-runbook | compiled | OPR.0.3.2.5 | 2026-11-26T03:48:02+00:00 compiled |
<!-- END HACF GENERATED: slice-table -->

## Open decisions

- RT-3209 (stale cassette manifest after the tag, mission §2.3): asked on `qitem-20261126034918-4f873953e24f30bb`
  (question-for-tj, advisor-lead@kernel). **Answered: TJ C** on `qitem-20261126035055-f11439f0c8f21b2d`; written into §2.3 and slice 06.
