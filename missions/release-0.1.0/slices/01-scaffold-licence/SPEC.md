---
id: OPR.0.1.0.1
slice: 01-scaffold-licence
mission: release-0.1.0
status: active
stage: wip
verified: "2026-11-25 against uv.lock (139 packages), replan R40"
created: "2026-11-25"
intent: "Create the uv-managed MIT hakf package skeleton with ruff/pytest gates, an offline socket guard, CPU-only torch and opt-in [hnx] extras, a committed uv.lock and a fail-closed licence allowlist test over the whole lock."
depends_on: []
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: hakf_scaffold
parent: null
hacf_touches: [pyproject.toml, uv.lock, README.md, LICENSE, ".gitignore", src/hakf/__init__.py, src/hakf/errors.py, src/hakf/cli.py, tests/conftest.py, tests/unit/test_offline_guard.py, tests/unit/test_licences.py, tests/unit/test_footprint.py, "tests/live/**", "licenses/**", scripts/licence_refresh.py, spec/compiled/architecture.yml]
hacf_oracle: [[uv, lock, "--check"], [env, "UV_OFFLINE=1", uv, run, "--frozen", pytest], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Scaffold, offline test harness and licence guard

## Intent

Create the uv-managed MIT package skeleton:
- ruff (Google pydocstyle) and pytest gates;
- an offline socket guard and the `live` marker;
- the extras, with CPU-only torch and an opt-in `[hnx]`;
- a committed `uv.lock`;
- a reviewed licence allowlist with a fail-closed test over the whole lock;
- a core-footprint test;
- the ledger's initialisation.

Context the builder needs:
- **Project:** HAKF (Metis), a standalone MIT knowledge-factory package.
- **Authority:** mission `missions/release-0.1.0/SPEC.md`: §2 (TJ's decisions Q2, Q5, Q6, Q7), §5.0
  R20, R24, R29, R38, R40 (replan of this slice); §5.5; §5.8; US-017.
- **Seed (reference only, untracked; never commit it):** `incoming/handoff-v0.1.3/`.
- **Remote:** `origin` is TJ's private GitHub. **Never push.**
- **Ledger:** `spec/compiled/architecture.yml` does not exist. Run
  `python3 .agents/scripts/hyper_ledger.py init`, then
  `python3 .agents/scripts/hyper_ledger.py ensure-node --from-spec missions/release-0.1.0/slices/01-scaffold-licence/SPEC.md --dimension Module`
  (node `hakf_scaffold`, parent `null`).

## 1. The Confidence Mandate

**Score: 9/10.** TJ settled all the policy (Q5-Q7), and resolve checked the dependency facts on
PyPI on 2026-11-25:
- `hypernetx` ≥2.3.0 requires GPL `igraph`;
- `certifi` is MPL-2.0;
- `torch` 2.15.0 requires `nvidia-*-cu13` on Linux.

The residual uncertainty is environmental: a transitive package whose PyPI metadata has no SPDX
expression. The procedure for it is fixed (Task 6): read its LICENSE file from the sdist or wheel,
and record the SPDX by hand with the evidence. **Never** allow-list an unknown package to make the
test pass. If you cannot classify one, stop and report it to the lead.

**Replan (R40, 2026-11-25):**
- The first real `uv lock` (139 packages) had three operands outside the policy: cffi `MIT-0`,
  regex `CNRI-Python` and torch `BSL-1.0`.
- The lead added all three to `allowed`. They are permissive, so this is not an exception.
- Mini-requirements 5, 6 and 8 and Task 6 now also fix:
  - how multi-version packages are listed;
  - the evidence for torch `+cpu` builds;
  - the classifier-to-SPDX rule.

## Mini-requirements

1. **US-017a, `pyproject.toml`:**
   - name `hakf`, version `0.1.0`, `license = "MIT"`, `license-files = ["LICENSE"]`;
   - authors `[{name = "Thomas J. L. Mustard Ph.D."}]`, `requires-python = ">=3.10"`;
   - backend `hatchling`, src layout, package data `src/hakf/_data/**` included.
   - **Core deps:** `pydantic>=2.0`, `pyyaml>=6.0`, `jsonschema>=4.0`, `typer>=0.12`,
     `numpy>=1.26`.
   - **Extras:**
     - `triage = ["sentence-transformers>=3.0", "transformers>=4.48", "onnxruntime>=1.19", "torch"]`;
     - `judge = ["dspy>=3.4.1"]`;
     - `connectors = ["watchfiles>=1.0"]`;
     - `mcp = ["mcp"]`;
     - `hnx = ["hypernetx>=2.4"]`.
   - **Dev group:** `pytest>=8.0`, `ruff`, `tomli>=2; python_version < '3.11'`.
   - `[project.scripts] hakf = "hakf.cli:app"`. Slice 13 fills it; for now `cli.py` holds a typer
     `app` with a `version` command.
2. **TJ Q6 A, CPU torch:**
   - `[[tool.uv.index]] name = "pytorch-cpu"`, `url = "https://download.pytorch.org/whl/cpu"`,
     `explicit = true`;
   - `[tool.uv.sources] torch = [{ index = "pytorch-cpu" }]`. torch is listed directly in
     `[triage]` because uv applies sources to direct dependencies.

   After `uv lock`, `grep -c '^name = "nvidia-' uv.lock` prints `0`.
3. **R38, ruff:**
   - `line-length = 100`, `target-version = "py310"`;
   - `extend-exclude = [".agents", "incoming", "spec", "missions", "lore"]`;
   - lint `select = ["E", "F", "W", "I", "D", "UP", "B"]`, `ignore = ["D100", "D104"]`;
   - `[tool.ruff.lint.pydocstyle] convention = "google"`;
   - `per-file-ignores = {"tests/**" = ["D"]}`.
4. **R24 / §5.8, the offline harness** in `tests/conftest.py`:
   - An autouse fixture patches `socket.socket.connect`, `socket.socket.connect_ex` and
     `socket.getaddrinfo` to raise `NetworkBlocked` for `AF_INET`/`AF_INET6`. `AF_UNIX` and
     `socket.socketpair` are allowed.
   - Tests marked `@pytest.mark.live` skip unless `HAKF_LIVE=1`; then the guard is not installed.
   - Register the marker in `[tool.pytest.ini_options]`, with `testpaths = ["tests"]`.

   `tests/unit/test_offline_guard.py` asserts that a connect to `127.0.0.1:9` raises
   `NetworkBlocked`, that an `asyncio` event loop starts and runs a coroutine, and that a
   `socketpair` works.
5. **R20 / R40 / TJ Q5 Q7, `licenses/allowlist.toml`.** One `[[package]]` per `[[package]]` in
   `uv.lock`, keyed by name **and** version. A name locked at several versions (numpy x3, torch x4,
   …) gets one entry per version. Each entry has:
   - `name`, and `version`: the exact locked version string, local segment included (`2.15.0+cpu`).
     No specifiers or ranges: a version bump must fail the test until a person reviews the new
     version;
   - `spdx`;
   - `evidence`: one of
     - `pypi:license_expression`;
     - `pypi:license` (only when that field is a valid SPDX expression);
     - `pypi:classifier` (only through the table in Mini-requirement 8);
     - `file:<dist filename>/<path in dist>`, for example `file:torch-2.15.0+cpu-cp312-cp312-manylinux_2_28_x86_64.whl/torch-2.15.0+cpu.dist-info/METADATA`
       or `file:hypernetx-2.4.3.tar.gz/hypernetx-2.4.3/LICENSE`;
   - `reviewed_by` and `date`;
   - optionally `exception`.

   `[policy]` lists:
   - `allowed`: MIT, MIT-0, BSD-2-Clause, BSD-3-Clause, Apache-2.0, ISC, 0BSD, Zlib, PSF-2.0,
     Python-2.0, CNRI-Python, BSL-1.0, CC0-1.0, Unlicense, HPND, MIT-CMU (R40 added MIT-0,
     CNRI-Python and BSL-1.0);
   - `dependency_only = ["MPL-2.0"]`;
   - `forbidden_names`: the mission §6 list.

   Exactly one exception is allowed: `igraph` with `exception = "TJ Q5: GPL, [hnx] extra only"`.
6. **US-017b, `tests/unit/test_licences.py`:**
   - It parses `uv.lock` with `tomllib`/`tomli`, and asserts every locked `(name, version)` pair
     (except `hakf` itself) has an allowlist entry with that name and the identical version string.
     Names compare after PEP 503 normalisation. It needs no `packaging` import.
   - It evaluates the SPDX expression: `OR` = any operand allowed, `AND` = all allowed,
     parentheses supported, `WITH` exceptions treated as the base licence.
   - Each operand must be in `allowed` or `dependency_only`, or the entry must carry an
     `exception`.
   - No package name may be in `forbidden_names`.
   - It asserts no `nvidia-*` package is in the lock.
   - Using `uv export --frozen --no-dev --no-hashes --no-emit-project` per extra (subprocess, env
     `UV_OFFLINE=1`), `igraph` appears **only** in the `--extra hnx` export.

   An unknown package, a forbidden name or a disallowed SPDX fails the test with its name.
7. **R29, `tests/unit/test_footprint.py`:** `uv export --frozen --no-dev --no-extras --no-hashes`
   contains none of `torch`, `transformers`, `sentence-transformers`, `dspy`, `hypernetx`,
   `igraph`, `mcp` or `watchfiles`.
8. **The refresher `scripts/licence_refresh.py`:**
   - It is network-allowed: run it by hand, or under `HAKF_LIVE=1` by the `live` test
     `tests/live/test_licence_refresh.py`.
   - For each locked `(name, version)` with no allowlist entry, it reads
     `https://pypi.org/pypi/<name>/<public version>/json` and prints **proposed** TOML entries with
     `reviewed_by = "proposed"`. `<public version>` is the version with the PEP 440 local segment
     stripped (`2.15.0+cpu` → `2.15.0`), because local versions 404 on PyPI.
   - The proposal keeps the full locked version. For a version with a local segment, it marks
     `evidence = "needs-file"`, since the PyPI page describes a different build. Task 6 replaces
     it with the wheel `METADATA` evidence.
   - It picks the SPDX in this order:
     1. `license_expression`;
     2. `license`, if it parses as SPDX;
     3. exactly one licence classifier from this fixed table:

        | Classifier | SPDX |
        |---|---|
        | `License :: OSI Approved :: MIT License` | MIT |
        | `License :: OSI Approved :: MIT No Attribution License (MIT-0)` | MIT-0 |
        | `License :: OSI Approved :: Apache Software License` | Apache-2.0 |
        | `License :: OSI Approved :: ISC License (ISCL)` | ISC |
        | `License :: OSI Approved :: Python Software Foundation License` | PSF-2.0 |
        | `License :: OSI Approved :: Mozilla Public License 2.0 (MPL 2.0)` | MPL-2.0 |
        | `License :: OSI Approved :: The Unlicense (Unlicense)` | Unlicense |
        | `License :: OSI Approved :: zlib/libpng License` | Zlib |
        | `License :: OSI Approved :: Boost Software License 1.0 (BSL-1.0)` | BSL-1.0 |
        | `License :: CC0 1.0 Universal (CC0 1.0) Public Domain Dedication` | CC0-1.0 |

     4. Otherwise `spdx = "UNKNOWN"`, `evidence = "needs-file"`.
   - A classifier that does not name one licence never maps. That covers `BSD License` (BSD-2 or
     BSD-3?), `Other/Proprietary License`, any bare `GPL`/`LGPL` classifier, `Public Domain`, and
     more than one licence classifier on one package. These need the LICENSE file.
   - It never writes the allowlist.
9. **Files:**
   - `LICENSE`: keep the existing MIT file; check its text names "Thomas J. L. Mustard Ph.D.".
   - `README.md`: what HAKF is, the offline test command `UV_OFFLINE=1 uv run --frozen pytest`, the
     licence policy, and the `[hnx]` GPL notice: "`hakf[hnx]` installs HyperNetX, which requires
     `igraph` (GPL). It is never bundled. Installing it is your choice and its licence applies to
     your environment."
   - `src/hakf/__init__.py`: `__version__ = "0.1.0"`.
   - `src/hakf/errors.py`: `HakfError`, `MissingExtra(extra)`.
   - `.gitignore`: `.venv/`, `__pycache__/`, `.ruff_cache/`, `.pytest_cache/`, `dist/`.

## 3. Implementation Plan (Task List)

- [x] Task 1: `git switch feature/hakf-v0.1.0` (or the branch the lead names). Never commit on
  `main`.
- [x] Task 2: write `pyproject.toml` (Mini-requirements 1-4). Run `uv lock`, then
  `grep -c '^name = "nvidia-' uv.lock` → `0`, then `uv sync`.
- [x] Task 3: the package files, `errors.py`, the `cli.py` stub, `.gitignore`, `README.md`.
- [x] Task 4: `tests/conftest.py` and the guard test.
- [x] Task 5: `scripts/licence_refresh.py`. Run it (network) to get proposals for every lock package.
- [x] Task 6: build `licenses/allowlist.toml` from the proposals. For each `needs-file` entry, open
  the dist's licence text. `uv pip download` is **not** allowed: read it from the uv cache, or
  fetch the file the PyPI JSON (or the index) links with `curl`.
  - Set `spdx` from that text, and `evidence = "file:<dist filename>/<path in dist>"`.
  - Set `reviewed_by = "agent:build-execute (pending TJ review)"`. The audit lists these entries
    for TJ.
  - **torch `+cpu` builds:** read `License-Expression` (else `License`) from the wheel's
    `*.dist-info/METADATA`. Use the wheel in the uv cache, or the index's PEP 658
    `<wheel URL>.metadata` file with `curl`, never the whole wheel. One wheel per version is
    enough: name the wheel you read in the evidence. If neither source is reachable, stop and
    report it.
  - **hypernetx:** its classifier is `Other/Proprietary License`, so it maps to nothing. Read its
    `LICENSE` file from the sdist. Record the SPDX only if the text is a standard SPDX licence text
    (permissive text with an added disclaimer is still that licence). A custom licence has no SPDX
    id: stop and report it to the lead. **Do not** add an exception for it.
  - **igraph:** record its real SPDX (`GPL-2.0-or-later` or as its metadata or file says, never a
    bare `GPL`) with its `exception`. The exception, not the SPDX, is what lets it pass.
- [x] Task 7: the licence and footprint tests.
- [x] Task 8: run the oracle, `ledger init`, `ensure-node`.

## 4. The Negative Space (Constraints)

- **DO NOT** use `pip install`, add any forbidden package, or allow-list a package you could not
  classify.
- **DO NOT** add any exception other than `igraph` for `[hnx]`.
- **DO NOT** let any required test touch the network. Only `scripts/licence_refresh.py` and `live`
  tests may.
- **DO NOT** read or print the HF token, Slack tokens or `.env` values.
- **DO NOT** commit `incoming/`, `CLAUDE.local.md` or `.claude/plugins/`.
- **DO NOT** push.

## Proof contract

- [x] `uv lock` succeeds. `grep -c '^name = "nvidia-' uv.lock` → `0`. `uv.lock` is committed.
- [x] `uv run ruff check .` and `uv run ruff format --check .` → exit 0. The `D` rules are active
  (a test file of undocumented public functions under `src/` would fail; checked by hand once, then
  removed).
- [x] `test_offline_guard.py`: an INET connect raises, `asyncio` runs, and `socketpair` works.
- [x] `allowlist.toml` has one entry per locked `(name, version)`, with no specifiers. The `+cpu`
  torch entries carry `file:…/METADATA` evidence, and no entry has `UNKNOWN` or `needs-file`.
- [x] `test_licences.py` passes. Deleting any allowlist entry makes it fail and name that package
  (shown once, then restored). `igraph` appears only in the `[hnx]` export.
- [x] `test_footprint.py` passes: no heavy or optional package in the core export.
- [x] `README.md` contains the `[hnx]` GPL notice and the offline command.
- [x] `spec/compiled/architecture.yml` exists and lists `hakf_scaffold`.
- [x] The oracle exits 0.

## Source material

- `missions/release-0.1.0/SPEC.md`: §2, §5.0 R20, R24, R29, R38; §5.5-§5.8; US-017.
- `incoming/handoff-v0.1.3/BUILD_PROMPT.md`, `HAKF_SPEC.md` §2 (reference only).
- `.agents/rules/package-management.md`, `python.md`, `testing.md`.

## Intent visual

N/A: a non-visual slice.

## Status

- compiled

## Dependencies

- None. This is the first slice.
