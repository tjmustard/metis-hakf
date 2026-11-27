# HAKF Living Master Plan — v0.1.0 → v1.0.0

> Codename **Metis**. This file is the living plan. It supersedes the seed at
> `incoming/handoff-v0.1.3/HAKF_Living_Master_Plan.md`, which keeps the history before 2026-11-25.
> **v0.1.0 is built, audited and mission-closed** (`missions/release-0.1.0/`, OPR.0.1.0, 17 slices,
> 5 replans), merged to `main` (`73fac65`), tagged `v0.1.0` and pushed. Its closing commit is `6c63702`
> (the message-only rewrite of `f82eb52`; sha map in `missions/release-0.1.0/NOTES.md`). The release in
> planning is **v0.2.0**, compiled (not dispatched) as the mission `missions/release-0.2.0/SPEC.md`
> (OPR.0.2.0) on `feature/hakf-v0.2.0`. Its Draft PRD and red-team report are archived.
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

### v0.2.0 — Real models, calibrated (Stage 0 completion)
> Draft PRD: `spec/active/Draft_PRD.md` (2026-11-25). TJ's answers, relayed by `advisor-lead@kernel`
> on row `qitem-20261125135038-a95c7e9aebc834fb`, are cited as (TJ, v0.2.0 Qn X).
- **Overnight-buildable** (no credentials, no network, no TJ; all tests offline):
  - [ ] **Follow-up fixes:**
    - the trust gate follows mission R1: any flag with `node_refs` blocks, whatever its kind;
    - carried-bundle dedupe under the writer lock;
    - a human-only `hakf discard` (an append-only record, no store-ABC change);
    - `approve` refuses an empty seed bundle;
    - `min_provenance_refs >= 1`;
    - the numpy/scipy bundled `libgfortran`/`libquadmath` recorded as `bundled_runtime` notes, pinned by
      a test (TJ, v0.2.0 Q4 A).
  - [ ] **NLI configuration and adapter:**
    - per-model `temperature`/`label_order`/`calibrated` in `config/triage.yaml`;
    - the `CrossEncoderNLIScorer` adapter takes `device=cpu`, `local_files_only=True` and
      `token=False`;
    - the CLI default scorer becomes `mock` (TJ, v0.2.0 Q3 A).
  - [ ] **The T\* calibration harness** `hakf calibrate nli`:
    - numpy-only NLL fit, with a split half for evaluation;
    - ECE over 15 bins, a reliability report and a label-order check;
    - it proposes a config patch and never writes config;
    - the dev sets are MNLI `dev_mismatched` **and** SNLI `dev` (TJ, v0.2.0 Q1 B, not the recommendation),
      read from local files TJ provides;
    - one T\* per model, with ECE reported per set and pooled.
  - [ ] **Judge cost metering:**
    - `config/prices.yaml` (USD per Mtok, keyed by model id, with `source`/`as_of`);
    - `DspyJudge` records real tokens and cost;
    - `hakf validate` refuses an unpriced judge model;
    - a spend cap `HAKF_LIVE_MAX_USD` (default $5; TJ, Q6 A) fails closed.
  - [ ] **`hakf bench triage`** (Stage B per claim), and `benchmarks/baseline-v0.2.0.json` holding the
        packet, Stage A and mock triage numbers. `bench packet` alone never calls a model, so
        re-baselining it "with real models" measured nothing.
  - [ ] **The live harness:** calibration, the golden rerun and the triage bench, all
        `@pytest.mark.live`, plus a mock-vs-live route diff. Outputs go to
        `tests/candidate_outputs/v0.2.0/<run_id>/`.
  - [ ] **Docs:** restore the README's source-authority list, a live-run runbook, and the CHANGELOG.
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
- [ ] A GitHub connector: local `git` diff first. An API adapter (issues and PRs) needs a client
      choice (`PyGithub`/`gidgethub`); `dlt` (Apache-2.0, verified 1.32.0) is a candidate `[github]`
      extra after a transitive licence audit.
- [ ] A Slack connector: `slack-sdk` Socket Mode, a lag-window lookback, edits and tombstones, and
      cursors.
- [ ] Transcript parsers (`webvtt-py`, `pysrt`) and `markdown-it-py`, with their SPDX licences
      verified first.
- [ ] Credentials come from the environment at run time, and only TJ provides them. No test needs
      them.
- [ ] A connector `domain` key in the connector config (v0.1.0 connectors emit none, so ids are
      `node:general:…`; R41 follow-up).
- [ ] **Data erasure before live sources (RT-M03):**
  - a human-only `hakf purge <node|source>` rewrites history for that content across node
    versions, snapshots, flags and the processed-chunk store, and leaves a tombstone;
  - a Stage A secret scanner quarantines chunks that match token patterns.
- **Done when:**
  - the curator turns a live Slack thread and a GitHub commit into auditable staging bundles;
  - packet p95 latency stays within ±10% of the v0.2.0 baseline while ingestion runs;
  - `purge` and the secret scanner are tested.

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
