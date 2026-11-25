---
id: OPR.0.2.0.8
slice: 08-bench-triage
mission: release-0.2.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Add hakf bench triage to time Stage B per claim and commit benchmarks/baseline-v0.2.0.json with packet, Stage A and mock triage numbers, leaving the v0.1.0 baseline byte-identical, and make hakf curate build Stage B from config/triage.yaml as hakf triage does."
depends_on: [OPR.0.2.0.5, OPR.0.2.0.7]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: hakf_surface
parent: null
hacf_touches: [src/hakf/bench.py, src/hakf/cli.py, tests/unit/test_cli.py, tests/unit/test_bench.py, benchmarks/baseline-v0.2.0.json, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: `hakf bench triage` and the v0.2.0 baseline (v0.1.0 baseline untouched)

## Intent

Benchmark the model-bound stage, Stage B triage, per claim, with the same percentile machinery as
`bench packet`. Commit `benchmarks/baseline-v0.2.0.json`, holding the packet, Stage A and mock
triage numbers. The audited `baseline-v0.1.0.json` stays byte-identical. The cross-encoder number is
TJ's (T3, slice 9).

**Replan R229 (`HACF-Replan-Of: OPR.0.2.0.5`): `hakf curate` honours `config/triage.yaml`.** The
audit of slice 05 (row `qitem-20261125144910-60acf472`, deviation 1) found a mission gap that no
slice owned:
- `hakf curate` builds `Curator(...)` with no `triage_config` (`cli.py:381`; true since v0.1.0), so
  the Curator's Stage B runs on `TriageConfig()` defaults for temperature and every threshold;
- `label_order` does reach curate, through the config-built adapter;
- so the T\* that TJ applies at T5 would change `hakf triage` but not `hakf curate`.

This slice already edits `cli.py` (`hakf_surface`) and runs before slice 9, so the wiring lands here
as requirement 6.

Context the builder needs:
- **Authority:** mission `missions/release-0.2.0/SPEC.md` §5.0 R224, R225, **R229**; US-209,
  **US-227**.
- **Ledger:** node `hakf_surface` (`bench.py`, `cli.py`, `tests/unit/test_cli.py`).
  `benchmarks/baseline-v0.2.0.json` is under `hakf_golden_slice`'s `benchmarks/**`.
- **Code facts (read at resolve):**
  - `bench.py`'s `write_baseline` always writes `BASELINE_RELPATH`
    (`benchmarks/baseline-v0.1.0.json`);
  - `run_packet_bench` runs Stage A in a throwaway state dir;
  - Stage B is `StageBTriageEngine(HybridNodeIndex(nodes), scorer, cfg).triage(text)`, as at
    `curate/curator.py:212`;
  - the committed v0.1.0 baseline records `revision: 0` (the example instance before seeding).
- **What a meaningful Stage B timing needs:** an instance at revision 0 has no nodes, so every claim
  routes `no_retrieval`.

## 1. The Confidence Mandate

**Score: 9/10.** This reuses `percentile`/`_summary`, Stage A in a throwaway dir, and the engine
exactly as the curator builds it. The point held back is the staged-seed fallback (requirement 2).
It depends on `bootstrap` staging nodes for the example corpus offline with mocks, which the golden
slice's step 2 already proves.

## Mini-requirements

1. **`write_baseline(root, record, relpath=BASELINE_RELPATH, *, merge_key=None) -> Path`.**
   - With `merge_key`, an existing JSON file at `relpath` is read and `record` is stored under that
     key, leaving the other keys intact.
   - **R224:** a test pins `sha256(benchmarks/baseline-v0.1.0.json)` at its `6c63702` value.
2. **`run_triage_bench(root, scorer, iterations, *, clock, timer, triage_config) -> dict`.**
   - **Claims:** decomposed from the instance's configured sources, via Stage A into a throwaway
     state dir (as in `run_packet_bench`).
   - **Nodes:** the current snapshot's nodes. If there are zero, it runs `bootstrap` in a throwaway
     **copy** of the instance and indexes the staged seed bundle's nodes. Nothing is approved or
     promoted, and the real instance is untouched (test: the instance's `graph/` and `queue/`
     trees hash the same before and after).
   - **Timing:** each iteration times `engine.route(claim)` per claim.
   - **Record:** `{scorer, claims, nodes, node_source: "snapshot"|"staged_seed", iterations,
     claim_ms: {p50, p95}, routes: {SKIP, NOVEL_EXTENSION, CONTRADICTION}}`. The route counts come
     from the first iteration.
3. **CLI** `hakf bench triage [--root .] [--scorer mock|cross-encoder] [--iterations N] [--out
   <relpath>]`:
   - the default scorer is `mock` (TJ, Q3 A);
   - `cross-encoder` is built from `config/triage.yaml` as in slice 5;
   - the default `--out` is `benchmarks/baseline-v0.2.0.json`, merged under key `triage`;
   - `iterations < 1` → exit 2.

   `hakf bench packet` gains `--out` (default unchanged: `baseline-v0.1.0.json`), so the v0.2.0
   file can hold the packet numbers.
4. **The v0.2.0 baseline:** the builder runs, on the build machine, against
   `examples/reaction-screening`:
   - `hakf bench packet --out benchmarks/baseline-v0.2.0.json`;
   - then `hakf bench triage --scorer mock --out benchmarks/baseline-v0.2.0.json`;
   - then commits the result.

   The record carries `baseline_for: "v0.2.0"` beside `hakf_version`. The version bump is the
   lead's release step, not this slice's.
6. **US-227, curate honours the triage config (R229):**
   - **One loader:** a single helper in `cli.py`, `_triage_config(root) -> TriageConfig`, returns
     `load_triage_config(root/config/triage.yaml)` when the file exists, else `load_triage_config(None)`.
   - **Both commands use it:** `hakf triage` uses it (replacing its inline `cfg_path` logic), and so
     does `hakf curate`, which passes it as `Curator(..., triage_config=_triage_config(root))`.
     `cli.py:381` is the only `Curator(` construction in `src/` (checked at replan).
   - **Errors:** a `TriageConfigError` from either command exits non-zero with the message, as
     other `_run` failures do.
   - **Tests:**
     - with a `config/triage.yaml` whose selected model's `temperature` and `entail_threshold`
       differ from the defaults, `hakf curate` constructs its Curator with a `TriageConfig` equal to
       `load_triage_config(<that file>)` (capture the kwarg by monkeypatching `Curator` in the CLI
       module);
     - without the file it gets the defaults;
     - `hakf triage` and `hakf curate` receive equal configs from the same file.
   - **Interaction with slice 7:** slice 7 also edits the same `Curator(...)` line (it adds
     `prices=load_prices(root)` to `build_ensemble`). Keep both changes.
7. **Tests (CLI runner):**
   - triage bench on a seeded tmp instance: `node_source: snapshot` and keys present;
   - on a revision-0 copy of the example: `node_source: staged_seed`, `nodes > 0`, instance
     unchanged;
   - the merge keeps the packet keys;
   - the v0.1.0 sha pin;
   - `--iterations 0` → exit 2.

## 3. Implementation Plan (Task List)

- [ ] Task 1: the failing tests (the sha pin first).
- [ ] Task 2: `bench.py`: `write_baseline` relpath/merge, and `run_triage_bench` with the staged-seed
  fallback.
- [ ] Task 3: `cli.py`: `bench triage`, and `bench packet --out`.
- [ ] Task 3b (R229): `cli.py`: `_triage_config(root)`, used by `triage` and `curate`, with the
  requirement-6 tests (failing first).
- [ ] Task 4: generate and commit `benchmarks/baseline-v0.2.0.json` (requirement 4), recording the
  commands and machine in the report.
- [ ] Task 5: the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** modify `benchmarks/baseline-v0.1.0.json`.
- **DO NOT** approve, promote or write anything in the instance passed as `--root`. All seeding
  happens in a throwaway copy.
- **DO NOT** run the cross-encoder in any test or in the committed baseline. That number is T3's.
- **DO NOT** bump `hakf.__version__`, the pyproject version or `uv.lock`.
- **DO NOT** change `Curator`, `StageBTriageEngine` or any threshold value. R229 is CLI wiring
  only.

## Proof contract

- [ ] `baseline-v0.1.0.json` sha256 is unchanged (test).
- [ ] `benchmarks/baseline-v0.2.0.json` is committed with `packet_ms`, `stage_a_chunk_ms` and
  `triage` (`scorer: mock`, `nodes > 0`).
- [ ] The staged-seed fallback leaves the instance byte-identical.
- [ ] R229: `hakf curate` and `hakf triage` both build Stage B from `config/triage.yaml` through
  `_triage_config` (tests), so a T\* applied at T5 reaches curate.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.2.0/SPEC.md` §5.0 R224
- `src/hakf/bench.py`, `src/hakf/cli.py:436-456`, `src/hakf/curate/curator.py:212`,
  `src/hakf/curate/bootstrap.py`

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 5 (the mock CLI default, the cross-encoder built from config, and `load_triage_config`'s
  per-model resolution).
- Slice 7 runs before it (mission order) and edits the same `Curator(...)` line; see requirement 6.
- Slice 9 depends on it (the live triage bench calls `run_triage_bench`).
