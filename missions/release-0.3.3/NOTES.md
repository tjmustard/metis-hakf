---
mission: OPR.0.3.3
name: release-0.3.3
created: "2026-12-04"
---

# Notes - release-0.3.3

Context and observations that help the mission but do not change its `SPEC.md` contract or its
`PROGRESS.md` acceptance checklist belong here. `hyper_lore.py note --mission <dir>` appends them.

## Notes

- 2026-12-04 - mission scaffolded.
- 2026-12-04 [field-note] (agent:hyper-execute, slice OPR.0.3.3.1) Tier A budget (R33-12): tests/unit/test_nli_eval_core.py, 3 runs of 'pytest -q -p no:cacheprovider' = 0.18, 0.18, 0.13 s; median 0.18 s, within 0.4 s (23 passed, load1 9.3 on 20 CPUs). anchors: none
- 2026-12-04 [field-note] (agent:hyper-execute, slice OPR.0.3.3.1) evals.time_offline before (fb6053e): full median wall 119.52 s (pytest 119.26), fast 3.61 s, 1784 passed 59 skipped, load1 14.36 at start and 9.47 at end. After: full 119.64 s (pytest 119.43), fast 3.32 s, 1807 passed 59 skipped, load1 9.85 at start and 3.70 at end. Both rc 0, host-queued, nice 19. Full-suite oracle: 1807 passed in 116.09 s, rc 0. The full median is within 0.5 s of the 120 s Tier A bound. anchors: none
- 2026-12-04 [field-note] (agent:hyper-execute, slice OPR.0.3.3.1) p_entail cannot equal 0.9 in the engine: softmax divides exp(0)=1 by a float64 sum and no sum gives 0.9. Tests use the neighbours 0.8999999999999999 and 0.9000000000000001, plus an equality case with veto_band_hi set to a reachable p. anchors: none
- 2026-12-04 [field-note] (agent:hyper-execute, slice OPR.0.3.3.1) Slice 02 risk: _route_node asks veto reverse pairs one call at a time, so with k=5 retrieval an item with 2 or more candidates in the veto band can still miss in round 3, where prescore(max_rounds=3) raises driver_not_converged. prescore takes max_rounds; R33-03 and R33-06 need a ruling. anchors: none
- 2026-12-04 [replan] (agent:hyper-resolve, slice OPR.0.3.3.2) Replan 1 of release-0.3.3 (lead row qitem-20261204205153-cd18e9b9): R33-23 sets the prescore round bound to 2 + c_max (2 + cfg.k with retrieval), slice 02 owns it, slice 01 code unchanged; R33-24 scopes the src/ config/ uv.lock gates to the mission's own commits (merge list: ca94762). replans += 1; the close-out story is the lead's at mission close. anchors: R33-23, R33-24, ADR-0030
- 2026-12-04 [field-note] (agent:hyper-execute, slice OPR.0.3.3.2) Tier A budget (R33-12): tests/unit/test_nli_eval_metrics.py, 3 runs of 'pytest -q -p no:cacheprovider' = 0.20, 0.16, 0.15 s; median 0.16 s, within 0.4 s (16 passed, load1 4.67 on 20 CPUs). anchors: none
- 2026-12-04 [field-note] (agent:hyper-execute, slice OPR.0.3.3.2) evals.time_offline before (b523df3 tree): full median wall 114.69 s (pytest 114.48), fast 3.32 s, 1808 passed 58 skipped, load1 0.77 at start and 2.33 at end. After: full 113.27 s (pytest 113.06), fast 3.24 s, 1824 passed 58 skipped, load1 2.84 at start and 1.46 at end. Both rc 0, host-queued, nice 19. Full-suite oracle: 1824 passed 58 skipped in 116.23 s, rc 0; ruff check and ruff format --check rc 0. anchors: none
- 2026-12-04 [field-note] (agent:hyper-execute, slice OPR.0.3.3.2) The R33-05 integrity check runs before the label-order check, so a real column swap would normally report calibration_integrity first (its ECE moves); the label_order_suspect test computes the stored ECE from the swapped columns. Slice 03: pass chem_pairs to calibration_block for the chemistry ECE, after their sentence-form logits are in the same cache. anchors: none
- 2026-12-04 [field-note] (agent:hyper-execute, slice OPR.0.3.3.3) Tier A budget (R33-12): tests/unit/test_nli_eval_report.py plus tests/live/test_nli_eval_live.py, 3 runs of 'pytest -q -p no:cacheprovider' = 0.28, 0.19, 0.19 s; median 0.19 s, within 0.3 s (25 passed, 2 skipped, load1 8.9 on 20 CPUs). anchors: none
- 2026-12-04 [field-note] (agent:hyper-execute, slice OPR.0.3.3.3) evals.time_offline before (31b17c2 tree): full median wall 113.66 s (pytest 113.43), fast 3.45 s, 1824 passed 58 skipped, load1 10.26 at start and 5.59 at end. After: full 114.66 s (pytest 114.44), fast 3.28 s, 1851 passed 60 skipped, load1 2.39 at start and 2.61 at end. Both rc 0, host-queued, nice 19. Full-suite oracle: 1851 passed 60 skipped in 114.76 s, rc 0; ruff check and ruff format --check rc 0. anchors: none
- 2026-12-04 [field-note] (agent:hyper-execute, slice OPR.0.3.3.3) Slice 03 requirement 8 asks the README to say no one raises the host queue heavy-job wait variable, while its negative space forbids that variable name in the README: the README says 'No one raises the host queue's own heavy-job wait limit' and tests/unit/test_readme.py pins the name's absence. anchors: none
- 2026-12-04 [replan] (agent:hyper-resolve, slice OPR.0.3.3.4) Replan 2 of release-0.3.3 (lead row qitem-20261204225005-e813ebba; advisor row qitem-20261204221234-219ebbb912ebd56a): R33-25 adds test-only slice 04 (OPR.0.3.3.4): tests/unit/test_purge_tty.py counts descriptors through /dev/fd (fallback /proc/self/fd) with a liveness probe; Linux /dev/fd is a symlink to /proc/self/fd and lists the same descriptors. No src/ config/ uv.lock change; R33-24 unchanged. replans = 2; the close-out story is the lead's at mission close. anchors: R33-25, R33-24
- 2026-12-04 [field-note] (agent:hyper-execute, slice OPR.0.3.3.4) test_purge_tty via /dev/fd. Mutant (FD_DIR forced to an empty static directory, not committed): the six _CONFIRM tests failed, 1 passed (rc 1), log shows fd_listing_not_live; restored: 7 passed (rc 0). Tier A cost 0 s (no test or file added; module 1.00 s). evals.time_offline before (e94dabc test file): full median wall 116.29 s (pytest 116.06), fast 3.28 s, 1851 passed 60 skipped, load1 9.92 at start and 3.10 at end. After: full 116.69 s (pytest 116.48), fast 4.05 s (one run 8.34 s under load), 1851 passed 60 skipped, load1 3.10 at start and 10.46 at end. Both rc 0, host-queued, nice 19. Full-suite oracle: 1851 passed 60 skipped in 125.19 s (above 120 s, load1 10.46 at start and 7.69 at end), rc 0; ruff check and format --check rc 0. macOS not run (TJ's runner). anchors: none

## Lore capture

- replans: 2
- stories: STORY-0019, STORY-0020
