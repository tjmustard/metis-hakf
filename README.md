<div align="center">
    <img src="./media/icons/web/icon-256.webp" alt="Metis logo" width="200" height="200"/>
    <h1>Metis</h1>
    <h3><em>HAKF, the Hypergraph Agentic Knowledge Framework: a knowledge factory whose claims are gated before agents act on them.</em></h3>
</div>

<p align=center><img src=./media/banner/banner-1024x573.webp alt='Metis banner' width=100%/></p>

<p align="center">
    <strong>Metis is a domain-agnostic knowledge factory, the sibling of the Hypergraph Agentic Coding Framework (HACF). It keeps what is true and what to do as one dual-projection hypergraph, in three tiers. Incoming material passes through deterministic dedup, hybrid retrieval with NLI triage, invariant-first judges and a human gate before it reaches the graph. Agents then read a single cited, token-budgeted context packet. v0.1.0 is built and runs offline, v0.2.0 adds real-model scorers and live judges behind the same frozen protocols, and v0.3.0 adds GitHub and Slack connectors, a secret scanner and `hakf purge`; see [Status & Roadmap](#-status--roadmap) and [Install and run](#-install-and-run).</strong>
</p>

<p align="center">
    <img src="https://img.shields.io/badge/release-v0.1.0-blue" alt="Release: v0.1.0"/>
    <a href="https://github.com/tjmustard/metis-hakf/stargazers"><img src="https://img.shields.io/github/stars/tjmustard/metis-hakf?style=social" alt="GitHub stars"/></a>
    <a href="https://github.com/tjmustard/metis-hakf/blob/main/LICENSE"><img src="https://img.shields.io/badge/licence-MIT-blue" alt="Licence: MIT"/></a>
</p>

---

## Table of Contents

- [🤔 What is Metis?](#-what-is-metis)
- [🧱 Core architecture](#-core-architecture)
- [🏛️ Source authority](#️-source-authority)
- [🧭 Status & Roadmap](#-status--roadmap)
- [📦 Install and run](#-install-and-run)
- [🧪 Running the tests](#-running-the-tests)
- [🚦 Test tiers](#-test-tiers)
- [🔬 Live run (TJ only)](#-live-run-tj-only)
- [🔌 Connectors (v0.3.0)](#-connectors-v030)
- [🛡️ Secret scanner and quarantine](#️-secret-scanner-and-quarantine)
- [🧹 Purge: erase content](#-purge-erase-content-hakf-purge)
- [🔬 Live run: v0.3.0 (TJ only)](#-live-run-v030-tj-only)
- [📼 Judge cassettes (v0.3.2)](#-judge-cassettes-v032)
- [📜 Licence & clean-room rules](#-licence--clean-room-rules)
- [🙏 Acknowledgements](#-acknowledgements)

## 🤔 What is Metis?

Fluent prose can carry a contradiction, a stale assumption or an unsourced claim, and an agent will
retrieve it and act on it. Knowledge has no compiler or unit test to catch that. HAKF (Metis) is
meant to be that check.

It stores knowledge in two projections of one hypergraph:

- the **Context Map**: what is true, since when, from where, and who may see it;
- the **Kinetic Map**: who decides, which steps run, and which template governs them.

Agents read both through a single call, `assemble_context_packet`. The packet is filtered by access
scopes, fits a token budget, cites every item, and flags any item that has not yet been human-approved.

Metis is standalone. It has no runtime dependency on OpenRig or HACF. OpenRig is one host it ships
seat specs for.

## 🧱 Core architecture

**Three tiers**

- **Tier 0, Canon:** human-ratified laws, closed enums and templates. Only a human can change it.
- **Tier 1, the curated graph:** written only through staging bundles, which are promoted atomically to
  an immutable snapshot (`graph_revision` N+1). Readers see only promoted snapshots.
- **Tier 2, append-only logs:** gap and patch flags, flag resolutions, notifications and connector
  cursors.

**Dual projections.** Every procedure (`kinetic_sop`) must carry both a Context Projection and a
Kinetic Projection. That was TJ's decision (Q4 B, with Q8 A).

**Verification gates.** Incoming material passes these gates in order:

1. **Stage A:** hash dedup per chunk.
2. **Stage B:** hybrid retrieval and NLI triage, with a bidirectional veto and a numeric-divergence
   check. The `hakf` CLI scores with the deterministic `mock` scorer by default (TJ, Q3 A), so it
   runs offline; `--scorer cross-encoder` is opt-in and needs the `[triage]` extra plus local weights.
3. **Synthesis:** a deterministic `NodeSynthesizer` turns the chunk into a node.
4. **Stage C, judges:** deterministic invariants first, then a pluggable judge ensemble. A judge cannot
   override `template_complete` or `provenance_grounded`. **Parent-vs-Candidate** fails a candidate
   whenever an invariant that holds on the parent no longer holds on the candidate.
5. **Supersession:** source authority decides. Supersession is non-destructive: the superseded version
   gets a `valid_to`, and equal-authority conflicts go to a human.

**HITL → HOTL.** Each template earns unattended promotion on its own schedule. Promotion happens at
its `min_consecutive_passes` (15, 20 or 25) with no unresolved flags, and a human edit, a
contradiction, an ESCALATE or a REJECT demotes it again. A HITL bundle waits for a human `approve`.
A HOTL bundle is promoted by the curator and leaves a notification.

## 🏛️ Source authority

When two sources disagree, the source with the higher authority wins. The precedence is Tier 0 Canon,
in `src/hakf/_data/canon/constitution.yaml` under `source_authority_precedence`; that file is the
source of truth, and `hakf.core.canon.authority()` reads it. Highest first:

1. `canon` (5)
2. `decision_record` (4)
3. `github` (3)
4. `transcript` (2)
5. `doc` (2)
6. `slack` (1)

A higher-authority update supersedes a lower-authority node non-destructively: the old version gets a
`valid_to` and a `supersedes` hyperedge. `transcript` and `doc` share a rank, and an equal-authority
contradiction goes to a human (`ESCALATE_TO_HUMAN`) instead of merging automatically. An instance may
carry its own `canon/constitution.yaml`, which `authority()` reads when given the instance root.

## 🧭 Status & Roadmap

**v0.3.3 built and audited, unreleased; the project is on hold (TJ, 12-05).** (mission [`release-0.3.3`](missions/release-0.3.3/SPEC.md), OPR.0.3.3). It adds the Tier B NLI eval, `evals/nli_eval.py`, run offline on two models. TJ's R1 and R2 are recorded in the master plan's Change Log. The tag waits on TJ lifting the hold, then on the quiet-host time gate and his release go.

**v0.3.2 released.** (mission [`release-0.3.2`](missions/release-0.3.2/SPEC.md), OPR.0.3.2). It adds the seeded adversarial mutator, judge cassettes (replay by default, [Judge cassettes](#-judge-cassettes-v032)), the offline time gate (`evals.time_gate`) and a scoped exception to ADR-0023 for two `src/` defects. TJ recorded and promoted the cassettes (R1, R2) and passed the quiet-host time gate on 2026-12-04; tagged `v0.3.2` and pushed.

**v0.3.1 released.** (mission [`release-0.3.1`](missions/release-0.3.1/SPEC.md), OPR.0.3.1). It adds the test tiers (see [Test tiers](#-test-tiers)), the `evals/` skeleton, the `chem-cat-opt-v1` corpus and Golden 8. TJ passed T1-T3 on 2026-12-04 (10/10 corpus licences CC BY); tagged `v0.3.1` and pushed.

**v0.3.0 released.** (mission [`release-0.3.0`](missions/release-0.3.0/SPEC.md), OPR.0.3.0). It adds GitHub and Slack connectors, a secret scanner with quarantine, the human-only `hakf purge`, an ingest-load benchmark and the L0-L4 live runbook ([Live run: v0.3.0](#-live-run-v030-tj-only)). L0-L4 results are in the CHANGELOG; tagged `v0.3.0` and pushed.

**v0.2.0 released.** The v0.1.0 core below is unchanged; its protocols are
frozen and pinned by `tests/unit/test_protocols_frozen.py`. v0.2.0
([mission `release-0.2.0`](missions/release-0.2.0/SPEC.md), OPR.0.2.0) adds per-model NLI config, a
calibration harness, metered and capped judge spend, a triage benchmark and a shadow-mode live harness. The offline suite passes (615 passed, 10 skipped, at the v0.2.0 release commit).
The TJ-run live steps T0-T5 are recorded in [Live run (TJ only)](#-live-run-tj-only); one known issue is recorded there.

**v0.1.0:** all 17 slices of mission
[`release-0.1.0`](missions/release-0.1.0/SPEC.md) (OPR.0.1.0) are audited. At the v0.1.0 close, the
offline suite passed (443 passed, 4 skipped). Five mid-mission replans are recorded as PROPOSED stories
in `lore/STORIES/`. The living plan is [`HAKF_Living_Master_Plan.md`](HAKF_Living_Master_Plan.md).

| Release | Goal |
|---|---|
| **v0.1.0** | Local core engine and a golden vertical slice, offline. The slice is a synthetic reaction-screening fidelity escalation. Judges are mocks; the NLI scorer was a cross-encoder by default, and `mock` became the default in v0.2.0. Built. |
| **v0.2.0** | Real NLI models and live judges, calibrated. Built; the tag waits on the TJ-run live steps T0-T5. |
| **v0.3.0** | Live engineering loop: GitHub and Slack connectors, data erasure (`hakf purge`) and a secret scanner. Released; L0-L4 run by TJ, the purge confirmation fixed on a real terminal (D30-0001) before the tag. |
| **v0.4.0** | Documents and drives, an external instance root, and authenticated scopes. |
| **v0.5.0** | Domain proving ground, with a first recurring workflow run in HOTL. |
| **v0.6.0** | Embedded store: LadybugDB, with an SQLite fallback if LadybugDB is unhealthy. |
| **v0.7.0** | Hardening: security review, signed ratification records, network MCP. |
| **v0.8.0** | Release candidate: documentation and the API freeze. |
| **v1.0.0** | The stated, testable bar. It requires the offline suite and the golden slice to pass, a real HOTL workflow with zero rollback regressions, and the store contract suite to pass. |
| **v1.1.0+** | PostgreSQL with pgvector and multi-writer concurrency. Deliberately after v1.0.0. |

## 📦 Install and run

Requires Python 3.10 or later and [uv](https://docs.astral.sh/uv/). Dependencies come from the lock:

```bash
uv sync                      # core dependencies, from uv.lock
uv run hakf --help           # the CLI: version, init, bootstrap, validate, compile, triage, curate, judge, approve, discard, status, serve, ratify, bench, calibrate, flag, ingest, watch, quarantine, scan-secrets, purge
```

Optional extras:

| Extra | Adds | Needed for |
|---|---|---|
| `triage` | `sentence-transformers`, `torch` (CPU wheels) | `--scorer cross-encoder`, `hakf calibrate nli`, and the live T3/T4 runs |
| `judge` | `dspy` (`>=3.5.0`) | a DSPy judge backend (`backend: dspy`); the default backend is mock. dspy routes `anthropic/` natively, so no provider package is added |
| `connectors` | `watchfiles` | watching the local file connector for changes |
| `slack` | `slack-sdk` (MIT) | the Slack connector and `hakf watch slack` (Socket Mode push) |
| `github` | `gidgethub` (Apache-2.0) | the `github_api` connector |
| `mcp` | `mcp` | `hakf serve`, the seven tools over MCP stdio |
| `hnx` | `hypernetx` | the optional HyperNetX store (see the GPL notice below for `igraph`) |

The instance is a directory of its own, passed with `--root` or `HAKF_ROOT`. The repository ships a
synthetic example instance, so the read-only commands run from a checkout:

```bash
uv run hakf validate --root examples/reaction-screening
uv run hakf status --root examples/reaction-screening
```

> **Note:** `hakf triage`, `hakf curate` and `hakf bench triage` default to `--scorer mock`, which runs
> offline with no extra. `--scorer cross-encoder` is opt-in: it needs the `triage` extra and model
> weights already on disk, and it never downloads.

### CLI reference (v0.3.0 additions)

| Command | What it does |
|---|---|
| `hakf ingest [--connector <id>] [--root R]` | Runs every configured connector (or one) and prints `<id>: new= quarantined= tombstoned=` counts, never text. |
| `hakf watch slack [--root R]` | Holds the Slack Socket Mode connection open until SIGINT or SIGTERM. Exit 2 missing extra, config or token variable; 1 another watcher is running. |
| `hakf quarantine list [--json]` | Counts chunks the secret scanner withheld, by connector and pattern id. |
| `hakf scan-secrets [--root R]` | Scans the instance for secrets and prints locations, pattern ids and counts. Exit 0 clean, 3 on a match. |
| `hakf purge node\|source <id> [--target-file F] [--apply --plan-sha S] [--reason T]` | Human-only erasure: plan first, then apply. See [Purge](#-purge-erase-content-hakf-purge). |
| `hakf bench packet --under-ingest [--load fixture\|instance] [--blocks N] [--warmup N] [--per-block N] [--baseline-for V]` | Also times packets in idle and ingest-load blocks. `--out` is now resolved against the working directory. |

`hakf triage` and `hakf curate` run every configured connector, so with `github` or `slack` configured and a token exported they use the network.

### CLI reference (v0.2.0 additions)

| Command | What it does |
|---|---|
| `hakf calibrate nli --dev <file> [--dev <file>…] --model <id> --out <dir> [--root R]` | Fits a temperature `T*` for one model in `nli.models` from NYU-format JSONL dev files, and writes `report.json` and `report.md` to `--out` with a proposed config patch. It never writes config. Exit 0 ok; 2 bad input (unknown model, unreadable dev file, no usable rows); 3 the configured `label_order` looks wrong (no patch). |
| `hakf bench triage [--scorer S] [--iterations N] [--out P] [--root R]` | Times Stage B per claim and merges the result under `triage` in `benchmarks/baseline-v0.2.0.json` (or `--out`). Scorer defaults to `mock`. |
| `hakf bench packet [--iterations N] [--scopes S] [--out P] [--root R]` | Times packet assembly and Stage A. With no `--out` it writes `benchmarks/baseline-v0.1.0.json` under the root; with `--out` it writes that path instead (v0.3.0: a relative path is resolved against the working directory, not the root). |
| `hakf discard <bundle> --reason <text> [--root R]` | A human verb: records a staged bundle as discarded in `queue/bundles/discarded.jsonl`. A bundle with demotions is refused. |
| `hakf triage` / `hakf curate` `--scorer mock\|cross-encoder` | The default is `mock` (TJ, Q3 A). |

`hakf curate` and the cross-encoder read `config/triage.yaml`, which holds per-model `temperature`,
`label_order` and `revision` under `nli.models`. `config/prices.yaml` holds the judge model prices.

## 🧪 Running the tests

The suite runs offline. A socket guard blocks every internet connection, so a test that needs the
network fails instead of hiding a dependency on it:

```bash
UV_OFFLINE=1 uv run --frozen pytest
```

Tests marked `live` skip unless `HAKF_LIVE=1`. `python3 scripts/licence_refresh.py` (network
allowed) proposes allowlist entries for locked packages that have none; it never writes the
allowlist.

## 🚦 Test tiers

The tiers are names over the existing pytest markers and paths. The offline gate (below) enforces the
Tier A and Tier A-fast times; no test asserts a wall time.

| Tier | What runs | How |
|---|---|---|
| Tier A | The default offline suite | `UV_OFFLINE=1 uv run --frozen pytest` |
| Tier A-fast | The named paths below, a subset of Tier A | `UV_OFFLINE=1 uv run --frozen pytest` followed by the paths |
| Tier B | Tests marked `live_offline`: live inputs, no network, socket guard on | By file name with `HAKF_LIVE=1` (see T3) |
| Tier C | Tests marked `live`: network or credentials | By file name with `HAKF_LIVE=1`; TJ only |

`extras` belongs to no tier: those tests need the `[slack]` and `[github]` extras and run in
`.venv-extras` with `-m extras`.

Tier A-fast paths:

- `tests/unit/test_corpus_guard.py`
- `tests/unit/test_git_store.py`
- `tests/unit/test_canon.py`
- `tests/unit/test_context_packets.py`
- `tests/unit/test_surface.py`
- `tests/unit/test_triage.py`
- `tests/unit/test_trust.py`
- `tests/unit/test_stage_a.py`

The Golden 8 file (under `tests/integration/`) is left out of Tier A-fast because it alone takes far
longer than the 15 s target. It stays in Tier A.

To time Tier A and Tier A-fast (three runs each, with the machine facts):

```bash
uv run python -m evals.time_offline
```

That command measures and enforces nothing; its exit code is the worst pytest exit.

To enforce the times:

```bash
uv run python -m evals.time_gate [--fast-only] [--runs N]
```

It compares the median wall time of `N` runs of each tier (default and minimum 3) with
`config/evals.yaml` `offline.*`: Tier A-fast at most 15 s and Tier A at most 120 s, both `enforce`.
A `measure` leaf is printed and not judged. The first matching row wins:

| Exit | Meaning |
|---|---|
| 2 | Usage error, such as `--runs` below 3; nothing runs |
| 12 | Bad thresholds file, a `null` bound on an `enforce` leaf, or `busy_load1_per_cpu` not enforcing; nothing runs |
| pytest's own | A run's pytest exit was not 0; printed as `pytest_exit=N`, and timing is not judged |
| 11 | `unknown (host load)`: a tier is over its bound while the host was busy |
| 10 | Breach: a tier is over its bound on a quiet host; names the leaf, median and bound |
| 11 | `unknown (not measured: ...)`: an `enforce` leaf was not run, for example with `--fast-only` |
| 0 | Pass |

**Load rule.** `load1` is sampled at the start and end of each run. A breach is `unknown`, not a fail,
when the tier's worst sample divided by the CPU count is above `offline.busy_load1_per_cpu.max`
(0.75). The load never changes a pass. Unknown is not a pass: it never satisfies mission close or the
release tag, so run the gate again on a quiet host.

## 🔬 Live run (TJ only)

v0.2.0 is built and tested offline. Its last steps need real models, a real API key and datasets, so
only TJ runs them (T0-T5). No seat runs them, sets a key or reads `tests/candidate_outputs/`. The
v0.2.0 tag waits for T0-T5, and T4 is on that gate (TJ, R201 A).

**Rules for every step**

- **Credentials come only from the environment.** The only credential is `ANTHROPIC_API_KEY`, read by
  the provider library. HAKF never reads, prints or writes its value, and never reads the Hugging
  Face token file. Write nothing but the placeholder `ANTHROPIC_API_KEY=…` in any file or note.
- **Weights and datasets are run-time inputs.** HAKF never downloads them. The datasets stay outside
  the repository, and only aggregates are written.
- **Name the live test files.** Never set `HAKF_LIVE=1` against the whole `tests/live/` directory:
  that also runs `tests/live/test_licence_refresh.py`, which needs the network.
- **Outputs** land in `tests/candidate_outputs/v0.2.0/<run_id>/`. That path is git-ignored, so the
  outputs are never committed, and nothing is promoted automatically. `<run_id>` is UTC
  `YYYYMMDDTHHMMSSZ`, a dash and six hex characters, one per pytest session.
- Without `HAKF_LIVE=1` the live tests skip. With it, a missing input is a failure that names the
  reason, raised before any file is written or model called.

### T0: enter real prices (before any live run)

Edit `config/prices.yaml`. Each of `claude-sonnet-5-5`, `claude-opus-5-5` and `claude-haiku-5-5` ships
as `input: 0.0`, `output: 0.0`, `source: null`, `as_of: null`, `unverified: true`. These are placeholders,
and no seat fills a price. Prices are USD per million tokens.

- Enter a **real, positive** `input` and `output` for all three models. A zero or negative price is
  refused before any spend, whatever else you set (R230). `hakf validate` fails on it only when
  `config/judges.yaml` has `backend: dspy`. With the default mock backend it passes the shipped
  placeholders, so set `backend: dspy` before you rely on `validate` at T0.
- Then either set `source` and `as_of` and clear `unverified`, or leave `unverified: true` and run T4
  with `HAKF_ACCEPT_UNVERIFIED_PRICES=1`. That variable only waives the missing citation. It never
  admits a placeholder.
- Cost per call is `round((input_tokens × input + output_tokens × output) / 1e6, 6)`.

### T1: fetch the NLI weights

```bash
hf download dleemiller/ModernCE-base-nli     # optionally: --revision <sha>
hf download dleemiller/ModernCE-large-nli    # optionally: --revision <sha>
```

They go into your Hugging Face cache. The runs below set `HF_HUB_OFFLINE=1`, so they fail rather than
download. Both models are MIT-licensed (model cards, checked 2026-11-25).

### T2: obtain the dev sets, outside the repository

- MultiNLI `multinli_1.0_dev_mismatched.jsonl`
- SNLI `snli_1.0_dev.jsonl` (CC BY-SA 4.0)

Put both outside the repository (TJ, Q1 B). A path inside it is refused. Never commit or redistribute
them. ANLI (CC BY-NC) is not allowed.

### T3: calibration and the live triage benchmark (no network)

```bash
HAKF_LIVE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
HAKF_NLI_DEV=/path/to/multinli_1.0_dev_mismatched.jsonl:/path/to/snli_1.0_dev.jsonl \
UV_OFFLINE=1 uv run --frozen --extra triage pytest -m live_offline \
  tests/live/test_calibration_live.py tests/live/test_bench_triage_live.py
```

`HAKF_NLI_DEV` joins the paths with `os.pathsep` (`:` on Linux and macOS). The socket guard stays on.

- **Inputs:** the cached weights, the two dev files, and the model entries in `config/triage.yaml`.
- **Outputs:** per model, `calibration/<model-slug>/report.json` and `report.md`, plus
  `bench_triage.json` and `run.json`, all in the run directory. The calibration is `hakf calibrate nli`
  run once per model in `config/triage.yaml`, on both dev files. You can also run it alone:
  `hakf calibrate nli --dev <mnli> --dev <snli> --model dleemiller/ModernCE-base-nli --out <dir>`.
- **Estimate (R225):** about 9.8k MNLI `dev_mismatched` pairs plus about 9.8k SNLI `dev` pairs, so
  about 19.6k pairs, scored by 2 models (base and large). That is CPU only (ONNX and GPU are v0.5.0, TJ,
  Q2 A). **Time: not measured;** no CPU timing for the real models exists yet. Expect hours for
  `-large` on CPU. `nli.batch_size` is 16 and `nli.max_length` is 1024. There is no spend.
- **Preflight:** it checks that `CrossEncoder` takes the keyword arguments HAKF needs, before any model
  loads. On a library mismatch the run fails before spend. Send back the printed problem line, the
  installed `sentence-transformers` and `torch` versions (`uv pip list`) and the command you ran.
- **Exit codes** of `hakf calibrate nli`: 0 ok; 2 bad input; 3 `label_order` looks wrong (no patch).

### T4: the shadow-mode live golden rerun (spends money)

```bash
HAKF_LIVE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 ANTHROPIC_API_KEY=… \
UV_OFFLINE=1 uv run --frozen --extra triage --extra judge pytest tests/live/test_golden_live.py
```

Use your real key from your own environment; never write it into a file. Add
`HAKF_ACCEPT_UNVERIFIED_PRICES=1` only if T0 left `unverified: true`. In shadow mode mocks drive state
and the live models only record what they would have said.

`UV_OFFLINE=1` keeps uv from fetching packages during the run. Without it, a run would fetch wheels
mid-run. With it, a cache that lacks the `triage` or `judge` wheels fails before any spend. To warm the
cache first, run `uv sync --frozen --extra triage --extra judge` once, before the run.

- **Outputs:** `route_diff.json`, `verdicts.json`, `cost.json` and `run.json`.
- **Judge calls (R225):** one run makes **30 shadow judge calls**. This is the count recorded and pinned
  by `tests/unit/test_live_replay.py` (`EXPECTED_SHADOW_CALLS = 30`) over the 12 golden steps.
- **Spend:** the worst case is at most 30 calls. Each call is charged the provider's reported usage, per
  million tokens at your T0 prices. Only when the provider reports no usage is it charged the ceiling
  `ceil(prompt_bytes / 2) × input + 1024 × output`; dspy's prompt wrapping can exceed `bytes / 2`, so the
  ceiling is not a bound on reported usage. **No dollar figure is given here; not measured.** `cost.json`
  holds the real `cost_usd` per call and the total.
- **Cap:** `HAKF_LIVE_MAX_USD` sets it (else `budget_usd` in `config/judges.yaml`, else **5**; TJ, Q6 A).
  It must be a finite number above zero. The meter is checked before each call and charged after each
  call returns or fails, so a run can pass the cap by about one call. Once spent reaches the cap, no
  further call starts.
- **Preflight (before any model call):** `check_cross_encoder`, `check_dspy` and `check_prices`. The
  `judge` extra needs no provider package: dspy `>=3.5.0` routes `anthropic/` natively (R232), and
  `check_dspy` probes that route without a request or a key. A library mismatch, a missing or
  non-positive price, or an unverified price without the override fails the run before spend. Send
  back the printed problem lines and `uv pip list` output for `dspy`, `sentence-transformers` and
  `torch`.
- **Secrets:** the run scans its outputs for any secret-looking environment value and fails if one
  appears. It reports file names only.

### R1 (v0.3.3): the Tier B NLI eval (no network, no spend)

It scores what Stage B decides on the chemistry NLI pairs, MNLI and SNLI dev and the v0.3.2 `MUT-NUM`
mutations, once per model, as two jobs on the host heavy-job queue, base first. Run it from the
repository root:

```bash
uv sync --frozen --extra triage      # once, warms the cache; network allowed here only
: "${HAKF_NLI_DEV:?export HAKF_NLI_DEV=<mnli dev_mismatched>:<snli dev> first, as for T3}"
H=~/.openrig/specs/metis-hakf-hacf/bin/hacf-host.py
python3 $H job run --job hakf-nli-eval-base --ram-mb 4096 --wait-s 7200 --rig metis-hakf-hacf -- \
  env HAKF_LIVE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 UV_OFFLINE=1 HAKF_NLI_DEV="$HAKF_NLI_DEV" \
  uv run --frozen --extra triage pytest -m live_offline "tests/live/test_nli_eval_live.py::test_nli_eval[base]" \
&& python3 $H job run --job hakf-nli-eval-large --ram-mb 8192 --wait-s 7200 --rig metis-hakf-hacf -- \
  env HAKF_LIVE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 UV_OFFLINE=1 HAKF_NLI_DEV="$HAKF_NLI_DEV" \
  uv run --frozen --extra triage pytest -m live_offline "tests/live/test_nli_eval_live.py::test_nli_eval[large]"
```

- **Exit 75** means the host was busy: nothing ran. Run the same line again.
- **`--ram-mb`** is an admission figure, not a cap. A job is admitted when `MemAvailable` is at least
  `max(6144, ram_mb + 2048)` MB. The base figure (4096) gives exactly the 6144 MB floor. The large figure
  (8192, so 10240 MB) is an **estimate** until the first run records `peak_rss_mib_process`.
- **Order:** `&&` enqueues the large job only after the base job exits 0, so it never waits behind base.
- **Waiting:** `--wait-s 7200` covers another rig's heavy job. No one raises the host queue's own
  heavy-job wait limit.
- **Do not overlap** R1 with a slice audit's `uv run python -m evals.time_gate` on this host.
- **Preflight (before any model load):** the sha256s of the `HAKF_NLI_DEV` files must equal each model's
  `calibrated.dev_sha256s`, every chemistry `premise_node_id` must be a gold node, and `CrossEncoder` must
  take the keyword arguments HAKF needs.
- **Outputs:** each job writes `nli_report.json`, `nli_report.md` and `run.json` into its own
  `tests/candidate_outputs/v0.3.3/<run_id>/`, and prints the report path. Nothing is enforced: you read the
  two reports side by side (R2).

### T5: review and apply

1. Read each `calibration/<model-slug>/report.md`. Check `label_order_suspect` is false, and
   `ece_after <= ece_before`.
2. Apply the proposed patch to `config/triage.yaml` by hand. Copy `temperature` (`T*`, rounded to four
   places) into `nli.models.<model>.temperature`. The patch has no `revision` key: copy
   `calibrated.model_revision` into `nli.models.<model>.revision`. Nothing writes that file for you. The
   `calibrated` block records `dev_sha256s`, `ece`, `n`, `model_revision` and `fitted_at`. `model_revision`
   is the commit the scorer loaded. If it is null, the loaded model reported no commit hash: note that in
   your T5 record and do not invent one. `hakf validate` warns when the fitted and pinned revisions differ.
3. Promote the triage baseline from the run's `bench_triage.json` into `benchmarks/` yourself.
4. Triage every `route_diff.json` row with `diverged: true`. Add one line per row to the Change Log of
   `HAKF_Living_Master_Plan.md`:

   ```text
   - `YYYY-MM-DD`: route divergence `<claim_hash>`: `<mock_route>` -> `<live_route>`: <disposition>.
   ```

   The disposition is `accept-live`, `threshold-v0.5.0` or `bug`.
5. Check `cost.json`: `spent_usd` is at or under the cap and every charge has `cost_usd > 0`.

### Known issue (v0.2.0)

With the real NLI scorer, a novel claim that shares no sentence with a retrieved node can route CONTRADICTION against it (an escalation at equal authority, a supersede candidate at higher authority) until the v0.5.0 routing work.

Recorded from T4 run `20261127T184118Z-d580c2`: all 59 divergences are `NOVEL_EXTENSION` -> `CONTRADICTION` in golden steps 11-12, with no aligned sentence. Cause: the forward `contra_threshold` branch in `src/hakf/curate/triage.py`. Disposition `threshold-v0.5.0` (TJ, 2026-11-27); each divergence has a Change Log line in `HAKF_Living_Master_Plan.md`.

## 🔌 Connectors (v0.3.0)

An instance reads live sources through `config/connectors.yaml`: local file roots, GitHub and Slack.
`hakf ingest` runs **every** configured connector and prints counts only, never text. `hakf triage`
and `hakf curate` also run every configured connector first. **With `github` or `slack` configured
and the token exported, those two commands use the network.** `github_api` is skipped, with a one-line note
naming what is missing (never a value), when the `[github]` extra is not installed or its token variable
is unset. Slack polling is skipped only when the bot `token_env` variable is unset: it needs no extra
and no `app_token_env`. The `[slack]` extra and the app-level token are needed only by `hakf watch slack`.
`hakf ingest --connector <id>` runs one (`local_fs`, `github_git`, `github_api` or `slack`) and fails
instead of skipping.

```yaml
# <instance>/config/connectors.yaml  (every id below is invented)
roots:                          # local files (unchanged since v0.1.0)
- path: sources/docs
  source_type: doc
  acl_scopes: [public]
  domain: chem-lab              # optional; one lowercase slug. Unset = the default domain, no id changes
github:
  token_env: GITHUB_TOKEN       # the NAME of an environment variable, never a value
  repos:
  - owner: example-org
    repo: example-repo
    path: /home/you/clones/example-repo   # a local clone: turns on github_git (commits)
    acl_scopes: [engineering]             # required: a live entry has no default
    include: ["docs/**"]                  # globs whose diffs are ingested; none by default
    rescan_days: 30
slack:
  team_id: T0EXAMPLE
  token_env: SLACK_BOT_TOKEN              # bot token name (Web API reads)
  app_token_env: SLACK_APP_TOKEN          # app-level token name (Socket Mode push)
  lag_window_hours: 72                    # backfill looks this far back
  max_inferred_deletions: 5               # more than this in one run raises a flag, no tombstones
  channels:
  - id: C0EXAMPLE1
    acl_scopes: [engineering]             # required
    domain: chem-lab
```

- **`acl_scopes` is required** on every GitHub repository and Slack channel; there is no default, so a
  live entry fails closed. Root entries keep the `instance` default.
- **Tokens come only from the environment.** `token_env` and `app_token_env` hold variable **names**.
  HAKF reads the value from the environment when a connector needs it, wraps it so it never prints, and sends it only as the HTTP `Authorization`
  header. It never reads a token file, and no log, flag, exception or output carries a value.
- `git` must be on `PATH`: `github_git` runs it with a minimal environment (`PATH`, `HOME`, `LANG`),
  no shell and no network verb. `github_api` reads issues, pull requests and issue and pull-request
  review comments. It has no deletion feed, so a deleted GitHub comment is not tombstoned in v0.3.0.
- **Extras.** Slack and GitHub need `uv sync --extra slack` and `uv sync --extra github`
  (`slack-sdk` for Socket Mode, `gidgethub` for the GitHub API). They are separate from the offline
  suite: CI and the plain `uv run --frozen pytest` never install them. Their tests are marked `extras`
  and run in a second environment:

  ```bash
  UV_PROJECT_ENVIRONMENT=.venv-extras uv sync --frozen --extra slack --extra github   # once
  UV_OFFLINE=1 UV_PROJECT_ENVIRONMENT=.venv-extras uv run --frozen \
    --extra slack --extra github pytest -q -m extras
  ```

  `.venv-extras/` is git-ignored. The new entries in `licenses/allowlist.toml` are marked
  `pending TJ review`.
- **Push and polling.** `hakf watch slack` holds the Socket Mode connection open until SIGINT or
  SIGTERM, stores a content-free intent for each event and acks only after it is stored. The Slack
  worker fetches the thread behind each intent. A polling backfill (`conversations.history` over
  the last `lag_window_hours`, plus `conversations.replies` for every thread active in that window)
  covers what push missed; both paths share one dedup table. `hakf watch slack` exits 2 without the
  extra, the `slack:` section with channels, or a token variable; 1 when another watcher holds
  `queue/state/.watch.lock`; 0 after a signal.
- **Limit (R313).** In polling-only operation, a new reply on a thread older than the lag window that
  push never saw is missed. A deletion is inferred only from a complete, error-free read of a thread,
  or from an explicit `message_deleted` event.

### L0: set up Slack and GitHub (TJ only)

Use one **test** channel and one **test** repository.

1. **Slack app.** Create an app for the test workspace. Turn **Socket Mode** on.
2. **App-level token.** Create one with the scope `connections:write`. Its name goes in `app_token_env`.
3. **Events.** Subscribe to `message.channels`, plus `message.groups` only if the channel is private.
4. **Bot token.** Read scopes only: `channels:history` and `channels:read`, plus `groups:history` only
   if the channel is private. Its name goes in `token_env`.
5. **Invite the bot to the test channel** (`/invite @<your app>`). Without that, the bot sees nothing.
6. **GitHub.** Create a **read-only fine-grained personal access token** for the one test repository
   (permissions derived from the endpoints `github_api` calls; not verified in GitHub's UI, so grant read-only access and nothing more). Clone the repository locally and put the
   clone's path in `path:`. The token's name goes in `github.token_env`.
7. Put the three variables in your own shell only. Never write a value into a file, a note or a
   command line you keep:

   ```bash
   export SLACK_BOT_TOKEN SLACK_APP_TOKEN GITHUB_TOKEN   # set each value in your shell, not in a file
   ```

8. Create the instance **outside this repository** (`hakf init <dir>`), add the connectors file above
   and set `HAKF_ROOT` to it. The live tests refuse an instance inside the repository.

## 🛡️ Secret scanner and quarantine

Every chunk is scanned before it is stored, with a pure, bounded pattern table (Slack, GitHub,
GitLab, Anthropic, OpenAI-style, Stripe, Hugging Face, AWS, Google, npm and PyPI tokens, private-key
headers and PEM bodies, JWTs, credentials in URLs, and a keyword-plus-high-entropy rule for hex and
base64). It scans the chunk text, its section path, its source id and its metadata. A field over 1 MiB
is quarantined unscanned.

- A chunk that matches is **never stored and never ingested.** What is recorded is a keyed hash of the
  chunk, the source id and the section path, the pattern id and the scanner version. The matched text,
  and its offsets, are written nowhere: not a log, a flag, an exception or a test message.
- One content-free `secret_quarantined` flag is raised per source and scanner version. It carries a
  count and pattern ids.
- The hashes are `HMAC-SHA256` under an instance key, `queue/state/instance_hmac.key` (32 random bytes,
  mode 0600, created on the first keyed use, which includes a purge plan). `queue/state/` is never copied
  into outputs. It is git-ignored only under this repository's `.gitignore`: `hakf init` writes no
  `.gitignore`, so if you put an instance under git, keep `queue/state/` out of it yourself.
  A lost key is never replaced silently, because a new key would re-admit quarantined and purged
  content: ingest refuses until you restore the key from a backup.
- `hakf quarantine list [--json]` counts withheld chunks by connector and pattern id (no text, no
  hashes).
- `hakf scan-secrets` scans the whole instance (snapshots, staging, the flag, resolution and discard
  logs, queued work items). It prints location, pattern id and count, never a match. Exit 0 clean, 3 on any
  match.
- **There is no allow verb.** A quarantined chunk is re-scanned on every ingest. It is re-admitted
  only when the source changes or when the scanner table changes with a `SCANNER_VERSION` bump.
- Placeholders in this repository's docs are written `<xoxb token>`; a test runs the scanner over this
  README and the CHANGELOG.

## 🧹 Purge: erase content (`hakf purge`)

`hakf purge node <id>` removes one node with all its versions. `hakf purge source <id>` removes every
node that cites a source. It also removes their edges, bundles, flags, resolutions and chunk rows, and
rewrites every retained snapshot (the retention count is kept). A purge is a **human-only** verb.

```bash
NODE_ID=...   # the node id to erase (set it in your shell; a bare <placeholder> would be read as a redirection)
PLAN_SHA=...  # the 64-hex sha the plan printed
hakf purge node "$NODE_ID" --root "$HAKF_ROOT"            # 1. the plan: prints counts and a 64-hex sha
hakf purge node "$NODE_ID" --root "$HAKF_ROOT" --apply --plan-sha "$PLAN_SHA" --reason "why"
hakf purge source --root "$HAKF_ROOT" --target-file ./target.txt   # the id is in the file: give the argument or the file, not both
```

- **Plan, then apply.** Without `--apply`, the command prints the content-free plan and its sha. The plan
  runs anywhere and writes nothing, except creating the instance key if it is absent. `--apply`
  needs `--plan-sha`, recomputes the plan and refuses if it changed.
- **A real terminal.** The confirmation is read from `/dev/tty`, never from stdin. You type back the
  **first 12 hex characters** of the plan sha. There is no bypass flag.
- **`--apply` is refused in an agent harness.** It refuses to run when `OPENRIG_SESSION_NAME`, `CLAUDECODE` or
  `CLAUDE_CODE_ENTRYPOINT` is set, and while `hakf watch slack` holds the watch lock. `hakf compile` takes the
  store lock and refuses during a purge.
- **Resume.** Each step is marked in a journal under the instance. After a crash, rerun the same
  `--apply --plan-sha` command and the purge resumes. Only one purge can be pending.
- **`--reason`** is kept in the tombstone (up to 200 characters, scanned): describe the request, never
  restate the content.
- **A purged chunk is never re-ingested:** its keyed hash goes on a denylist.
- **Node purge versus source purge (R341).** A node purge removes only the chunk rows that node was
  built from, and the plan reports `chunk_unrelated` for rows of the same sources that stay. A source
  purge removes every chunk row of the source.
- **Trust counters.** Purge leaves the trust counters and HITL/HOTL state as they are and raises one
  advisory, non-blocking `purge_affected_template` flag per affected template (template id and the
  count of removed bundles, no content).

**Stated limits** (every apply prints a short form of these four; in full):

- A TTY confirmation is not proof that a human typed it. Only the absence of an agent harness in the
  environment is checked.
- The hashes in the plan, journal, tombstone and denylist are **pseudonymous**: they hide the target from
  anyone without the instance key, not from the key's holder.
- A purge also scrubs the reason text of old trust-ledger approvals it cannot attribute to a retained
  revision, because their bundle was pruned (R342). The plan discloses the count as
  `ledger_rows_unattributable`. Counters and HITL/HOTL state are unchanged.
- HAKF cannot reach copies **outside the instance root**: backups, clones, exports, the git history of
  an instance you committed (it prints the tracked paths and says history is not rewritten),
  `tests/candidate_outputs/` and the original source (a Slack message, a commit, a file). HAKF never
  deletes the original.

**TJ: before the v0.3.0 tag, do one manual `--apply` on a fresh `cp -a` scratch copy.** The confirmation
is tested on a real pseudo-terminal (D30-0001, fixed in this release).

## 🔬 Live run: v0.3.0 (TJ only)

v0.3.0's live steps are L0 to L4. No seat runs them, sets a token or reads `tests/candidate_outputs/`.
They need real Slack and GitHub accounts, so only TJ runs them. **L0-L4 gate the v0.3.0 tag, and the
v0.2.0 tag comes first** (its T0-T5 steps are in [Live run (TJ only)](#-live-run-tj-only)). After
that the lead merges `feature/hakf-v0.2.0` forward and runs the 0.3.0 release step.

**Rules for every step**

- **Name the live test file.** Never run `HAKF_LIVE=1` on all of `tests/live/`: that also runs
  `tests/live/test_licence_refresh.py`, which needs the network.
- **Tokens are environment variable names** (`SLACK_BOT_TOKEN`, `SLACK_APP_TOKEN`, `GITHUB_TOKEN`,
  or whatever your `connectors.yaml` names). Export them in your shell; never put a value in a file.
- **`HAKF_ROOT`** is the instance, **outside** this repository. A path inside it is refused (R325).
- Without `HAKF_LIVE=1` the live tests skip. With it, a missing input fails with a named reason before
  any call: `HAKF_ROOT`, a token variable, a missing section, the extra, or `git` not on `PATH`.
- NLI and the judges are mocks in L1-L2. **Outputs** go to
  `tests/candidate_outputs/v0.3.0/<run_id>/` (git-ignored; the run id is UTC `YYYYMMDDTHHMMSSZ`, a dash and six
  hex characters). Only TJ promotes anything out of it.
- The extras environment is `UV_PROJECT_ENVIRONMENT=.venv-extras` with `--extra slack --extra github`.
  Run each command below from the repository root.

After each test run its `run.json` records ids and counts only, and the run scans every output for
the configured token values and for the instance key, and fails if one appears. It reports file names.

### L1: live Slack (push and backfill)

1. In one terminal, start the watcher:

   ```bash
   UV_PROJECT_ENVIRONMENT=.venv-extras uv run --frozen --extra slack --extra github \
     hakf watch slack --root "$HAKF_ROOT"
   ```

2. In the test channel, post a known synthetic thread: a decision plus replies. **Edit one reply and
   delete one reply.** Wait a few seconds, then stop the watcher with Ctrl-C (exit 0).
3. Run the test, by file name:

   ```bash
   HAKF_LIVE=1 HAKF_ROOT="$HAKF_ROOT" UV_PROJECT_ENVIRONMENT=.venv-extras \
     uv run --frozen --extra slack pytest -q tests/live/test_slack_live.py
   ```

It asserts that intents exist in `slack_inbox` (pushed by the running watcher), that all of them are
processed with `work_items > 0`, that a backfill adds no new work items, and that a tombstone and a
`source_tombstoned` flag exist for the deleted reply. It curates with mock NLI and judges and records
the bundle, the tombstone ids and the flag ids.
Outputs: `slack_bundle.json`, `tombstones.json`, `quarantine.json`, `run.json`.

### L2: live GitHub

Make one synthetic commit in the cloned test repository (push it), and one issue with a comment on
GitHub. Then:

```bash
HAKF_LIVE=1 HAKF_ROOT="$HAKF_ROOT" UV_PROJECT_ENVIRONMENT=.venv-extras \
  uv run --frozen --extra github pytest -q tests/live/test_github_live.py
```

The `github_git` leg reads the local clone with no network. The `github_api` leg is the only one that
reaches `api.github.com`. Outputs: `github_bundle.json`, `run.json`.

### L3: ingest-load benchmark (the paired p95)

```bash
RUN_ID=...   # a directory name you choose; the L1 run's own directory name is fine
UV_PROJECT_ENVIRONMENT=.venv-extras uv run --frozen --extra slack --extra github \
  hakf bench packet --root "$HAKF_ROOT" --under-ingest --load instance --baseline-for v0.3.0 \
  --out "tests/candidate_outputs/v0.3.0/$RUN_ID/bench_packet_ingest.json"
```

- `--out` is resolved **against the working directory** (v0.3.0 behaviour change), so run it from the
  repository root. The directory is created. `--baseline-for v0.3.0` stamps the record with the version
  under test, which the installed package does not yet carry.
- **Not covered by the automatic scan.** The post-run secret scan belongs to the L1 and L2 tests. It does
  not scan `bench_packet_ingest.json`, which holds timings only. Open the file and check by hand that it
  holds numbers and ids and no text from your sources before you keep it. `hakf scan-secrets` (L4 step 3)
  scans the instance, not this file.
- It times packet assembly in alternating idle and load blocks (A-B-A-B): `--blocks 4`, `--warmup 20`
  and `--per-block 200` by default. `--load instance` runs `hakf ingest`, curate and stage against
  your instance in a second process each loop and **never promotes**. With the connectors configured
  and the tokens exported, that load uses the network. It does not depend on the watcher.
  `--load fixture` (the default) ingests synthetic sources into a temporary copy instead.
- The record's `under_ingest` section holds `idle` and `ingest` summaries, `ratio_p95`, `gate_met`
  (`p95_ingest <= 1.10 * p95_idle`), `load_loops`, `load_errors` and `reference_baseline` (the v0.2.0 packet p95
  from `benchmarks/baseline-v0.2.0.json`, kept for reference, not gated).
- `--baseline-for <version>` sets the version stamp written with `--out`; the default is `v` plus the
  installed package version.

### L4: review

Review the outputs yourself:

1. Both bundles are auditable: each node's provenance resolves to a Slack `ts` or a commit sha.
2. `quarantine.json` is empty, or explained.
3. The post-run secret scan was clean (each test asserted it), and `hakf scan-secrets --root "$HAKF_ROOT"` exits 0.
4. `under_ingest.ratio_p95 <= 1.10` (`gate_met` is true).
5. Record the run id and the result in the Change Log of `HAKF_Living_Master_Plan.md`, and promote the
   baseline from the run directory into `benchmarks/` yourself if you want it.

## 📼 Judge cassettes (v0.3.2)

A **cassette** is one recorded judge verdict: the exact inputs sent to a judge and what came back.
Replaying cassettes tests the golden shadow replay with live-model verdicts, offline and at no cost.

- **Replay is the default and fails closed.** A missing, renamed or edited cassette is a judge error,
  and no model is called.
- **Only TJ records and promotes** (R0-R2 below). A seat copies or promotes only when TJ explicitly asks, as at `aba9fd2`. No seat records or reads a key.
- **Committed cassettes** live in [`tests/fixtures/cassettes/`](tests/fixtures/cassettes/README.md),
  with a `MANIFEST.json`. That file states what may be committed, the threat model and the checks.
- **The key covers only what `DspyJudge` sends** (candidate, parent, findings), plus the judge id, the
  model and the prompt id. **v0.3.4 will extend the cassette key** (normalised source ids with their
  sha256, and triage route labels) before the seat judge records (R32-07).
- **Re-recording.** A change to the golden slice, a persona prompt, a default judge model or
  `max_tokens` makes the manifest stale. A **`dspy` upgrade** does not change the digest, so nothing
  detects it: re-recording after a dspy upgrade or a golden-slice edit is your decision to make.

### The offline replay test

```bash
UV_OFFLINE=1 uv run --frozen pytest -rs tests/integration/test_cassette_replay.py
```

| State of `tests/fixtures/cassettes/` | `test_promoted_cassettes_replay_offline` |
|---|---|
| No `MANIFEST.json` | Skips: nothing is promoted yet (R1, R2) |
| Manifest matches the golden inputs | Replays them; fails on any miss, invalid or changed file |
| Manifest is stale | Skips with `stale manifest: re-record (TJ R1)` |
| Manifest is stale and `HAKF_CASSETTE_STRICT=1` | Fails with the same text (the mission-close and tag checklists set it) |

### R0: precondition, real prices

R1 needed v0.2.0's T0 prices merged forward onto `feature/hakf-v0.3.2`. That merge came after the
v0.2.0 tag (R337) and was the lead's release step; it is done. **Why:** before it, `config/prices.yaml` held
zeros. A zero price is refused before any spend (R230), because a $0 charge would never trip the cost
cap. So no recording was possible before R0. Check that each of the three models has a non-zero
`input` and `output`:

```bash
git branch --show-current
cat config/prices.yaml
```

### R1: record (spends money)

On a checkout of `feature/hakf-v0.3.2`, with `ANTHROPIC_API_KEY` already set in your own environment
(never typed into a file or a note):

```bash
HAKF_LIVE=1 HAKF_CASSETTE_MODE=record uv run --extra judge pytest tests/live/test_record_cassettes.py
```

- **Calls:** the golden shadow replay makes 30 judge calls over 24 distinct cassettes (six calls repeat
  one), so a clean first run calls the provider 24 times.
- **Spend cap:** `HAKF_LIVE_MAX_USD` (else `budget_usd` in `config/judges.yaml`, else **5**). **The cap
  is per run**, not per chain of re-runs. It is checked before each call and charged after it, so a run
  can pass it by about one call. No dollar estimate is given; not measured.
- **Before the first call** the test prints the `run_id`, the planned calls, the hits from a prior run,
  the per-run ceiling and `chain_usd` (spend of the earlier runs in this chain).
- **Preflight, before any call or file:** the mode is `record`, `ANTHROPIC_API_KEY` is set (its value is
  never printed or stored), no `HAKF_JUDGE_MODEL__*` override is set, `check_dspy`, `check_prices` and the
  cap. Add `HAKF_ACCEPT_UNVERIFIED_PRICES=1` only if T0 left `unverified: true`.
- **Outputs:** `tests/candidate_outputs/v0.3.2/<run_id>/` (git-ignored) holds `cassettes/`,
  `run.json` (with the `git_sha` that R2 needs), `cost.json` (`run_usd`, `chain_usd`, every charge)
  and `record_report.json` (errors, refusals, ids).
- **Pass:** every call was recorded or hit, with no miss, judge error or refused write. A failed run is
  not promotable as it is; read `record_report.json`.
- A `refusals` entry means a cassette held a host path or something secret-shaped and was not written.
  Send the lead the entry (id and reason only) before re-running.

**Re-run** after a cap hit or a provider error, naming the earlier run. Its cassettes that still pass
every load check are copied forward as hits, and only the rest are paid for:

```bash
RUN_ID=...   # the run_id of the earlier run
HAKF_LIVE=1 HAKF_CASSETTE_MODE=record HAKF_CASSETTE_PRIOR_RUN="$RUN_ID" \
uv run --extra judge pytest tests/live/test_record_cassettes.py
```

The earlier run needs its `cost.json`; without it its spend is unknown and the preflight refuses. The
test writes that file even when a run fails or is interrupted, but not if the process is killed. Then
the only way on is a run without `HAKF_CASSETTE_PRIOR_RUN`, which pays for every call again.

### R2: review and promote

1. Read the cassettes in `tests/candidate_outputs/v0.3.2/<run_id>/cassettes/`: `inputs` is what was
   sent, `outcome` is the verdict.
2. **To reject a verdict,** delete that file from the run's `cassettes/`, then do the re-run above. A
   rejected file left in place is copied forward again. Re-record rejected cassettes before the tag.
3. Replace the committed set with the accepted run (the `README.md` there stays), write the manifest
   and check it. Unset any `HAKF_JUDGE_MODEL__*` override first.

```bash
RUN_ID=...   # the accepted run
find tests/fixtures/cassettes -mindepth 1 -maxdepth 1 -type d -exec rm -rf {} +
rm -f tests/fixtures/cassettes/MANIFEST.json
cp -R "tests/candidate_outputs/v0.3.2/$RUN_ID/cassettes/." tests/fixtures/cassettes/
UV_OFFLINE=1 uv run --frozen python -m evals.cassette manifest tests/fixtures/cassettes --run-id "$RUN_ID"
UV_OFFLINE=1 uv run --frozen pytest -q tests/unit/test_cassette.py -k committed
HAKF_CASSETTE_STRICT=1 UV_OFFLINE=1 uv run --frozen pytest -v -rs tests/integration/test_cassette_replay.py
```

4. Read the diff of `MANIFEST.json` and the cassettes, then commit them, or tell the lead to:

```bash
git add tests/fixtures/cassettes
git commit -m "Promote judge cassettes"
```

The `manifest` command writes `MANIFEST.json` only.

### Tag check

The v0.3.2 tag needed the v0.2.0, v0.3.0 and v0.3.1 tags, R1, R2 and this command over the committed
cassettes (all met on 2026-12-04):

```bash
HAKF_CASSETTE_STRICT=1 UV_OFFLINE=1 uv run --frozen pytest -v -rs tests/integration/test_cassette_replay.py
```

`test_promoted_cassettes_replay_offline` must show **PASSED**, not SKIPPED. The other tests in the file
pass with or without promoted cassettes, so a green summary line alone proves nothing. The tag also
needed `uv run python -m evals.time_gate` to exit 0 (met on `bb88727`).

### Recomputing the golden pins

`tests/integration/test_cassette_golden_offline.py` pins the digest of the 30 call payloads
(`FULL_CALLS_DIGEST`) and of the 24 cassette ids (`FULL_IDS_DIGEST`). After an intended change to the
golden slice, a persona prompt or a default judge model, print both from a full-step run (no
`HAKF_JUDGE_MODEL__*` override set):

```bash
UV_OFFLINE=1 uv run --frozen python -c "import hashlib; from evals import cassette as c; p = c.golden_payloads(); i = {hashlib.sha256(x.encode()).hexdigest() for x in p}; print(len(p), c.digest_of(p)); print(len(i), c.digest_of(i))"
```

## 📜 Licence & clean-room rules

- **MIT.** Copyright (c) 2026 Thomas J. L. Mustard Ph.D. See [`LICENSE`](LICENSE).
- **Permissive dependencies only.** Every package in the lock must have a reviewed licence entry, and
  the licence test fails closed.
- **MPL-2.0 is allowed only unmodified and separately installed,** never vendored, copied or bundled.
- **HyperNetX is an opt-in extra, `hakf[hnx]`,** and it is never bundled. Releases from 2.3.0 require
  the GPL `igraph` library, so install it separately.
  > **GPL notice.** `hakf[hnx]` installs HyperNetX, which requires `igraph` (GPL). It is never
  > bundled. Installing it is your choice and its licence applies to your environment. `igraph` is
  > the one named licence exception in `licenses/allowlist.toml`, and only for `[hnx]`.
- **Optional extras stay out of the core.** `[judge]` holds `dspy`. `[triage]` takes CPU-only `torch`,
  so no NVIDIA wheels are in the lock.
- **Never installed, referenced or copied:** `kuzu`, `neo4j`, `markitdown` / `markitdown-ocr`, the
  `apache/opendal` wheels, `guardrails-ai`, `Bespoke-MiniCheck-7B`, `HHEM-2.3`,
  `modelcontextprotocol/servers-archived`, and any `kortix-ai/CompanyOS` code.
- **Framework is not instance.** This repository ships the framework and synthetic examples only. A
  knowledge instance lives outside the repository, at `--root` or `HAKF_ROOT`. Confidential domain
  content never enters this repository.

## 🙏 Acknowledgements

- **[HACF](https://github.com/tjmustard/Hypergraph-Agentic-Coding-Framework)**, the Hypergraph Agentic
  Coding Framework, whose staged, fresh-context design Metis is a sibling of.
- **OpenRig**, the agent-team runtime that hosts Metis's seat specs. The `rig/metis/` specs ship as package data in `src/hakf/_data/rig/metis/`.

Copyright (c) 2026 Thomas J. L. Mustard Ph.D.
