# Changelog

All notable changes to this project are recorded here, following [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [Unreleased]

## [0.2.0] - 2026-11-27

Version 0.2.0 is set in `pyproject.toml`, `src/hakf/__init__.py` and `uv.lock`. Mission `release-0.2.0` (OPR.0.2.0).

**Added**
- **Protocol freeze (slice 01):** `tests/unit/test_protocols_frozen.py` pins every protocol frozen at v0.1.0 against `tests/unit/protocols_v0.1.0.json`.
- **`hakf discard` (slice 03):** a human-only verb that records a staged bundle as discarded in `queue/bundles/discarded.jsonl`. A bundle carrying demotions is refused.
- **Per-model NLI config (slice 05):** `config/triage.yaml` holds `temperature`, `label_order` and `revision` per model under `nli.models`, plus `nli.batch_size` and `nli.max_length`. The cross-encoder adapter loads with `token=False`, `local_files_only` and no remote code.
- **`hakf calibrate nli` (slice 06):** fits a temperature per NLI model on NYU-format dev files, reports ECE and a label-order check, and proposes a config patch. It never writes config.
- **Judge metering and budget (slice 07):** `config/prices.yaml`, token and USD metering from provider usage, and a process-wide budget meter that charges every started call. The cap is `HAKF_LIVE_MAX_USD`, else `config/judges.yaml: budget_usd`, else 5.0 (TJ, Q6 A).
- **`hakf bench triage` (slice 08):** times Stage B per claim and merges the result into `benchmarks/baseline-v0.2.0.json`. `hakf bench packet` takes `--out`; the v0.1.0 baseline is unchanged.
- **Live harness (slice 09):** a shadow-mode golden rerun, route diff, pre-spend preflight, the `live_offline` marker, git-ignored `tests/candidate_outputs/`, and a secret scan. The live tests are `tests/live/test_calibration_live.py`, `tests/live/test_bench_triage_live.py` and `tests/live/test_golden_live.py`.
- **Preflight route check (slice 10):** `check_dspy` probes that dspy routes `anthropic/` natively. No lock change was needed (R232); the `[judge]` floor is now `dspy>=3.5.0`.
- **Docs (slice 11):** the "Live run (TJ only)" runbook (T0-T5), the CLI reference for the new verbs, and `tests/unit/test_readme.py`, which checks the README authority list against the Canon.

**Changed**
- **CLI default scorer is `mock` (slice 05; TJ, Q3 A).** `hakf triage`, `hakf curate` and `hakf bench triage` run offline by default. `--scorer cross-encoder` is opt-in.
- **`hakf curate` honours `config/triage.yaml` (slice 08)**, as `hakf triage` does.
- **Licence allowlist (slice 04):** the numpy and scipy entries carry per-version `bundled_runtime` notes for `libgfortran` and `libquadmath`, pinned by a licence-test case (TJ, Q4 A).
- **README:** the "Source authority" list is restored from `constitution.yaml: source_authority_precedence`, and the stale claim that the CLI scores with a cross-encoder by default is corrected.

**Fixed**
- **Flags that name nodes now block (slice 02, F1):** any flag with `node_refs` blocks its templates until resolved.
- **Templates need provenance (slice 02, F4):** `min_provenance_refs >= 1` is required on every template.
- **Carried-forward bundles are deduplicated (slice 03, F2)** under a curate sidecar lock, and an empty seed no longer locks an instance out (bootstrap refuses only when the graph holds a node).
- **Non-positive prices are refused before spend (R230):** a price at or below zero is no price, whatever `HAKF_ACCEPT_UNVERIFIED_PRICES` says, and `hakf validate` fails on it only when `config/judges.yaml` has `backend: dspy`.

**Protocols (H6):** no frozen protocol changed; see `tests/unit/test_protocols_frozen.py`.

**Live steps (TJ-run):** T4 live golden rerun (shadow mode, run `20261127T184118Z-d580c2`: 1 passed, $0.284436 of the $5 cap) and T5 triage, both recorded in `HAKF_Living_Master_Plan.md`. `calibrated.model_revision` is null in `config/triage.yaml`: the scorer reported no commit hash, and TJ accepted that at D1-D3.

**Known issues**
- With the real NLI scorer, a novel claim that shares no sentence with a retrieved node can route CONTRADICTION against it (an escalation at equal authority, a supersede candidate at higher authority) until the v0.5.0 routing work.
  All 59 divergences of T4 run `20261127T184118Z-d580c2` are `NOVEL_EXTENSION` -> `CONTRADICTION` in golden steps 11-12. Cause: `src/hakf/curate/triage.py:231`. Disposition `threshold-v0.5.0` (TJ).


## [0.1.0] - 2026-11-25

Tagged `v0.1.0` at 73fac65.

### Added
- **`hakf` package, v0.1.0 build**: the local, offline core engine of Metis (HAKF). It covers the core models and id grammar, Canon and templates, the hypergraph compiler, the git-markdown snapshot store, Stage A dedup and the local filesystem connector, Stage B triage, judges and gates, the trust gate, the curator, the day-0 bootstrap, cited context packets, the `hakf` CLI, and an MCP stdio adapter (`hakf serve`).
- **`rig/metis` seat specs**: the OpenRig rig, agent specs and seat contracts ship as package data under `src/hakf/_data/rig/metis/`.
- **Golden slice**: the synthetic reaction-screening example instance under `examples/reaction-screening/`, with end-to-end tests.
- **Licence guard**: `licenses/allowlist.toml` and an offline licence test that fails closed, with `scripts/licence_refresh.py` to propose new entries.

### Changed
- **Licence allowlist**: `MIT-0`, `CNRI-Python` and `BSL-1.0` are admitted as permissive licences, with allowlist entries pinned to exact locked versions.
- **Extensions retire their parent**: a new version that extends or supersedes a node sets `valid_to` on its parent, to the new version's `valid_from`. At most one version of a logical id is valid at any `as_of`.
- **Stage B `NOVEL_EXTENSION`**: a neutral route carries the aligned retrieved node as `matched_ref`, so the SOP's next version can be built.
- **MCP adapter**: built on `MCPServer` from the locked `mcp` 2.x, not the renamed `FastMCP`.
