---
id: OPR.0.3.0.2
slice: 02-secret-scanner
mission: release-0.3.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Add a pure, bounded, versioned secret scanner and call it in Stage A on every chunk field before anything is written, quarantining a hit by hash with one content-free flag per source so the match never reaches a log, flag, SQLite page, staging file or exception."
depends_on: [OPR.0.3.0.1]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: hakf_connectors
parent: null
hacf_touches: [src/hakf/connectors/scanner.py, src/hakf/connectors/base.py, src/hakf/curate/stage_a.py, "src/hakf/queue/**", src/hakf/core/models.py, tests/unit/test_scanner.py, tests/unit/test_stage_a.py, tests/unit/test_models.py, tests/conftest.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Secret scanner and Stage A quarantine

## Intent

Add a pure, bounded secret scanner with a versioned pattern table and call it in Stage A on every
chunk field before anything is written, so a matching chunk is quarantined by hash with one
content-free flag per source and the match never reaches a log, flag, SQLite page, staging file or
exception.

Context the builder needs:
- **Authority:** mission `SPEC.md` §5.0 R307, R308, R321, R322, R323, R324; §5.1 D-303; §5.4 the
  scanner table v1 and `quarantined_chunks`; US-302, US-303, US-304, US-329, US-330.
- **Ledger:** `hakf_connectors` (`src/hakf/connectors/scanner.py` new, `src/hakf/curate/stage_a.py`,
  `src/hakf/connectors/base.py` for the table, `src/hakf/queue/**`), `hakf_core_models`
  (`GapFlag.kind` gains `secret_quarantined`).
- **Code facts:** Stage A at `stage_a.py:39-64` chunks, checks `has_chunk`, then
  `commit_chunks`; the deterministic per-source flag id pattern is `stage_a.py:66-70`
  (`ratification_missing`); the state store schema is `connectors/base.py:23-40`.
- The connectors' parse-step scanning (R308) lands in slices 3, 5 and 6, which call this module.

## 1. The Confidence Mandate

**Score: 9/10.** The pattern table and the entropy thresholds are fixed in §5.4, and the module is
pure. Held back: the regex worst-case timing on the builder's machine (US-329's 0.5 s bound); if a
pattern cannot meet it with bounded quantifiers, the builder tightens that pattern's bounds and
records it, without dropping a `pattern_id`.

## Mini-requirements

1. **`hakf.connectors.scanner`:** `SCANNER_VERSION = 1`; `PATTERNS` (the §5.4 table, every
   quantifier bounded at 512, compiled once); `Hit(pattern_id, start, end)` (frozen, no text field);
   `scan(text: str) -> list[Hit]`, pure. A field over 1 MiB returns `[Hit("oversize", 0, 0)]` without
   scanning. The entropy rule: within 20 characters after `key|token|secret|password|passwd|bearer`
   (case-insensitive), a hex run ≥ 32 with Shannon entropy ≥ 3.0, or a base64 run ≥ 32 with entropy
   ≥ 4.3. The `pem_body` rule: 3 or more consecutive lines of 60-76 base64 characters.
2. **Stage A:** before `has_chunk`, scan the chunk text, `section_path`, `env.path`, `env.source_id`
   and every string value in the meta. On any hit the chunk is not added to `fresh` and a
   `quarantined_chunks` row is written (§5.4 columns; `source_id_sha256` and
   `section_path_sha256` are sha256 hex; `pattern_id` is the first hit's). The row is written in the
   same `commit_chunks` transaction (add a `quarantined` argument) so a crash leaves both or neither.
3. **Flag:** one `secret_quarantined` `GapFlag` per source per run, flag id
   `flag:secret-quarantined:<sha256(source_id_sha256 + scanner_version)[:16]>`, detail `{pattern_ids:
   sorted, count}`; skipped if that id exists. `GapFlag.kind` gains `secret_quarantined`.
4. **No-leak harness** (`tests/unit/test_scanner.py`, `tests/unit/test_stage_a.py`): one synthetic
   token per `pattern_id`, assembled at run time from fragments; Stage A under `caplog` at DEBUG on
   the root logger; then a WAL checkpoint and raw-byte search of the SQLite file and `-wal`,
   `flags.jsonl`, the staging dir, captured stdout/stderr and the `str`/`repr` of any raised
   exception. No byte sequence of the token may appear. The harness is a reusable fixture
   (`assert_no_leak(root, token, caplog, capsys)`) that slices 3, 5, 6 and 9 call.
5. **Per-pattern tests:** one positive and one near-miss negative per `pattern_id`, the hex entropy
   case (a 40-char random hex after `token=` hits; an English sentence does not), and a 40 KB
   adversarial input that scans in < 0.5 s.
6. **Clean sources:** the scanner over `README.md`, `CHANGELOG.md`, `examples/**` and
   `tests/fixtures/sources/**` finds nothing (US-330). A real hit there is a finding to report, not a
   pattern to weaken.
7. **Grep test** (extends v0.2.0's): no `xoxb-`, `xapp-`, `ghp_` or `github_pat_` literal in `src/`.

## 3. Implementation Plan (Task List)

- [ ] Task 1: failing tests for requirements 1, 5 (scanner unit tests).
- [ ] Task 2: `scanner.py`. Make them pass.
- [ ] Task 3: failing Stage A tests (requirements 2-4) and the no-leak fixture.
- [ ] Task 4: `quarantined_chunks`, the transaction argument, the flag kind and the Stage A wiring.
- [ ] Task 5: requirements 6-7. Run the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** store, log, hash or return the matched text; `Hit` has offsets only, and no caller
  slices the text with them.
- **DO NOT** commit a full token-shaped literal anywhere, tests included.
- **DO NOT** add an allow/re-admit verb (R322).
- **DO NOT** change any chunker's output or an existing state-store table.
- **DO NOT** weaken a pattern to make a docs or example file pass; report it.

## Proof contract

- [ ] Every `pattern_id` has a passing positive and near-miss test; the hex entropy case fires.
- [ ] The no-leak harness passes for every pattern through Stage A.
- [ ] A quarantined chunk has no `work_items` or `processed_chunks` row and one `quarantined_chunks`
  row; one flag per source.
- [ ] The 40 KB timing test passes; README, CHANGELOG and examples scan clean.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.3.0/SPEC.md` §5.0 R307, R308, R321-R324; §5.4
- RedTeam report RT-307 (`~/.hacf/metis-hakf-hacf/drafts/release-0.3.0/RedTeam_Report.md`)
- `src/hakf/curate/stage_a.py:39-80`, `src/hakf/connectors/base.py:23-160`,
  `src/hakf/core/models.py:196-210`

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 1 (the Stage A meta). Slices 3, 5, 6, 8 and 9 use the scanner and the no-leak fixture.
