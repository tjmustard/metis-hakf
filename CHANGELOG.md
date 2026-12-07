# Changelog

All notable changes to this project are recorded here, following [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [Unreleased]

### v0.3.3 (unreleased: built and audited, release parked)

Mission `release-0.3.3` (OPR.0.3.3). Range `322acce..4de378f`, 23 commits. Version 0.3.2 stays in `pyproject.toml`, `src/hakf/__init__.py` and `uv.lock`; the bump waits for the release commit after TJ lifts the hold.

**Added**
- **Tier B NLI eval (slices 01-03):** `evals/nli_eval.py` routes the chemistry NLI pairs, MNLI and SNLI dev, and the `MUT-NUM` and `MUT-TEMP` mutations through `StageBTriageEngine`, for two models (`base` and `large`). It reports every `nli` leaf with n, misses and a Wilson 95 % interval, both premise forms, calibration integrity and label-order checks, and CPU latency shapes. The live test is `tests/live/test_nli_eval_live.py`. No `src/` change (ADR-0023).

**Changed**
- **Replan 1 (R33-23, R33-24, slice 02):** the prescore round bound is `2 + c_max`, so an item with several veto-band candidates does not raise `driver_not_converged` on a correct run. The release gates count only the mission's own commits, so the v0.3.2 merges do not trip them. ADR-0030 decision 2 is amended to match (PROPOSED).
- **Replan 2 (R33-25, slice 04):** `test_purge_tty` counts descriptors through `/dev/fd`, so the fd-leak check runs on macOS as well as Linux. Test-only.

**TJ-run, recorded:**
- **R1 (run, offline, rc 0 at `7221878`):** base (gating) contradiction recall 0.9167 against a 0.96 bound, SKIP yield 0.7895; large SKIP yield 0.7368 against 0.75. Latency was not measured (host busy).
- **R2 (decisions, 12-05):** D1 enforce five measures at today's bounds, with contradiction recall measure-only at 0.90; D2 the whole-node premise form gates; D3 no p95 bound yet; D4 hold out half of the 116 chemistry pairs; D5 no temperature patch; D6 large `--ram-mb` 4096. Each is recorded in the master plan's Change Log with its row id.

**Not released:** the v0.3.3 tag waits on TJ lifting the hold, then the quiet-host time gate and his release go.

**Lore:** STORY-0019 and STORY-0020 (replans 1 and 2) are PROPOSED. Nothing is approved.

## [0.3.2] - 2026-12-04

Version 0.3.2 is set in `pyproject.toml`, `src/hakf/__init__.py` and `uv.lock`. Mission `release-0.3.2` (OPR.0.3.2). Range `d8ae0d6..860c735`, 22 commits.

**Added**
- **Adversarial mutator (slice 03):** `evals/mutator.py` generates six operators over the `chem-cat-opt-v1` gold graph, with labels computed in code and a seeded self-test. `MutationSample` is in `evals/schemas.py`, and both NOTICE files mark the changes.
- **Mutation routing (slice 04):** every model-free mutation case (MUT-NUM, MUT-TEMP, MUT-ACL, MUT-CANON, and the deterministic layer of MUT-PROV), 119 in all, runs through the product pipeline with mocks and reaches its computed label.
- **Judge cassettes (slices 05, 06):** `CassetteJudge` (in `evals/cassette.py`) records and replays judge verdicts. Replay is the default and fails closed; a write that holds a host path or a secret is refused. The golden shadow replay is 30 judge calls over 24 distinct cassettes. The TJ-run record test (`tests/live/test_record_cassettes.py`), the offline replay test and the README runbook (R0-R2) are in place. No seat ran the record test: TJ recorded the cassettes (R1) and promoted them (R2), see TJ-run below.
- **Offline time gate (slice 02):** `evals.time_gate` (`uv run python -m evals.time_gate`) enforces Tier A-fast at most 15 s and Tier A at most 120 s, with exit codes 0, 10 (breach), 11 (unknown: host busy) and 12 (bad thresholds), and pytest's own exit passed through.

**Changed**
- **Load-sensitive tests (slice 01):** `test_surface` uses named ready and exit budgets, `test_scanner` bounds CPU time rather than wall time at the same 0.5 s, and `test_context_packets` checks defaults against a named constant. Test files only.
- **Scoped exception to ADR-0023 (slice 07, replan 53a4294, `HACF-Replan-Of: OPR.0.3.2.4`).** TJ's words, from advisor row `qitem-20261126195134-c24c136be114e911`:
  > "Scoped exception in v0.3.2 (Recommended) = A. This is TJ's one-time exception to ADR-0023 / RT31-07. One replanned slice changes ONLY `src/hakf/curate/synth.py` `_kinetic`, keeping the section body and appending or updating the Owner/Authority lines, plus its unit tests. It runs through the full red team (light) → resolve → execute → audit. The 2 strict xfails become regression tests, and it is fixed before the v0.3.2 tag."

  > "Yes, include it (Recommended). Add the one-line `watch_slack` signal-handler fix (src/hakf/cli.py:652, set a flag that the poll loop sees) to the same slice, with its own test."

  > "The exception covers only those two src/ changes. ADR-0023 stays CANON otherwise. Record the exception and TJ's words in the slice and in the release notes."

  - **D32-0401:** synthesis dropped the Kinetic Projection body on a new version. `_kinetic` in `src/hakf/curate/synth.py` now keeps a non-blank body and only updates, restores or appends the Owner and Authority lines. The two strict xfails are regression tests.
  - **D32-0402:** the `watch_slack` signal handler called `Event.set`, which can deadlock on the lock `wait()` holds. It now sets a plain flag on `_WatchStop` in `src/hakf/cli.py`, which the poll loop sees.
  - **Only these two files changed under the exception.** No other slice changed `src/`. The slice 07 scope check (`394f29c`) confirms it.
  - **ADR-0028 is CANON** (approved by TJ; `hyper_lore.py list` on this tree). ADR-0023 stays CANON and is not edited.

**TJ-run, passed (2026-12-04):**
- **R0:** the v0.2.0 T0 prices are in `config/prices.yaml`, non-zero for all three models.
- **R1 (record):** run `20261204T191236Z-69ab70`, 24 of 24 cassettes, $0.212351 spent against a $1 cap.
- **R2 (promote):** committed at `aba9fd2` (24 cassettes and `MANIFEST.json`). `HAKF_CASSETTE_STRICT=1` replay: `test_promoted_cassettes_replay_offline` PASSED, on `aba9fd2` and on `bb88727`.
- **Time gate:** `evals.time_gate` exit 0 on a quiet host, on `bb88727`: Tier A median 114.64 s (limit 120 s), Tier A-fast 3.26 s (limit 15 s).
- **Tags:** v0.2.0, v0.3.0 and v0.3.1 are tagged in that order; v0.3.1 was pushed 2026-12-04.

**Lore:** on this tree, STORY-0018 and ADR-0029 read PROPOSED (the D30-0001 purge confirmation, carried on this branch from v0.3.0). All other nodes are CANON. Twenty-three CANON nodes are flagged stale: ADR-0009 to ADR-0027 (19 nodes) and STORY-0006 to STORY-0009 (4 nodes).

## [0.3.1] - 2026-12-04

Version 0.3.1 is set in `pyproject.toml`, `src/hakf/__init__.py` and `uv.lock`. Mission `release-0.3.1` (OPR.0.3.1). No `src/` change (R31-07).

**Added**
- **Evals skeleton (slice 01):** the top-level `evals/` package: versioned pydantic schemas, a thresholds loader that rejects missing, unknown or mistyped leaf names, and a report writer.
- **Corpus guard (slice 02):** `licenses/doi_denylist.toml` (both CC BY-NC-ND items) and `licenses/corpus_sources.toml` (the ten CC BY DOIs), with `tests/unit/test_corpus_guard.py`. It fails on a denylisted or unlisted DOI under `examples/` or `evals/`, on any PDF, and on Terray content.
- **Corpus sources (slice 03):** the DOI landing-page check, the paper-fact sources, `ATTRIBUTION.md` and `NOTICE`. One landing page was verified (Nature); nine publisher pages refused automated access (403 challenge), and TJ hand-checked all nine on 2026-12-04.
- **`chem-cat-opt-v1` corpus (slice 04):** a synthetic instance with five connector roots, synthetic governance and restricted sources, and a 20-node, 16-edge gold graph that keeps chemistry (Context-only nodes citing papers) apart from governance (kinetic nodes citing policy). `evals/corpus.py` publishes the gold graph.
- **NLI calibration pairs (slice 05):** 116 grounded rows with a fixture `NOTICE`. The seed labels map to `entailment`, `contradiction` and `neutral`.
- **Golden 8 (slice 06):** eight offline end-to-end tests on `chem-cat-opt-v1` in `tests/integration/test_e2e_golden_8.py` (G1-G8), including 32-reader snapshot isolation and a transitive inter-edge ACL leak check.
- **Test tiers and timing baseline (slice 07):** README "Test tiers" names Tier A, Tier A-fast, Tier B and Tier C over the existing markers and paths. `evals/time_offline.py` (standard library only) measures Tier A and Tier A-fast. Nothing is enforced yet.

**Changed**
- **G6 hang detection (slice 08, replan R31-34):** the 32-reader test no longer bounds total run time with `join(timeout=30)`. It fails only when no stage has completed for 120 s, and a failing thread aborts the barrier. The assertions are unchanged. The audit ran it 10 of 10 under all-core contention on the final code.

**TJ-run, passed (2026-12-04):**
- **T1 (licence records):** TJ approved the ten entries in `licenses/corpus_sources.toml` and `examples/chem-cat-opt-v1/ATTRIBUTION.md`; all ten read `checked_by = tj-reviewed`.
- **T2 (hand check of the refused pages):** all nine refused publisher pages were confirmed CC BY (CC BY 4.0, Gee CC BY 3.0 Unported), with title, first author and published version matching; they are `status = tj-verified`. Xu stays `verified`. **10/10 CC BY.**
- **T3 (timing baselines):** approved with Tier A ≤ 120 s and Tier A-fast ≤ 15 s (slice 07 medians: 91.26 s and 3.31 s).

**Lore:** on this tree, ADR-0001 to ADR-0024 and STORY-0001 to STORY-0016 (40 nodes) read PROPOSED. TJ approved all of them to CANON on the v0.3.2 line (`0fc9ac8`, 2026-11-26), which is in that branch's history.

## [0.3.0] - 2026-11-27

Version 0.3.0 is set in `pyproject.toml`, `src/hakf/__init__.py` and `uv.lock`. Mission `release-0.3.0` (OPR.0.3.0).

**Added**
- **Connectors config (slice 01):** an optional `domain` per root, repository and channel (one lowercase slug; unset keeps every id as it was), and `github:` and `slack:` sections in `config/connectors.yaml` whose `token_env` / `app_token_env` hold environment variable **names**. `acl_scopes` is required on every live entry.
- **Secret scanner and quarantine (slice 02):** a pure, bounded pattern table (`SCANNER_VERSION` 1). A chunk that matches is never stored; Stage A records keyed hashes, the pattern id and the scanner version, and raises one content-free `secret_quarantined` flag per source. The hashes are HMAC-SHA256 under `queue/state/instance_hmac.key`, which is never copied and is git-ignored only under this repository's `.gitignore` (`hakf init` writes none). There is no allow verb: re-admission is a scanner-table change with a `SCANNER_VERSION` bump.
- **Connector transport (slice 03):** an HTTP transport that adds the credential itself, environment-only tokens wrapped so they never print, backoff with a 300 s `Retry-After` cap, and errors that carry ids only.
- **`[slack]` and `[github]` extras (slice 04):** `slack-sdk` (MIT) and `gidgethub` (Apache-2.0), added to `uv.lock` additions-only, with the `extras` pytest marker and a separate `.venv-extras/` run. The new allowlist entries are marked `pending TJ review`.
- **GitHub connectors (slice 05):** `github_git` (a local clone through a locked-down `git` child process) and `github_api` (issues, pull requests and both kinds of comments through `gidgethub.sansio`). GitHub comment deletions are not tombstoned (the API has no deletion feed).
- **Slack connector (slice 06):** Socket Mode push into a durable `slack_inbox`, a worker, a polling backfill over `lag_window_hours`, edits as new chunks, and tombstones and flags for deletions (inferred ones capped by `max_inferred_deletions`). In polling-only operation a new reply on a thread older than the lag window is missed (R313).
- **`.srt` transcripts (slice 07):** an in-house SRT chunker, and `.srt` in the local file connector's default include.
- **Ingest surface (slice 08):** `hakf ingest [--connector <id>]`, `hakf watch slack`, `hakf quarantine list [--json]` and `hakf scan-secrets` (exit 3 on a match).
- **`hakf purge node|source` (slices 09, 13):** a human-only, journalled, resumable erasure. A dry-run plan with a sha, `--apply --plan-sha`, a confirmation read from `/dev/tty` with the first 12 hex characters typed back, no bypass flag, and a refusal inside an agent harness. A purge scrubs old trust-ledger reasons it cannot attribute to a retained revision and discloses the count as `ledger_rows_unattributable`. Trust counters and HITL/HOTL state are unchanged, and one advisory `purge_affected_template` flag is raised per affected template. `hakf compile` takes the store lock and refuses while a purge is pending. HAKF cannot reach copies outside the instance root.
- **`hakf bench packet --under-ingest` (slice 10):** packet timings in alternating idle and ingest-load blocks (`--load fixture|instance`, `--blocks`, `--warmup`, `--per-block`), with the gate `p95_ingest <= 1.10 * p95_idle` and the v0.2.0 p95 as a reference. `--baseline-for` stamps the version written with `--out`, and the record carries `hakf_version`. `benchmarks/baseline-v0.3.0.json` is committed.
- **Live connector harness (slice 11):** `tests/live/test_slack_live.py` and `tests/live/test_github_live.py` for TJ's L1 and L2, with outputs in `tests/candidate_outputs/v0.3.0/<run_id>/`, an instance-outside-the-repository guard, named failures instead of skips, and a post-run scan over the configured token names and the instance key.
- **Docs (slice 12):** the README sections for connectors, the L0 Slack and GitHub setup, the scanner, purge and its limits, and the L0-L4 runbook; `tests/unit/test_readme.py` now also runs the scanner over `README.md` and `CHANGELOG.md`.

**Changed**
- **`hakf bench packet --out` is resolved against the working directory (R334).** A relative path used to be joined to the instance root; it now lands in the directory you run the command from, and an absolute path is used as is. Scripts that passed a relative `--out` and expected it under the root must pass an absolute path, or run from the root.
- **`hakf triage` and `hakf curate` run every configured connector.** With `github` or `slack` configured and a token exported, they use the network. `github_api` is skipped with a one-line note when the `[github]` extra or its token variable is missing; Slack polling is skipped only when the bot token variable is unset.

**Protocols (H6):** no frozen protocol changed; see `tests/unit/test_protocols_frozen.py`.

**Fixed before the tag**
- **D30-0001: `hakf purge --apply` could not confirm on a real terminal.** `tty_confirm` opened `/dev/tty` in text `r+` mode, which needs a seekable stream, so every real terminal was refused. TJ found it in his manual purge test. Fixed in slice 14 (replan R345, `OPR.0.3.0.14`, 29a9af7, audited f3bee09): `/dev/tty` is opened with `os.open(O_RDWR | O_NOCTTY)`, and the gate is tested on a real pseudo-terminal. TJ's purge re-run on a fresh scratch copy at f3bee09 passed (`purge 8f2316706bfe30bc done: revision 0 -> 1`; the four limit lines printed; the optional wrong-answer refusal not run).

**Live steps (TJ-run, see the README runbook)**
- **L0-L4 results (TJ):** L1 live Slack, run `20261127T193409Z-ce0404`, 1 passed. L2 live GitHub, run `20261127T193554Z-960f8e`, 2 passed. L3 ingest-load benchmark, `gate_met` true, ratio p95 0.9953 (bench in the L1 run directory; baseline not promoted). L4 review: `scan-secrets` exit 0 (39 locations), quarantine empty, provenance resolves (Slack ts and commit `6f74597`).

**Lore:** on this tag, ADR-0009 to ADR-0019 and STORY-0006 to STORY-0014 read PROPOSED. TJ approved them to CANON on the v0.3.2 line (0fc9ac8), and they reach main with v0.3.2. STORY-0018 and ADR-0029 (the slice 14 replan and its real-pty decision) are PROPOSED on the v0.3.2 line too.

The `pending TJ review` allowlist entries are reviewed before the v0.8.0 release candidate.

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
