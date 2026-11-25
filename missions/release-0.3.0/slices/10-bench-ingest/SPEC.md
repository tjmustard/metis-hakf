---
id: OPR.0.3.0.10
slice: 10-bench-ingest
mission: release-0.3.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Add hakf bench packet --under-ingest with a defined second-process load and ABAB idle/load blocks, an explicit --baseline-for stamp with the measured hakf_version, relative --out against the working directory, and commit benchmarks/baseline-v0.3.0.json."
depends_on: [OPR.0.3.0.3, OPR.0.3.0.8]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: hakf_surface
parent: null
hacf_touches: [src/hakf/bench.py, src/hakf/cli.py, tests/unit/test_bench.py, benchmarks/baseline-v0.3.0.json, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [env, "UV_OFFLINE=1", "UV_PROJECT_ENVIRONMENT=.venv-extras", uv, run, "--frozen", "--extra", slack, "--extra", github, pytest, "-q", "-m", extras], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Packet bench under ingestion load, honest baseline stamp

## Intent

Add `hakf bench packet --under-ingest`, which times packet assembly in alternating idle and load
blocks while a second process ingests, curates and stages (and, on its own temp instance, promotes),
recording both distributions and their p95 ratio; make the `baseline_for` stamp an explicit flag with
the measured package version beside it; resolve a relative `--out` against the working directory; and
commit `benchmarks/baseline-v0.3.0.json`.

Context the builder needs:
- **Authority:** TJ, v0.3.0 Q6 A ("a paired p95 test on TJ's machine in one session; the v0.2.0
  baseline is recorded for reference"). Mission `SPEC.md` §5.0 R311, R312, R333, R334; US-318, US-319.
- **Ledger:** `hakf_surface` (`src/hakf/bench.py`, `src/hakf/cli.py`, `tests/unit/test_bench.py`),
  `hakf_golden_slice` (`benchmarks/baseline-v0.3.0.json`).
- **Replan R340 (`HACF-Replan-Of: OPR.0.3.0.5`):** `_staged_seed_nodes` (`bench.py:125-128`)
  copytrees the whole instance root, so the copy carries `queue/state/instance_hmac.key` (found by the
  slice 05 builder, mission NOTES.md). Requirement 7 fixes it.
- **Code facts:** `bench_packet` (`cli.py:533-556`): with a non-default `--out` it hard-codes
  `baseline_for: "v0.2.0"` and `write_baseline(root, record, out)` joins `out` under `root`
  (`bench.py:203`). `hakf.__version__` reads `0.1.0` at `22c3b71` and is **not** bumped in this
  mission (R311).

## 1. The Confidence Mandate

**Score: 9/10.** The measurement is defined in R333 and the load runs through fixtures. Held back:
cross-process timing noise on the build machine; overnight the bench only records (no gate), and the
gate is TJ's at L3.

## Mini-requirements

1. **Stamp (R311):** `bench packet --baseline-for <vX.Y.Z>` (default `"v" + hakf.__version__`), used
   whenever `--out` is given, replacing the hard-coded `"v0.2.0"`; every new record also carries
   `hakf_version` (the package version that measured it). Without `--out`, behaviour is unchanged.
2. **`--out` (R334):** a relative `--out` resolves against the current working directory; an absolute
   one is used as is. Help text says so.
3. **`--under-ingest` (R333):**
   - The load runs in a second process (`multiprocessing`, spawn) with its own clock.
   - `--load fixture` (default): a temp instance seeded from the golden example; per loop it writes
     fresh synthetic sources (loop counter in the text), ingests them through `FixtureTransport` and
     `local_fs`, curates with the mock scorer and judges, stages a bundle, and promotes every 5th
     loop.
   - `--load instance`: per loop it runs the same code as `hakf ingest` over the configured
     connectors against `--root`, curates and stages; it never promotes.
   - Measurement: ABAB blocks (`--blocks 4` idle and 4 load, alternating), `--warmup 20` and
     `--per-block 200` packets per block; the load process is paused (an event) during idle blocks.
   - Record: `{idle: {p50, p95, samples_ms}, ingest: {p50, p95, samples_ms}, ratio_p95, blocks,
     warmup, per_block, load, gate: "p95_ingest <= 1.10 * p95_idle", gate_met, reference_baseline:
     <v0.2.0 packet p95 or null>}`. Overnight it records; it never fails on the gate.
4. **Baseline file:** `benchmarks/baseline-v0.3.0.json` measured against `examples/reaction-screening`
   with `--out benchmarks/baseline-v0.3.0.json --baseline-for v0.3.0`, including an `under_ingest`
   section from a fixture-load run.
5. **Pins (R312):** a test pins the sha256 of `baseline-v0.1.0.json`; `baseline-v0.2.0.json` is not
   pinned but must be unchanged in this slice's diff.
6. **Tests:** `--baseline-for` and `hakf_version`; relative and absolute `--out`; a short
   `--under-ingest` run (`--blocks 1 --warmup 1 --per-block 5`) with the fixture load writes every
   field; the load process exits when the bench ends (no orphan).
7. **Instance copies exclude `queue/state/` (R340):** one helper `copy_instance(src, dst)` in
   `bench.py` copies an instance root with `shutil.ignore_patterns`-style exclusion of the whole
   `queue/state/` directory (the HMAC key, `connector_state.sqlite` and its `-wal`/`-shm`); every
   instance copy in `bench.py` uses it (`_staged_seed_nodes` and the `--load fixture` temp instance).
   Excluding only the key would make the copied quarantine rows trip `MissingInstanceKey` (R338), and
   the copies need no connector state (the seed copy only bootstraps; the fixture instance starts
   fresh). **Tests:** an instance with a key file, a state DB and a quarantine row: the copy holds no
   `queue/state/` and no file whose bytes contain the key, the bench still runs, and the source
   instance is unchanged; a grep test that `shutil.copytree(` on an instance root appears in `src/`
   only inside `copy_instance` (the store's snapshot copies under `graph/` are allowed and named).

## 3. Implementation Plan (Task List)

- [x] Task 1: failing tests for requirements 1-2; implement.
- [x] Task 2: failing tests for the under-ingest record shape; implement the load process and ABAB.
- [x] Task 2b (R340): failing copy tests, then `copy_instance` and its call sites.
- [x] Task 3: generate and commit `baseline-v0.3.0.json`; the pins. Run the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** edit `benchmarks/baseline-v0.1.0.json` or `baseline-v0.2.0.json`.
- **DO NOT** bump `hakf.__version__` or `pyproject.toml`'s version (R311).
- **DO NOT** promote on a `--load instance` run.
- **DO NOT** open a socket; the fixture load uses `FixtureTransport`.
- **DO NOT** copy an instance's `queue/state/` (the HMAC key) anywhere (R340).
- **DO NOT** fail the bench on the p95 gate overnight.

## Proof contract

- [x] `baseline_for` comes from the flag and `hakf_version` is recorded (tests).
- [x] Relative `--out` resolves against the working directory (test); CHANGELOG note left to slice 12.
- [x] `--under-ingest` writes both distributions and the ratio with ABAB blocks (test).
- [x] `benchmarks/baseline-v0.3.0.json` is committed with `baseline_for: "v0.3.0"`.
- [x] `git diff --exit-code 22c3b71 -- benchmarks/baseline-v0.1.0.json benchmarks/baseline-v0.2.0.json`
  is clean.
- [x] No instance copy contains `queue/state/` or the key's bytes (R340 tests).
- [x] The oracle exits 0.

## Source material

- `missions/release-0.3.0/SPEC.md` §5.0 R311, R312, R333, R334; US-318, US-319
- `src/hakf/cli.py:533-556`, `src/hakf/bench.py:38-215`

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 3 (`FixtureTransport`) and slice 8 (`hakf ingest`'s connector builder). Slice 11 records the
  L3 output.
