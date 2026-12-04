# Active Context

## Purpose
The "Now" of this project: what was just done, what is in progress, and any blockers or open questions.

## Usage
Agents read this file first to see where to pick up, and update it after each task.

## Current Sprint Goal
- [x] v0.1.0 mission `release-0.1.0` (OPR.0.1.0): all 17 slices audited.
- [ ] Human decisions before release: the version bump, and whether to push `feature/hakf-v0.1.0`.

## Session State
- v0.1.0 is tagged (`v0.1.0` at 73fac65) and pushed. Its CHANGELOG section is `## [0.1.0]`.
- v0.2.0 (mission `release-0.2.0`, OPR.0.2.0): all 11 slices audited. The offline suite gives 616 passed, 7 skipped. The v0.2.0 tag waits on the TJ-run live steps T0-T5 in the README runbook.
- v0.3.0 (mission `release-0.3.0`, OPR.0.3.0, branch `feature/hakf-v0.3.0`): all 13 slices audited. Mission closed by desk-scribe. The v0.3.0 tag waits on TJ's L0-L4 runs and the v0.2.0 tag. The L3 bench JSON is checked by hand, not by the secret scan (see NOTES.md errata).
- v0.3.0 replans R338-R344 are recorded as STORY-0010 to STORY-0014, all PROPOSED.
- v0.3.1 (mission `release-0.3.1`, OPR.0.3.1, branch `feature/hakf-v0.3.1`): all 8 slices audited (last 58b1454). Adds the test tiers, the `evals/` skeleton, the `chem-cat-opt-v1` corpus and Golden 8. The v0.3.1 tag waits on TJ's hand checks and timing review, and on the v0.2.0 and v0.3.0 tags. Replans R31-27..R31-33 and R31-34 are STORY-0015 and STORY-0016, PROPOSED.
- v0.3.2 (mission `release-0.3.2`, OPR.0.3.2, branch `feature/hakf-v0.3.2`): all 7 slices audited (last 860c735). Adds the seeded adversarial mutator, judge cassettes (replay by default; the TJ-run record and promote steps are not done), and `evals.time_gate`. One replan (53a4294, slice 07) fixes D32-0401 and D32-0402 under TJ's one-time exception to ADR-0023, recorded as ADR-0028, PROPOSED. The v0.3.2 tag waits on TJ R0-R2, ADR-0028 approval, a quiet-host `evals.time_gate` (never measured: unknown) and the earlier tags. Replan story: STORY-0017, PROPOSED.
- The v0.2.0 and v0.3.0 entries are under the CHANGELOG's `(unreleased)` headings. The version bump is the lead's release step.
- Replan stories STORY-0001 to STORY-0014 are PROPOSED. Their approval is the person's, through `/hyper-lore-approve`.

## Recent Decisions
- The licence allowlist admits `MIT-0`, `CNRI-Python` and `BSL-1.0` (R40, lead decision; TJ informed).
- An extension retires its parent with no `valid_to` overlap. Option B, serving the highest version, was rejected (R43).
- The MCP adapter uses `MCPServer`. No `mcp<2` pin (R42).

## Next Steps
- Lore: TJ approved ADR-0001..0027 and STORY-0001..0016 to CANON (0fc9ac8). ADR-0028 and STORY-0017 await TJ.
- TJ runs L0-L4 (README, "Live run (TJ only)"), and the L3 bench JSON gets a manual secret check. Nothing runs them for TJ.
- The person decides on the version bump in `CHANGELOG.md`; `[Unreleased]` is what has been written so far.
- TJ runs T0-T5 (README, "Live run (TJ only)"). Nothing runs them for TJ.

## Field Notes (legacy)
`hyper_lore.py note --legacy` appends field notes below this line.
