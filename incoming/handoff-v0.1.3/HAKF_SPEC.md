# HAKF (Hypergraph Agentic Knowledge Framework) — Codename: Metis
## Technical Specification v0.1.3 (Autonomous Build Handoff)

### 1. Overview & First Principles
HAKF (`metis`) is a domain-agnostic **Knowledge Factory** framework built on **OpenRig** as the direct sibling to **HACF (Hypergraph Agentic Coding Framework)**.

Unlike coding factories where compilers and unit tests verify outputs deterministically, knowledge factories govern epistemic claims and operational workflows where fluent prose can mask contradictions or stale assumptions. HAKF enforces seven core architectural invariants:

1. **Coupled Dual-Projection Hypergraphs**: Every knowledge node projects onto a **Context Map** (semantic/epistemic: definitions, domain facts, data locations, temporal validity `valid_from`/`valid_to`, anchor provenance) and/or a **Kinetic Map** (procedural/operational: decision authorities, workflows, skills, templates). Typed hyperedges connect nodes within a dimension (`intra_context`, `intra_kinetic`), across dimensions (`inter`), or self-reflexively between dimensions on the same node (`self_cross`). Inline `self_cross_relations` on nodes serve as the single source of truth and compile deterministically into `graph/.compiled/hypergraph.json`.
2. **Three-Tier Epistemic Separation & CQRS Snapshot Isolation**:
   - **Tier 0 — Canon (Constitution Layer)**: Human-ratified laws, closed flat schema enums (no implicit OWL inheritance), source-authority precedence rules, invariants, and mandatory templates. Strictly **read-only** to all autonomous agents (`CanonGuard` + Git `CODEOWNERS`).
   - **Tier 1 — Curated Hypergraph**: Versioned Markdown + YAML frontmatter nodes and multi-node hyperedges. Writable **only** by the asynchronous `Curator` seat in isolated staging branches/transactions, promoted atomically to a published snapshot (`graph_revision = N + 1`) only after passing Gates 1–4. Live agents read only published snapshots (`CQRS`).
   - **Tier 2 — Ephemeral Execution & Append-Only Queues**: Read-only snapshot access for `Worker` seats paired with an append-only `queue/flags/flags.jsonl` stream (`flag_knowledge_gap`, `propose_patch`), while connectors persist atomic watermarks in `queue/state/connector_cursors.sqlite`.
3. **ACL Visibility Scopes**: Every node and hyperedge carries `acl_scopes` (e.g., `["public"]`, `["team:comp-chem"]`, `["restricted:leadership"]`). `ContextCompiler` and `mcp_server` enforce `caller_scopes` filtering prior to retrieval and packet assembly.
4. **Agent-First Active Retrieval & Budgeted Reasoning Packets**: External agents receive a compact `session_manifest` with `graph_revision` ETag caching and invoke `assemble_context_packet(intent, domain, token_budget, caller_scopes)` (powered by `ContextCompiler`) to obtain a token-bounded synthesis of applicable Canon constraints, Context facts, Kinetic decision/SOP steps, citations, and `HITL`/`HOTL` trust metadata in a single round-trip.
5. **3-Stage Triage & Verification Pipeline**:
   - **Stage A (Deterministic Hash Deduplication)**: Skip unchanged `SHA-256` chunks (<5 ms).
   - **Stage B (Local Hybrid Retrieval + 8k NLI Triage — `StageBTriageEngine`)**: BM25 + Dense RRF retrieval over Tier 0/1 nodes followed by batched 3-way NLI (`dleemiller/ModernCE-large-nli` MIT on GPU/MPS; `dleemiller/ModernCE-base-nli` MIT ONNX on CPU) with post-hoc temperature scaling, bidirectional contradiction veto, and deterministic numeric-divergence checks to classify deltas into `SKIP`, `NOVEL_EXTENSION`, or `CONTRADICTION`.
   - **Stage C (Invariant-First Multi-Model DSPy Judge Panel + Paired Regression)**: Evaluates hard binary invariants (`canon_compliant`, `provenance_grounded`, `no_contradiction`, `template_complete`), runs paired Parent-vs-Candidate checks on updates, meters token/USD cost, and emits tri-state verdicts (`CONFIDENT_ACCEPT | ESCALATE_TO_HUMAN | REJECT`).
