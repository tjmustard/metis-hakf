---
intent: 'Build HAKF (Metis) v0.1.0: a standalone, MIT, offline-testable Python package that runs one local golden vertical slice of the knowledge factory (seed, retrieve, flag a gap, triage, curate, judge, approve, promote a snapshot) end to end with mock scorers and mock judges.'
hacf_schema: 1
hacf_type: SuperPRD
hacf_status: draft
lore_refs: []
---

# SuperPRD: HAKF (Metis) v0.1.0 — Local Core Engine and Golden Vertical Slice

## Intent

HAKF v0.1.0 will be a standalone, MIT, offline-testable Python package. It runs TJ's chosen golden vertical slice end to end with mock scorers and mock judges:
- seed the graph;
- serve a context packet;
- flag a gap;
- triage the new material;
- supersede the prior node;
- judge the candidate;
- get HITL approval;
- promote the snapshot.

The slice is synthetic reaction-screening fidelity escalation.

> Stage: Draft PRD (Phase 1, architect). Planning only: nothing in this document is built in this run.
> The red team attacks it next, then resolve compiles it into an undispatched mission.
> Ledger: **greenfield** (`python3 .agents/scripts/hyper_ledger.py show` → "no ledger at
> spec/compiled/architecture.yml"), so there is no measured blast radius. Lore: **empty**
> (`hyper_lore.py list --json` → `[]`), so the draft cites no binding lore ids.
> Gate mode: `interactive` (`hyper_gates.py mode`).

## Inputs (seed, not accepted code)

Under `incoming/handoff-v0.1.3/`, untracked:
- `HAKF_SPEC.md` (spec v0.1.3) is the product spec this draft builds on. "v0.1.3" is a **spec revision**, not a release.
- `BUILD_PROMPT.md` Steps 1-6 are input to the slicing, not a script to run.
- `HAKF_Living_Master_Plan.md`, `canon/` and `rig/metis/` are also seed.

The living master plan for v0.1.0 → v1.0.0 is `HAKF_Living_Master_Plan.md` at the project root. Scope this draft cuts is moved there.

## The person's words (quoted)

- TJ, verbatim (goal row `qitem-20261125054317-502a875387f284a6`): "Spin up a new HACF rig for a new project HAKF (codename: Metis) hypergraph agentic knowledge framework. But don't start any development just planning for the development. It needs a new folder in ~/PROJECTS"
- TJ's recorded decisions (`~/.hacf/plans/hakf-metis-v010-brief.md`, advisor AskUserQuestion, 2026-11-25):
  - "local only, no GitHub remote"
  - Licence MIT, author "Thomas J. L. Mustard Ph.D."
  - Golden vertical slice: "decide during planning"
- Answers to this draft's questions: see §2, Decisions log.

---

## 1. Introduction & Goals

### Problem
A coding factory has compilers and unit tests to judge its output. Knowledge has no such check: fluent prose can carry a contradiction, a stale assumption or an unsourced claim, and an agent will retrieve it and act on it. Organizational and domain knowledge also has two faces:
- what is true (definitions, facts, where data lives, since when);
- what to do (who decides, which steps, which template).

Today these live in separate, drifting documents.

### Solution overview (v0.1.0)
HAKF is a Python package and CLI (`hakf`) that keeps knowledge as a **dual-projection hypergraph** (Context + Kinetic) in Git-backed Markdown/YAML. It has three tiers:
- **Tier 0, Canon:** human-only.
- **Tier 1, the curated graph:** written only by the curator, through atomic snapshots.
- **Tier 2, append-only queues.**

Incoming source material is gated by:
- Stage A: hash dedup;
- Stage B: retrieval + NLI triage;
- Stage C: invariant-first judges;
- a per-template HITL→HOTL trust ledger.

Agents read only published snapshots, filtered by ACL scope, through a stateless tool surface (`assemble_context_packet` and five companion tools).

v0.1.0 proves that loop **once, locally, offline**: one golden vertical slice from a local Markdown corpus and a local transcript. Mock NLI scorers and mock judges are the default. Real models and live connectors are later milestones (master plan).

### Audience
- **Primary:** TJ, as Canon Steward and first operator.
- **Secondary:** agent "worker" seats (any MCP-capable agent) that consume context packets.
- **Later:** a team (Stage 2, Terray R&D).

---

## 2. Confidence Mandate

**Score: 8/10.** Q1-Q4 are answered. What keeps it from 9:
- the size of the slice;
- the unproven claim that a deterministic mock pipeline exercises the same seams the real NLI and judge models will use. The red team should attack that claim.

### Settled (derived from the files, not asked)
- Greenfield; standalone package; MIT; Python 3.10+, `uv`, `ruff` (Google docstyle), `pytest` (`.agents/rules/`).
- Offline CI: every test runs with no network, no model download and no credentials (brief point 7).
- The judge model is configuration, never code (brief point 3).
- Each template promotes on its own `min_consecutive_passes`: 15, 20 or 25 (brief point 5).
- `rig/metis/` becomes real OpenRig RigSpec/AgentSpec files, validated by OpenRig tooling, with no runtime dependency on OpenRig (brief point 2).
- `dlt` is out of v0.1.0 (brief point 4, §5.6).

### Decisions log (TJ)
- **Question row:** `qitem-20261125054802-68116c63eb725123`.
- **Answers:** relayed verbatim by `advisor-lead@kernel` on row `qitem-20261125060700-dea7d8e2835f7167` (TJ chose via advisor AskUserQuestion).

| # | Decision | Recommended | TJ's answer (quoted) |
|---|---|---|---|
| Q1 | Golden vertical slice workflow | C | "Q1 C: reaction-screening fidelity escalation, synthetic comp-chem (recommended)." |
| Q2 | Is `dspy` core or the `[judge]` extra? | A, extra | "Q2 A: dspy moves to a [judge] extra; the core has a Judge protocol with mock judges (recommended)." |
| Q3 | Does v1.0.0 require PostgreSQL+pgvector? | A, no | "Q3 A: Postgres/pgvector, multi-writer and Redis go to v1.x, not v1.0.0 (recommended)." |
| Q4 | `kinetic_sop` requires a "Context Projection" section but only the `kinetic` dimension | A, drop the section | "Q4 B (NOT the recommendation): keep 'Context Projection' as a required section, and change kinetic_sop's required_dimensions to both context and kinetic. This is a Tier 0 canon change authorised by TJ." |

TJ also said: "Future Metis TJ questions: route them to advisor-lead@kernel."

**Q4 consequence.**
- What TJ decided: `canon/templates/kinetic_sop.yaml` gets `required_dimensions: ["context", "kinetic"]`, and "Context Projection" stays among its required sections. Every SOP node therefore carries both projections.
- What TJ did not decide: whether `context_projection.summary` also joins its `required_frontmatter_fields`, as it is for the other two-dimension template, `decision_record`.
  - The draft does not add it.
  - This is an open item for the red team and resolve, and a Tier 0 question for TJ if they want it.
- The Canon change is written by a person, or under TJ's authorisation recorded above. It is not invented by an agent.

### Open, not for TJ now
- **Confidential data (brief point 8):** see §7, R-7. TJ is asked when the Stage 2 milestone starts.

---

## 3. Scope

### In scope (v0.1.0)
1. **Scaffold.** Contents:
   - `pyproject.toml` (uv, MIT, author "Thomas J. L. Mustard Ph.D.", extras below), `LICENSE`, `README.md`;
   - the `src/hakf/` package;
   - `tests/unit/` and `tests/integration/`;
   - the instance-root layout (`canon/`, `graph/`, `queue/`, `rig/metis/`).
2. **Tier 0 Canon.** `canon/constitution.yaml` and the three starter templates, carried from the seed with one TJ-authorised change (Q4 B): `kinetic_sop.required_dimensions` becomes `["context", "kinetic"]`. Closed flat enums. Source-authority precedence.
3. **Core.**
   - `hakf.core.models`: Node, Hyperedge, SourceEnvelope, GapFlag, JudgeVerdict, ContextPacket.
   - `TemplateRegistry`, a flat-contract validator.
   - `CanonGuard`: blocks non-human Tier 0 writes and resolves authority precedence.
   - `HypergraphCompiler`: compiles `self_cross` plus `intra_*`/`inter` edges into `graph/.compiled/hypergraph.json`.
   - `ContextCompiler`: ACL-filtered and token-budgeted.
4. **Store.**
   - `hakf.store.base`: the `HypergraphStore` and `VectorIndex` ABCs.
   - `GitMarkdownStore`: CQRS staging vs. published snapshot, an atomic `graph_revision` bump, HyperNetX incidence queries, ACL filtering.
5. **Triage.**
   - Stage A: SHA-256 dedup against the cursor/watermark store.
   - Stage B: `HybridNodeIndex` (in-house BM25 + a pluggable dense index, a deterministic hashing embedder by default) with RRF, and `StageBTriageEngine`. The engine does atomic claim decomposition, temperature-scaled 3-way NLI, a bidirectional contradiction veto and a numeric-divergence check.
   - `NLIScorer` protocol, with a deterministic `MockNLIScorer` (the default) and a `CrossEncoderNLIScorer` adapter behind the `[triage]` extra. The adapter ships, but no test downloads a model.
6. **Gates.**
   - `hakf.gates.provenance`: template, anchor snippet and hash, temporal validity.
   - `hakf.gates.judge.JudgeEnsemble`: four binary invariants, a tri-state verdict, paired Parent-vs-Candidate evaluation, cost metering.
     - Judges are pluggable behind a `Judge` protocol; `MockJudge` is the default.
     - A DSPy-backed judge sits behind the `[judge]` extra (TJ, Q2 A).
     - Judge models are read from config.
   - `hakf.gates.trust.TrustGate`: per-template HITL⇄HOTL plus ROI fields, in `graph/trust_ledger.json`.
7. **Connectors (local only).**
   - `hakf.connectors.base`: the `SourceConnector` ABC plus a SQLite atomic cursor/watermark store.
   - `hakf.connectors.local_fs`: Markdown and plain-text/VTT transcripts. It has a one-shot scan, and a `watchfiles` watch mode behind the `[connectors]` extra.
8. **Curate.**
   - `hakf.curate.bootstrap`: a corpus-frequency census, giving a capped Day-0 seed bundle.
   - `hakf.curate.curator` and `diff_builder`: a priority flag queue vs. batch triage, non-destructive temporal supersession, and staging bundles.
9. **Agent surface.**
   - `hakf.mcp_server`, whose tools are plain, typed Python functions:
     - `session_manifest`
     - `assemble_context_packet`
     - `browse_semantics`
     - `resolve_semantics`
     - `resolve_workflow`
     - `flag_knowledge_gap`
     - `propose_patch`
   - A thin MCP stdio binding (`mcp` SDK) behind the `[mcp]` extra.
10. **CLI.** `hakf init | bootstrap | validate | compile | flag | triage | curate | judge | approve | status`.
11. **`rig/metis/`** as a real OpenRig RigSpec (`rig.yaml`, with `name` and `nodes`) plus AgentSpecs (`name`, `version`) for `worker`, `judge_panel` and `curator`. They are validated with `rig spec validate` and `rig agent validate`. The validating test skips when `rig` is not on PATH.
12. **Golden vertical slice E2E**, offline, on synthetic fixtures (§5.9).
13. **Licence guard test:** the forbidden-dependency list and the allowed-licence policy are checked against `pyproject.toml` and `uv.lock`.

### Out of scope (v0.1.0) — moved to the master plan
- **Connectors.** The live Slack (`slack-sdk`), GitHub (git/API, optional `dlt`), OneDrive/SharePoint (`msgraph-sdk`) and Google Drive (`gdrive-fsspec`) connectors. They ship in **v0.3.0** and **v0.4.0**, not even as stubs. Only the `SourceConnector` ABC must make them addable.
- **Real models.** Running ModernCE NLI weights or live LLM judges in any automated test. Real-model runs and temperature (T\*) calibration are **v0.2.0**.
- **`docling-parse` document ingestion:** **v0.4.0**.
- **The confidential-data path.** Any confidential or Terray domain content, and the external canon/graph instance path for it: **v0.4.0**/**v0.5.0**.
- **Stores.** `LadybugStore` is **v0.6.0**. `PostgresPgvectorStore`, multi-writer, sharded curators and Redis are **v1.x**, after 1.0 (TJ, Q3 A).
- **Curator loop.** The SkillAdam SOP optimisation loop and any DSPy optimiser/compile step. Judges in v0.1.0 are fixed signatures.
- **Hosting.** A network-served MCP (HTTP/SSE), auth and multi-tenant serving.
- **Publishing.** A GitHub remote, PyPI publishing, CI on a hosted runner. Local only, per TJ.
- **CODEOWNERS** enforcement (no remote). `CanonGuard` is the v0.1.0 enforcement.

---

## 4. User Stories (Atomic)

| ID | User Story | Acceptance Criteria | Priority |
|---|---|---|---|
| US-001 | As a Canon Steward, I want `hakf init <root>` to lay down a valid instance (canon, graph, queue, rig) so that I start from a schema-valid state | `hakf validate <root>` exits 0 on a fresh init; constitution and 3 templates load; enums are closed | P0 |
| US-002 | As a Canon Steward, I want any non-human write to Tier 0 rejected so that agents cannot change the law | A `CanonGuard` write with actor `agent:*` raises `CanonViolation`; a `human:*` actor with signed provenance succeeds; the test covers both | P0 |
| US-003 | As a curator, I want a node that is invalid for its template rejected deterministically | `TemplateRegistry.validate(node)` returns named missing fields/sections; no LLM is involved | P0 |
| US-004 | As a worker agent, I want inline `self_cross_relations` and edge files compiled into one hypergraph so that there is one source of truth | `hakf compile` writes `graph/.compiled/hypergraph.json` byte-identically on two runs from the same input; edge YAML declaring `self_cross` is rejected (compiled-only) | P0 |
| US-005 | As a worker agent, I want `assemble_context_packet(intent, domain, token_budget, caller_scopes)` to return Canon + Context + Kinetic + citations + trust state within budget | Packet token count ≤ budget (by the configured counter); no node outside `caller_scopes` appears; every claim carries a citation; non-HOTL nodes carry a HITL warning | P0 |
| US-006 | As a worker agent, I want to read only the published `graph_revision` so that I never see staging | During an open curator staging bundle, every read tool returns revision N content; after approval it returns N+1; the ETag changes exactly once | P0 |
| US-007 | As a worker agent, I want `flag_knowledge_gap` to append silently | One JSON line is appended to `queue/flags/flags.jsonl` per call; concurrent appends from 2 processes do not interleave lines | P0 |
| US-008 | As a curator, I want unchanged source chunks skipped (Stage A) | A re-ingested unchanged file produces 0 triage work items; the watermark persists across process restarts | P0 |
| US-009 | As a curator, I want Stage B to classify each atomic claim as SKIP, NOVEL_EXTENSION or CONTRADICTION | With `MockNLIScorer` fixtures, each of the three routes is produced by a named fixture; a numeric divergence (e.g. "5 mg" vs "50 mg") routes CONTRADICTION even when the NLI says entail | P0 |
| US-010 | As a curator, I want contradictions resolved by source authority, non-destructively | Higher authority: prior node gets `valid_to`, the new version N+1 is written and a `supersedes` edge is emitted, with the prior file retained. Equal authority: `ESCALATE_TO_HUMAN`, no write | P0 |
| US-011 | As a Canon Steward, I want every candidate judged on 4 binary invariants with a tri-state verdict | `JudgeEnsemble` returns the per-judge invariants and an aggregate verdict; any `false` invariant → not `CONFIDENT_ACCEPT`; an update is also judged Parent-vs-Candidate; cost is recorded (0.0 for mocks) | P0 |
| US-012 | As an operator, I want judge models set in configuration | Judge ids map to model ids in the instance config file; changing config changes the recorded `model` on the verdict with no code change; no model id literal appears in `src/` outside the defaults file | P0 |
| US-013 | As a Canon Steward, I want `hakf approve <bundle>` to promote a staging bundle atomically | Approval writes `revision.json` N+1 via an atomic rename; a crash injected between the staging write and the rename leaves revision N fully readable | P0 |
| US-014 | As a Canon Steward, I want each template to graduate HITL→HOTL on its own threshold | Parametrised over the 3 templates: promotion occurs at exactly 15/20/25 consecutive unanimous `CONFIDENT_ACCEPT` with 0 unresolved flags, and not one pass earlier; a human edit demotes immediately | P0 |
| US-015 | As a new instance owner, I want `hakf bootstrap` to propose a capped seed bundle from a corpus census | Given the fixture corpus, the bundle has ≤ the cap (default 25) nodes ranked by term frequency × source spread; all go through the same gates | P1 |
| US-016 | As a rig operator, I want `rig/metis/` to be real OpenRig specs | `rig spec validate rig/metis/rig.yaml` and `rig agent validate` on each seat agent exit valid; the test is skipped (not failed) when `rig` is absent | P1 |
| US-017 | As TJ, I want a forbidden or copyleft dependency impossible to add silently | The licence test fails if any resolved package in `uv.lock` matches the forbidden list or a copyleft licence | P0 |
| US-018 | As TJ, I want the golden vertical slice to run end to end offline | `uv run pytest tests/integration/test_golden_slice.py` passes with network disabled; covers every step listed in §5.9 | P0 |

---

## 5. Technical Specifications

### 5.1 Architecture and trade-offs
The architecture follows `HAKF_SPEC.md` §1-§6 unless this section says otherwise. Deviations from the seed, each with its reason:

1. **The framework and the instance are separate.** The repository ships the `hakf` package plus an *example* instance under `examples/` (synthetic fixtures only). A knowledge instance lives at a root given by `--root` / `HAKF_ROOT` and may be outside the repo. The seed puts `canon/`, `graph/` and `queue/` at the repo root; v0.1.0 keeps that layout as the instance layout `hakf init` creates. *Why:* confidential domain content (brief point 8) must never need to be committed into the framework repo.
2. **Pluggable scorers and judges, mock by default.**
   - `NLIScorer` and `Judge` are `typing.Protocol`s.
   - The core imports neither `transformers` nor `dspy`.
   - Mock implementations are deterministic: rule- and fixture-driven, seeded.
   - *Why:* offline CI (brief point 7) and a core that installs in seconds.
   - Accepted risk: the mocks can pass where real models would fail. That is v0.2.0's job (§7, R-1).
3. **Dense retrieval.** The default `VectorIndex` uses a deterministic hashing embedder (numpy only). A sentence-transformers embedder sits behind `[triage]`. BM25 is implemented in-house (around 60 lines), not via `rank-bm25`, to keep the core list as BUILD_PROMPT wrote it.
4. **The MCP tools are plain functions first.** `hakf.mcp_server` exposes typed functions that tests call directly. The stdio MCP binding is a thin adapter behind `[mcp]` (`mcp` SDK, MIT, verified §5.6), because BUILD_PROMPT's list has no MCP library.
5. **Snapshot isolation on the filesystem.**
   - The curator writes into `graph/.staging/<bundle_id>/`.
   - Approval builds the new compiled snapshot under a temp dir, then `os.replace`s `graph/.compiled/revision.json`, which is the read pointer that names the snapshot dir.
   - Readers resolve the pointer once per call.
   - Git commits of `graph/` are the operator's choice, not required for isolation.
6. **The edge scope enum.**
   - The constitution's `hyperedge_scopes` includes `self_cross`.
   - Edge YAML files may declare only `intra_context | intra_kinetic | inter`.
   - `self_cross` exists only as compiled output from inline `self_cross_relations`.
   - This matches spec §4.2.

### 5.2 Blast radius
Greenfield. There is no ledger and there are no nodes; `hyper_ledger.py impact` has nothing to measure. Every module below is new. The ledger is created by the build stage, not here.

### 5.3 Execution checklist (input to resolve's slicing; order is the dependency order)
1. Scaffold + licence guard test (US-017).
2. Canon files + `TemplateRegistry` + `CanonGuard` (US-001..003).
3. Models + `HypergraphCompiler` (US-004).
4. `GitMarkdownStore` + snapshot pointer + HyperNetX queries + ACL filter (US-006, US-013).
5. `ContextCompiler` + token budget (US-005).
6. Connector base + cursor store + `local_fs` (US-008).
7. Triage Stage A/B + `MockNLIScorer` + `CrossEncoderNLIScorer` adapter (US-009).
8. Provenance gate + `JudgeEnsemble` + `MockJudge` + judge config (US-011, US-012).
9. `TrustGate` + ledger (US-014).
10. Curator + diff_builder + supersession (US-010).
11. Bootstrap (US-015).
12. Tool surface + flag queue + CLI (US-005..007).
13. `rig/metis/` OpenRig specs (US-016).
14. Golden slice E2E (US-018).

Resolve may merge or split these. Each one is ≤ one MiniPRD.

### 5.4 Contracts
- **Node, Hyperedge:** as `HAKF_SPEC.md` §4.1 and §4.2. Node files are `graph/nodes/<slug>.md`. The id → filename slug rule is `:` → `__`.
- **`judge_verdicts[].model`** records the model actually configured. The literal `claude-sonnet-4-6` in spec §4.2 is an example of the past and is not used.
- **Judge config.** It lives in `<root>/config/judges.yaml`, which is not Canon:
  ```yaml
  backend: mock            # mock | dspy
  judges:
    - {id: "judge:schema-auditor",       persona: SchemaProvenanceAuditor,    model: "claude-sonnet-5-5"}
    - {id: "judge:contradiction-critic", persona: ContradictionCritic,        model: "claude-opus-5-5"}
    - {id: "judge:kinetic-reviewer",     persona: KineticCompletenessReviewer, model: "claude-haiku-5-5"}
  ```
  `HAKF_JUDGE_MODEL__<JUDGE_ID>` overrides one judge's model. With `backend: mock` the `model` field is recorded but no call is made.
- **`trust_ledger.json`:** per `template_id`:
  - `state`, `consecutive_passes`, `total_runs`, `human_overrides`, `contradictions`, `unresolved_flags`;
  - `retrieval_count`, `gap_flag_rate`, `human_edit_distance`, `cumulative_judge_cost_usd`;
  - `history[]`, an append-only array of transitions.
- **Promotion rule:** `consecutive_passes >= template.promotion_policy.min_consecutive_passes`, read from the template file and never a constant (brief point 5).
- **`flags.jsonl` line:**
  ```
  {flag_id, ts, kind: gap|patch, caller_scopes, intent, node_refs[], detail, graph_revision}
  ```
- **Cursor store:** `queue/state/connector_cursors.sqlite`, table `cursors(connector_id, key, watermark, updated_at)` in WAL mode. The update is a single transaction.

### 5.5 Dependencies

**Core:**
- `pydantic>=2.0`, `pyyaml>=6.0`, `jsonschema>=4.0`, `typer>=0.12`, `numpy>=1.26`, `hypernetx>=2.0`.
- No `dspy` (TJ, Q2 A).

**Extras:**
- `[triage]`: `sentence-transformers>=3.0`, `transformers>=4.48`, `onnxruntime>=1.19`.
- `[judge]`: `dspy>=3.4.1` (TJ, Q2 A).
- `[connectors]`: `watchfiles>=1.0`. The rest of the seed's connector extras move to the milestones that use them.
- `[mcp]`: `mcp`.

**Dev:** `pytest>=8.0`, `ruff`. `pytest` moves from the seed's core list to dev, per `.agents/rules/package-management.md`.

No extra is imported by any module that the core test suite imports.

### 5.6 Licence verification (how it was done)
Verified on 2026-11-25:
- **PyPI JSON API** (`https://pypi.org/pypi/<name>/json`): fields `license_expression`, `license` and the classifiers, at the current version.
- **Hugging Face model API** (`/api/models/<id>`): license tag, called unauthenticated (no token read).

| Package | Version seen | Licence | Note |
|---|---|---|---|
| dlt | 1.32.0 | Apache-2.0 (expression) | **Not in v0.1.0.** Optional `[github]` extra candidate in v0.3.0, after a transitive audit |
| hypernetx | 2.4.3 | "3-Clause BSD license" (field); classifier says "Other/Proprietary" | Classifier mismatch: the red team / slice 1 must read the shipped LICENSE file before lock |
| dspy | 3.5.0 | MIT (field) | Transitive deps (litellm, openai, …) need the slice-1 audit |
| pydantic / jsonschema / typer / pytest | 2.14.4 / 4.26.0 / 0.29.2 / 9.2.0 | MIT | |
| pyyaml | 6.0.4 | MIT | |
| numpy | 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | All permissive |
| sentence-transformers / transformers | 6.3.0 / 5.24.1 | Apache-2.0 | |
| onnxruntime | 1.32.0 | MIT | |
| watchfiles / slack-sdk / msgraph-sdk | 1.3.0 / 3.48.0 / 1.65.0 | MIT | |
| fsspec / gdrive-fsspec | 2026.9.0 / 0.4.1 | BSD-3-Clause | |
| docling-parse | 7.28.0 | MIT | |
| mcp | 2.3.0 | MIT | New: not in the seed |
| dleemiller/ModernCE-large-nli, -base-nli | HF | `license:mit` | Weights never downloaded by tests |

Top-level metadata is not a transitive audit. US-017's test checks every package in `uv.lock`, and fails closed on an unknown licence until a person allow-lists it.

### 5.7 Configuration and secrets
- No credential is read by any v0.1.0 code path.
- Live-connector credentials (Slack, Graph, Drive, HF) are later milestones and come from the environment at run time. They are never written to the instance, the logs or the repo.
- The HF token file is never read by HAKF code or tests. Model downloads use the library's own auth.

### 5.8 Offline CI
- `uv run pytest` must pass with network disabled.
- A `conftest.py` guard fails any test that opens a socket. The opt-in marker `@pytest.mark.live` skips by default unless `HAKF_LIVE=1`.

### 5.9 Golden vertical slice — **C, chosen by TJ (Q1)**
C is the slice to build. A and B are kept below as the considered alternatives. All three are synthetic and public, with no confidential content:

**A — "Release procedure drift"** (software engineering, dog-fooded).
- Seed: a release SOP from local Markdown docs.
- Then a meeting transcript says "we now tag before the changelog".
- Exercises: `kinetic_sop`, the contradiction transcript (2) vs. a doc (2) as an equal-authority **escalation**, and an HITL approval.
- Weak on: Context-projection facts and `self_cross`.

**B — "New-hire environment access"** (generic operations).
- A worker asks how to get access to a data store and hits a gap.
- A transcript supplies the answer.
- Exercises: gap flag → `NOVEL_EXTENSION` → a new `domain_concept` node, plus ACL scopes (a `team:` scope hidden from a `public` caller).
- Weak on: contradiction and supersession.

**C — "Reaction-screening fidelity escalation"** (synthetic computational chemistry; the spec's own §4.1 example). **Recommended.**
1. Seed: a `kinetic_sop` + `domain_concept` pair from synthetic Markdown.
2. A worker's packet request exposes a missing rule, and a gap flag is raised.
3. A transcript (authority 2) adds "novel scaffolds require human review before Tier-2 DFT": `NOVEL_EXTENSION`.
4. A signed `decision_record` (authority 4) later changes a numeric threshold: a numeric-divergence `CONTRADICTION`, which supersedes the prior version with `valid_to` and a `supersedes` edge.
5. Judges, then HITL approval, then a revision bump.
6. The repeat run is served from N+1.

It exercises all three templates, both projections, `self_cross`, precedence, supersession and numeric divergence. It is closest to Stage 2's real proving ground without using any Terray content.

**Chosen: C** (TJ: "Q1 C"). It is the only candidate that exercises every invariant in one run, and its fixtures are written from public textbook knowledge.
- Under Q4 B, the slice's `kinetic_sop` node carries both projections.
- The `self_cross` relation `governs_execution` (context → kinetic) on it is therefore part of the slice, not an option.

**The E2E steps:**
1. `hakf init`.
2. `hakf bootstrap` seeds nodes.
3. The worker calls `assemble_context_packet`.
4. It hits a gap, and a flag is appended.
5. The curator ingests the **local** transcript (+ Markdown).
6. Stage A/B NLI (mock) detects novelty or contradiction.
7. It builds a dual-projection node with a compiled `self_cross` edge and supersedes the prior node.
8. `JudgeEnsemble` and Parent-vs-Candidate both pass.
9. HITL approval atomically bumps `graph_revision`.
10. The repeat call returns revision N+1.
11. Each touched template is driven to **its own** `min_consecutive_passes` and promotes to HOTL; one pass fewer does not promote.
12. A human override demotes it back to HITL.

The seed's Slack ingestion in this step is replaced by the local transcript; Slack is v0.3.0.

---

## 6. Negative Constraints

**Licence and dependencies**
- **DO NOT** license the repository other than **MIT**, or add any dependency, model weight or copied code under GPL, AGPL, LGPL, MPL-bundled-in-wheel, SSPL, Elastic, BUSL, CC BY-NC, or any non-commercial or source-available licence.
- **DO NOT** install, depend on, vendor, copy from or reference as a target any of the following:
  - `kuzu` (archived)
  - `neo4j` (CE server bindings)
  - `markitdown` / `markitdown-ocr`
  - `apache/opendal` prebuilt wheels
  - `guardrails-ai`
  - `bespokelabs/Bespoke-MiniCheck-7B`
  - `HHEM-2.3`
  - `modelcontextprotocol/servers-archived`
  - any code from `kortix-ai/CompanyOS`
- **DO NOT** use `pip install`. Dependencies go through `uv add`, and `uv.lock` is committed.

**Offline tests and secrets**
- **DO NOT** make any test need network, model weights, a GPU or credentials. Real models and live connectors are opt-in (`@pytest.mark.live`, `HAKF_LIVE=1`) and absent from v0.1.0's required suite.
- **DO NOT** read, print, log or commit the HF token (`~/.cache/huggingface/token`), any Slack token or any `.env` value.

**Models and thresholds**
- **DO NOT** hard-code a model id in logic. Judge and NLI model ids come from configuration, with defaults in one defaults file.
- **DO NOT** hard-code a HOTL promotion threshold. Read `min_consecutive_passes` from each template.

**Canon, graph and readers**
- **DO NOT** let any non-human actor write Tier 0 Canon. Agents propose; a human ratifies.
- **DO NOT** let readers see curator staging, or let any read tool return a node or edge outside `caller_scopes`.
- **DO NOT** delete or overwrite a superseded node. Supersession sets `valid_to` and adds a `supersedes` edge.
- **DO NOT** auto-merge equal-authority contradictions. They escalate.

**OpenRig and HACF**
- **DO NOT** import or shell out to OpenRig or HACF from `src/hakf/`. HAKF is standalone; `rig` is used only by an optional, skippable test.
- **DO NOT** treat the HACF workbench (`spec/`, `lore/`, `missions/`, `.agents/`) as product code, or make the product read it.

**Repository and data**
- **DO NOT** add a git remote or push. TJ: "local only, no GitHub remote".
- **DO NOT** commit confidential or real organisational domain content. Fixtures are synthetic.

**Scope**
- **DO NOT** build Slack, GitHub, msgraph, gdrive or docling connectors, the LadybugDB or Postgres stores, a DSPy optimiser, or a network MCP server in v0.1.0.

---

## 7. Risks & Mitigation

| ID | Risk | Mitigation |
|---|---|---|
| R-1 | Mock NLI/judges pass where real models fail; the slice proves plumbing, not epistemics | The mocks implement the same protocol and calibrated-logit shape; v0.2.0 reruns the golden slice with real ModernCE + live judges as a manual, recorded check (candidate outputs, human-promoted) |
| R-2 | Filesystem snapshot isolation is not crash-safe on every FS | Pointer swap via `os.replace` (atomic on POSIX); a crash-injection test (US-013); document the Windows/network-FS caveat |
| R-3 | v0.1.0 is large (14 checklist items) | Scope cut already applied (§3 out-of-scope); resolve may split; the golden slice is the only E2E |
| R-4 | `hypernetx` licence metadata mismatch; `dspy` transitive tree | Slice-1 licence test reads `uv.lock`, fails closed; LICENSE file inspected before lock |
| R-5 | OpenRig spec schema drifts (installed 0.7.21) | Validate with the installed `rig`; the test records the `rig --version` it validated against; skip when absent |
| R-6 | Token budgeting depends on a tokenizer | Pluggable counter; default a deterministic whitespace/char heuristic with a safety margin; real tokenizer behind an extra |
| R-7 | Confidential Stage 2 content leaks into the repo | Framework/instance split (§5.1.1); an instance root outside the repo; **open question for TJ at the Stage 2 milestone**: external instance path vs. fixtures-only. Not asked now (brief point 8) |
| R-8 | `self_cross` in the constitution enum is misread as allowed in edge files | Explicit validator rule + test (US-004) |

---

## 8. Success Metrics

- `uv run pytest` passes with the network disabled: all unit and integration tests, golden slice included, exit 0.
- `uv run ruff check .` and `uv run ruff format --check .` exit 0.
- `hakf compile` is deterministic: two runs, the same sha256 of `hypergraph.json`.
- ACL: 0 out-of-scope nodes across the golden slice's packet calls (asserted).
- Promotion happens at exactly 15/20/25 for the three templates (parametrised test).
- The licence test passes over the whole `uv.lock`: 0 forbidden, 0 copyleft, 0 unknown.
- `rig spec validate` / `rig agent validate` report valid on `rig/metis/` (when `rig` is present).
- Core install footprint: `uv sync` with no extras pulls neither `torch`, `transformers` nor `dspy` (TJ, Q2 A).
- Canon: all three templates load, and a `kinetic_sop` node missing either projection fails validation (Q4 B).
