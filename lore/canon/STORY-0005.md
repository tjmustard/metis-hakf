## Planned
Slice 17 (OPR.0.1.0.17) enforces R43's strict clock rule: a child's `valid_from` must not precede its matched parent's, and a backwards clock is never clamped.

## What forced the replan
The builder halted on four pre-existing tests in `tests/unit/test_curator.py`: `test_higher_authority_supersedes`, `test_resolved_flag_narrows_the_node_scopes`, `test_neutral_claim_extends_the_aligned_node_else_builds_a_new_one` and `test_stale_node_bearing_demotion_is_carried_forward_not_lost`. Their `seed()` published the parent with `valid_from` 2026-11-25, the `node_data` default, while the `world` fixture clock was 2026-06-01. Every child therefore preceded its parent. The old `max(now, matched.valid_from)` clamp had hidden this. Replan R44, commit 5e5123b.

## What changed
- Lead decision (builder option a). R43's strict rule stays, and no clamp is restored.
- `seed()` in `tests/unit/test_curator.py` now defaults `valid_from` to T0 (2026-01-01), unless the caller overrides it. This is a fixture correction, and no assertion was changed.
- `test_provenance.py` stays unedited, so its recorded touches are unchanged.
- Checked on a scratch worktree of 520b92f: 4 failed and 416 passed without the change, and 420 passed with 5 skipped with it.