6. **Deterministic Conflict Resolution & Temporal Supersession**: When contradictions arise, the Curator applies source-authority precedence (`Tier 0 Canon > Signed Human Decision Record > Verified GitHub Schema/Code > Meeting Transcript > Slack Thread`), closing superseded nodes non-destructively (`valid_to` + `supersedes` edge) or escalating equal-authority deadlocks to humans.
7. **Cold-Start Seeding (`hakf bootstrap`) & Calibrated Autonomy (`HITL <-> HOTL`)**: `hakf bootstrap` runs a corpus-frequency census to generate a capped initial seed bundle (preventing Day-1 HITL overload). Every template starts in **HITL** and graduates to **HOTL** per template only after meeting consecutive pass thresholds with zero contradictions or human rollbacks, auto-demoting immediately on drift or human edit.

### 2. Licensing & Dependency Hygiene (Strict Clean-Room Rules)
- **Repository License**: MIT.
- **Verified Permissive Core Dependencies**:
  - `pydantic>=2.0` (MIT)
  - `pyyaml>=6.0` (MIT)
  - `jsonschema>=4.0` (MIT)
  - `typer>=0.12` (MIT)
  - `pytest>=8.0` (MIT)
  - `numpy>=1.26` (BSD-3-Clause)
  - `hypernetx>=2.0` (BSD-3-Clause) — in-memory hypergraph incidence algebra
  - `dspy>=3.4.1` (MIT) — declarative multi-model judge signatures & optimization
- **Optional Extras (Verified Permissive SPDX)**:
  - `[triage]`: `sentence-transformers>=3.0` (Apache-2.0), `transformers>=4.48` (Apache-2.0), `onnxruntime>=1.19` (MIT). Default checkpoints: `dleemiller/ModernCE-large-nli` (MIT, 8,192 tokens) and `dleemiller/ModernCE-base-nli` (MIT, 8,192 tokens).
  - `[connectors]`: `watchfiles>=1.0` (MIT), `slack-sdk>=3.35` (MIT), `msgraph-sdk>=1.60` (MIT), `fsspec>=2024.10` (BSD-3-Clause), `docling-parse>=5.0` (MIT).
- **Explicitly Forbidden Dependencies & Traps (NEVER INSTALL OR COPY)**:
  - **NO** `kuzu` (archived Oct 10, 2025; v0.2 local target is `ladybugdb`, MIT).
  - **NO** `neo4j` CE server bindings (GPLv3).
  - **NO** `markitdown` / `markitdown-ocr` (AGPL exposure).
  - **NO** `apache/opendal` prebuilt wheels (bundles MPL-2.0 crates and musllinux `libgcc_s` GPL-3.0-or-later).
  - **NO** `guardrails-ai` (`guardrails-api` uses Modified Elastic License), `bespokelabs/Bespoke-MiniCheck-7B` (`CC BY-NC 4.0` weights), `HHEM-2.3` (commercial-only), or `kortix-ai/CompanyOS` code (`Elastic-2.0` + Platinum Compute exclusivity).
  - **NO** archived `modelcontextprotocol/servers-archived` Slack/GDrive servers (archived May 29, 2025).

