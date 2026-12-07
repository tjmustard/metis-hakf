# HAKF Living Master Plan — v0.1.0 → v1.0.0

> Codename **Metis**. This file is the living plan. It supersedes the seed at
> `incoming/handoff-v0.1.3/HAKF_Living_Master_Plan.md`, which keeps the history before 2026-11-25.
> **v0.1.0 is built, audited and mission-closed** (`missions/release-0.1.0/`, OPR.0.1.0, 17 slices,
> 5 replans), merged to `main` (`73fac65`), tagged `v0.1.0` and pushed. Its closing commit is `6c63702`
> (the message-only rewrite of `f82eb52`; sha map in `missions/release-0.1.0/NOTES.md`).
> **v0.2.0 is built and mission-closed** (`missions/release-0.2.0/`, OPR.0.2.0, 11 slices, 4 replans) at
> `22c3b71` on `feature/hakf-v0.2.0`, **awaiting TJ's live steps T0-T5**; its tag and push wait on them.
> The release in planning is **v0.3.0** on `feature/hakf-v0.3.0` (cut from `22c3b71`); its Draft PRD
> is `spec/active/Draft_PRD.md`.
>
> **Version note.** The seed's "v0.1.3" was a *spec revision* (`HAKF_SPEC.md`), not a release. Its
> "v0.2" storage is now **v0.6.0** (LadybugDB) and **v1.1.0** (PostgreSQL; TJ, Q3 A). Release numbers below
> are the only ones in use.

## Project Objectives

- Build **HAKF (Hypergraph Agentic Knowledge Framework)**, a domain-agnostic, open-source (**MIT**,
  author "Thomas J. L. Mustard Ph.D.") **Knowledge Factory**.
  - It is the sibling of HACF (Hypergraph Agentic Coding Framework).
  - It is **standalone**: no runtime dependency on OpenRig or HACF. OpenRig is one host it ships
    specs for (`rig/metis/`).
- Give agents a single-call, ACL-filtered, token-budgeted, citation-stamped **Context + Kinetic
  packet**. It is `assemble_context_packet`, cached by the `graph_revision` ETag, and carries explicit
  HITL/HOTL trust signals and silent gap flagging.
- Model knowledge as a **dual-projection hypergraph**:
  - the Context Map (what is true, since when, from where, visible to whom);
  - the Kinetic Map (who decides, which steps, which template);
  - compiled `self_cross`, `intra_*` and `inter` hyperedges.
- Gate every change through:
  - Stage A hash dedup;
  - Stage B hybrid retrieval + NLI triage;
  - Stage C invariant-first multi-judge verdicts;
  - deterministic source-authority supersession;
  - human-only Tier 0 Canon;
  - per-template HITL→HOTL calibration.
- Scale from a Git-backed Markdown/YAML instance to embedded (LadybugDB) and then concurrent
  (PostgreSQL + pgvector) stores behind one `HypergraphStore` interface. Readers only ever see
  promoted snapshots.
- Prove domain-agnosticism by building generic primitives first. Terray Therapeutics computational
  chemistry / drug-discovery R&D is the real proving ground, and its content never enters this
  repository.

## Current Hypotheses & Architecture

- **H1, dual projection and a single source of truth.** Inline `self_cross_relations` compile
  deterministically, together with multi-node edge files, into `graph/.compiled/hypergraph.json`
  with HAKF's own incidence index. That prevents two-file drift. HyperNetX is an opt-in `hakf[hnx]`
  adapter only, because every release from 2.3.0 hard-requires GPL `igraph` (TJ, Q5). *Test:*
  byte-identical compile (v0.1.0).
- **H2, three tiers, ACL scopes and CQRS snapshots.**
  - Tier 0 Canon is human-only (`CanonGuard`).
  - Tier 1 is written only by the curator into staging and promoted atomically to `graph_revision`
    N+1.
  - Tier 2 is the append-only flags and connector cursors.
  - *Test:* staging-invisibility and crash-injection tests (v0.1.0); 20 concurrent readers on LadybugDB (v0.6.0);
    100+ concurrent readers on PostgreSQL (v1.1.0).
- **H3, asymmetric triage and authority-ordered resolution.**
  - The premise is the full 8k-token node and the hypothesis is atomic claims.
  - 3-way NLI with temperature scaling, a bidirectional veto and a numeric-divergence check.
  - Precedence `canon 5 > decision_record 4 > github 3 > transcript 2 = doc 2 > slack 1`.
  - Supersession is non-destructive, and equal-authority conflicts escalate.
  - *Test:* plumbing with mocks (v0.1.0); real ModernCE with calibrated T\* (v0.2.0, v0.5.0).
- **H4, packets, cold-start seeding and ROI telemetry.** `hakf bootstrap` prevents a Day-1 HITL
  flood, and `trust_ledger.json` measures `retrieval_count`, `gap_flag_rate`, `human_edit_distance`
  and `cumulative_judge_cost_usd`. *Test:* the golden slice (v0.1.0), then the Terray workflow in
  HOTL (v0.5.0).
- **H5, a clean-room permissive stack.** Every package in `uv.lock` has a reviewed entry in
  `licenses/allowlist.toml`, and the test fails closed. Permissive licences are allowed. MPL-2.0 is
  allowed only as an unmodified, separately installed dependency (TJ, Q7 A). `[triage]` takes
  CPU-only torch, so no NVIDIA wheels are in the lock (TJ, Q6 A). The one named exception is GPL
  `igraph`, reachable only through `[hnx]` (TJ, Q5). Extras keep the core light. *Test:* a licence
  test in every release.
- **H6 (new), mocks first.** Deterministic mock NLI scorers and mock judges behind the same
  protocols let the whole pipeline be built and tested offline. Real models plug in without changes
  to the core. "Core" means the protocols and public interfaces frozen at the end of v0.1.0
  (`NLIScorer` logits, `Judge` with `JudgeError`, `Embedder`, `NodeSynthesizer`, `HypergraphStore`).
  Config, adapters and price tables may change (RT-M07). *Test:* v0.2.0 reruns the golden slice with
  real models and no change to those protocols.
- **H7 (new), framework ≠ instance.** The repository ships the framework and synthetic examples. A
  knowledge instance (canon, graph, queue) lives at `--root`/`HAKF_ROOT` and may live outside the
  repository. This is how confidential domain content stays out.
- **Seat topology (`rig/metis/`)**, real OpenRig RigSpec and AgentSpec files from v0.1.0:
  - `worker`: consumes the tool surface.
  - `judge_panel`: heterogeneous judges. Models come from configuration, defaulting to
    `claude-sonnet-5-5`, `claude-opus-5-5` and `claude-haiku-5-5`.
  - `curator`: triage, supersession and staging bundles.
  - The human **Canon Steward** approves Canon changes, equal-authority conflicts and promotions.

## Actionable Steps (by version)

Each milestone has a "done when". Seed Stage → version mapping:

| Seed stage | Versions |
|---|---|
| Stage 0 | v0.1.0 to v0.2.0 |
| Stage 1 | v0.3.0 |
| Test and eval point releases | v0.3.1 to v0.3.4, then v0.4.1 (TJ, TE Q1) |
| Stage 2 | v0.4.0 to v0.5.0 |
| Stage 3 | v0.6.0 (LadybugDB); PostgreSQL is v1.1.0 (TJ, Q3 A) |
| Release | v0.7.0 to v1.0.0 |

### Already done (seed, 2026-11-24)
- [x] Named HAKF / Metis.
- [x] Ecosystem, connector and NLI licence audits.
- [x] Handoff package v0.1.3 (spec, build prompt, canon starters, seat sketches).

### Planning run (2026-11-25)
- [x] Project at `~/PROJECTS/hakf`. HACF v0.6.6 is installed (`da61bda`). TJ later added a private
      remote, `origin` = `github.com/tjmustard/metis-hakf`, merged at `b1efbff` with the LICENSE
      changed to MIT. No push during planning.
- [x] v0.1.0 Draft PRD, then red team (49 findings), then resolve, ending in the compiled,
      **undispatched** mission `missions/release-0.1.0/` (15 slices) on branch `feature/hakf-v0.1.0`.
  - *Done when* `missions/<m>/SPEC.md` and its slice SPECs lint clean (`python3
    .agents/scripts/hyper_spec.py lint`) and no slice is dispatched.

