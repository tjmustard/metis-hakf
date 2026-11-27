<div align="center">
    <img src="./media/icons/web/icon-256.webp" alt="Metis logo" width="200" height="200"/>
    <h1>Metis</h1>
    <h3><em>HAKF, the Hypergraph Agentic Knowledge Framework: a knowledge factory whose claims are gated before agents act on them.</em></h3>
</div>

<p align=center><img src=./media/banner/banner-1024x573.webp alt='Metis banner' width=100%/></p>

<p align="center">
    <strong>Metis is a domain-agnostic knowledge factory, the sibling of the Hypergraph Agentic Coding Framework (HACF). It keeps what is true and what to do as one dual-projection hypergraph, in three tiers. Incoming material passes through deterministic dedup, hybrid retrieval with NLI triage, invariant-first judges and a human gate before it reaches the graph. Agents then read a single cited, token-budgeted context packet. v0.1.0 is built and runs offline, and v0.2.0 (unreleased) adds real-model scorers and live judges behind the same frozen protocols; see [Status & Roadmap](#-status--roadmap) and [Install and run](#-install-and-run).</strong>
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
- [🔬 Live run (TJ only)](#-live-run-tj-only)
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

**Current state: v0.2.0 released.** The v0.1.0 core below is unchanged; its protocols are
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
| **v0.3.0** | Live engineering loop: GitHub and Slack connectors, data erasure (`hakf purge`) and a secret scanner. |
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
uv run hakf --help           # the CLI: version, init, bootstrap, validate, compile, triage, curate, judge, approve, discard, status, serve, ratify, bench, calibrate, flag
```

Optional extras:

| Extra | Adds | Needed for |
|---|---|---|
| `triage` | `sentence-transformers`, `torch` (CPU wheels) | `--scorer cross-encoder`, `hakf calibrate nli`, and the live T3/T4 runs |
| `judge` | `dspy` (`>=3.5.0`) | a DSPy judge backend (`backend: dspy`); the default backend is mock. dspy routes `anthropic/` natively, so no provider package is added |
| `connectors` | `watchfiles` | watching the local file connector for changes |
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

### CLI reference (v0.2.0 additions)

| Command | What it does |
|---|---|
| `hakf calibrate nli --dev <file> [--dev <file>…] --model <id> --out <dir> [--root R]` | Fits a temperature `T*` for one model in `nli.models` from NYU-format JSONL dev files, and writes `report.json` and `report.md` to `--out` with a proposed config patch. It never writes config. Exit 0 ok; 2 bad input (unknown model, unreadable dev file, no usable rows); 3 the configured `label_order` looks wrong (no patch). |
| `hakf bench triage [--scorer S] [--iterations N] [--out P] [--root R]` | Times Stage B per claim and merges the result under `triage` in `benchmarks/baseline-v0.2.0.json` (or `--out`). Scorer defaults to `mock`. |
| `hakf bench packet [--iterations N] [--scopes S] [--out P] [--root R]` | Times packet assembly and Stage A. With no `--out` it writes `benchmarks/baseline-v0.1.0.json`; with `--out` it writes that path instead. |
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
