---
id: OPR.0.3.0.12
slice: 12-docs
mission: release-0.3.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Document v0.3.0: connector configuration, Slack app and GitHub PAT setup, the scanner and quarantine, purge and its stated limits, the L0-L4 runbook targeting live files by path, and an unreleased CHANGELOG entry, all scanner-clean and with no version bump."
depends_on: [OPR.0.3.0.9, OPR.0.3.0.11]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: hakf_scaffold
parent: null
hacf_touches: [README.md, CHANGELOG.md, tests/unit/test_readme.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [env, "UV_OFFLINE=1", "UV_PROJECT_ENVIRONMENT=.venv-extras", uv, run, "--frozen", "--extra", slack, "--extra", github, pytest, "-q", "-m", extras], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: v0.3.0 docs (connectors, scanner, purge, L0-L4 runbook, CHANGELOG)

## Intent

Document v0.3.0 for TJ and future operators: connector configuration, Slack app and GitHub PAT setup,
the secret scanner and quarantine, the purge verb with its stated limits, the L0-L4 runbook with exact
commands that target live files by path, and an unreleased CHANGELOG entry, with every placeholder
scanner-clean and no version bump.

Context the builder needs:
- **Authority:** mission `SPEC.md` §3 (TJ-run steps, "What closes what"), §5.0 R311, R324, R325,
  R328, R329, R334, R337, R313's stated limit; US-330, US-334.
- **Ledger:** `hakf_scaffold` (`README.md`, `CHANGELOG.md`, and a docs test in
  `tests/unit/test_readme.py` or the existing README test file).
- **Read the shipped code, not this spec, for flags and defaults** (slices 1-11 are audited by then);
  any disagreement between code and spec goes in the report.

## 1. The Confidence Mandate

**Score: 9/10.** Docs over audited code, checked by tests. Held back: the exact Slack app manifest
steps in Slack's UI, which the runbook states as scopes and settings, not screenshots.

## Mini-requirements

1. **README, connectors:** the `config/connectors.yaml` shape (D-309) with a worked example (ids
   invented); `domain`; required `acl_scopes` for live entries; `token_env`/`app_token_env` hold env
   var **names**; tokens come only from the environment; `git` on `PATH`; the extras
   (`[slack]`, `[github]`) and the `.venv-extras` extras run.
2. **README, Slack and GitHub setup (L0):** Socket Mode on; app-level token scope `connections:write`;
   events `message.channels` (`message.groups` only if private); bot scopes `channels:history`,
   `channels:read` (`groups:history` only if private); **invite the bot to the channel**; a read-only
   fine-grained PAT for one repository. The R313 limit (polling-only misses new replies on threads
   older than the lag window).
3. **README, scanner and quarantine:** what is scanned, `hakf quarantine list`, `hakf scan-secrets`,
   re-admission by a scanner-version change (no allow verb).
4. **README, purge (US-334):** plan, `--plan-sha`, the 12-hex type-back, `--target-file`, resume after
   a crash, the refusal in agent-harness environments, and the stated limits: the TTY confirmer is not
   proof of a human; the recorded hashes are pseudonymous; HAKF cannot reach copies outside the
   instance root (backups, git history of the instance, `tests/candidate_outputs/`, the original
   source).
5. **Runbook L0-L4:** exact commands from the shipped code, e.g. `HAKF_LIVE=1 HAKF_ROOT=<outside the
   repo> UV_PROJECT_ENVIRONMENT=.venv-extras uv run --frozen --extra slack --extra github pytest
   tests/live/test_slack_live.py`; never `tests/live/` whole; what each step gates (mission §3).
6. **CHANGELOG:** an "Unreleased (0.3.0)" section: connectors, scanner, purge, bench changes,
   including the relative `--out` behaviour change (R334). The lead's release step renames it.
7. **Placeholders (R324):** `<xoxb token>` style only. A test runs the scanner over `README.md` and
   `CHANGELOG.md` and asserts no hit.

## 3. Implementation Plan (Task List)

- [x] Task 1: the failing scanner-clean docs test.
- [x] Task 2: README sections 1-5 from the shipped code.
- [x] Task 3: CHANGELOG. Run the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** bump the version in `pyproject.toml`, `src/hakf/__init__.py` or `uv.lock` (R311).
- **DO NOT** write a token-shaped placeholder.
- **DO NOT** describe behaviour the code does not have; report gaps.
- **DO NOT** edit the plan's Change Log or any v0.2.0 runbook text beyond what the merge-forward
  needs (that is the lead's, R337).

## Proof contract

- [ ] README covers connectors, L0 setup, scanner, purge limits and the runbook.
- [ ] CHANGELOG has the unreleased 0.3.0 section with the `--out` note.
- [ ] The scanner-clean docs test passes.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.3.0/SPEC.md` §3, §5.0
- `missions/release-0.2.0/slices/11-docs/SPEC.md` (precedent), `README.md`, `CHANGELOG.md`

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 9 (purge docs) and slice 11 (runbook commands).
