---
id: OPR.0.3.0.4
slice: 04-connector-deps-lock
mission: release-0.3.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Under TJ one-time network grant, verify the slack-sdk and gidgethub wheels and transitive tree, add the [slack] and [github] extras with an additions-only uv lock and pending-review allowlist entries, and make the extras run work offline in .venv-extras, reverting everything on any failure."
depends_on: []
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: hakf_scaffold
parent: null
hacf_touches: [pyproject.toml, uv.lock, licenses/allowlist.toml, ".gitignore", tests/conftest.py, tests/unit/test_licences.py, tests/unit/test_extras_imports.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [env, "UV_OFFLINE=1", "UV_PROJECT_ENVIRONMENT=.venv-extras", uv, run, "--frozen", "--extra", slack, "--extra", github, pytest, "-q", "-m", extras], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Connector extras lock change ([slack], [github]) under TJ's one-time grant

## Intent

Under TJ's one-time network grant for this slice only, verify the `slack-sdk` and `gidgethub` wheels
(licences, gidgethub's transitive tree, and that the sync paths import no async HTTP or websocket
library), add them as the `[slack]` and `[github]` extras with an additions-only `uv lock`, mark new
allowlist entries pending TJ review, fill the uv cache so the extras run works offline in its own
environment, and revert everything if any check fails.

Context the builder needs:
- **Authority:** TJ, v0.3.0 Q1 C (row `qitem-20261125161515-f11c4daeb00bdf13`, quoted in mission
  `SPEC.md` §2.1): "Use one slice-scoped, one-time network grant under the R201 A rules: verify the
  licences from the actual wheels (yours are from memory), uv lock, the licence test must pass, new
  entries are marked 'pending TJ review', and stop with no lock change if anything fails. Check
  gidgethub's transitive tree too." Mission §5.0 R310, R320, R335; US-324, US-328.
- **The grant covers only:** downloading the two wheels and their dependencies into a scratch dir and
  the uv cache, `uv lock`, and `uv sync` into a **scratch** `UV_PROJECT_ENVIRONMENT`. Nothing else.
- **Ledger:** `hakf_scaffold` (`pyproject.toml`, `uv.lock`, `licenses/allowlist.toml`, `.gitignore`,
  `tests/unit/test_licences.py`, new `tests/unit/test_extras_imports.py`).
- **Precedent:** v0.2.0 slice 10 (`missions/release-0.2.0/slices/10-judge-provider-lock/SPEC.md`):
  read wheels in a scratch dir; record file:line evidence. `test_licences.py:26` hard-codes `EXTRAS`.
- **Unverified recollections** (to check, not trust): slack-sdk MIT with no required dependencies;
  gidgethub Apache-2.0 requiring `uritemplate` and `PyJWT[crypto]` (`PyJWT` and `cryptography` are
  already locked).

## 1. The Confidence Mandate

**Score: 9/10.** The procedure is v0.2.0 slice 10's, with a revert rule for every failure. Held back:
the wheel facts themselves, which only this slice can learn; a failure is an expected, designed
outcome (the mission §3 fallback), not a slice defect.

## Mini-requirements

1. **Verify before changing anything** (scratch dir outside the repo, e.g. `mktemp -d`):
   - Download the latest `slack-sdk` and `gidgethub` wheels and every package `gidgethub` requires
     that is not already in `uv.lock`. Read each wheel's licence file and `METADATA`
     (`License-Expression`/`License`/classifiers). Each must be on the allowlist policy (permissive;
     MIT/BSD/Apache/ISC/PSF family). Record SPDX, version and the evidence file per package.
   - Read `gidgethub/sansio.py` and `slack_sdk/socket_mode/builtin/*.py`: record (file:line) that
     neither imports `aiohttp`, `httpx`, `tornado`, `websockets` or `websocket`, nor stdlib `cgi`.
2. **Executable import facts (R320):** in the scratch env, on the lowest and the highest Python that
   `uv python list --only-installed` offers, import `gidgethub.sansio` and
   `slack_sdk.socket_mode.builtin.client` and assert none of the forbidden modules is in
   `sys.modules`. Record the Python versions used.
3. **The change:** `[project.optional-dependencies]` gains `slack = ["slack-sdk>=<verified>"]` and
   `github = ["gidgethub>=<verified>"]`; `uv lock` with no `--upgrade`. **Diff rule (R335):** the
   `uv.lock` diff may only add `[[package]]` entries and the `hakf` entry's new extras and
   requirement lines; any existing package's version change, or any of the forbidden distributions
   appearing, means stop.
4. **Allowlist:** one entry per new package, SPDX from the wheel, `evidence` naming the file,
   `reviewed_by = "agent:build-execute (pending TJ review)"`. `EXTRAS` in `test_licences.py` gains
   `slack` and `github`; the licence test passes with 0 forbidden or unknown.
5. **Lock test:** a test asserts that `aiohttp`, `httpx`, `tornado`, `websockets` and
   `websocket-client` are absent from `uv.lock`.
6. **Offline extras environment (R310):** under the grant, `UV_PROJECT_ENVIRONMENT=<scratch1> uv sync
   --frozen --extra slack --extra github`; then the exit criterion `UV_OFFLINE=1
   UV_PROJECT_ENVIRONMENT=<scratch2> uv sync --frozen --extra slack --extra github` succeeds. Then,
   offline, the extras run's own env: `.venv-extras/` added to `.gitignore`, and the extras run
   command (mission §3) exits 0.
7. **Test plumbing:** register the `extras` marker in `pyproject.toml`. `tests/unit/test_extras_imports.py`
   (marked `extras`) repeats requirement 2's assertion in a subprocess. In the plain run, `extras`
   tests skip when the real package is absent; when `-m extras` is selected and it is absent, they
   fail (a `conftest.py` hook).
8. **Revert rule:** if any of requirements 1-6 fails: `git checkout -- pyproject.toml uv.lock
   licenses/allowlist.toml tests/unit/test_licences.py`, confirm `git diff` shows none of them
   changed, delete the scratch envs, and stop with a report naming the failing fact. That is the
   mission §3 fallback trigger for the lead.

## 3. Implementation Plan (Task List)

- [ ] Task 1: requirements 1-2 in a scratch dir; write the evidence into the slice report.
- [ ] Task 2: requirement 3 and the diff check (revert on failure).
- [ ] Task 3: requirements 4-5 (tests first).
- [ ] Task 4: requirements 6-7. Then the oracle (plain and extras runs).

## 4. The Negative Space (Constraints)

- **DO NOT** use the network for anything but requirement 1's downloads, requirement 3's `uv lock`
  and requirement 6's first scratch sync. No other slice gets network.
- **DO NOT** install or sync anything into the repo `.venv`.
- **DO NOT** run `uv lock --upgrade` or accept an existing package's version change.
- **DO NOT** add `aiohttp`, `httpx`, `tornado`, `websockets` or `websocket-client`.
- **DO NOT** read, set or print any token.
- **DO NOT** mark an entry reviewed by TJ.

## Proof contract

- [ ] Licence, transitive-tree and import evidence (file:line, Python versions) is recorded.
- [ ] The `uv.lock` diff only adds packages; the licence test passes; new entries are pending TJ
  review. Or: everything reverted, with the failing fact named.
- [ ] The offline scratch sync succeeded, and the extras run exits 0 in `.venv-extras`.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.3.0/SPEC.md` §2.1, §5.0 R310, R320, R335, §5.5, §5.6
- `missions/release-0.2.0/slices/10-judge-provider-lock/SPEC.md` (precedent)
- `pyproject.toml`, `uv.lock`, `licenses/allowlist.toml`, `tests/unit/test_licences.py:26`

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- None in code. Runs before slices 5 and 6, which import the extras; a failure here triggers the
  mission §3 fallback before they are built.