### v0.1.0 — Local core engine and golden vertical slice (Stage 0, offline) — DONE 2026-11-25
> Mission `missions/release-0.1.0/` (OPR.0.1.0): 17 slices, all audited, with the mission-close lint
> ok. That is the 15 planned slices plus 16 (R41, Stage B `matched_ref`) and 17 (R43, an extension
> retires its parent).
> - **Replans (5):** R40 licence operands, R41, R42 (`MCPServer` not `FastMCP`), R43 and R44
>   (fixture dates); stories STORY-0001..0005.
> - **Result:** `UV_OFFLINE=1 uv run --frozen pytest -q` gives 443 passed, 4 skipped, exit 0. The
>   golden slice passes offline with mocks.
> - **Ledger:** `spec/compiled/architecture.yml` has 15 Module nodes, all clean. Closed at `6c63702`
>   on `feature/hakf-v0.1.0` (`f82eb52` before TJ's message-only trailer rewrite; the trees are identical).
> - **Released:** merged to `main` as `73fac65`, tagged `v0.1.0` and pushed by the lead. The trailer
>   question (row `qitem-20261125084729-85671b15f09f47a7`) was settled by the rewrite.
- [x] The scaffold, plus a licence-guard test over `uv.lock`.
- [x] Tier 0 canon, `TemplateRegistry` and `CanonGuard`. `kinetic_sop` requires both the context and kinetic
      dimensions (TJ, Q4 B).
- [x] Models, `HypergraphCompiler` and `ContextCompiler`.
- [x] `GitMarkdownStore`: immutable snapshots, a single-writer lock, a `base_revision` check, fsync,
      ACL bound at launch, and HAKF's own incidence index. Plus the **store contract suite** that later
      stores must pass (RT-M04).
- [x] Connector base, the SQLite cursor store, and `local_fs` (Markdown and transcripts).
- [x] Stage A/B triage with `MockNLIScorer` (default) and a `CrossEncoderNLIScorer` adapter (`[triage]`, untested
      against real weights).
- [x] The provenance gate, `JudgeEnsemble` (mock default, configurable models; `dspy` only in the `[judge]` extra,
      TJ Q2 A) and `TrustGate`
      (per-template thresholds 15/20/25).
- [x] Curator, diff builder, temporal supersession and `hakf bootstrap`.
- [x] The tool surface as plain functions with `schema_version` "0.1" (RT-M11), an `[mcp]` stdio
      adapter, the CLI, and `hakf bench packet`, which commits the latency baseline
      `benchmarks/baseline-v0.1.0.json` (RT-M05).
- [x] `rig/metis/` converted to real OpenRig RigSpec/AgentSpec and validated by `rig spec validate` / `rig
      agent validate`.
- [x] The golden vertical slice E2E: **C, synthetic reaction-screening fidelity escalation** (TJ, Q1 C).
- **Done when:**
  - `uv run pytest` passes with the network disabled;
  - ruff check and format are clean;
  - the golden slice covers seed → packet → gap → triage → supersession → judges → HITL approve →
    revision N+1 → per-template HOTL promotion at exactly its threshold → human demotion;
  - the licence test reports 0 forbidden, copyleft or unknown packages;
  - `rig/metis/` validates.

### v0.2.0 — Real models, calibrated (Stage 0 completion) — BUILT, awaiting TJ T0-T5
> Mission `missions/release-0.2.0/` (OPR.0.2.0): **11 slices, all audited**, mission closed at
> `22c3b71` on `feature/hakf-v0.2.0`. **Replans (4):** R228 (an empty seed is approved; bootstrap
> refuses only a graph with nodes), R229 (`hakf curate` uses `config/triage.yaml`), R230/R231 (a
> non-positive price is refused before spend; charge key `cost_usd`), R232 (dspy 3.5.0 reaches
> Anthropic natively, so no lock change); stories STORY-0006..0009.
> - **Result:** `UV_OFFLINE=1 uv run --frozen pytest -q` gives 616 passed, 7 skipped.
> - **Not tagged or pushed.** The tag waits on TJ-run T0-T5, which TJ runs in a separate worktree.
>   The lead then merges v0.2.0 to `main`, tags and pushes, and merges it forward into v0.3.0.
> - TJ's answers, relayed by `advisor-lead@kernel` on row `qitem-20261125135038-a95c7e9aebc834fb`,
>   are cited as (TJ, v0.2.0 Qn X).
- **Overnight-buildable** (no credentials, no network, no TJ; all tests offline) — all built and audited:
  - [x] **Follow-up fixes:**
    - the trust gate follows mission R1: any flag with `node_refs` blocks, whatever its kind;
    - carried-bundle dedupe under the writer lock;
    - a human-only `hakf discard` (an append-only record, no store-ABC change);
    - `approve` refuses an empty seed bundle;
    - `min_provenance_refs >= 1`;
    - the numpy/scipy bundled `libgfortran`/`libquadmath` recorded as `bundled_runtime` notes, pinned by
      a test (TJ, v0.2.0 Q4 A).
  - [x] **NLI configuration and adapter:**
    - per-model `temperature`/`label_order`/`calibrated` in `config/triage.yaml`;
    - the `CrossEncoderNLIScorer` adapter takes `device=cpu`, `local_files_only=True` and
      `token=False`;
    - the CLI default scorer becomes `mock` (TJ, v0.2.0 Q3 A).
  - [x] **The T\* calibration harness** `hakf calibrate nli`:
    - numpy-only NLL fit, with a split half for evaluation;
    - ECE over 15 bins, a reliability report and a label-order check;
    - it proposes a config patch and never writes config;
    - the dev sets are MNLI `dev_mismatched` **and** SNLI `dev` (TJ, v0.2.0 Q1 B, not the recommendation),
      read from local files TJ provides;
    - one T\* per model, with ECE reported per set and pooled.
  - [x] **Judge cost metering:**
    - `config/prices.yaml` (USD per Mtok, keyed by model id, with `source`/`as_of`);
    - `DspyJudge` records real tokens and cost;
    - `hakf validate` refuses an unpriced judge model;
    - a spend cap `HAKF_LIVE_MAX_USD` (default $5; TJ, Q6 A) fails closed.
  - [x] **`hakf bench triage`** (Stage B per claim), and `benchmarks/baseline-v0.2.0.json` holding the
        packet, Stage A and mock triage numbers. `bench packet` alone never calls a model, so
        re-baselining it "with real models" measured nothing.
  - [x] **The live harness:** calibration, the golden rerun and the triage bench, all
        `@pytest.mark.live`, plus a mock-vs-live route diff. Outputs go to
        `tests/candidate_outputs/v0.2.0/<run_id>/`.
  - [x] **Docs:** restore the README's source-authority list, a live-run runbook, and the CHANGELOG.
- **TJ-run** (TJ's environment and credentials; no seat runs or promotes these). The exact commands are in
  mission `release-0.2.0` §3 and the README runbook:
  - [x] **T0:** (done, f886b07, 2026-11-26) enter real, positive prices for the three judge models in `config/prices.yaml`
        before any live run (the build seats write `0.0` placeholders marked `unverified`; no
        price comes from a model's memory). `HAKF_ACCEPT_UNVERIFIED_PRICES=1` only waives the
        missing source citation; a zero or negative price is always refused before spend
        (mission R230).
  - [x] **T1:** (done by TJ, 2026-11-26) `hf download` ModernCE `-base-nli` and `-large-nli`. Both run on the CPU torch already
        locked; ONNX and GPU move to v0.5.0 (TJ, v0.2.0 Q2 A).
  - [x] **T2:** (done by TJ, 2026-11-26) fetch the MNLI `dev_mismatched` and SNLI `dev` files.
  - [x] **T3:** (done, run 20261126T005437Z-70e602, 2026-11-26, 2 passed; applied in eb18223) the live calibration and triage bench.
  - [x] **T4:** the live golden rerun in **shadow mode**: mocks drive all 12 steps, while real NLI and
        real judges see the same inputs and are recorded; step 11 shadows NLI only. The locked dspy
        3.5.0 reaches Anthropic natively (its vendored `lm15`), so no provider package is added
        (mission R232). T4 stays on the v0.2.0 tag gate (TJ, R201 A).
  - [x] **T5:** TJ reviews `tests/candidate_outputs/`, applies T\* and the baseline, and triages each
        route divergence in the Change Log.
- [ ] **Credentials (RT-M06):**
  - the live run is **TJ-run**;
  - HAKF reads credentials only from the environment and never reads the HF token file;
  - HAKF never downloads weights or datasets.
- **Not in v0.2.0:**
  - the model-backed `NodeSynthesizer` moves to v0.4.0 (TJ, v0.2.0 Q7 A);
  - routing-threshold retuning moves to v0.5.0, and carries the rule that an `nli` CONTRADICTION needs an
    aligned sentence (or a retrieval floor). Test it against the 59 claim hashes of v0.2.0 T4 run
    `20261127T184118Z-d580c2`.
- **Done when** (MP-2: each item is a test or a record):
  - **T\* fitted:** a TJ-applied T\* for `-base` is in `config/triage.yaml`, with
    `calibrated.model_revision` set, `ece_after ≤ ece_before` and `label_order_suspect: false`
    (record: `calibrated.model_revision` is **null**; the scorer reported no commit hash, TJ accepted
    null at D1-D3, eb18223, and the value is not changed);
  - **live run recorded** (T4; TJ, R201 A): shadow mode completed all 12 steps,
    every started judge call was charged, spend ≤ the cap, and the secret scan is clean;
  - **triaged:** each `route_diff.json` row with `diverged: true` has a Change Log line naming its
    `claim_hash`, the mock→live route and a disposition (`accept-live` | `threshold-v0.5.0` | `bug`);
  - **H6:** `tests/unit/test_protocols_frozen.py` (a snapshot taken at the v0.1.0 tree) passes.
  - The mission can close on the overnight slices; **the v0.2.0 tag waits for T0-T5.**

### v0.3.0 — Live engineering loop: GitHub and Slack (Stage 1)
> Draft PRD: `spec/active/Draft_PRD.md` (spec-architect, 2026-11-25; base `22c3b71`, branch
> `feature/hakf-v0.3.0`). TJ answered v0.3.0 Q1-Q6 (answers row
> `qitem-20261125161515-f11c4daeb00bdf13`): Q1 C, Q2 B, Q3 B (not the recommendations), Q4 A, Q5 A,
> Q6 A. Cited as (TJ, v0.3.0 Qn X).
- **Overnight-buildable** (no credentials; all tests offline against synthetic fixtures shaped like
  the documented API responses and events; the network only in the one lock-change slice):
  - [ ] A connector `domain` key on every connector entry; the default stays `general`, so existing
        ids do not change (R41 follow-up).
  - [ ] **The Stage A secret scanner:** a versioned token-pattern table plus an entropy rule over each
        chunk's text, section path and meta, run before anything is written. A hit quarantines the
        chunk by hash and raises a flag; the match is never written anywhere (logs, flags, SQLite,
        exceptions, test output).
  - [ ] An injectable HTTP transport (stdlib `urllib`, fixture transport for tests, `Retry-After`
        backoff) and an env-only credential reader whose value never prints.
  - [ ] **One lock-change slice** (TJ, v0.3.0 Q1 C; a one-time network grant for that slice only,
        R201 A rules): `slack-sdk` in `[slack]` and `gidgethub` in `[github]`. The licences are
        verified from the actual wheels, including gidgethub's transitive tree. New allowlist entries
        are marked pending TJ review. Any failure means no lock change, and the connectors fall back
        to stdlib REST and polling only.
  - [ ] **GitHub:** `github_git` (local `git log` as a subprocess, never a network git command) and
        `github_api` (issues, PRs and comments through `gidgethub.sansio` over the HAKF transport;
        TJ, v0.3.0 Q2 B). **Decision (MP-304):** the earlier "local `git` diff first" is narrowed:
        a commit is ingested as subject, body and changed paths, with diffs only for files matching
        the repo entry's `include` globs (default none), because diffs are where secrets live.
  - [ ] **Slack:** Socket Mode push via slack-sdk's built-in client (an `xapp-` app token; `hakf
        watch slack` is the long-running process; TJ, v0.3.0 Q3 B), with Web API polling and the
        72 h lookback as backfill on start and on every reconnect. Edits become new chunks. Deletions
        become tombstones whose flag blocks HOTL for the citing nodes' templates.
  - [ ] An in-house SRT chunker beside the existing VTT chunker.
  - [ ] `hakf ingest` over every configured connector, `hakf watch slack`, `hakf quarantine list`,
        `hakf scan-secrets`.
  - [x] **Data erasure (RT-M03):** a human-only `hakf purge node|source`: a dry-run plan with a sha,
        `--apply --plan-sha` with a TTY confirm and the target typed back, fixed lock order, a new
        revision first, every retained snapshot rewritten (TJ, v0.3.0 Q5 A), bundles/flags/resolutions/work
        items removed, SQLite scrubbed (`secure_delete`, `VACUUM`), a re-ingest denylist, and a
        `queue/purges.jsonl` tombstone holding hashes only. A source purge removes every citing node
        with all its versions (TJ, v0.3.0 Q4 A).
        Purge is a separate `Purgeable` protocol, not an ABC change (H6).
        Ticked 2026-11-27: the D30-0001 fix (slice 14, 29a9af7, audited f3bee09); TJ's manual purge re-run on a fresh copy at f3bee09 passed (`purge 8f2316706bfe30bc done: revision 0 -> 1`).
  - [ ] **Bench:** `bench packet --under-ingest` (paired idle vs ingest p95; TJ, v0.3.0 Q6 A); `baseline_for`
        from an explicit `--baseline-for` (default from `hakf.__version__`; resolve R311) and a relative `--out` against the working directory (slice 08
        audit, deviations 3-4); `benchmarks/baseline-v0.3.0.json`.
  - [ ] The TJ-run live harness for L1-L3 (`@pytest.mark.live`; the instance root must be outside
        the repository).
  - [ ] Docs: README connector setup and the L0-L4 runbook; CHANGELOG. **The `0.3.0` version
        bump is not a slice** (resolve R311): it is the lead's release step before the tag, after the
        v0.2.0 merge-forward, as v0.2.0's was.
- **TJ-run** (TJ's tokens, a TJ-chosen test channel and test repository; outputs to
  `tests/candidate_outputs/v0.3.0/<run_id>/`; no seat runs or promotes them):
  - [ ] **L0:** a Slack app with Socket Mode (an `xapp-` app token, a read-only bot token) and a
        read-only fine-grained GitHub PAT for one test repository, in env vars the instance config
        names. TJ invites the bot to the test channel (MP-306).
  - [ ] **L1:** a synthetic Slack thread (one reply edited, one deleted) → staging bundle, tombstone
        and flag (mock NLI and judges; no spend).
  - [ ] **L2:** a synthetic commit and an issue comment → staging bundle.
  - [ ] **L3:** packet p95 measured while a second process runs `hakf ingest` over the configured
        connectors, curates and stages in a loop (`--load instance`; it does not rely on the
        watcher, which polls only on reconnect; MP-306).
  - [ ] **L4:** TJ reviews the outputs and records the result in the Change Log.
- **Not in v0.3.0:** `webvtt-py`, `pysrt` (GPL-3.0, unverified), `markdown-it-py` as the chunker
  (it would change every existing chunk hash), `dlt`, `PyGithub` (LGPL-3.0, unverified) and any
  async HTTP client. Purge never reaches copies outside the instance root (backups, an
  operator's git history of the instance, the original source); it says so on every apply.
- **Done when** (each item is a test or a record):
  - **tested offline:** the scanner (no planted token byte appears in any log, flag, SQLite file,
    exception or output) and purge (a canary planted across 3 revisions is found nowhere by a byte
    search of the whole instance root, SQLite pages included, outside the original source file; the
    plan sha, human gate, journal resume and crash matrix pass; MP-303);
  - **L1/L2:** the curator turns a live Slack thread and a GitHub commit into auditable staging
    bundles whose provenance resolves to the Slack ts and the commit sha;
  - **L3:** packet p95 while ingesting is ≤ 1.10 × the idle p95 on the same machine in the same
    session (TJ, v0.3.0 Q6 A; the v0.2.0 baseline is recorded beside it);
  - **H6:** `tests/unit/test_protocols_frozen.py` passes unchanged; `uv.lock` changes only by the
    verified `[slack]`/`[github]` packages and the `hakf` self-entry version.
  - The mission closes on slices 1-13 audited (13 is the R342 purge-ledger slice), none of which waits on TJ or on v0.2.0 (MP-302,
    resolve R311); **the v0.3.0 tag waits for the v0.2.0 tag, the lead's merge-forward, L0-L4 and
    the lead's 0.3.0 release step.**

### Test and evaluation point releases: v0.3.1 to v0.3.4, then v0.4.1 (TJ, TE Q1-Q4)
> Source: `~/.hacf/plans/hakf-test-eval/BRIEF.md` (advisor-lead@kernel, 2026-11-25), relayed on row
> `qitem-20261125192851-2046dcf68c7884c6`. It holds TJ's decisions TE Q1-Q4, cited as (TJ, TE Qn).
> The Gemini living plan and build prompt beside it are **input, not spec**. Where they conflict with
> this plan or TJ's earlier decisions, the earlier decisions win.
> **Order (TJ, TE Q1):** v0.3.1 starts after mission `release-0.3.0` closes. Each release runs the
> normal Draft PRD → red team → resolve process.
>
> **Rules for all five releases.** These are the Gemini conflicts, settled:
> - **`hypernetx` stays the opt-in `[hnx]` extra** (TJ, Q5). It is not a test or eval dependency.
> - **`dspy` stays in `[judge]`** (TJ, Q2 A). Nothing on the offline path imports it. The record/replay
>   cassettes sit at the `Judge` protocol, not at `dspy.LM`.
> - **Runtimes are CPU-only until v0.5.0** (TJ, v0.2.0 Q2 A). That means no ONNX, CUDA or MPS, so every
>   latency gate before v0.5.0 is a CPU torch gate. Gemini's GPU and ONNX numbers are parked for v0.5.0.
> - **HAKF never downloads weights or datasets** (RT-M06). Each eval loader reads local files that TJ
>   fetches.
> - **Reuse the existing Tier A.** It already has `MockNLIScorer`, mock judges, the golden slice,
>   `CanonGuard`, the store contract suite, the snapshot and crash tests, and the licence guard. Add
>   only what is missing.
> - **No new markers.** Gemini's tiers map onto the existing markers:
>   - Tier A is the default offline suite;
>   - Tier B is `live_offline` (local weights, socket guard on);
>   - Tier C is `live` (network or credentials, `HAKF_LIVE=1`).
> - **The Gemini judge is a harness-neutral adapter** behind the existing `Judge` protocol (TJ, TE Q2).
>   It is a seat or external judge reached by a request/verdict file handoff or a command adapter.
>   HAKF stays standalone (no runtime dependency on OpenRig). The OpenRig wiring for the Gemini seat
>   lives in `rig/metis/`. Other providers (Ola: DeepSeek/Qwen/GLM/Kimi) are a configuration slot only.
> - **Gates: measure, then enforce** (TJ, TE Q4). Gemini's numbers become config thresholds. The first
>   live run of a release records a baseline and reports pass/fail. TJ reviews them, and they block
>   from the next release on.
> - **Corpus licences** (TJ, TE Q3):
>   - only the **10 CC BY papers** are used;
>   - for AIMNet2-NSE that is the published ANIE version (`10.1002/anie.202516763`);
>   - the corpus holds derived facts plus short attributed quotes, with an ATTRIBUTION/NOTICE file;
>   - **the PDFs are never committed**;
>   - chemistry facts go only in the Context projection, and governance (owner, authority, triggers,
>     HITL/HOTL gates) only in the Kinetic projection;
>   - no Terray content.
> - **The CC BY-NC-ND denylist.** Both NC-ND items, chemrxiv.15010937_v1 (AutoMeKin) and
>   chemrxiv-2025-kdg6n-v2 (the AIMNet2-NSE preprint), are on a DOI denylist, and a test enforces it.
>   The Gemini plan missed the second one.
> - The forbidden list stays as it is. RAGAS, DeepEval and the rest are never imported.

#### v0.3.1 — Test tiers, eval skeleton and the `chem-cat-opt-v1` corpus — RELEASED (0.3.1, 2026-12-04; tag pending the lead's release step)

> Built on `feature/hakf-v0.3.1`: 8 slices audited (01-07 and the G6 replan slice 08, R31-34), 2 replans (R31-27..R31-33, R31-34), PROPOSED as STORY-0015 and STORY-0016. Offline suite 1435 passed, 57 skipped (`58b1454`).
- [ ] **Re-verify each licence at source before use** (TJ, TE Q3). The source is the publisher's licence
      statement for each of the 10 DOIs. The PDF's own text (the advisor's check) is not enough.
      Record the URL, licence and date checked in the ATTRIBUTION file. This is the first task of the
      corpus slice, before any corpus file is written (MP-06).
      **Decided (TJ, OQ-TE3 B):** the corpus slice gets a one-time network grant under R201 A rules.
      It reads only the 10 DOI landing pages and records the URL, licence and date in
      `ATTRIBUTION.md`. TJ reviews the result. A page that refuses the fetch falls back to TJ checking
      it by hand.
- [ ] **Tier mapping.**
  - Document the Tier A/B/C mapping onto the existing markers in the README and `pyproject.toml`
    comments.
  - Record the offline suite's wall-clock time. The <15 s target is a measurement first (TJ, TE Q4).
  - *Refinement:* the default suite is already 600+ tests, so v0.3.1 measures before it enforces. If
    the whole suite misses 15 s, the architect proposes a named fast subset at the v0.3.1 Draft rather
    than cutting tests (OQ-TE4).
  - **Settled at the v0.3.1 Draft (OQ-TE4, architect):** the full offline suite measured **60.0 s**
    (1261 passed, 57 skipped, serial, 2026-11-25). Tier A stays the whole default suite. **Tier A-fast**
    is a named, path-based subset (no new marker) printed by `uv run python -m evals.time_offline` (stdlib-only, R31-17) and quoted
    in README. v0.3.1 records both times; TJ reviews them at the tag (T3); v0.3.2 enforces Tier A-fast
    ≤ 15 s and a full-suite budget TJ sets. No `pytest-xdist` (it would change `uv.lock`).
  - The `extras` marker belongs to none of the tiers: it runs separately in `.venv-extras` with
    `-m extras` (MP-04).
- [ ] **The `evals/` skeleton.** `evals/schemas.py` (pydantic `EvalSample`, `MutationRecord`,
      `NLIEvalReport`, `JudgeEvalReport`, `UXEvalReport`) plus a reports directory.
  - Reports go to `tests/candidate_outputs/<version>/<run_id>/`, as the live harness already does,
    and a human promotes them.
  - Thresholds live in config (`config/evals.yaml`), never in code.
- [ ] **The `chem-cat-opt-v1` corpus.**
  - *Refinement:* it is a second **example instance**, `examples/chem-cat-opt-v1/`, in HAKF's own
    on-disk format (canon templates, versioned node files, edge files), beside `examples/reaction-screening/`.
    It is not Gemini's free-standing `seed_nodes.yaml`. That way `hakf validate`, `hakf bootstrap`, the
    packet and the existing contract tests run on it unchanged.
  - *Refinement (v0.3.1 Draft):* no production path authors hyperedges, so the instance ships a
    `gold/` graph (`gold/nodes/*.md` versioned node files, `gold/edges/*.yaml` authored edges) that
    `evals/corpus.py` stages and promotes through the store API, beside `sources/papers/` (derived
    facts, quotes ≤ 40 words, ≤ 5 per paper) and `sources/policy/` (synthetic governance).
  - Authored from the papers by a build seat. Gemini's `chem_cat_opt_v1_seed_corpus.yaml` was never
    provided.
  - Coupling `self_cross`/`inter` edges bind Context thresholds to Kinetic gates (instance policy,
    never "the paper requires"; corrected at resolve, MP-03/R31-11): an element outside AIMNet2-NSE's 14
    trained elements → escalate to DFT, HITL; ≤ 20 % soluble yield with mostly gaseous products → human
    search-space redesign; a cheap-method descriptor below R² 0.7 against DFT → not used for screening
    until reviewed.
    - *Resolve (R31-05):* the split is at node level. Context-only nodes cite paper sources; every node
      with a `kinetic` dimension cites only synthetic governance sources and has no digit in its Kinetic
      fields or Context summary; the chemistry→governance link is only the `inter` edge.
    - *Correction (v0.3.1 Draft):* Kinetic gates are the instance's own **synthetic** policy and are
      never attributed to a paper. The "Z > 36 → escalate" rule is not in Gee 2025 (it is a train/test
      split by charge and by elements beyond Kr); the 20 % soluble-yield intervention is in Pennel et al.
  - With `ATTRIBUTION.md`/`NOTICE` listing each DOI, its authors, its licence and what was derived.
  - With `evals/fixtures/chem_cat_opt_v1/nli_calibration_pairs.jsonl`, whose pairs cite a node id and
    a source DOI.
- [ ] **The DOI denylist** (`licenses/doi_denylist.toml`) and a test.
  - The test fails if any denylisted DOI, or any DOI not in the attribution allowlist, appears
    anywhere under `examples/` or `evals/`.
  - It also fails if any `*.pdf` is tracked in git.
- [ ] **The Golden 8 as named E2E tests** (`tests/integration/test_e2e_golden_8.py`), one function per
      scenario.
  - *Resolve (MP-02):* all eight run on `chem-cat-opt-v1` with their own setup through the existing
    verbs (`make_world` gains an `example`). That is new coverage on a second instance rather than
    duplication, and `test_golden_slice.py` and `tests/live/replay.py` stay byte-identical, so the
    shadow replay is unaffected.
  - Three tests are new:
    - 32 concurrent readers of `assemble_context_packet` during an atomic N → N+1 promotion. The test
      asserts zero `JSONDecodeError`/`FileNotFoundError` and monotonic revisions.
    - A transitive ACL leak through an `inter` edge from a `public` Kinetic SOP to a `restricted:*`
      Context node. The test asserts that no title, summary, URI or provenance string of the
      restricted node leaks.
    - Numeric divergence on chemistry units: one kcal/mol and one % divergence taken from the corpus
      values, plus Gemini's literal pairs (22.5 → 28.0 kcal/mol, ee ≥ 90.0 % → 80.0 %) as synthetic
      in-test strings that cite no DOI; each gives `CONTRADICTION` with high entailment logits (MP-05).
  - *Resolve (R31-07):* a new test that fails is a finding. The slice stops (`xfail(strict=True)` with
    the defect id, repro in NOTES) and the lead replans a separate fix slice. No v0.3.1 slice changes
    `src/`.
- **TJ-run:**
  - [x] Review the licence records in `ATTRIBUTION.md`. (TJ 2026-12-04: all ten Confirmed CC BY; `checked_by = tj-reviewed`.)
  - [x] Check by hand any DOI page that refused the fetch (TJ, OQ-TE3 B). (TJ 2026-12-04: nine refused pages confirmed CC BY; status `tj-verified`.)
  - [x] T3: review the Tier A and Tier A-fast baselines and set v0.3.2's full-suite budget (TE Q4). (TJ 2026-12-04: approved; Tier A ≤ 120 s, Tier A-fast ≤ 15 s.)
- **Done when:**
  - the instance ships `hakf init` output at revision 0 (R21), and `hakf validate` on a copy of the
    instance prints `valid` (MP-01);
  - the denylist test and the no-PDF test pass;
  - the Golden 8 pass offline;
  - the offline wall-clock time is recorded in the release record;
  - the licence test reports 0 forbidden packages and `uv.lock` is unchanged;
  - `tests/unit/test_protocols_frozen.py` passes unchanged.

#### v0.3.2 — The adversarial mutator and judge record/replay — RELEASED (0.3.2, 2026-12-04; tag pending the lead's release step)

> Built on `feature/hakf-v0.3.2`: 7 slices audited (last 860c735), 1 replan (53a4294, slice 07 for D32-0401 and D32-0402, under TJ's one-time exception to ADR-0023, recorded as ADR-0028, PROPOSED). Offline suite 1771 passed, 59 skipped. Tier A timing is at risk (113.76 s and 117.29 s against 120 s); `evals.time_gate` has not run on a quiet host.
- [ ] **`evals/mutator.py`** (`AdversarialMutator`) has six operators, each with a ground-truth label:
  - `MUT-NUM`: thresholds moved ±15-40 %, expecting Stage B `CONTRADICTION`;
  - `MUT-TEMP`: higher-authority and equal-authority conflicting pairs, expecting supersede or
    `ESCALATE_TO_HUMAN`;
  - `MUT-KIN`: the human gate stripped, or `decision_authority: autonomous` while HITL, expecting
    Stage C `REJECT`;
  - `MUT-PROV`: a modal verb changed in `quote_snippet`, or `source_hash` changed, expecting `REJECT`
    with `provenance_grounded=False`;
  - `MUT-ACL`: a restricted node on an `inter` edge, expecting 0 leaked substrings;
  - `MUT-CANON`: an unregistered family, expecting rejection by `TemplateRegistry`; a `tier: 0` node,
    expecting the human route (the HOTL approve path raises `NeedsHuman`, "touches the Canon (tier 0)");
    a `canon/` write without a confirmer, expecting `CanonGuard`'s `CanonViolation`. *Correction (v0.3.2
    resolve, R32-11, MP-06):* nothing rejects a tier-0 node; sending it to a human is the designed behaviour.
  - The mutator is seeded and deterministic, and runs over the `chem-cat-opt-v1` instance.
  - `python -m evals.mutator --verify-self-test` generates every class and checks its labels.
  - *Refinement (v0.3.2 Draft):* labels are computed from the gold graph, the Canon authority table and the
    template registry; per-case randomness is `sha256(seed, operator, node, index)`; mutations are generated,
    not committed, and a pinned seed-0 digest proves determinism. Mutated paper-derived text carries its DOI
    and `modified: true`, and the NOTICE files say changes were made (CC BY). *Resolve (R32-12, R32-15):*
    `MUT-TEMP` "higher" is a `decision_record` ratified in the test's instance copy (unratified ones are
    `doc`); `MUT-KIN`'s label is an operator rule.
- [ ] **Offline routing tests** for the operators that need no model: `MUT-NUM` (numeric divergence),
      `MUT-TEMP` (authority order), `MUT-ACL` and `MUT-CANON`. Each runs against the real pipeline
      with mocks. `MUT-KIN` and `MUT-PROV` are judged in v0.3.4.
      *Refinement:* the deterministic provenance gate is also tested offline on every `MUT-PROV` case
      (`provenance_grounded=False`) when the source is in `JudgeContext.sources`; with the source absent the
      check does not read the text (a recorded gap, MP-01). Model judging of `MUT-KIN`/`MUT-PROV` stays in v0.3.4.
- [ ] **Judge record/replay cassettes.**
  - A `CassetteJudge` wraps any `Judge`. Its key is the sha256 of the judge id, the model id, a prompt id and
    the canonical inputs the model sees, with instance-root paths in `local_fs:` source ids normalised (they
    are absolute per run, so a raw key never hits). The prompt id is **derived** from the persona
    instructions, the signature and the model settings, not passed freehand (MP-02). The key covers
    DspyJudge-shaped judges; v0.3.4 extends it to the context a seat judge reads before that judge records
    (R32-07). It lives in `evals/cassette.py` (no `src/` change, ADR-0023). A miss is
    `JudgeError(kind="other")`, so `JudgeError` is unchanged (H6).
  - `HAKF_CASSETTE_MODE=replay` is the default, and a cassette miss fails closed (`JudgeError`).
    `record` runs only under `live`.
  - TJ, Q1 A: *"Recorded into `tests/candidate_outputs/v0.3.2/<run_id>/cassettes/`; TJ promotes them to
    `tests/fixtures/cassettes/` with a MANIFEST. The v0.3.0 scanner and the env-value scan run before every
    write, and a test scans every committed cassette."* The MANIFEST records each promoted file's sha256 and
    replay refuses a mismatch; any write holding a host path (home, temp, repo, instance root) is refused
    (MP-03, R32-01, R32-04). TJ, RT-3209 C: a stale manifest skips in Tier A and fails under
    `HAKF_CASSETTE_STRICT=1`, which the mission-close and tag checks set.
  - *Refinement:* Gemini put the cassette at `dspy.LM`. At the `Judge` protocol it needs no dspy on
    the offline path (TJ, Q2 A), and the v0.3.4 seat judge records and replays through the same
    wrapper.
- **TJ-run:**
  - [x] R0: the v0.2.0 T0 prices are merged forward; recording cannot spend before that (R230). (Met: non-zero prices in `config/prices.yaml`.)
  - [x] Record the cassettes live against the existing Anthropic judges (TJ, Q2 A: golden shadow replay
        calls only, ~30, under `HAKF_LIVE_MAX_USD=5`; mutation cassettes in v0.3.4). The cap is per run;
        a re-run reuses an earlier run's valid cassettes via `HAKF_CASSETTE_PRIOR_RUN` and shows the
        chain's cumulative spend (MP-05, R32-02).
  - [x] Review the cassettes in `tests/candidate_outputs/`. TJ promotes them to `tests/fixtures/`. (R1 run `20261204T191236Z-69ab70`, 24 of 24 cassettes, $0.212351; R2 promoted at `aba9fd2`.)
- **Done when:**
  - the mutator self-test passes;
  - the four offline operators route to their labels in the offline suite;
  - a replay run of the golden slice makes no network call;
  - the cassette miss and secret tests pass;
  - TJ, Q3 A: `evals.time_gate` exits 0 with Tier A-fast ≤ 15 s and Tier A ≤ 120 s enforced (TJ, TE Q4);
    non-finite threshold bounds are rejected. *Resolve (R32-29, MP-04):* the gate is `uv run python -m
    evals.time_gate` (`time_offline` stays stdlib-only); any pytest failure wins with its own code, else
    breach 10, unknown (host load) 11, pass 0; the load guard applies only to a breach and its threshold
    lives in `config/evals.yaml`; unknown never satisfies mission close or the tag. *Met 2026-12-04 on `bb88727`:
    exit 0, Tier A median 114.64 s, Tier A-fast 3.26 s.*
  - Tag (TJ, Q4 A): the tag waits for TJ's record and promote plus a seat-run offline replay pass
    (`HAKF_CASSETTE_STRICT=1`, passes not skips); tags go in order (v0.2.0, v0.3.0, v0.3.1 first). *Met 2026-12-04:
    replay PASSED on `aba9fd2` and `bb88727`; v0.2.0, v0.3.0 and v0.3.1 tagged.*

#### v0.3.3 — Tier B: the in-domain NLI evaluation

> Draft PRD (archived by resolve; copy at `~/.hacf/metis-hakf-hacf/drafts/release-0.3.3/`) (base `322acce`, branch `feature/hakf-v0.3.3`; TJ, row
> `qitem-20261204160348-9c94f4504094b567`, "Full build"). *Refinement (v0.3.3 Draft):* the eval is
> `evals/nli_eval.py` plus a `live_offline` test, one case per model (no `src/` change, ADR-0023;
> TJ E1 A). Each pair is routed through the real `StageBTriageEngine` against a one-node index
> whose text is the premise, from a fail-closed cache of batched logits (reverse pass only for the veto
> band). Gated ECE is the configured T on the dev eval half; T\* refit is shown, not applied. `MUT-NUM`
> recall routes the 17 seed-0 cases with retrieval over the gold nodes. Gated leaves come from the
> configured model on in-domain data (TJ E4 A); MNLI/SNLI stay aggregates only. Three overnight
> slices, ≤ 1.1 s of Tier A in all. ContractNLI/SciNLI/RAGTruth are dropped and recorded (TJ E2 A); they can return later, for example in v0.3.4. TJ E3 A: two queued jobs, base then large.
> *Compiled (resolve, row `qitem-20261204175557-87566fb2`):* mission `missions/release-0.3.3/`
> (OPR.0.3.3), slices 01 `nli-eval-core`, 02 `nli-eval-calibration-latency-mutations`, 03
> `nli-eval-report-and-live`; trade-off log R33-01..R33-22 in its SPEC §5.0. Red team H1: chemistry
> recall and SKIP yield are reported in sentence form **and** whole-node form; TJ picks the gating form at R2.
- [ ] **`evals/nli_eval.py`** plus `tests/live/test_nli_eval_live.py` (`live_offline`, CPU torch, one model
  per process, ids `base` and `large`). No `hakf eval` CLI verb (TJ E1 A).
  - It routes through `StageBTriageEngine` the chemistry NLI pairs, MNLI `dev_mismatched` and SNLI `dev`
    (TJ, v0.2.0 Q1 B; aggregates only), and the v0.3.2 `MUT-NUM`/`MUT-TEMP` mutations.
  - *Refinement:* it calls `hakf.calibrate`'s `fit_temperature`, `ece` and `split_half` on the cached dev
    logits; it does not run `hakf calibrate nli` and adds no second fitter. The recomputed ECE must match the
    stored `calibrated.ece` and `n` (integrity check, R33-05).
- [ ] **The metrics, measured against `config/evals.yaml`** (TJ, TE Q4: measure, then enforce):
  - contradiction recall (Gemini: ≥ 0.96);
  - `MUT-NUM` recall (Gemini: 1.00);
  - contradiction precision;
  - SKIP precision and yield (Gemini: ≥ 0.98 precision);
  - ECE at the configured T on the dev eval half (Gemini: ≤ 0.05);
  - **CPU** p95 for a batch of 16 pairs, in two shapes (sentence pairs, and whole node × claim). The bound
    is set from the first measurement, because Gemini's 450 ms assumed ONNX.
  - n, miss count and a Wilson 95 % interval beside every rate.
- **Datasets beyond MNLI/SNLI:** ContractNLI, SciNLI and RAGTruth are **dropped for v0.3.3** (TJ E2 A),
  recorded as dropped, not permanently excluded; a later release (for example v0.3.4) may bring one back
  under a licence check. Nothing is fetched for v0.3.3.
- **TJ-run:**
  - [x] R1: run the eval as two host-queue jobs, base then large (TJ E3 A; the README "R1 (v0.3.3)" block).
  - [x] R2: review the reports. TJ sets which leaves block in v0.3.4, the premise form and latency shape
        that gate, the latency bound, whether part of the chemistry pairs is held out from v0.5.0 tuning, any
        temperature patch, and the large job's `--ram-mb`.
- **Done when:**
  - [x] the eval runs offline on TJ's machine with the socket guard on and `UV_OFFLINE=1`;
  - [x] a report holding every `nli` leaf, its bound and `would_pass` is in `tests/candidate_outputs/v0.3.3/`;
  - [x] TJ's review is recorded in the Change Log;
  - [x] the default triage config stays unchanged unless TJ applies a patch.

#### v0.3.4 — Tier C: the cross-vendor judge evaluation
- *Carried from v0.3.3 R2 (TJ, row `qitem-20261205013249-b82fabd2`):* D1-D4 and D6 go into this plan, D4 (the held-out half of the 116 chemistry pairs) first. The release is parked until TJ lifts the hold.
- [ ] **The seat/external judge adapter** behind `Judge` (TJ, TE Q2), with two transports:
  - **a file handoff:** HAKF writes a request JSON and waits, with a timeout, for a verdict JSON that
    matches the `Outcome` schema;
  - **a command:** a configured argv, request on stdin and verdict on stdout.
  - A timeout, a malformed verdict or a schema miss raises `JudgeError` and fails closed.
  - The adapter has no OpenRig import. `rig/metis/` gains the Gemini reviewer seat and its wiring,
    validated with `rig agent validate`.
  - **Decided (TJ, OQ-TE1):** the Gemini reviewer is an OpenRig seat on the **Antigravity (`agy`)
    community harness**.
    - The harness needs **OpenRig ≥ 0.7.22**. Its example is
      `daemon/docs/reference/community-harness-examples/agy/openrig-agy-launch`, plus the
      community-harness presets, launcher and runner.
    - It is a community example, not a Google-supported integration.
    - `rig/metis/` carries the agy seat wiring and cites the 0.7.22 preset as the tested version.
    - The seat answers through the file handoff or the command adapter, so HAKF itself does not
      depend on agy or OpenRig.
- [ ] **The heterogeneous panel in `config/judges.yaml`.**
  - `SchemaProvenanceAuditor` is `claude-haiku-5-5`, with a configured `max_prompt_tokens` (Gemini:
    100 000) checked before dispatch.
  - `KineticCompletenessReviewer` is the Gemini seat judge.
  - `ContradictionCritic` is `claude-opus-5-5`.
  - The panel is configuration, not code. An Ola profile slot exists in config only.
- [ ] **`hakf eval judges`** (or `evals/run_judge_eval.py`), `live`. It runs over clean updates and the
      v0.3.2 mutations, and reports:
  - invariant precision and recall per invariant;
  - the clean false-reject rate;
  - the parent-vs-candidate catch rate;
  - Fleiss' κ;
  - cost.
  - *Refinement:* each persona judges different invariants, so per-invariant κ is undefined. κ is
    computed over the shared overall verdict (ACCEPT/REVISE/REJECT/ESCALATE) only, and the report
    says so.
- [ ] **Cost.**
  - Metered judges are charged from `config/prices.yaml` under `HAKF_LIVE_MAX_USD`, as in v0.2.0.
  - A seat judge is subscription use. Its tokens are recorded when it reports them, and it is never
    priced from memory.
  - **Decided (TJ, OQ-TE2 A):** the $/update gate covers metered judges only. The seat judge's
    tokens are shown beside the gate and never priced.
- **TJ-run:**
  - [ ] **G0:** OpenRig ≥ 0.7.22 is installed. TJ then launches the agy seat and signs it in (TJ,
        OQ-TE1).
    - The OpenRig upgrade (tj-intel is on 0.7.21) is a separate ops decision for TJ and the
      operator. It is never done from the Metis rig.
    - Record any gaps found in the agy example in the Change Log. TJ gives that feedback to the
      OpenRig developers.
  - [ ] **G1:** the live judge eval under the spend cap.
  - [ ] **G2:** TJ reviews the scorecard. Its baselines become blocking in the next release (TJ, TE Q4).
- **Done when:**
  - the adapter's fail-closed tests pass offline;
  - the golden slice passes with the seat judge replayed from cassettes;
  - `rig/metis/` validates;
  - G1's scorecard is recorded with its κ definition stated;
  - HAKF runs with OpenRig absent (a test);
  - `uv.lock` is unchanged, or changed only by a verified, allowlisted package.

### v0.4.0 — Documents, drives and the external instance (Stage 2a)
- [ ] `docling-parse` document ingestion, with multi-paragraph chunks (v0.1.0 Stage A chunks are
      single paragraphs, so labelled `Owner:` lines must share the claim's paragraph).
- [ ] A model-backed `NodeSynthesizer` (moved from v0.2.0; TJ, Q7 A) and a real `Embedder`
      behind the existing protocols.
- [ ] OneDrive/SharePoint (`msgraph-sdk` `/delta`) and Google Drive (`gdrive-fsspec`) incremental
      connectors.
- [ ] Hardened external instance roots: the instance lives outside the repository, with a
      guard that refuses to run an instance inside the framework repo's git tree unless it is marked
      `example: true`.
- [ ] **Authenticated scopes (RT-M01).** The MCP server derives scopes from operator-bound identity
      (a per-seat config or a token → scopes map), never from the caller's argument. This must land
      before v0.5.0 puts confidential content behind scopes.
- [ ] **`decay_rate` semantics and Canon migration (RT-M09):**
  - each rate gets a re-verification interval in config, and stale nodes carry a packet warning;
  - tooling to amend a template (a ratified Tier 0 change) and migrate existing nodes to it.

  Both land before TJ authors templates in v0.5.0.
- **Done when:**
  - a document and a drive change each reach a staging bundle;
  - the external-instance guard is tested;
  - a caller that misstates its scopes gets only its bound scopes (test);
  - a template amendment migrates a fixture instance.

#### v0.4.1 — The agent-UX flywheel evaluation (TJ, TE Q1)
> This release follows v0.4.0 because it needs v0.4.0's model-backed `NodeSynthesizer` and real
> `Embedder`. The rules at the top of the v0.3.1-v0.3.4 section apply.
- [ ] **`hakf eval agent-ux`** (or `evals/run_agent_ux_eval.py`), `live`, over `chem-cat-opt-v1`.
  - It is a 3-run simulated Worker campaign: Run 1 starts cold and sparse and raises gap flags, the
    curator updates, then Run 2 and Run 3 follow.
  - The judges are the v0.3.4 panel.
- [ ] **The metrics, gated from config** (TJ, TE Q4: measure, then enforce):
  - the `gap_flag_rate` reduction from Run 1 to Run 3 (Gemini: ≥ 60 %);
  - dual-projection subgraph completeness (Gemini: ≥ 0.90);
  - the HOTL false-promotion and rollback rate (Gemini: ≤ 0.02).
  - **Hard zeros from the first run:** ACL and Canon leakage = 0, and token-budget adherence = 1.00.
    These are invariants, not calibrations, and their offline tests already exist.
- [ ] **Measured over the authenticated scopes of v0.4.0 (RT-M01)**, not over caller-supplied scopes.
- **TJ-run:**
  - [ ] The live campaign under the spend cap.
  - [ ] TJ reviews the UX report.
- **Done when:**
  - the campaign report is in `tests/candidate_outputs/v0.4.1/`, with leakage 0 and budget adherence
    1.00;
  - the `gap_flag_rate` baseline is recorded and reviewed by TJ;
  - the offline suite and the protocol snapshot are unchanged.

### v0.5.0 — Domain proving ground: Terray R&D (Stage 2b)
- [ ] TJ authors the Tier 0 canon templates for comp-chem / drug-discovery workflows in a private
      instance.
- [ ] Tier 1 seeding with `hakf bootstrap` over Terray sources.
- [ ] Calibrate T\* on 200+ in-domain pairs, and retune the routing thresholds from the v0.2.0 route
      divergences. An `nli` CONTRADICTION needs an aligned sentence (or a retrieval floor); test it
      against the 59 claim hashes of v0.2.0 T4 run `20261127T184118Z-d580c2`.
- [ ] The ONNX and GPU NLI runtimes, if in-domain throughput needs them (TJ, v0.2.0 Q2 A).
- [ ] Graduate a proven template to HOTL.
- **Done when:**
  - the first Terray workflow runs end to end through HITL;
  - at least one recurring workflow operates in HOTL with zero rollback regressions over its
    threshold window.
- **Definitions (RT-M02):**
  - A *rollback regression* is any of these, for that template within the window: a HOTL-promoted
    node later reverted or superseded by a human; a demotion caused by a contradiction; an
    ESCALATE/REJECT.
  - The *evidence* is an export of that template's `trust_ledger.json` history, with node ids hashed,
    the threshold, the window dates and TJ's sign-off. It is stored in the private instance, and its
    sha256 is recorded in the public release notes.

### v0.6.0 — Embedded store: LadybugDB (Stage 3a)
- [ ] `LadybugStore` (MIT; verify the licence and release health at the start of the milestone).
  Reified `:Hyperedge`, `:PARTICIPATES_IN {role}`, FTS and vectors.
- [ ] It passes the store contract suite written in v0.1.0.
- [ ] **Contingency (RT-M08):** if OQ-7 finds LadybugDB unhealthy, build an SQLite-backed store instead
      (stdlib, no licence risk).
- **Done when:**
  - the contract suite passes on both stores;
  - MVCC read snapshots hold under one writer and 20 concurrent readers.

### v0.7.0 — Hardening
- [ ] An ACL and Canon security review.
- [ ] Cryptographic signing of ratification records (`ssh-keygen -Y sign` or `git commit -S`). v0.1.0
      ships TTY-confirmed records plus Canon-hash drift detection.
- [ ] CODEOWNERS on the private remote for `canon/`.
- [ ] A network-served MCP (HTTP/SSE) with auth, on top of v0.4.0's identity binding.
- [ ] The licence test in every release.
- [ ] Fuzz the template validator and the edge compiler.
- [ ] Freeze the tool-surface schema (versioned).
- **Done when** no open P0/P1 finding remains.

### v0.8.0 — Release candidate
- [ ] Documentation:
  - a quick start;
  - an instance-authoring guide;
  - a canon-steward guide;
  - the OpenRig `metis` rig guide.
- [ ] The API is frozen and the migration notes are written.
- [ ] TJ reviews the allowlist entries marked "pending TJ review" (138 at v0.1.0), as a release
      gate (TJ, v0.2.0 Q5 B).
- [ ] Distribution (RT-M10): the fresh user clones `origin` (private today) or unpacks a release
      tarball. Whether to make the repository public or publish to PyPI is TJ's decision at this
      milestone.
- **Done when** a fresh user on a clean machine reaches a working golden slice from the README alone.

### v1.0.0 — The bar (stated, testable)
v1.0.0 ships when **all** of the following hold. Each item is a test or a recorded check:
1. The offline suite passes with the network disabled. Ruff is clean. The licence test reports 0
   forbidden, copyleft or unknown packages over `uv.lock`.
2. The golden slice passes offline (mocks) **and** in a recorded live run (real NLI + judges).
3. At least one real Terray recurring workflow has operated in **HOTL** with zero rollback
   regressions (as defined in v0.5.0) for its template's full threshold window. It runs in a private
   instance outside the repository, and its evidence export's sha256 is in the release notes.
4. Live Slack and GitHub connectors produce staging bundles without packet p95 regression.
5. `GitMarkdownStore` and one embedded transactional store pass the store contract suite. The plan
   is `LadybugStore`, with an SQLite store as the fallback (RT-M08). PostgreSQL is **not** part of
   the bar (TJ, Q3 A).
6. The tool-surface schema is versioned and frozen, with a compatibility test.
7. `rig/metis/` validates with the then-current OpenRig, and HAKF runs with OpenRig absent.
8. ACL holds against a caller that misstates its scopes, through authenticated binding (a test;
   RT-M01).
9. `hakf purge` removes a planted secret from every node version, snapshot, flag and processed-chunk
   record (a test; RT-M03).

### Post-1.0
#### v1.1.0 — Concurrent store: PostgreSQL + pgvector (seed Stage 3b; TJ, Q3 A)
- [ ] `PostgresPgvectorStore` with multi-writer MVCC, HNSW, domain-sharded parallel curators and a Redis
      `graph_revision` cache.
- **Done when** load tests confirm read/write isolation across 100+ simulated readers with continuous
  ingestion, and the store passes the same contract suite.

#### v1.x, unscheduled (RT-23)
- The SkillAdam SOP optimisation loop and any DSPy optimiser/compile step for judges. In v0.x, judges
  are fixed signatures.

## Known Constraints & Open Questions

### Constraints

**Licensing**
- MIT only. No copyleft, no MPL-in-wheel, no non-commercial or source-available terms.
  - MPL-2.0 is allowed only as an unmodified, separately installed dependency (TJ, Q7 A).
  - GPL `igraph` is allowed only through the opt-in `[hnx]` extra, never bundled (TJ, Q5).
  - No NVIDIA proprietary wheels in the lock: `[triage]` takes CPU-only torch (TJ, Q6 A).
- Forbidden, never installed, referenced or copied:
  - `kuzu`
  - `neo4j`
  - `markitdown` / `markitdown-ocr`
  - `apache/opendal` wheels
  - `guardrails-ai`
  - `Bespoke-MiniCheck-7B`
  - `HHEM-2.3`
  - `modelcontextprotocol/servers-archived`
  - any `kortix-ai/CompanyOS` code

**Repository**
- Private remote `origin` = `github.com/tjmustard/metis-hakf`. TJ (row
  `qitem-20261125061443-d93fb7dbedf01756`): "Push: NOTHING during planning. After planning, push main
  plus an annotated tag only when a version passes its verdict and checks". The lead pushes; no other
  seat does. Never push secrets.

**Bundled runtime libraries.** TJ accepted the GPL/LGPL-family runtime libraries that the numpy/scipy
Linux wheels declare (`libgfortran`, GPL-3.0 + GCC Runtime Library Exception; `libquadmath`,
LGPL-2.1+) as named `bundled_runtime` notes on the allowlist, pinned by a test (TJ, v0.2.0 Q4 A). The
notes are recorded **per locked version**, from what each wheel's licence file names. They are not a
fixed pair: numpy 2.5.5, for example, names libgfortran only. A version whose wheel could not be
inspected offline is marked pending TJ review (MP-3, RT-213).

**Tests and models**
- Offline CI: mock NLI scorers and mock judges are the test default. Model downloads and live
  connectors are opt-in only.
- Model ids are configuration (judges and NLI), never code.
- HOTL promotion follows each template's own `min_consecutive_passes`.

**Canon and graph**
- Tier 0 Canon mutation is human-only.
- Readers see only promoted snapshots filtered by `caller_scopes`.

**Secrets and data**
- Never read or print the HF token, Slack tokens or `.env` values. Live credentials are TJ's to
  provide, from v0.2.0 (the TJ-run live judges) on.
- Confidential domain content never enters this repository.

### Open questions
- **Decided by TJ, 2026-11-25** (question row `qitem-20261125054802-68116c63eb725123`; answers row
  `qitem-20261125060700-dea7d8e2835f7167`, relayed verbatim by `advisor-lead@kernel`):
  - **Q1, the golden slice** (was seed OQ2): "Q1 C: reaction-screening fidelity escalation, synthetic comp-chem
    (recommended)."
  - **Q2, `dspy`:** "Q2 A: dspy moves to a [judge] extra; the core has a Judge protocol with mock judges
    (recommended)."
  - **Q3, Postgres:** "Q3 A: Postgres/pgvector, multi-writer and Redis go to v1.x, not v1.0.0 (recommended)."
  - **Q4, `kinetic_sop`:** "Q4 B (NOT the recommendation): keep 'Context Projection' as a required section, and
    change kinetic_sop's required_dimensions to both context and kinetic. This is a Tier 0 canon change
    authorised by TJ."
- **Decided by TJ, 2026-11-25** (question row `qitem-20261125061821-c3b260084664c588`; answers row
  `qitem-20261125062651-7897551fa5c439fd`, relayed by `advisor-lead@kernel`):
  - **Q5, HyperNetX:** "Own index + optional extra". The core gets HAKF's own index; `hakf[hnx]` is
    opt-in and separately installed, with a README GPL notice; `igraph` is the named exception for
    `[hnx]` only.
  - **Q6:** A. `[triage]` takes CPU-only torch, so no `nvidia-*` is in the lock.
  - **Q7:** A. MPL-2.0 only as an unmodified, separately installed dependency.
  - **Q8:** A. `kinetic_sop` also requires `context_projection.summary` and `self_cross_relations`
    (Tier 0, TJ-authorised).
  - **No objection from TJ** to resolve's settlements of RT-08 (versioned node files), RT-13
    (`trust_state` as a staging stamp) and RT-M09 (moved to v0.4.0).
- **OQ-5 (ask at v0.4.0/v0.5.0, not now): confidential Terray content.** Choose between:
  - (a) a private external instance root on Terray-controlled storage;
  - (b) fixtures-only synthetic analogues in the repo plus a private instance.
- **OQ-6 (v0.3.0): the GitHub API client.** `PyGithub` vs `gidgethub` vs `dlt`. Decide after a
  transitive licence audit.
  **Decided (TJ, v0.3.0 Q2 B):** `gidgethub` (Apache-2.0) in `[github]`, used through
  `gidgethub.sansio`; its licence and transitive tree are verified from the wheels in v0.3.0's
  lock-change slice.
- **Decided by TJ, 2026-11-25: OQ-TE1 to OQ-TE3 (the test and eval releases).** The questions row was
  `qitem-20261125193151-8edd0526a91ef9e2`. The answers row, relayed by `advisor-lead@kernel`, is
  `qitem-20261125195609-c6adba7f9c277407`.
  - **OQ-TE1, the Gemini seat runtime.** TJ: "It need rig v0.7.22". The seat runs on the OpenRig
    0.7.22 Antigravity (`agy`) community harness. This was not one of the three options offered.
    The OpenRig upgrade is a separate ops step.
  - **OQ-TE2: A.** The $/update gate covers metered judges only. The seat judge's tokens are recorded
    and never priced.
  - **OQ-TE3: B.** A one-time network grant to read the 10 DOI pages, with TJ reviewing.
- **OQ-TE4 (ask at v0.3.1's architect stage, after measuring).** If the whole offline suite misses
  15 s, should Tier A be a named fast subset?
- **OQ-7 (v0.6.0): LadybugDB health.** Licence and release cadence must be re-verified before
  committing. Kuzu's archival is the precedent.
- **Resolved, seed OQ1 (the rig YAML format):** `rig spec validate` on the seed `rig.yaml` reports
  "name is required … nodes is required"; `rig agent validate` on a seed seat reports "name …
  version: required". They become real RigSpec/AgentSpec files in v0.1.0, validated with the
  installed OpenRig 0.7.21.

## The Graveyard

Carried from the seed (2026-11-24), unchanged:
- The candidate names HACF (Context) and HASF.
- `kuzu`, `Neo4j CE`, `CompanyOS` code and `markitdown`.
- Raw scalar float consensus for judges.
- `opendal` wheels and `servers-archived`.
- `Bespoke-MiniCheck-7B`, `HHEM-2.3`, `InFi-Check`, `guardrails-ai`, and runtime `RAGAS`/`DeepEval`.
- The reasons are in the seed plan.

New (2026-11-25):
- **A hard-coded judge model (`claude-sonnet-4-6` in spec §4.2).** Discarded: judge models are
  configuration, and the defaults are the current `claude-*-5-5` ids.
- **A single "20 passes → HOTL" constant (seed BUILD_PROMPT Step 6).** Discarded: each template's
  own `min_consecutive_passes` (15/20/25) governs.
- **Slack as the v0.1.0 E2E source (seed Step 6).** Discarded for v0.1.0: the golden slice uses a
  local transcript, because live Slack needs credentials and network. Slack is v0.3.0.
- **The seed `rig/metis/*.yaml` key set (`rig_name`, `seats`, `seat_name` …).** Discarded: it is
  not OpenRig RigSpec/AgentSpec format and fails `rig spec validate`.
- **All of BUILD_PROMPT Steps 1-6 in one release.** Discarded: live Slack/GitHub/cloud connectors and
  docling move to v0.3.0 and v0.4.0.
- **HyperNetX as a core dependency (seed §2/§3).** Discarded (TJ, Q5): releases from 2.3.0 hard-require
  GPL `igraph`. It survives only as the opt-in `[hnx]` adapter.
- **"Local only, no GitHub remote" (brief, 2026-11-25).** Replaced by TJ's private remote with no push
  during planning (row `qitem-20261125061443-d93fb7dbedf01756`).

## Custom Commands
- `status`: output the Living Master Plan in full, unabridged.
- `deepdive <topic>`: pause plan updates and explore `<topic>` exhaustively from first principles,
  proposing plan updates at the end.
- `newcommand <name> <description>`: register a new custom command in this section and honour it in
  future turns.

## Change Log
- `2026-11-24`: (seed) Plan initialised. Named HAKF/Metis. Audits done. Spec v0.1.1 → v0.1.3. Handoff
  package built. See `incoming/handoff-v0.1.3/HAKF_Living_Master_Plan.md`.
- `2026-11-25`: Project created at `~/PROJECTS/hakf` (local only; HACF v0.6.6 installed at `da61bda`;
  rig `metis-hakf-hacf`).
- `2026-11-25`: Rebased the roadmap onto release versions v0.1.0 → v1.0.0 and stated a testable v1.0.0
  bar.
  - Scope cut from v0.1.0: the Slack, GitHub, msgraph, gdrive and docling connectors and live models.
  - Added H6 (mocks first) and H7 (framework ≠ instance).
- `2026-11-25`: Licences re-verified via the PyPI JSON API and the HF model API.
  - `dlt` is Apache-2.0 (1.32.0) and deferred to v0.3.0.
  - `mcp` (MIT) was added for the stdio adapter.
  - `hypernetx`'s classifier/licence-field mismatch is flagged for a LICENSE-file check.
- `2026-11-25`: Seed OQ1 resolved: the seed rig YAML fails OpenRig validation, so it is converted in
  v0.1.0.
- `2026-11-25`: Q1-Q4 sent to TJ (row `qitem-20261125054802-68116c63eb725123`).
- `2026-11-25`: TJ answered Q1 C, Q2 A, Q3 A and Q4 B.
  - PostgreSQL moves to v1.1.0, so hardening is v0.7.0 and the release candidate is v0.8.0.
  - `kinetic_sop` requires both dimensions.
  - Future Metis TJ questions go to `advisor-lead@kernel`.
- `2026-11-25`: Resolve (spec-resolve, row `qitem-20261125061607-5147d4fb`) compiled the v0.1.0 mission
  `missions/release-0.1.0/`: OPR.0.1.0, 15 slices, lint at `--min-confidence 9` exits 0, undispatched.
  - TJ answered Q5-Q8 (answers row `qitem-20261125062651-7897551fa5c439fd`). H1 and H5 are updated,
    and HyperNetX moves to the Graveyard as a core dependency.
  - The master-plan findings RT-M01 to RT-M11 are applied:
    - M01: authenticated scopes at v0.4.0, bar item 8;
    - M02: "rollback regression" and its evidence defined at v0.5.0 and in bar item 3;
    - M03: purge and a secret scanner at v0.3.0, bar item 9;
    - M04: the store contract suite in v0.1.0;
    - M05: a latency baseline in v0.1.0, re-baselined at v0.2.0;
    - M06: the v0.2.0 live run is TJ-run;
    - M07: "core" defined as the frozen protocols;
    - M08: an SQLite fallback for LadybugDB;
    - M09: `decay_rate` and Canon migration at v0.4.0;
    - M10: how the v0.8.0 fresh user gets the code;
    - M11: `schema_version` from v0.1.0.
  - RT-23 also lands its deferred scope: the SkillAdam/optimiser loop (v1.x), the network MCP,
    signing and CODEOWNERS (v0.7.0), and auth (v0.4.0).
  - The repository constraint now reflects TJ's private remote.
- `2026-11-25`: **v0.1.0 done.**
  - Mission `release-0.1.0` closed at `f82eb52`:
    - 17 slices audited (15 planned, plus 16 and 17 from replans R41 and R43);
    - 5 replans (R40-R44, STORY-0001..0005);
    - 443 passed and 4 skipped offline;
    - the golden slice passes offline with mocks;
    - the ledger has 15 nodes, all clean.
  - The push is held on a TJ trailer question (row `qitem-20261125084729-85671b15f09f47a7`).
- `2026-11-25`: **v0.2.0 architected** (spec-architect, row `qitem-20261125101152-bad02c96`); the
  Draft PRD is `spec/active/Draft_PRD.md`.
  - v0.2.0 is split into overnight-buildable slices and TJ-run steps T1-T5. The tag waits for T3-T5.
  - Bench: `bench packet` calls no model, so a new `hakf bench triage` carries the real-model
    baseline.
  - The plan line "`-large-nli` (GPU/MPS)" conflicts with Q6 A (CPU-only torch). Both models run on
    CPU (TJ, v0.2.0 Q2 A).
  - The v0.1.0 follow-ups are placed:
    - into v0.2.0: R1 trust-gate reconcile, carried-bundle dedupe, the discard verb and empty-seed
      refusal, `min_provenance_refs >= 1`, the stale `label_order` comments, the CLI default scorer,
      and the README authority list;
    - the connector `domain` key goes to v0.3.0;
    - multi-paragraph chunks go to v0.4.0;
    - the model-backed synthesizer moves v0.2.0 → v0.4.0 (TJ, v0.2.0 Q7 A);
    - the allowlist TJ review is a v0.8.0 gate (TJ, v0.2.0 Q5 B);
    - the numpy/scipy bundled libraries are a constraint (TJ, v0.2.0 Q4 A).
  - Not placed in a version, with their owners:
    - the R29 `uv export --no-extras` text: closed, and the v0.1.0 test uses `--frozen --no-dev
      --no-hashes`;
    - the fadaab6 trailer: with TJ;
    - the `.git/info/exclude` entries: the lead's.
  - v0.2.0 Q1-Q7 were sent as one batched row to `advisor-lead@kernel`.
- `2026-11-25`: **TJ answered v0.2.0 Q1-Q7** (a new series, not the v0.1.0 Q1-Q8) (question row `qitem-20261125101756-c8ae8ea7bcb6ca77`; answers row
  `qitem-20261125135038-a95c7e9aebc834fb`, relayed by `advisor-lead@kernel`): Q1 B, Q2 A, Q3 A, Q4 A, Q5 B,
  Q6 A, Q7 A.
  - **v0.2.0 Q1 B was not the recommendation:** "MultiNLI dev_mismatched PLUS SNLI dev (CC BY-SA 4.0)". T\*
    calibrates on both sets, with ECE per set and pooled.
  - The Draft PRD is updated and ready for the red team.
- `2026-11-25`: **v0.2.0 resolved and compiled** (spec-resolve, row `qitem-20261125140054-28e93c56`).
  - **v0.1.0 record corrected (MP-1):**
    - `f82eb52` was rewritten message-only to `6c63702` (identical trees);
    - v0.1.0 is merged to `main` (`73fac65`), tagged `v0.1.0` and pushed;
    - the "push held" note above is historical.
  - **Mission:** `missions/release-0.2.0/` (OPR.0.2.0) on `feature/hakf-v0.2.0`, base `6c63702`. Not
    dispatched.
    - Slices 01-09 and 11 are compiled.
    - Slice 10 (the judge provider lock change) waits on TJ's R201 answer.
    - The trade-off log R201-R227 disposes of all 31 red-team findings.
  - **Decisions taken at resolve, from the artifacts:**
    - R205: T4 runs in shadow mode;
    - R213: the bundled-runtime notes are recorded per locked version;
    - R202-R204: the budget meter is process-wide, charges every started call, and parses its cap
      strictly;
    - R206/R207: discard refuses demotions and takes a curate-owned lock;
    - R214: a protocol snapshot test makes H6 mechanical.
  - **Plan edits:**
    - MP-2: the v0.2.0 Done-when is now testable;
    - MP-3: the bundled-runtime constraint is reworded;
    - MP-4: T0 (TJ confirms prices) is added, and R201's owner is named (TJ, via `advisor-lead@kernel`).
  - **Open (TJ, R201):** `uv.lock` has no Anthropic provider for `dspy` (`litellm` and `anthropic`
    are both dspy extras). Option A adds a lock-change slice, B moves T4 to v0.3.0, C has TJ change
    the lock himself.
- `2026-11-25`: **Replan R230/R231** (spec-resolve, from the slice 07 audit): with `0.0` placeholder
  prices and the unverified-price override, the $5 cap could never trip. A non-positive price is now
  refused before spend whatever the override says (slice 09). T0 requires TJ to enter real prices,
  and the override only waives the citation. R231 aligns the charge-row key to `cost_usd`.
- `2026-11-25`: **TJ answered R201: A** (row `qitem-20261125152416-0aafef068fc23309`, relayed by
  `advisor-lead@kernel`).
  - Slice 10 (`10-judge-provider-lock`) adds the `[judge]` Anthropic provider under a one-time
    network grant, preferring `dspy[anthropic]` over litellm.
  - New packages are marked pending TJ review, and any failing package means no lock change.
  - T4 stays on the v0.2.0 tag gate.
- `2026-11-25`: **Replan R232** (spec-resolve; builder halt on slice 10, row
  `qitem-20261125153130-1f93c09c`): RT-201's premise was false.
  - dspy 3.5.0 routes `anthropic/` natively through its vendored `lm15`, as checked from source and
    from a scratch env built on the unchanged lock.
  - **No lock change** (the lead's ruling, keeping TJ's intent).
  - Slice 10 now pins the native route in the live preflight and raises the `[judge]` floor to
    `dspy>=3.5.0` if the lock diff is one line.
- `2026-11-25`: **v0.3.0 architected** (spec-architect, row `qitem-20261125155132-b61306dfd50c0ae2`);
  the Draft PRD is `spec/active/Draft_PRD.md`, base `22c3b71`, branch `feature/hakf-v0.3.0`.
  - **v0.2.0 marked built, awaiting TJ T0-T5:** 11 slices audited, 4 replans (R228-R232), 616 passed
    and 7 skipped offline, mission closed at `22c3b71`; not tagged or pushed.
  - **Scope:** connector `domain` key; a Stage A secret scanner with quarantine; an injectable
    stdlib HTTP transport and env-only credentials; GitHub (`github_git` + `github_api`) and Slack
    (polling, lag-window lookback, edits, tombstones) connectors; SRT transcripts; `hakf ingest`;
    the human-only `hakf purge` with a plan sha, tombstone and re-ingest denylist; the ingest-load
    packet bench. Split as v0.2.0 was: 11 overnight slices and TJ-run L0-L4. The tag waits on L0-L4
    and on the v0.2.0 tag.
  - **No H6 finding:** purge is a separate `Purgeable` protocol, not a `HypergraphStore` change.
  - **Follow-ups placed:**
    - into v0.3.0: the connector `domain` key (slice 1); `bench packet --out`'s hard-coded
      `baseline_for` and relative `--out` (slice 9); the package version, still `0.1.0` at `22c3b71`
      (slice 11);
    - the stale mission `release-0.2.0` §3 T3 text (names `tests/live/` whole; the README is
      right): resolve appends an errata note to `missions/release-0.2.0/NOTES.md` when it compiles
      v0.3.0; no slice;
    - the README T1 claim that both ModernCE models are MIT: already checked against the HF model
      cards (mission `release-0.2.0` §5.6); closed;
    - TJ's: the 138 allowlist entries (v0.8.0 gate, TJ v0.2.0 Q5 B); lore approvals (ADR-0001..0013,
      STORY-0001..0009 PROPOSED); the commit-msg hook rule rejecting `Co-Authored-By` trailers; the
      check of `tests/candidate_outputs/`;
    - the lead's: the `.git/info/exclude` entries.
  - **v0.3.0 Q1-Q6 sent to TJ** as one batched row to `advisor-lead@kernel`: Q1 lock change (rec A:
    none), Q2 GitHub client (rec A: stdlib), Q3 Slack mode (rec A: polling), Q4 what a source purge
    removes (rec A: whole citing nodes), Q5 older snapshots (rec A: rewrite all retained), Q6 the
    p95 measure (rec A: paired same-session).
- `2026-11-25`: **TJ answered v0.3.0 Q1-Q6** (question row `qitem-20261125155823-93f4b087acdc0afc`;
  answers row `qitem-20261125161515-f11c4daeb00bdf13`, relayed by `advisor-lead@kernel`).
  - **Q1 C, Q2 B, Q3 B (not the recommendations):** `slack-sdk` in a `[slack]` extra for Socket Mode
    push, with polling and the 72 h lookback as backfill, and `gidgethub` in a `[github]` extra. There
    is one slice-scoped, one-time network grant under the R201 A rules: licences verified from the
    actual wheels, including gidgethub's transitive tree; new entries pending TJ review; no lock
    change if anything fails.
  - **Q4 A:** a purge removes every citing node with all its versions.
  - **Q5 A:** every retained snapshot is rewritten.
  - **Q6 A:** the p95 test is paired, on TJ's machine, in one session.
  - **Draft updated:** 12 slices, slice 4 being the lock change.
  - **Architect's choices within the answers:**
    - gidgethub is used through `gidgethub.sansio` over HAKF's sync transport, so no async HTTP
      client is added;
    - Socket Mode uses slack-sdk's built-in, stdlib-based client;
    - a fallback to stdlib REST and polling applies if the lock slice stops.
- `2026-11-25`: **v0.3.0 resolved** (spec-resolve, row `qitem-20261125162846-0bc9fe07`): mission
  `missions/release-0.3.0/` (OPR.0.3.0), compiled from the Draft and the RedTeam report (36 Draft
  findings, 6 plan findings; copies in `~/.hacf/metis-hakf-hacf/drafts/release-0.3.0/`). Every
  finding is disposed of in the mission's §5.0 (R301-R337, RMP).
  - **Purge:** a journal in `queue/purge-pending/` makes a crashed purge resumable (RT-301); one
    lock order covers every writer, and every writer refuses while a journal exists (RT-302);
    older snapshots are filtered, never recompiled, and keep their revision numbers (RT-304,
    RT-332); node ids are redacted in the plan and the human types back the plan sha (RT-305);
    `--apply` refuses in agent-harness environments (RT-328).
  - **RT-306 trust counters after a purge** went to TJ (row
    `qitem-20261125163121-36acf401f8a3c4b4`, recommendation A); slice 9 (purge) is compiled after
    the answer. The other 11 slices are compiled and lint clean.
  - **Version (RT-311):** the 0.3.0 bump left the build slices and is the lead's release step before
    the tag, so the mission close waits on nothing of TJ's; the bench stamp is an explicit
    `--baseline-for`.
  - **Plan fixes:** MP-301: the "Follow-ups placed" entry above numbers slices before slice 4 was
    inserted; read its slice 9 as slice 10 and its slice 11 as slice 12, and "11 overnight slices" as
    12. MP-302: Done-when corrected (the mission closes on slices 1-12). MP-303: the purge Done-when
    states the whole-root byte search. MP-304: the GitHub diff narrowing is recorded as a decision.
    MP-305: "4 replans R228-R232" is right as a count, since R230/R231 was one replan. MP-306: L0
    invites the bot; L3's load is a second-process `hakf ingest` loop.
  - **Errata:** mission `release-0.2.0` §3 T3 names `tests/live/` whole; a note in its `NOTES.md`
    says to target the files by path, as its README does.
- `2026-11-25`: **TJ answered RT-306: A** (row `qitem-20261125164727-bad39595f5477bf9`, relayed by
  `advisor-lead@kernel`): a purge leaves the trust counters and HITL/HOTL state unchanged and raises
  one advisory, non-blocking `purge_affected_template` flag per affected template. Slice 9 (purge)
  compiled; mission `release-0.3.0` now has all 12 slices compiled and lint clean.
- `2026-11-25`: **Replan R338** (spec-resolve; slice 02 audit note, row
  `qitem-20261125170753-38cbc562`): a plain sha256 of a source id or section path that is itself a
  secret was a confirmation oracle. Every identity hash HAKF stores about quarantined or purged
  content is now an HMAC with a per-instance random key (`queue/state/instance_hmac.key`), failing
  closed if the key is lost. Placed in slice 05 (quarantine) and slice 09 (purge); slice 02 stays
  audited. Pre-live, so existing quarantine rows are dropped once and re-derived.
- `2026-11-25`: **Test and evaluation point releases planned** (spec-architect, row
  `qitem-20261125192925-a0d88362`; brief `~/.hacf/plans/hakf-test-eval/BRIEF.md`; TJ, TE Q1-Q4). This
  is a plan edit only: no Draft PRD and no code. v0.3.1's Draft PRD starts after `release-0.3.0` closes.
  - **Added:** v0.3.1 (test tiers, the eval skeleton, the `chem-cat-opt-v1` corpus, the DOI denylist,
    the Golden 8), v0.3.2 (the mutator and judge cassettes), v0.3.3 (the Tier B NLI eval), v0.3.4 (the
    Tier C cross-vendor judge eval and the seat judge adapter) and v0.4.1 (the agent-UX flywheel).
    Also a stage-table row.
  - **Gemini conflicts carried, the earlier decisions winning:** `hypernetx` stays `[hnx]`; `dspy`
    stays `[judge]`; CPU-only latency gates until v0.5.0; HAKF never downloads (RT-M06); the existing
    Tier A and the `live`/`live_offline` markers are reused (A is the default suite, B is
    `live_offline`, C is `live`); the Gemini judge is a harness-neutral adapter behind `Judge`; HAKF
    stays standalone.
  - **Licences:** only the 10 CC BY papers, with the published ANIE version for AIMNet2-NSE. Other
    rules: ATTRIBUTION/NOTICE; the PDFs never committed; both CC BY-NC-ND items (chemrxiv.15010937_v1,
    chemrxiv-2025-kdg6n-v2) on a DOI denylist with a test; re-verification at source as a v0.3.1
    step. The PDFs were not read for this edit.
  - **Refinements to the brief's slicing, and why:**
    - The corpus is an example instance in HAKF's own format (`examples/chem-cat-opt-v1/`), not
      Gemini's free-standing `seed_nodes.yaml`. That lets `hakf validate`, bootstrap and the existing
      contract and golden machinery run on it unchanged.
    - The cassettes wrap the `Judge` protocol, not `dspy.LM`. The offline path then needs no dspy
      (TJ, Q2 A), and the v0.3.4 seat judge records and replays through the same wrapper.
    - The Tier B eval reuses v0.2.0's `hakf calibrate nli` for T\* and ECE, rather than adding a
      second fitter.
    - The <15 s offline target is measured in v0.3.1 and enforced from v0.3.2 (TE Q4). The default
      suite is already 600+ tests (OQ-TE4).
    - The Golden 8 call the existing golden-slice step helpers for the six scenarios already covered.
      Only the three named gaps are new tests.
    - Fleiss' κ is computed over the shared overall verdict only, because each persona judges
      different invariants.
    - ACL/Canon leakage = 0 and budget adherence = 1.00 are hard from v0.4.1's first run, not
      measured first, because they are invariants.
    - RAGTruth is dropped, like ContractNLI and SciNLI, unless its licence verifies.
    - Gemini's GPU/ONNX latency numbers are parked for v0.5.0.
  - **TJ questions:** OQ-TE1 to OQ-TE3 were asked now, in one row,
    `qitem-20261125193151-8edd0526a91ef9e2` to `advisor-lead@kernel`, because the Gemini seat has a
    setup lead time. OQ-TE4 waits for v0.3.1's architect stage.
- `2026-11-25`: **TJ answered OQ-TE1 to OQ-TE3** (row `qitem-20261125195609-c6adba7f9c277407`, relayed
  by `advisor-lead@kernel`).
  - **OQ-TE1:** the Gemini reviewer is an OpenRig seat on the 0.7.22 Antigravity (`agy`) community
    harness. That is not the recommended terminal-runtime option.
    - v0.3.4's G0 now starts with OpenRig ≥ 0.7.22 and TJ launching and signing in to the agy seat.
    - The upgrade from 0.7.21 is a separate ops decision and is never done from the Metis rig.
    - `rig/metis/` cites the 0.7.22 preset as tested.
    - HAKF still reaches the seat only through the harness-neutral adapter.
  - **OQ-TE2 A** and **OQ-TE3 B** were recorded in v0.3.4 and v0.3.1, as recommended.
  - Plan edit only, uncommitted.
- `2026-11-25`: **v0.3.0 built; awaiting TJ L0-L4 and the v0.2.0 tag** (desk-scribe, mission close `release-0.3.0`). All 13 slices audited; 5 replans (R338-R344) recorded as STORY-0010 to STORY-0014, PROPOSED. The entry above now says slices 1-13 (was 1-12). The 0.3.0 version bump is the lead's release step (R311).
- `2026-11-25`: **v0.3.1 Draft PRD written** (spec-architect, row `qitem-20261125203306-e411113f7bd55d15`;
  `spec/active/Draft_PRD.md`). No TJ question was needed.
  - **OQ-TE4 settled:** full offline suite measured at 60.0 s (1261 passed, 57 skipped); Tier A-fast is a
    named path subset, measured in v0.3.1, enforced from v0.3.2; TJ reviews both baselines at the tag (T3).
  - **Corpus:** a `gold/` graph of node and edge files beside the paper and policy sources; Kinetic
    governance is synthetic and never attributed to a paper (the "Z > 36 → escalate" rule is not in Gee
    2025). The DOI landing-page grant belongs to the `chem-cat-opt-v1` slice only.
  - Six slices: evals-skeleton, corpus-guard, chem-cat-opt-v1 (grant), nli-calibration-pairs, golden-8,
    tier-map-and-timing. Plan edit only, uncommitted.
- `2026-11-25`: **v0.3.1 resolved; mission `release-0.3.1` compiled** (spec-resolve, row
  `qitem-20261125205029-22fd3caf`; `missions/release-0.3.1/`, trade-off log §5.0 R31-01..R31-26 + RMP).
  No TJ question was needed: every finding was settled from the code, the papers and TJ's decisions.
  - **Seven slices:** 01 evals-skeleton, 02 corpus-guard, 03 corpus-sources (**the only network
    grant**: the 10 DOI landing pages, pinned procedure §5.7), 04 corpus-gold, 05 nli-calibration-pairs,
    06 golden-8, 07 tier-map-and-timing. The Draft's slice 03 was split into 03 (grant, sources,
    ATTRIBUTION) and 04 (instance, gold graph); 04 waits until no DOI is `pending-source-check`.
  - **Critical:** the instance ships `hakf init` revision 0 because `validate` fails without it and is
    read-only (R31-01, MP-01); gold provenance carries root-relative source ids that `publish_gold`
    rewrites, and a test asserts no id is skipped (R31-02).
  - **No `src/` change in v0.3.1** (R31-07): a failing new test stops the slice for a lead replan.
  - **Tag gate:** slices 01-07 audited; TJ T1 (ATTRIBUTION review, `checked_by = tj-reviewed`), T2
    (hand check of `refused` pages), T3 (timing baselines, v0.3.2 budget); v0.2.0 and v0.3.0 tagged first.
  - **Plan edits (MP-01..MP-06):** validate rationale and done-when; the Golden 8 sentence; the
    "Z > 36" example replaced by the corrected couplings; `extras` outside the tiers; numeric divergence
    from corpus values plus synthetic literals; "pre-build step" reworded; the R31-07 stop rule.
- **2026-11-25, v0.3.1 slice 07 (OPR.0.3.1.7), offline timing baseline:** Tier A median 91.26 s (min 89.96,
  1435 passed, 57 skipped); Tier A-fast median 3.31 s (min 3.28, 266 passed), Golden 8 file excluded. Measured
  in a held-quiet window (load1 10.77 residual at start, 2.54 at end, 20 cores). Nothing enforced (TE Q4);
  detail and an earlier contaminated run in `missions/release-0.3.1/NOTES.md` "Slice 07 timing baseline". For TJ's T3.
- `2026-11-26`: **v0.2.0 live T3 applied (T5 steps 1-3)**, on TJ's approval "All recommended" (D1-D3 A,
  advisor row `qitem-20261126025712-dda2d4fe6dd576d2`, relayed in `qitem-20261126025741-76485c83`).
  Calibration run `20261126T005437Z-70e602` (MNLI dev_mismatched + SNLI dev, 9,776 eval pairs;
  SNLI from the HF `stanfordnlp/snli` fallback, TJ's A, because nlp.stanford.edu refused connections).
  - `dleemiller/ModernCE-base-nli`: T* 1.405, ECE 0.0381 -> 0.0053, label_order not suspect;
    revision pinned to `0aa042c69d22274d7354f23005fb2da1709434af` (the T1 download, D2).
  - `dleemiller/ModernCE-large-nli`: T* 1.149, ECE 0.0114 -> 0.0038, label_order not suspect;
    revision pinned to `3108638018c4386f9edf92fa31519f16cee7b7a5` (the T1 download, D2).
  - `calibrated.model_revision` is null for both: the scorer reported no commit hash.
  - Live cross-encoder triage baseline promoted into `benchmarks/baseline-v0.2.0.json` under
    `triage` (D3): p50 1,790 ms, p95 36,892 ms per claim, 14 claims x 5 iterations, on a shared host.
- `2026-11-26`: **v0.3.1 built; awaiting TJ T1-T3 and the v0.2.0/v0.3.0 tags** (desk-scribe, mission close `release-0.3.1`). All 8 slices audited (58b1454); 2 replans (R31-27..R31-33, R31-34) recorded as STORY-0015 and STORY-0016, PROPOSED. The entry above is marked built; the v0.3.2 section is untouched.
- `2026-11-26`: **v0.3.2 Draft PRD and resolve** (spec-architect `qitem-20261126032126-53a88cfc`; TJ Q1-Q4 A on
  `qitem-20261126032908-4041f17289d94561`; spec-resolve `qitem-20261126034018-252fd99d`; TJ RT-3209 C on
  `qitem-20261126035055-f11439f0c8f21b2d`). Mission `release-0.3.2` (OPR.0.3.2), 6 slices, base d8ae0d6. v0.3.2
  section refined per the Draft's edits 1-8 and red-team MP-01..06: `MUT-CANON` tier 0 is a human route; cassette
  manifest digests and host-path refusal; derived prompt id; `evals.time_gate` exit codes and breach-only load guard;
  R0 precondition and per-run cap. Lore ADR-0025..0027 CANON (TJ, 0fc9ac8).
- `2026-11-26`: **v0.3.2 built; awaiting TJ R0-R2, ADR-0028 approval, the quiet-host `evals.time_gate` and the earlier tags** (desk-scribe, mission close `release-0.3.2`). All 7 slices audited (860c735). 1 replan (53a4294: slice 07, D32-0401 and D32-0402) recorded as STORY-0017, PROPOSED. The one-time exception to ADR-0023 covers only `src/hakf/curate/synth.py` (`_kinetic`) and `src/hakf/cli.py` (`watch_slack`); ADR-0028 is PROPOSED. The v0.3.2 section above is marked built; no other section was edited.
- `2026-11-27`: route divergence `faab539389ee6535354f4fe615ce75ecb25c5e62d4d9d496c899f69cf91738c9`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `92df676e503c8dd7d131b1ac12a1a0e619c29cb83a6120e13da06d04b8ade065`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `dc0b679a5f4a702a1dd7095e38459f34f5d468ac28c194f78e7d177010315494`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `24be5db76c741842cd7d3d33ccaf04132109b40af9dc93f9b3f5482fc17b71b2`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `75cd0aa4362c0232b17e1dcf6740049f3a5b784e293c932f9d599ccbf1c2ac2b`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `ea930a8412e576b156e6cc71ed3010b3f87796fcfabc9ee1bf23a0370f838504`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `cc887d6c142b8d367dfe231b90971cd2eefff968c6d0678306a7619b875d887a`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `1fc88d66223812d43487f2d46bc10dd3d77a769163ccbb5ba3b323da1db3290c`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `0f0c9e851f1ee0d61c0a3ba95e95a4876e3a3aa4eca092a7794d3192fc81349e`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `02428b4376334191daad768f41da2a8361ea62ccd24c9480cd469ac055d7251f`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `f01eae9e8be69f98f0b756354e1daa0403b03972ac6a71f30b2a4ca098dc4acf`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `9baac814540c8ef6cbe6643e17eece2035956411c8636094c9cd13e358d2d79c`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `741faf1bf8a3128704cd0c8e2bd4d84120a08d2f500aa402408e91352430a14e`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `a3348a78ca03e871338af53d5bf38555abd14d4ec540a6b64d64d85c2ef4a843`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `e726912b677462cffc16656a6f67d0b998ef23fc5a124765947a3f23372482f6`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `6ca69d669088f187bc730add1895bfec4111b2c69ec07a7873b8fcf125a7a70e`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `40be4111cd3d327ba983ba413824013ee3f04f1c2a318ff9529e129cc7fe680c`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `64e42702687b0a1457e29de8ddde59ec286d5b1e6b3546e97a5ed935e6519f96`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `a178a01a243a06716d794ec1bc9e6aa88d8bf79a5262e2e999bae8cf6b07d879`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `2afd35d266515377d7eb466d3c4518e9551298f748fdc40663863bac5a541fef`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `7f11d4e3791e44fe513efb2cfd05c9b61c6d4958182e235d017f48702df84e7c`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `386266eb3697e2c9f7bb1fc75a1f4be0c677d723395a64f8374c497aa55a9a52`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `f4c69db54cf789965d2d5709a973487f46ee6e419081df6347951ff6a3edd885`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `86dfa75a868ee8f75e92870c42576639b8f279e1e54f704689ca3676adc682bf`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `4eb2c549fa2ab4e373969b9d56e744542ff5a193fbb26d6d10fced13d3191b3a`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `7881ebb795d5a98f0ab9731d6e7862beff8190c6d6146a3c736513a660cda52d`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `01cf99d2a3158f3ee6a8a745cdf00696f248f40fbbca4d760939e8345999b19c`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `d00d0962d9bce79ac46e87436930f319ec91315678d7ecc2ff0a398c93939998`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `3c3729b80c203093c23798a6e11ead7b92875682413c0cbdff7d281555a4e8fc`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `b40344d05ed4ae4de1acb111bd9f942776b76fcb4f036fc8e03986e3b80a5ddb`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `d5139ad44d566868c754d631835fc0ea2e29f332c672d94784feb39d4d6a03b4`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `7cb635204bf6d9bf6fb54345f06691258069150ad6952cfaaa2c0455247dd29e`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `8b1d167b1749886a4f7265d76db8aa8174261dbd97db176bc98f6890a5b59e20`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `fbbe6b99ed917b330f795b187962667a0f95fcdfcdda2c8499ede4c94237a400`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `079908ada39ac86e80d370ed8e06904e8ba811dcf7cd3f18d5e9e1467d91ccc9`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `602b56e64c70fa1338ce52fe1a6eace3d84b0bd149553aca90feb17149adae91`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `e068b6a207ef73863deb8fe0a8c0d3c61caa1ddf1de4baa713ce75f9fce03502`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `1ad11679bb4d35f11beeec3410171244e0eac6c1fb9c9d644276f5a650b1b8d1`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `948924bc2993c781eb9981fd1e49cdd6720025fb9ee49dc884f9887f2f784d4c`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `164233f251030f31ded28f0125306574cdec5ee70728dbc2bb16a3deeca2d5af`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `f8c9be8bca85ab7b1fe926cbc20c52f23f2da69155e82dfccd90f113d4702d17`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `b369af57e1a992141657f0a3666d06c2c11775e50a4b5449ffcdae24bb4decab`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `235ce1e23ca8acc2116ac767ee58472bae7d118707a76d4c9d397bd10571bfc0`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `a91505b4f3ea60c8203cafa1b0acb6c776ef88d599c0e3d016e1b1a3706be146`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `bf4a18b52c910295d77f5cb1fecd19e3408d5aef96255de94cae8cd88065d01a`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `1d5dd037b1af68ed7c07f6bfec3d356dc687cec3e221e87688d1c043ee9c830b`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `5ebd242f6e214a3b29238b02f6e9c769fa80dedf0e5ba8574fb1728f3f46a712`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `262cfb25f02ad59d555e42963d666d02c6a0e4fe0c59925474c88827663acb19`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `b27964f166372237208896cf16632feb3e36bbd0c8294fe8463ab8f36f426ad0`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `71451cc081101833e6fec5fb25b5794a35382903b18dbf115aeaa0e161e34fb4`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `48c67c5c842be1b28f975f3629bb446c108f8d22334831efafc48651d4b06e24`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `f3cee594c85ed0bd949dd0078f4eaf30a41c4795dd638ba4f529168aa3abbcc8`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `db9cfa07e8936eda5f91810c0a69536d421798febad91ab4a80235c09b210d2b`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `5ae51be52cfb0828f4d72b80527ef6e7064cf85a0970d8b62b0ae817dba98418`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `11254d337e41dd9604570196058df151655b567c17e2357cfb71935f175f1cce`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `bf6c589e28dbd4e5af3edea2c0a4bc0c8762b341d24a71ab602ea024fddabf07`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `ae0851b32e63e8f2f933e06cb45a899ffa92315978fdee57f055d4921c4658e4`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `f0316f419e550796f0a6cf180bb3ba0fdd9730b9a505e6e6d1ba3f02809f4e1d`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: route divergence `193e12e787c4f6b0bd56cc374855c5be163f590dcb858fb8661126c78b3b7000`: `NOVEL_EXTENSION` -> `CONTRADICTION`: threshold-v0.5.0.
- `2026-11-27`: v0.2.0 T4 live golden rerun (shadow mode), run `20261127T184118Z-d580c2`: 1 passed in 677.64 s; spent $0.284436 of the $5 cap; step 5 check: 30 charges, all > 0. T5 step 4 decision (TJ, advisor row `qitem-20261127190738-a03c813b044ba67a`, verbatim): "A: threshold-v0.5.0, tag now (Recommended)". All 59 divergences are `threshold-v0.5.0`; cause and evidence in `triage.py:231` (diagnosis in the T5 drafts).
- `2026-11-27`: v0.3.0 L0-L4 (TJ): L1 run `20261127T193409Z-ce0404` 1 passed; L2 run `20261127T193554Z-960f8e` 2 passed; L3 gate_met true, ratio_p95 0.9953 (bench in the L1 run dir; baseline not promoted); L4 scan-secrets exit 0 (39 locations), quarantine empty, provenance resolves (msg-1795807963-602129 = Slack ts; commit-6f7459736e6e = 6f74597). Manual purge test: plan OK (1 node, 6 node files, 6 staged bundles, 1 chunk); `--apply` refused on a real tty: D30-0001 (`src/hakf/store/purge.py:187`), fixed in OPR.0.3.0.14 before the tag.
- `2026-11-27`: v0.3.0 purge re-run (TJ, advisor row `qitem-20261127201458-7332fa4f84adcf2e`, "purge OK"): on a fresh scratch copy at f3bee09, plan sha `8f2316706bfe30bc9f9f092278fe313dc7a6e4db9d8875ed8f261a8b5cd0545b` (1 node, 6 node files, 6 staged bundles, 1 chunk, 1 snapshot) applied with `purge 8f2316706bfe30bc done: revision 0 -> 1`, the 4 limit lines printed; the optional wrong-answer refusal not run. Closes D30-0001 (`tty_confirm` on a real terminal: R345 replan slice 14, fixed 29a9af7, audited f3bee09; STORY-0018 and ADR-0029 PROPOSED on feature/hakf-v0.3.2).
- `2026-12-04`: v0.3.3 Draft PRD written (spec-architect, row `qitem-20261204161007-dc1551714e210c36`) at `spec/active/Draft_PRD.md`: Tier B NLI eval in `evals/` with a `live_offline` test, three overnight slices (≤ 1.1 s Tier A), TJ steps R1 run and R2 review. TJ questions E1-E4 (home, extra datasets, large model, gated data) sent to advisor-lead@kernel; answers to be quoted in the Draft.
- `2026-12-04`: v0.3.3 TJ decisions (row `qitem-20261204161453-a8f892fa12d12c06`, relayed on `qitem-20261204174819-a7f3886d`), verbatim: E1 "evals/ script (Recommended)"; E2, after an ELI5, "Drop all three (Recommended)", recorded as dropped rather than permanently excluded; E3 "Two queued jobs (Recommended)"; E4 "Chemistry data (Recommended)". Draft PRD updated; slice 04 removed.
- `2026-12-04`: v0.3.3 resolved (spec-resolve, row `qitem-20261204175557-87566fb2`): mission `missions/release-0.3.3/` (OPR.0.3.3), 3 slices, Tier A budget ≤ 1.1 s. Red team 0C/2H/10M/10L, every High and Medium decided in R33-01..R33-22. Lead rulings: H1 both premise forms reported, TJ picks at R2; M3 settled by E4 A's text, integrity and label-order checks added; M4 hold-out to TJ's R2 list. The Draft's 116.35 s Tier A figure has no source and is replaced by the cited 113.76 s and 117.29 s readings (R33-12).
- `2026-12-04`: v0.3.1 TJ-run T1-T3 recorded (TJ, advisor row `qitem-20261204194148-7209526fee9d236c`, sign-off export sha256 6bb64d35f848b6ea9f20a0c520e6ae63c3e2c5ae3c714c184f8bd17d2ad00b6d): T1 approved the ten `licenses/corpus_sources.toml` and `ATTRIBUTION.md` records (`checked_by = tj-reviewed`); T2 hand-checked the nine refused DOI pages, all Confirmed CC BY (`status = tj-verified`; Xu stays `verified`); T3 approved the slice 07 baselines (Tier A median 91.26 s, Tier A-fast 3.31 s) with limits Tier A ≤ 120 s and Tier A-fast ≤ 15 s.
- `2026-12-04`: **v0.3.2 released** (desk-scribe, release commit on `feature/hakf-v0.3.2`; no tag or push by the seat). TJ-run R1 recorded 24 of 24 cassettes (run `20261204T191236Z-69ab70`, $0.212351 of a $1 cap), R2 promoted them at `aba9fd2` with the strict replay PASSED, and `evals.time_gate` exited 0 on `bb88727` (Tier A median 114.64 s, Tier A-fast 3.26 s). ADR-0028 is CANON; STORY-0018 and ADR-0029 remain PROPOSED.
- `2026-12-04`: v0.3.3 R1 run (advisor delegated answer, row `qitem-20261204225110-6ab93b84`, Q1 A; handback `qitem-20261205013109-e2c96cf4`), offline, rc 0, at `7221878`. Base `20261204T232022Z-f0ed04` (gating): contradiction recall 0.9167 (bound 0.96, 4 misses), MUT-NUM recall 1.00, contradiction precision 0.8148, SKIP precision 1.00, SKIP yield 0.7895, ECE 0.0053. Large `20261205T002749Z-13d901` (not gating): the same 4 recall misses, SKIP yield 0.7368 (bound 0.75). Latency unknown (host busy, load 1.0-1.2 against 0.75). Reports in `tests/candidate_outputs/v0.3.3/`.
- `2026-12-04`: v0.3.3 R2, TJ's six decisions (TJ, 12-05 ~01:45Z, row `qitem-20261205013249-b82fabd2`, answers `qitem-20261205013146-c1ab2e18`), all Recommended. D1 "Enforce 5; recall measure-only (Rec)": v0.3.4 enforces MUT-NUM recall, SKIP precision, ECE, contradiction precision and SKIP yield at today's bounds; contradiction recall stays measure-only with its bound changed to 0.90, and its 4 shared misses go to v0.5.0's routing work. D2 "Whole node (Rec)": the whole-node premise form gates recall and yield. D3 + D4 "No bound yet; hold out half (Rec)": no p95 bound yet, re-measure on the node16 shape in a quiet host window early in v0.3.4; a seeded half of the 116 chemistry pairs is held out before v0.5.0 tunes. D5 + D6 "No patch; large RAM 4096 (Rec)": no temperature patch; the large job's `--ram-mb` is 4096.
- `2026-12-04`: **v0.3.3 hold** (TJ, row `qitem-20261205013304-57383e6f54c37f9c`, 12-05 ~01:50Z), verbatim: "With the introduction of the TS project, I think we should put Metis on hold after its next slice is completed". Slice 04 (`OPR.0.3.3.4`) was that slice and is audited PASS at `4de378f`. Then, on row `qitem-20261205013944-f2fe221f`, verbatim: "Docs close now; park release (Rec)". The v0.3.3 release and the Saturday lore set are parked until TJ lifts the hold. No builds, heavy jobs or planning until then, and v0.3.4 does not start.
