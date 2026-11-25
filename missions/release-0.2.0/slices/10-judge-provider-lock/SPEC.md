---
id: OPR.0.2.0.10
slice: 10-judge-provider-lock
mission: release-0.2.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Under TJ's one-time network grant, confirm from dspy 3.5.0's source which extra reaches Anthropic, add it to [judge], lock it and admit every new package through the licence allowlist as pending TJ review, or stop with no lock change if any package fails."
depends_on: [OPR.0.2.0.4, OPR.0.2.0.7, OPR.0.2.0.9]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: hakf_scaffold
parent: null
hacf_touches: [pyproject.toml, uv.lock, licenses/allowlist.toml, src/hakf/defaults.py, tests/unit/test_licences.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Judge provider lock change: add the dspy extra that reaches Anthropic (TJ, R201 A)

## Intent

Make the `[judge]` extra able to reach Anthropic, so T4 (the live golden rerun) can run. This slice
holds **the only network use and the only `uv.lock` change in v0.2.0**, under TJ's one-time grant.
- Read dspy 3.5.0's source to confirm which dspy extra serves `anthropic/…` models.
- Add that extra to `[judge]` and lock it.
- Admit every new package through the fail-closed licence allowlist, with each new entry marked
  pending TJ review (TJ, Q5 B).
- Stop with **no lock change** if any package fails.

Context the builder needs:
- **Authority:** mission `missions/release-0.2.0/SPEC.md` §5.0 R201 (TJ answered A), R208, R222;
  §5.5; ADR-0002 (licence policy); the R40/STORY-0001 precedent (the v0.1.0 lock replan).
- **TJ's answer (binding),** row `qitem-20261125152416-0aafef068fc23309`, relayed by
  `advisor-lead@kernel` for question `qitem-20261125140221-1b36ff60258b443f`. TJ chose "Q1 A, the
  recommendation":
  - "Add one lock-change slice to v0.2.0, with a one-time network grant for that slice only";
  - "Confirm in dspy 3.5.0's source which extra serves anthropic/ models, preferring
    dspy[anthropic] over litellm";
  - "Add that extra to [judge] and run uv lock";
  - "The licence test must pass, with new entries marked 'pending TJ review' (his Q5 B)";
  - "Stop with no lock change if any package fails";
  - "T4 stays on the v0.2.0 tag gate. Never read or print API keys; the live run uses TJ's
    environment."
- **Ledger:** node `hakf_scaffold` (`pyproject.toml`, `uv.lock`, `licenses/**`,
  `tests/unit/test_licences.py`). The prefix constant, if it changes, is `src/hakf/defaults.py`
  (`hakf_triage`).
- **Facts at resolve** (offline, from the uv cache metadata
  `~/.cache/uv/wheels-v7/pypi/dspy/3.5.0-py3-none-any.msgpack`):
  - dspy 3.5.0 declares `anthropic>=0.18.0,<1.0.0 ; extra == 'anthropic'` and
    `litellm>=1.65.8,… ; extra == 'litellm'`;
  - neither is in `uv.lock`, and `pyproject.toml` has `judge = ["dspy>=3.4.1"]`;
  - `DspyJudge` calls `dspy.LM(JUDGE_PROVIDER_PREFIX + model, cache=False, max_tokens=…)`, with
    `JUDGE_PROVIDER_PREFIX = "anthropic/"` in `defaults.py`;
  - `[tool.uv.sources]` pins `torch` to the `pytorch-cpu` index (TJ v0.1.0 Q6 A).
- **Already built:** `hakf.live.preflight.check_dspy()` (slice 9) introspects a real dspy for
  `LM(cache=, max_tokens=)` and a usage path. This slice can run it against the real package in a
  scratch environment. That verifies the dspy half of R208 without any API call.

## 1. The Confidence Mandate

**Score: 9/10.**
- **Settled:** TJ's decision is binding, the stop rule is explicit, and the licence machinery
  (`allowlist.toml`, `scripts/licence_refresh.py`, `test_licences.py`) already admitted a whole
  lock at v0.1.0 (R40).
- **Held back:** which extra dspy 3.5.0's `LM` actually uses for `anthropic/` is unknown until its
  source is read. If it routes through litellm even with `[anthropic]`, the slice takes the litellm
  path, and litellm's wheel must pass the licence check: its source tree carries an `enterprise/`
  directory under a non-OSS licence. Either outcome is specified below, so there is no guess.

## Mini-requirements

1. **The grant boundary.** Network is allowed only in this slice, and only for:
   - (a) downloading the dspy 3.5.0 wheel (and, if needed, the candidate provider wheels) into a
     **scratch directory outside the repo** for reading (`uv pip download` or `pip download
     --no-deps`), never installing them into `.venv`;
   - (b) `uv lock`;
   - (c) `uv sync --frozen --extra judge` into a **scratch environment**
     (`UV_PROJECT_ENVIRONMENT=<scratch>`) for the import check in requirement 5.

   The repo `.venv` and `UV_OFFLINE=1` test runs are untouched. No API call, no key.
2. **Confirm the route (recorded in the report with file:line evidence from the wheel).** Read
   dspy 3.5.0's `LM` client code and answer:
   - which import serves a model string starting `anthropic/`;
   - whether `[anthropic]` alone suffices;
   - the exact provider prefix `LM` expects.
   - **Decision rule:** if `dspy[anthropic]` suffices, use it. Use `dspy[litellm]` only if dspy
     3.5.0 cannot reach Anthropic without litellm. If the prefix differs from `"anthropic/"`, change
     `JUDGE_PROVIDER_PREFIX` in `defaults.py`, and only there.
3. **The lock change.**
   - `pyproject.toml`: `judge = ["dspy[<extra>]>=3.4.1"]`.
   - Then `uv lock` **without** `--upgrade`.
   - The `uv.lock` diff may only **add** packages, plus the dspy entry's extra metadata. If any
     existing package's version changes, or the `pytorch-cpu` source of torch changes, or any
     `nvidia-*` appears: stop, revert `pyproject.toml` and `uv.lock` (`git checkout --`), and report.
4. **Licence admission (ADR-0002, R40 rules).**
   - Every new `(name, version)` gets a `[[package]]` entry in `licenses/allowlist.toml` with
     `spdx`, `evidence` (`pypi:license_expression`, or `file:<wheel>/…` when the classifier is
     ambiguous), `reviewed_by = "agent:build-execute (pending TJ review)"` and `date`.
   - For litellm, if chosen, the evidence must come from the **wheel contents**: if the wheel ships
     the `enterprise/` code or any non-OSS-licensed file, it fails.
   - `scripts/licence_refresh.py` may propose entries. The builder verifies each one.
   - **Stop rule (TJ):** any package forbidden, unknown, or outside `[policy]` → revert
     `pyproject.toml`, `uv.lock` and `allowlist.toml` to HEAD, commit nothing for the lock, and report
     the package, version and licence evidence. Do not widen `[policy]`: that is TJ's decision.
5. **Verification.**
   - `UV_OFFLINE=1 uv run --frozen pytest -q` passes, with the licence suite included and 0
     forbidden/unknown.
   - In the scratch environment: `python -c "import dspy, <provider>"` succeeds, and
     `python -c "from hakf.live.preflight import check_dspy; print(check_dspy())"` prints `[]`.
     Record the output. A non-empty result is a finding to report: the slice still lands if the lock
     and licences are clean, but say so for T4.
   - `uv export --frozen --no-dev --no-hashes --no-emit-project --extra judge` lists the provider
     package.
6. **T4 command.** If the extra or prefix differs from mission §3 T4's
   `uv run --frozen --extra triage --extra judge …`, report the exact command for slice 11's
   runbook. The extra name stays `judge`, so normally nothing changes.

## 3. Implementation Plan (Task List)

- [ ] Task 1: download dspy 3.5.0 to a scratch dir and read its LM client. Record the route,
  extra and prefix with file:line.
- [ ] Task 2: edit `pyproject.toml`, run `uv lock`, and check the diff against requirement 3
  (stop rule).
- [ ] Task 3: add the allowlist entries for new packages, verifying each licence (stop rule).
- [ ] Task 4: requirement 5's checks (offline suite, scratch-env import and preflight, export).
- [ ] Task 5: change `JUDGE_PROVIDER_PREFIX` only if requirement 2 says so, then run the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** use the network outside requirement 1's three uses, or after this slice.
- **DO NOT** install anything into the repo `.venv`. Scratch environments live outside the repo,
  under the seat's scratch dir.
- **DO NOT** run `uv lock --upgrade`, or change any existing package's version, torch's index, or
  add `nvidia-*`.
- **DO NOT** widen `[policy]` or mark any entry as TJ-reviewed.
- **DO NOT** read, set or print `ANTHROPIC_API_KEY` or any credential. Make no API call.
- **DO NOT** commit a partial lock change. All or nothing (TJ's stop rule).
- **DO NOT** edit `src/` beyond `JUDGE_PROVIDER_PREFIX` in `defaults.py`.

## Proof contract

- [ ] The route evidence (extra, prefix, file:line in dspy 3.5.0) is recorded.
- [ ] `uv.lock` only adds packages (diff summary recorded). Torch stays on `pytorch-cpu`, and there
  is no `nvidia-*`.
- [ ] Every new package has a verified allowlist entry marked pending TJ review. The licence suite
  reports 0 forbidden/unknown.
- [ ] The scratch-env import succeeds, and the `check_dspy()` output is recorded.
- [ ] Or, under the stop rule: nothing is committed for the lock, and the blocking package and its
  evidence are reported.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.2.0/SPEC.md` §5.0 R201, R208; §5.5
- `pyproject.toml:29, 48-54`, `uv.lock`, `licenses/allowlist.toml`, `scripts/licence_refresh.py`,
  `tests/unit/test_licences.py`, `src/hakf/defaults.py:43`, `src/hakf/live/preflight.py:43-66`
- TJ's answer: row `qitem-20261125152416-0aafef068fc23309`

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 4 (the allowlist's bundled-runtime pin must stay green after new entries).
- Slice 7 (`JUDGE_PROVIDER_PREFIX`, the `DspyJudge` call).
- Slice 9 (`check_dspy` preflight used in requirement 5).
- Slice 11 depends on it (the runbook's T4 command and the tag gate).