### 3. Target Repository Layout
```text
hakf/
├── LICENSE                         # MIT License
├── README.md
├── pyproject.toml
├── canon/                          # Tier 0: Human-only laws, closed flat schemas, and templates
│   ├── constitution.yaml           # Global invariants, closed node/edge enums, authority order, Canon amendment rules
│   └── templates/
│       ├── domain_concept.yaml     # Context-dimension template
│       ├── kinetic_sop.yaml        # Kinetic-dimension skill/SOP template
│       └── decision_record.yaml    # Cross-dimensional ADR/decision template
├── graph/                          # Tier 1: Git-backed Markdown + YAML hypergraph (v0.1)
│   ├── nodes/                      # Individual node .md files with YAML frontmatter
│   ├── edges/                      # Multi-node (k>=2) intra/inter hyperedge .yaml definitions
│   ├── .compiled/                  # Deterministic derived index (hypergraph.json, revision.json)
│   └── trust_ledger.json           # Per-template HITL/HOTL calibration, ROI & cost metrics
├── queue/                          # Tier 2: Append-only queues & connector watermarks
│   ├── flags/
│   │   └── flags.jsonl
│   └── state/
│       └── connector_cursors.sqlite
├── rig/
│   └── metis/                      # OpenRig seat definitions, prompts, and MCP bindings
│       ├── rig.yaml
│       └── seats/
│           ├── worker.yaml
│           ├── judge_panel.yaml
│           └── curator.yaml
├── src/
│   └── hakf/
│       ├── __init__.py
│       ├── cli.py                  # CLI: init, bootstrap, validate, compile, flag, triage, curate, judge, approve, status
│       ├── mcp_server.py           # Stateless MCP: session_manifest, assemble_context_packet, browse_semantics, resolve_semantics, resolve_workflow, flag_knowledge_gap
│       ├── core/
│       │   ├── models.py           # Pydantic models: Node, Hyperedge, SourceEnvelope, GapFlag, JudgeVerdict, ContextPacket
│       │   ├── templates.py        # TemplateRegistry & deterministic flat-contract validator
│       │   ├── canon.py            # CanonGuard immutability verifier & authority precedence resolver
│       │   └── compiler.py         # ContextCompiler (ACL-filtered budgeted subgraph assembly) & HypergraphCompiler (self_cross + edge compiler)
│       ├── gates/
│       │   ├── provenance.py       # Resilient anchor provenance (quote_snippet + section_path + source_hash) & temporal validity checker
│       │   ├── judge.py            # DSPy binary-invariant + tri-state judge panel + paired Parent-vs-Candidate eval
│       │   └── trust.py            # HITL <-> HOTL state machine, ROI metrics, and cost ledger
│       ├── curate/
│       │   ├── triage.py           # Stage A (SHA-256) + Stage B (HybridNodeIndex + 8k NLI StageBTriageEngine)
│       │   ├── bootstrap.py        # Corpus-frequency census & capped Day-0 seed bundle generator
│       │   ├── curator.py          # Asynchronous priority/batch queue reconciliation, supersession, & SkillAdam SOP loop
│       │   └── diff_builder.py     # Generates auditable staging PR/patch bundles & atomic revision swaps
│       ├── connectors/
│       │   ├── base.py             # Abstract SourceConnector + SQLite atomic cursor/watermark manager
│       │   ├── local_fs.py         # watchfiles awatch + Markdown/transcripts + docling-parse adapter
│       │   ├── github.py           # Git commit diffing + GitHub issues/PR incremental adapter
│       │   ├── slack.py            # slack-sdk Socket Mode + lag-window thread/edit/tombstone adapter
│       │   └── cloud_drives.py     # msgraph-sdk (/delta) & gdrive-fsspec incremental adapters
│       └── store/
│           ├── base.py             # Abstract HypergraphStore & VectorIndex interfaces (v0.2 seam)
│           └── git_markdown.py     # v0.1 snapshot-isolated Git Markdown + YAML + HyperNetX adapter
└── tests/
    ├── test_models_and_compiler.py
    ├── test_canon_guard.py
    ├── test_triage_nli.py
    ├── test_templates_and_gates.py
    ├── test_trust_state_machine.py
    ├── test_curator_bootstrap_and_connectors.py
    ├── test_git_store.py
    └── test_mcp_surface.py
```

### 4. Core Data Schemas

