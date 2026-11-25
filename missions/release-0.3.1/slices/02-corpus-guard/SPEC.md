---
id: OPR.0.3.1.2
slice: 02-corpus-guard
mission: release-0.3.1
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Land the DOI denylist (both CC BY-NC-ND items), the 10-DOI corpus allowlist at pending-source-check, and one hermetic test that fails on a denylisted or non-allowlisted DOI under examples/ or evals/, on any PDF, or on Terray content."
depends_on: []
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: hakf_scaffold
parent: null
hacf_touches: [licenses/doi_denylist.toml, licenses/corpus_sources.toml, tests/unit/test_corpus_guard.py]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Corpus guard — DOI denylist, corpus allowlist, no PDF, no Terray

## Intent

Land the licence guard before any corpus file exists: `licenses/doi_denylist.toml` (both CC BY-NC-ND
items), `licenses/corpus_sources.toml` (the 10 allowlisted DOIs, `pending-source-check`), and one
hermetic test module that fails on a denylisted or non-allowlisted DOI under `examples/` or `evals/`,
on any PDF, or on Terray content.

Context the builder needs:
- **Authority:** TJ, TE Q3 ("both CC BY-NC-ND DOIs on a denylist with a test; PDFs never committed;
  no Terray content"); the advisor's licence check in `~/.hacf/plans/hakf-test-eval/BRIEF.md`; mission
  `SPEC.md` §5.0 R31-15, R31-21; §5.4 (both TOML contracts, the DOI scan); US-305..US-307.
- **Ledger:** `hakf_scaffold` (`licenses/`). New test file only.
- **Offline test command:** `UV_OFFLINE=1 uv run --frozen pytest -q tests/unit/test_corpus_guard.py`.
- Checked at resolve: `examples/` holds no DOI string, no `terray` and git tracks no `*.pdf`; `evals/`
  does not exist yet (slice 01 may have created it by the time this runs).

## 1. The Confidence Mandate

**Score: 9/10.** Small, deterministic file scanning with every edge case named by the red team.
Held back: DOI-like false positives in files a later slice adds; the guard names file and line, and the
allowlist grows only with a verified source.

## Mini-requirements

1. **US-305 denylist:** `licenses/doi_denylist.toml` with two `[[deny]]` entries (`stem`, `ids`,
   `reason`, `licence`, `source`) per mission §5.4. The guard fails if any file in scope contains a
   denylisted stem as a prefix of a scanned DOI, or a bare id anywhere (case-insensitive). Self-tests,
   on synthetic strings in `tmp_path` files, prove each of these is caught: `/v1`, `/v2`, `_v2`,
   `-v2`, `.v1`, upper case, a bare id, a `doi.org` URL with `?` and `%2F`.
2. **US-306 allowlist:** `licenses/corpus_sources.toml` with the 10 `[[source]]` entries of §5.4, every
   field present, `status = "pending-source-check"`, check fields empty strings or 0. The guard fails on
   any DOI in scope not in the allowlist (after the §5.4 normalisation: cut at `?`/`#`, `%2F` → `/`,
   trailing `.,;:` stripped, lower-case), and on any allowlist entry with `status = "mismatch"` whose
   DOI still appears in scope. A schema test checks the allowed `status` values and required fields.
   The count is **not** hard-coded (R31-21); a test asserts DOIs are unique.
3. **US-307 no PDF / no Terray:** fails if `git ls-files` lists any `*.pdf` (any case) anywhere in the
   repo, if any `*.pdf` exists on disk under `examples/` or `evals/` (tracked or not), or if `terray`
   (case-insensitive) appears in any file in scope.
4. **Hermetic scope (R31-15a, e):** files in scope = `git ls-files -co --exclude-standard -- examples
   evals`, decoded as UTF-8 (binary files skipped and counted). Without a `.git` directory or `git`
   binary the module skips with a stated reason. Failures name file and line.
5. **Self-tests are synthetic:** test strings are built at runtime in `tmp_path` (e.g. by joining
   parts) so that `tests/` itself never needs an exception and no denylisted id sits in scope.

## 3. Implementation Plan (Task List)

- [x] Task 1: write both TOML files (req 1, 2).
- [x] Task 2: write the scanner helpers in `tests/unit/test_corpus_guard.py` (normalisation, scope
  listing, denylist/allowlist matchers) with unit tests on synthetic inputs (req 1, 2, 5).
- [x] Task 3: add the repo-level checks (DOIs, PDFs, Terray) and the no-git skip (req 3, 4).
- [x] Task 4: run the module and the oracle; record counts in PROGRESS.

## 4. The Negative Space (Constraints)

- **DO NOT** change anything under `src/` or `uv.lock`.
- **DO NOT** put a real denylisted id literally into any file under `examples/` or `evals/`.
- **DO NOT** scan gitignored local state (use the `git ls-files -co --exclude-standard` list).
- **DO NOT** add DOIs beyond the 10 in §5.4; no bibliography or dataset DOI is allowlisted.
- **DO NOT** touch the network.

## Proof contract

- [ ] Both TOML files exist with the §5.4 shape; every allowlist entry is `pending-source-check`.
- [ ] Self-tests prove every denylisted form in req 1 is caught and URL forms normalise (tests).
- [ ] A non-allowlisted DOI, a tracked or on-disk PDF and a `terray` string each fail the guard on
  `tmp_path` fixtures (tests).
- [ ] The guard passes on the real repo; it skips with a reason when no `.git` exists (test).
- [ ] `git diff 2178438 -- src uv.lock` is empty.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.3.1/SPEC.md` §5.0 R31-15, R31-21; §5.4; US-305..US-307
- `~/.hacf/plans/hakf-test-eval/BRIEF.md` (advisor licence check); `licenses/allowlist.toml` (format
  precedent)

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- None. Slice 03 fills the allowlist check fields; slice 07 lists this test module in Tier A-fast.
