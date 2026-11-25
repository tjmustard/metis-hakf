# Active Context

## Purpose
The "Now" of this project: what was just done, what is in progress, and any blockers or open questions.

## Usage
Agents read this file first to see where to pick up, and update it after each task.

## Current Sprint Goal
- [x] v0.1.0 mission `release-0.1.0` (OPR.0.1.0): all 17 slices audited.
- [ ] Human decisions before release: the version bump, and whether to push `feature/hakf-v0.1.0`.

## Session State
- Branch `feature/hakf-v0.1.0`: the 17 slices are committed, and the scribe commit adds the README, CHANGELOG `[Unreleased]` and this file. Nothing is pushed.
- Offline suite: `UV_OFFLINE=1 uv run --frozen pytest` gives 443 passed, 4 skipped.
- `hakf validate` and `hakf status` pass on `examples/reaction-screening`.
- Five replans (R40 to R44) are PROPOSED stories STORY-0001 to STORY-0005. Their approval is the person's, through `/hyper-lore-approve`.

## Recent Decisions
- The licence allowlist admits `MIT-0`, `CNRI-Python` and `BSL-1.0` (R40, lead decision; TJ informed).
- An extension retires its parent with no `valid_to` overlap. Option B, serving the highest version, was rejected (R43).
- The MCP adapter uses `MCPServer`. No `mcp<2` pin (R42).

## Next Steps
- The person reviews STORY-0001 to STORY-0005 and approves or rejects each one.
- The person decides on the version bump in `CHANGELOG.md`; `[Unreleased]` is what has been written so far.
- Check the `hakf` CLI default NLI scorer (cross-encoder, which needs `[triage]`) against the "offline by default" wording in the docs.

## Field Notes (legacy)
`hyper_lore.py note --legacy` appends field notes below this line.
