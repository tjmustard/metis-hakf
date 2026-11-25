---
id: OPR.0.1.0.6
slice: 06-connectors-stage-a
mission: release-0.1.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Implement the SourceConnector ABC, the SQLite state store, stable chunking with exactly-once Stage A enqueueing, and a confined local_fs connector whose source type and scopes come only from config."
depends_on: [OPR.0.1.0.2, OPR.0.1.0.3]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: hakf_connectors
parent: null
hacf_touches: ["src/hakf/connectors/**", src/hakf/curate/__init__.py, src/hakf/curate/stage_a.py, "src/hakf/queue/**", src/hakf/errors.py, tests/unit/test_connectors.py, tests/unit/test_stage_a.py, "tests/fixtures/sources/**", spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, tests/unit], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Connector base, SQLite state store, Stage A and local_fs

## Intent

Implement the `SourceConnector` ABC and the SQLite state store (cursors, processed chunks, work
items); Stage A, which does stable chunking and exactly-once enqueueing; and the `local_fs`
connector. `local_fs` reads Markdown, plain text and VTT under configured roots, with
include/deny globs, root confinement, and per-root `source_type` and scopes.

Context the builder needs:
- **Authority:** mission `missions/release-0.1.0/SPEC.md`: §5.0 R5(d), R14, R15, R17; §5.4 "Connector
  config" and "State store".
- **Ratification records** (R12/R14): `<root>/ratifications.jsonl` is written only by slice 03's
  `CanonGuard`. This slice only reads it, through `hakf.core.canon.load_ratifications(root)`.
- **Ledger:** node `hakf_connectors` (depends on `hakf_core_models`, `hakf_canon`). Register it with
  `python3 .agents/scripts/hyper_ledger.py ensure-node --from-spec missions/release-0.1.0/slices/06-connectors-stage-a/SPEC.md --dimension Module`.
- **Push:** never.

## 1. The Confidence Mandate

**Score: 9/10.** The tables, the chunking rule, the transaction boundary, the deny list and the
authority rule are all fixed by R14, R15 and R17. Watch mode needs the optional `watchfiles` extra.
Its test uses `pytest.importorskip("watchfiles")`, so the core suite never needs it.

## Mini-requirements

1. **`hakf.connectors.base`:**
   - `SourceConnector` ABC: `connector_id`, `scan() -> Iterator[SourceEnvelope]`, and
     `watch(stop_event) -> Iterator[SourceEnvelope]`, which by default raises `NotImplementedError`.
   - `StateStore(root)` opens `queue/state/connector_state.sqlite`. It sets `PRAGMA
     journal_mode=WAL` and creates the 3 tables of mission §5.4 if they are absent.
   - `StateStore.commit_chunks(connector_id, cursor_key, watermark, chunks)` does all of the
     following in **one** `BEGIN IMMEDIATE` transaction:
     - inserts the `processed_chunks` rows for new hashes;
     - inserts one `work_items` row per new chunk (`chunk_hash` UNIQUE);
     - upserts the cursor.

     It returns the new work items.
2. **Chunking (`hakf.connectors.chunking`):**
   - Markdown is split at H1-H3 headings, then blank-line paragraphs. `section_path` =
     "H1 > H2 > H3".
   - VTT is split per cue, merging consecutive cues of the same speaker (`<v Name>`).
     `section_path` = `"cue <start>-<end>"`.
   - Plain text is split by blank-line paragraph.
   - `chunk_hash = sha256(source_id + "\x00" + section_path + "\x00" + normalised_text)`, where
     normalisation strips trailing whitespace and `\r`.
   - Editing one paragraph changes exactly one chunk hash.
3. **Stage A (`hakf.curate.stage_a.StageA`):** `ingest(connector)` scans, chunks, drops chunks whose
   hash is in `processed_chunks`, and calls `commit_chunks`. A re-ingest of an unchanged file
   enqueues 0 items. A crash between building the work items and `COMMIT` (a `fault` hook) leaves
   no rows. The re-run then enqueues them exactly once.