#### 4.1 Dual-Projection Knowledge Node (`graph/nodes/<node_id>.md`)
```yaml
---
id: "node:chem:reaction-screening-sop"
title: "Automated Reaction Screening Protocol"
tier: 1                             # 0 = canon (read-only), 1 = curated
node_family: "sop"                  # closed flat enum: ["term", "entity", "sop", "role", "constraint", "evidence"]
dimensions: ["context", "kinetic"]  # one or both: "context", "kinetic"
template_id: "tpl:kinetic_sop:v1"
acl_scopes: ["public"]              # visibility scopes e.g. ["public"], ["team:comp-chem"], ["restricted:leadership"]
decay_rate: "medium"                # enum: ["immutable", "low", "medium", "high"]
trust_state: "HITL"                 # enum: ["HITL", "HOTL"]
valid_from: "2026-11-24T00:00:00Z"
valid_to: null                      # null = active; ISO-8601 timestamp when superseded/tombstoned
self_cross_relations:               # compiled into self_cross hyperedges automatically
  - relation: "governs_execution"
    from_dimension: "context"
    to_dimension: "kinetic"
context_projection:
  summary: "Defines target scope, DFT/MLIP fidelity tiers, and data storage paths."
  canonical_terms: ["ReactionGraph", "transition-state ensemble"]
  data_sources:
    - uri: "s3://domain-data/reaction-profiles/"
      access_skill: "node:data:s3-reaction-query"
kinetic_projection:
  owner_role: "Computational Chemistry Lead"
  decision_authority: "human_required_for_novel_scaffolds"
  triggers: ["new_target_scaffold_registered"]
  steps_ref: "#kinetic-projection"
provenance:
  - source_id: "src:transcript:2026-11-10-rd-sync"
    source_type: "transcript"       # enum: ["canon", "decision_record", "github", "transcript", "slack", "doc"]
    source_hash: "sha256:9f86d081884c7d659a2feaa0c55ad015..."
    section_path: "Agenda > Screening Fidelity"
    quote_snippet: "All novel scaffolds require human review before launching Tier-2 DFT."
    snippet_hash: "sha256:4b227777d4dd1fc61c6f884f48641d02..."
    verified_by: "human:tj.mustard"
    verified_at: "2026-11-24T17:00:00Z"
version: 1
updated_at: "2026-11-24T17:00:00Z"
---

## Context Projection {#context-projection}
...

## Kinetic Projection {#kinetic-projection}
...
```

#### 4.2 Multi-Node Typed Hyperedge (`graph/edges/<edge_id>.yaml`)
Reserved for $k \ge 2$ distinct nodes (`intra_context`, `intra_kinetic`, `inter`), loaded alongside compiled `self_cross` edges into `hypernetx.Hypergraph`:
```yaml
id: "edge:001"
relation: "requires_input_schema"
projection_scope: "inter"           # enum: ["intra_context", "intra_kinetic", "inter"]
acl_scopes: ["public"]
endpoints:
  - node_id: "node:chem:reaction-graph-schema"
    dimension: "context"
    role: "input_specification"
  - node_id: "node:chem:reaction-screening-sop"
    dimension: "kinetic"
    role: "consumer_workflow"
judge_verdicts:
  - judge_id: "judge:schema-auditor"
    model: "claude-sonnet-4-6"
    verdict: "CONFIDENT_ACCEPT"     # enum: ["CONFIDENT_ACCEPT", "ESCALATE_TO_HUMAN", "REJECT"]
    invariants:
      canon_compliant: true
      provenance_grounded: true
      no_contradiction: true
      template_complete: true
provenance:
  - source_id: "src:canon:constitution-v1"
    source_type: "canon"
    source_hash: "sha256:..."
    section_path: "Section 2"
    quote_snippet: "Every kinetic workflow must bind to a typed context input schema."
```

### 5. Verification Gates, Triage, Conflict Resolution & MCP Surface
1. **Stage A & Stage B Triage (`hakf.curate.triage.StageBTriageEngine`)**:
   - **Stage A**: Drop chunks whose `source_hash` already exists in the processed watermark store.
   - **Stage B**: Retrieve top-$k$ Tier 0/1 nodes via BM25 + Dense Cosine RRF (`HybridNodeIndex`). Deterministically split incoming snippets into atomic claims and run batched 3-way NLI (`dleemiller/ModernCE-large-nli` MIT, 8,192 tokens; fallback `dleemiller/ModernCE-base-nli` MIT ONNX) with temperature scaling ($T^*$), bidirectional contradiction veto on borderline pairs, and deterministic numeric-divergence checks. Route to `SKIP`, `NOVEL_EXTENSION` (batch Curator queue), or `CONTRADICTION` (high-priority Curator alert).
