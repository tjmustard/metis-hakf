---
mission: OPR.0.3.1
name: release-0.3.1
created: "2026-11-25"
---

# Notes - release-0.3.1

Context and observations that help the mission but do not change its `SPEC.md` contract or its
`PROGRESS.md` acceptance checklist belong here. `hyper_lore.py note --mission <dir>` appends them.

## Notes

- 2026-11-25 - mission scaffolded.
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.1.1) pytest imports top-level evals with no pythonpath setting (tests/__init__.py puts the repo root on sys.path), so pyproject.toml is unchanged; hakf_evals ensure-node skipped pyproject.toml (owned by hakf_scaffold), which the updater also marked dirty. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.1.1) Leaf-name sets (evals.thresholds.LEAVES) are names, not numbers, so the no-numeric-default test still holds; bool is an int in Python, so bounds and schema need explicit type checks, not pydantic lax coercion. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.1.2) Corpus guard decodes %2F before the DOI regex (so an encoded prefix slash still matches) and runs the denylist bare-id check on the raw line; self-test strings are built from licenses/doi_denylist.toml at runtime so tests/ holds no denylisted id. anchors: none

## Lore capture

- replans: <filled by the lead at mission close>
- stories: <STORY ids proposed by the scribe, or none>