4. **`local_fs` (R15):**
   - **Config:** roots come from `config/connectors.yaml` (`path`, `source_type`, `acl_scopes`,
     `include`; default include `["**/*.md", "**/*.txt", "**/*.vtt"]`).
   - **Deny list:** a fixed list always applies: `.env*`, `*token*`, `.git/**`, `.cache/**`,
     `*.key`, `*.pem`.
   - **Confinement:** each path is resolved, and anything outside its root (including via a symlink)
     is skipped. Files are read as UTF-8, and undecodable files are skipped with a warning count.
5. **Authority (R14):**
   - `source_type` and `acl_scopes` come **only** from the root's config. A root with no
     `acl_scopes` gets `["instance"]`.
   - A file's own frontmatter `source_type` is ignored.
   - A `decision_record` root file whose sha256 has no `kind: source` ratification record is
     emitted as `source_type: doc`. Stage A then appends a `ratification_missing` flag through
     `hakf.queue.flags.append_flag` (slice 13 owns the hardened writer). Until then this slice
     defines a minimal `append_flag(root, GapFlag)` in `hakf/queue/flags.py` that slice 13 hardens.
6. **Watch mode:** `LocalFsConnector.watch()` uses `watchfiles.watch` (lazy import; without it,
   `MissingExtra("connectors")`).

## 3. Implementation Plan (Task List)

- [ ] Task 1: `connectors/__init__.py`, `base.py` (ABC, `StateStore`, `MissingExtra` in
  `hakf/errors.py` if it is not there yet).
- [ ] Task 2: `chunking.py`, plus tests over synthetic MD/VTT/TXT samples you write under
  `tests/fixtures/sources/`.
- [ ] Task 3: `curate/stage_a.py` with a `fault` hook before `COMMIT`.
- [ ] Task 4: `connectors/local_fs.py` and the config loader (validated by a Pydantic model).
- [ ] Task 5: the R14 downgrade and flag, using `load_ratifications`.
- [ ] Task 6: tests:
  - `tests/unit/test_connectors.py`;
  - `tests/unit/test_stage_a.py`, including a subprocess crash test with `os._exit(1)` in the fault
    hook;
  - planted `.env` and `.cache/huggingface/token` files under a watched root (fake content written
    by the test), asserting they are never opened. Patch `builtins.open`/`Path.read_text` with a
    spy and assert no call names them.
- [ ] Task 7: the oracle, then `ensure-node`.

## 4. The Negative Space (Constraints)

- **DO NOT** read any real secret file, and never use a real token in a test. Planted files hold
  the literal `FAKE`.
- **DO NOT** take `source_type`, authority or scopes from file content.
- **DO NOT** follow a symlink out of a root.
- **DO NOT** build Slack, GitHub, drive or docling connectors (v0.3.0/v0.4.0).

## Proof contract

- [ ] Re-ingesting an unchanged file → 0 work items. Editing one paragraph → exactly 1. The
  watermark persists across a new `StateStore` instance.
- [ ] Crash before `COMMIT` → 0 rows, and the re-run enqueues each chunk exactly once (no
  duplicates).
- [ ] Planted `.env` and `.cache/huggingface/token` are never opened. A symlink leaving the root is
  skipped.
- [ ] A file with frontmatter `source_type: decision_record` under a `doc` root ingests as `doc`. An
  unratified file under a `decision_record` root ingests as `doc` with one `ratification_missing`
  flag. A ratified one ingests as `decision_record`.
- [ ] A root with no scopes yields `["instance"]`.
- [ ] Without `watchfiles`, `watch()` raises `MissingExtra`. The watch test is skipped when the extra
  is absent.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.1.0/SPEC.md`: §5.0 R5, R14, R15, R17; §5.4.
- Seed `HAKF_SPEC.md` §5.1 (reference only).

## Intent visual

N/A: a non-visual slice.

## Status

- compiled

## Dependencies

- Slice 02 (models), slice 03 (`load_ratifications`).