2. **Conflict Resolution & Supersession (`hakf.curate.curator`)**:
   - Precedence order: `canon (5) > decision_record (4) > github (3) > transcript (2) > doc (2) > slack (1)`.
   - Higher-authority updates non-destructively supersede lower/equal prior Tier 1 nodes by setting `valid_to` on `version: N`, writing `version: N+1`, and emitting an `inter`/`intra` `supersedes` hyperedge. Equal-authority contradictions escalate to `ESCALATE_TO_HUMAN`.
3. **Stage C — Invariant-First Multi-Judge Panel (`hakf.gates.judge.JudgeEnsemble`)**:
   - Checks hard binary invariants (`canon_compliant`, `provenance_grounded`, `no_contradiction`, `template_complete`) across heterogeneous `DSPy` judge personas (`SchemaProvenanceAuditor`, `ContradictionCritic`, `KineticCompletenessReviewer`), runs paired Parent-vs-Candidate checks on updates, records token/USD cost, and emits tri-state verdicts (`CONFIDENT_ACCEPT | ESCALATE_TO_HUMAN | REJECT`).
4. **Gate 4 — HITL / HOTL Trust & ROI Ledger (`graph/trust_ledger.json`)**:
   - Tracks per-template `state` (`HITL` | `HOTL`), `consecutive_passes`, `total_runs`, `human_overrides`, `contradictions`, `retrieval_count`, `gap_flag_rate`, and `cumulative_judge_cost_usd`.
   - Promotes `HITL -> HOTL` only when `consecutive_passes >= min_consecutive_passes`, all judges emit `CONFIDENT_ACCEPT`, and `unresolved_flags == 0`. Demotes `HOTL -> HITL` immediately on human edit/override, contradiction, or `ESCALATE_TO_HUMAN`/`REJECT`.
5. **Stateless Active-Retrieval MCP Surface (`hakf.mcp_server`)**:
   - `session_manifest(caller_scopes)`: Compact Tier 0 Canon rules + `graph_revision` ETag.
   - `assemble_context_packet(intent, domain, token_budget, caller_scopes)`: Single-call `ContextCompiler` packet synthesizing applicable Canon rules, ACL-filtered Context facts, Kinetic decision/SOP steps, citations, and `HITL`/`HOTL` trust warnings.
   - `browse_semantics(query, dimension, tag, caller_scopes)` & `resolve_semantics(node_ids, caller_scopes)`.
   - `resolve_workflow(node_id_or_trigger, caller_scopes)`: Traverses `inter`, `intra_kinetic`, and `self_cross` edges to return active template, SOP steps, decision authority, and `HITL`/`HOTL` state.
   - `flag_knowledge_gap(...)` / `propose_patch(...)`: Silent background append to `queue/flags/flags.jsonl`.

### 6. Storage Backend Roadmap (`hakf.store.base`)
- **v0.1 (`GitMarkdownStore`)**: Snapshot-isolated Git Markdown + YAML + `HyperNetX` incidence graph + compiled `graph/.compiled/hypergraph.json`.
- **v0.2 Local-First (`LadybugStore` — planned seam)**: Embedded **LadybugDB** (MIT, active C++ Kuzu successor) with reified `:Hyperedge` nodes, `:PARTICIPATES_IN {role}` edges, FTS, and vector search.
- **v0.2+ Enterprise Concurrent (`PostgresPgvectorStore` — planned seam)**: **PostgreSQL + pgvector** (permissive PostgreSQL License) with MVCC snapshot isolation, HNSW vectors, domain-sharded parallel Curator workers, and Redis `graph_revision` caching.
