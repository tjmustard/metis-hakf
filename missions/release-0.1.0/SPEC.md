---
id: OPR.0.1.0
mission: release-0.1.0
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope mission create)"
created: "2026-11-25"
intent: "Build HAKF (Metis) v0.1.0: a standalone, MIT, offline-testable Python package that runs one local golden vertical slice of the knowledge factory (seed, retrieve, flag a gap, triage, curate, judge, approve, promote a snapshot) end to end with mock scorers and mock judges."
depends_on: []
hacf_schema: 1
hacf_type: SuperPRD
hacf_status: compiled
node_id: null
lore_refs: []
hacf_source: {draft: spec/active/Draft_PRD.md}
---

# SuperPRD: HAKF (Metis) v0.1.0 — Local Core Engine and Golden Vertical Slice

## Intent

Build HAKF (Metis) v0.1.0: a standalone, MIT, offline-testable Python package that runs one local
golden vertical slice of the knowledge factory end to end with mock scorers and mock judges. The
steps are: seed, retrieve, flag a gap, triage, synthesize, supersede, judge, approve, promote a
snapshot, graduate each template to HOTL and demote it. The slice is TJ's choice C: synthetic
reaction-screening fidelity escalation.

> This mission was compiled by resolve from `spec/active/Draft_PRD.md` and
> `spec/active/RedTeam_Report.md` (49 findings; both now archived, readable copies at `~/.hacf/metis-hakf-hacf/drafts/release-0.1.0/`), so it **replaces** the draft. It is **planning only**:
> the slices below are compiled and not dispatched. The ledger is greenfield
> (`spec/compiled/architecture.yml` is absent) and the build stage creates it. The seed lives under
> `incoming/handoff-v0.1.3/` (untracked). It is reference, not accepted code. Where this document and
> the seed disagree, this document wins (§5.1, deviations D-1 to D-9).

## 1. Introduction & Goals

### Problem
A coding factory has compilers and unit tests to judge its output. Knowledge has no such check.
Fluent prose can carry a contradiction, a stale assumption or an unsourced claim, and an agent will
retrieve it and act on it. Organisational and domain knowledge also has two faces:
- what is true: definitions, facts, where data lives, since when;
- what to do: who decides, which steps, which template.

Today those two faces live in separate documents that drift apart.

### Solution overview (v0.1.0)
`hakf` is a Python package and CLI. It keeps knowledge as a **dual-projection hypergraph**
(Context + Kinetic) in Markdown/YAML under an instance root, in three tiers:
- **Tier 0, Canon:** human-ratified laws, closed enums and templates.
- **Tier 1, the curated graph:** written only through staging bundles that are promoted atomically
  to an immutable snapshot (`graph_revision` N+1).
- **Tier 2, append-only queues:** gap and patch flags, flag resolutions, notifications, and a SQLite
  connector state store.

Incoming material passes through these gates in order:
1. Stage A: hash dedup per chunk.
2. Stage B: hybrid retrieval and NLI triage, with a numeric-divergence check.
3. A deterministic `NodeSynthesizer`.
4. Stage C: deterministic invariants plus pluggable judges.
5. Source-authority supersession.
6. A per-template HITL→HOTL trust ledger.

Agents read only published snapshots. What they see is filtered by ACL scopes that the operator
bound at server launch, and they read through a stateless tool surface.

v0.1.0 proves this loop **once, locally and offline**, on synthetic public fixtures. Mock NLI and mock
judges are the defaults. Real models and live connectors come in later milestones (see
`HAKF_Living_Master_Plan.md`).

### Audience
- **Primary:** TJ, as Canon Steward and first operator.
- **Secondary:** agent worker seats (any MCP-capable agent) that consume context packets.
- **Later:** a team (Stage 2, Terray R&D; v0.5.0).

## 2. Confidence Mandate

**Score: 9/10.** Every red-team finding has a recorded decision (§5.0). TJ's binding decisions are
Q1-Q4 (row `qitem-20261125060700-dea7d8e2835f7167`) and Q5-Q8 (question row
`qitem-20261125061821-c3b260084664c588`, answers row `qitem-20261125062651-7897551fa5c439fd`). The remaining point keeps the score at
9 rather than 10: the mock pipeline proves plumbing, not epistemics. That is accepted risk R-1, and
v0.2.0 retires it. RT-06 narrows the gap now by freezing the protocols, with their failure variants,
that the real backends must satisfy.

### Decisions log (TJ)
| # | Decision | TJ's answer (quoted) | Row |
|---|---|---|---|
| Q1 | Golden slice | "Q1 C: reaction-screening fidelity escalation, synthetic comp-chem (recommended)." | `qitem-20261125060700-dea7d8e2835f7167` |
| Q2 | `dspy` | "Q2 A: dspy moves to a [judge] extra; the core has a Judge protocol with mock judges (recommended)." | same |
| Q3 | Postgres | "Q3 A: Postgres/pgvector, multi-writer and Redis go to v1.x, not v1.0.0 (recommended)." | same |
| Q4 | `kinetic_sop` dimensions | "Q4 B (NOT the recommendation): keep 'Context Projection' as a required section, and change kinetic_sop's required_dimensions to both context and kinetic. This is a Tier 0 canon change authorised by TJ." | same |
| Q5 | HyperNetX (GPL `igraph`) | "Own index + optional extra": HAKF's own incidence index in core; HyperNetX only as an opt-in `hakf[hnx]` extra, installed separately, never vendored or bundled; GPL notice in the README; `igraph` allowed as a named licence exception for `[hnx]` only; H1 no longer requires HyperNetX in core | `qitem-20261125062651-7897551fa5c439fd` (answers to `…061821…`) |
| Q6 | `torch` CUDA wheels | "Q6: A": CPU-only `torch` for `[triage]` from the PyTorch CPU index; no `nvidia-*` in the lock | same |
| Q7 | MPL-2.0 dependencies | "Q7: A": MPL-2.0 only as an unmodified, separately installed dependency, never vendored, copied or bundled, named in the allowlist (TJ: "can we include it the bundled users a required to download it separately") | same |
| Q8 | `kinetic_sop` frontmatter | "Q8: A": add `context_projection.summary` and `self_cross_relations` to `kinetic_sop` required frontmatter (Tier 0, TJ-authorised) | same |
| — | Licence, author | MIT, "Thomas J. L. Mustard Ph.D." | `qitem-20261125061443-d93fb7dbedf01756` |
| — | Remote | origin `github.com/tjmustard/metis-hakf` (private). "Push: NOTHING during planning. After planning, push main plus an annotated tag only when a version passes its verdict and checks". The lead pushes; no other seat does. | same |

## 3. Scope

### In scope (v0.1.0), as slices
1. **Scaffold and licence guard** (slice 01): `pyproject.toml` (uv, MIT, the author, extras),
   `LICENSE`, `README.md`, `src/hakf/`, `tests/{unit,integration}/`, the offline socket guard, the
   `live` marker, the reviewed licence allowlist and its test, the core-footprint test, and ruff
   with Google pydocstyle.
2. **Models, ids and path safety** (slice 02): the Pydantic models, the closed id regex, the
   injective slug rule, the versioned node-file layout, tier-confined path resolution and an
   injectable clock.
3. **Canon** (slice 03): the starter constitution and the 3 templates as package data, with Q4 B
   and the Q8 outcome; `TemplateRegistry` with the per-dimension rule; `CanonGuard` with
   ratification records, the Canon hash, the human-actor rules and the bootstrap-only init write.
4. **Hypergraph compiler** (slice 04): `self_cross`, authored edges and compiled `supersedes`
   edges into a byte-identical `hypergraph.json`, plus the incidence index (HAKF's own, dict-based; HyperNetX only via the opt-in `[hnx]` adapter, TJ Q5).
5. **Snapshot store** (slice 05): `GitMarkdownStore` (staging, immutable snapshots, the single
   writer lock, `base_revision`, fsync, retention, the ETag, ACL filtering) and the reusable store
   contract suite.
6. **Connectors and Stage A** (slice 06): the `SourceConnector` ABC, the SQLite state store
   (cursors, processed chunks, work items), chunking, and `local_fs` with include and deny globs,
   root confinement and per-root `source_type` and scopes.
7. **Stage B triage** (slice 07): BM25, the `Embedder` protocol with a hashing embedder, RRF, claim
   decomposition, the `NLIScorer` logits protocol, `MockNLIScorer`, temperature scaling, the
   reverse veto, numeric divergence, and the `CrossEncoderNLIScorer` adapter (`[triage]`, untested
   against real weights).
8. **Gates and judges** (slice 08): the provenance gate, deterministic invariants, the `Judge`
   protocol with `JudgeError`, `MockJudge`, `JudgeEnsemble` aggregation, Parent-vs-Candidate, judge
   config and env overrides, cost metering, and a DSPy judge adapter behind `[judge]`.
9. **Trust gate** (slice 09): the per-template ledger, the pass definition, promotion, all seed
   demotion triggers, flag attribution and resolution.
10. **Curator** (slice 10): `NodeSynthesizer` and `TemplateFillSynthesizer`, authority routing,
    versioned supersession, scope derivation, staging bundles, the human approve path and HOTL
    auto-promotion.
11. **Bootstrap** (slice 11): a corpus census that selects source passages; the synthesizer turns
    them into a capped seed bundle.
12. **Context packets** (slice 12): `ContextCompiler` with typed cited items, the budget and
    truncation rules, `as_of` validity and untrusted-data framing.
13. **Tool surface and CLI** (slice 13): seven typed tool functions, a `schema_version`, bound
    scopes, the flag queue, the `[mcp]` stdio adapter, the `hakf` CLI, config validation and
    `hakf bench packet`.
14. **`rig/metis/`** (slice 14): a real OpenRig RigSpec and AgentSpecs, with HAKF seat contracts
    preserved beside them; validated when `rig` is present.
15. **Golden slice E2E** (slice 15): the synthetic fixtures, the example instance and the full
    offline E2E, with promotion driven through the pipeline.

### Out of scope (v0.1.0), each landed in a named plan version
- **Connectors:**
  - Slack and GitHub: v0.3.0.
  - msgraph, gdrive and docling: v0.4.0.
- **Real models:** real NLI and judge runs and T\* calibration are v0.2.0.
- **Purge and secret scanning:** `hakf purge` and the Stage A secret scanner are v0.3.0 (RT-M03).
- **Access control and decay:**
  - authenticated caller → scope binding: v0.4.0 (RT-M01);
  - `decay_rate` behaviour, and template amendment and node migration tooling: v0.4.0 (RT-M09).
- **Stores:** `LadybugStore` is v0.6.0, with an SQLite-store fallback (RT-M08). Postgres,
  multi-writer and Redis are v1.1.0 (TJ, Q3 A).
- **v0.7.0 hardening:**
  - cryptographic signing of ratification records;
  - CODEOWNERS on the private remote;
  - the network-served MCP;
  - the schema freeze.
- **Post-1.0:** the SkillAdam SOP loop and any DSPy optimiser (v1.x, RT-23).
- **Publishing:** any push or publish during planning. Pushes happen later, by the lead, under
  TJ's rule.

## 4. User Stories (Atomic)

| ID | User Story | Acceptance Criteria | Priority |
|---|---|---|---|
| US-001 | As a Canon Steward, I want `hakf init <root>` to lay down a valid instance | `hakf validate <root>` exits 0 on a fresh init. The constitution and 3 templates load, and the enums are closed. The init records one ratification entry. A second `init` on a root that has `canon/` is refused | P0 |
| US-002 | As a Canon Steward, I want Canon writes limited to the ratified human path | `CanonGuard` refuses `agent:*` actors and calls with no confirmer (`CanonViolation`). A `human:*` actor with a confirmer that returns True writes the file and appends a ratification record. `hakf validate` and `approve` fail with `CanonDrift` when the Canon hash differs from the last record | P0 |
| US-003 | As a curator, I want a node that is invalid for its template rejected deterministically | `TemplateRegistry.validate(node)` names the missing fields and sections. A `kinetic_sop` node missing either projection block or section fails | P0 |
| US-004 | As a worker, I want one compiled hypergraph | `hakf compile` writes `hypergraph.json` byte-identically on two runs. Edge YAML declaring `self_cross` or relation `supersedes` is rejected. A version file with `supersedes_version` yields one compiled `supersedes` edge | P0 |
| US-005 | As a worker, I want `assemble_context_packet(intent, domain, token_budget, caller_scopes, as_of)` to return a typed, cited packet within budget | Item tokens ≤ budget. Every item has ≥1 citation `{node_id, version, source_id, section_path}`. Applicable Canon comes first, truncation drops whole items with `truncated` and `omitted_count`, and a budget below the minimum returns an error object. Only nodes valid at `as_of` and visible to the effective scopes appear. Non-HOTL items carry a HITL warning | P0 |
| US-006 | As a worker, I want to read only the published revision | While a bundle is staged, every read tool returns revision N. After approval they return N+1. The ETag (revision + Canon hash) changes exactly once | P0 |
| US-007 | As a worker, I want `flag_knowledge_gap` to append safely | One validated JSON line per call. Two processes appending concurrently never interleave. A line over 16 KiB is refused. The per-process rate limit comes from config | P0 |
| US-008 | As a curator, I want unchanged chunks skipped | A re-ingested unchanged file produces 0 work items. One edited paragraph produces exactly 1. A crash injected between enqueue and commit leaves no lost or duplicated work after restart | P0 |
| US-009 | As a curator, I want Stage B to route each atomic claim | Named fixtures produce SKIP, NOVEL_EXTENSION and CONTRADICTION. "5 mg" vs "50 mg" routes CONTRADICTION despite entailment. "Step 3" vs "Step 4" and "2025" vs "2026" do not. The reverse-direction veto flips one forward entailment | P0 |
| US-010 | As a curator, I want contradictions resolved by source authority, non-destructively | Higher authority writes version N+1 as a new file with `supersedes_version`, and the prior file is unchanged except for `valid_to`. Equal authority gives `ESCALATE_TO_HUMAN` and no write. Lower authority gives SKIP plus a `contradiction_rejected` flag and no write | P0 |
| US-011 | As a Canon Steward, I want every candidate judged | Per-judge invariants and an aggregate (REJECT > ESCALATE/JudgeError > CONFIDENT_ACCEPT). Deterministic `template_complete` and `provenance_grounded` cannot be overridden by a judge. Parent-vs-Candidate fails when an invariant true on the parent is false on the candidate. Cost and tokens are recorded | P0 |
| US-012 | As an operator, I want judge models set in configuration | Changing `config/judges.yaml` or `HAKF_JUDGE_MODEL__SCHEMA_AUDITOR` changes the recorded `model`. No model-id literal appears in `src/` outside `hakf/defaults.py` | P0 |
| US-013 | As a Canon Steward, I want `hakf approve <bundle>` to promote atomically | Revision N+1 is published by an `os.replace` of `revision.json` naming an immutable snapshot dir. A crash before the rename leaves N fully readable. Of two concurrent approvals one wins and the other gets `RevisionConflict`. A stale-base bundle is refused | P0 |
| US-014 | As a Canon Steward, I want each template to graduate HITL→HOTL on its own threshold, and HOTL to mean something | Promotion happens at exactly 15/20/25 passes, with 0 unresolved flags attributed, and not one pass earlier. Demotion happens on a human edit, a contradiction against the template, ESCALATE or REJECT. A HOTL bundle auto-promotes without `approve` and writes a notification. A HITL bundle does not | P0 |
| US-015 | As a new instance owner, I want `hakf bootstrap` to propose a capped seed bundle | ≤ cap (default 25) nodes, ranked by term frequency × source spread. The census picks passages and the synthesizer builds the nodes. The same gates apply | P1 |
| US-016 | As a rig operator, I want `rig/metis/` to be real OpenRig specs | `rig spec validate` and `rig agent validate` exit 0, and are skipped when `rig` is absent. Every seed seat permission line has a destination | P1 |
| US-017 | As TJ, I want a forbidden or unreviewed dependency impossible to add silently | Every `uv.lock` package is in `licenses/allowlist.toml` with a permitted SPDX expression. Forbidden names fail, and an unknown package fails. The core export contains no `torch`, `transformers`, `dspy` or `sentence-transformers` | P0 |
| US-018 | As TJ, I want the golden slice to run end to end offline | `UV_OFFLINE=1 uv run --frozen pytest tests/integration/test_golden_slice.py` passes with the socket guard on and covers every §5.9 step | P0 |
| US-019 | As an operator, I want the MCP server's scopes bound at launch | A call whose `caller_scopes` exceed the bound set gets only the intersection. A restricted node never appears for a `public`-bound server | P0 |

## 5. Technical Specifications

### 5.0 Trade-off log (resolve; every red-team finding)
Each R-row is one decision. "Accept" means the red team's proposal is adopted as written in
`RedTeam_Report.md` (copy at `~/.hacf/metis-hakf-hacf/drafts/release-0.1.0/`); the contract text it adds is below in
§5.4. Slices cite R-ids.

| R | Finding (sev) | Decision |
|---|---|---|
| R1 | RT-01 (Crit) flags never resolve | Append-only `queue/flags/resolutions.jsonl` `{flag_id, resolution: resolved\|dismissed, bundle_id\|null, actor, ts}`. A bundle declares `resolves_flags[]`, and approval (human or HOTL auto) appends the resolutions. `hakf flag dismiss` (human, TTY) is the only other writer. Attribution: a flag with `node_refs` counts against those nodes' templates; a gap flag with no `node_refs` is unattributed until resolved and blocks no template. `unresolved_flags[t]` = attributed flags with no resolution |
| R2 | RT-02 (Crit) no node author | A `NodeSynthesizer` protocol `synthesize(claims, matched: Node\|None, template, source_meta) -> Node` with the deterministic `TemplateFillSynthesizer` (field map in §5.4). A model-backed synthesizer is v0.2.0. Bootstrap uses the same synthesizer |
| R3 | RT-03 (High) HOTL meaningless | HITL needs `hakf approve` (human). HOTL: a bundle whose every node's template is HOTL, whose aggregate is unanimous CONFIDENT_ACCEPT, which touches no Canon and has no escalation, is promoted by the curator (`actor: curator`) and appends a `queue/notifications.jsonl` line. Anything else stops for a human |
| R4 | RT-04 (Med) demotion and "pass" | Accept: one pass = one node of template t in an approved bundle with unanimous CONFIDENT_ACCEPT. A non-pass resets to 0. Demote on human edit/override, a contradiction routed against a node of t, or ESCALATE/REJECT on t, each gated by the template's `promotion_policy` flags |
| R5 | RT-05 (High) ACL | Accept (a)-(e): visible iff `acl_scopes ∩ effective_scopes ≠ ∅`, and `public` is visible to all. An edge is visible iff the edge and every endpoint are visible. Filter before ranking. A new node gets the scopes of its most restrictive source; differing non-public scopes escalate. A source without scopes defaults to `["instance"]`. The server binds scopes at launch and arguments only narrow them. Advisory until v0.4.0 (R-9) |
| R6 | RT-06 (High) mock seam | Accept: the logits protocol, `JudgeError` fails closed, and the deterministic invariants are computed in code |
| R7 | RT-07 (Med) hashing embedder | Accept as a stated limit. `VectorIndex` takes a batched `Embedder` protocol |
| R8 | RT-08 (High) version identity | Settled with no Tier 0 change: the logical `id` is stable; each version is `graph/nodes/<slug>@v<N>.md` with `version` and `supersedes_version`; edges bind to the logical id, resolved at `as_of`. `supersedes` is compiled only (never authored) between `X@vN` and `X@vN+1`, with scope `intra_<supersedes_dimension>`, where `supersedes_dimension` (context|kinetic) is set by the synthesizer from the projection section holding the contradicted sentence. No `supersession` enum value |
| R9 | RT-09 (High) snapshot contract | Accept in full (§5.4 Snapshot) |
| R10 | RT-10 (Med) packet assertable | Accept. `domain` matches the id's domain segment (`node:<domain>:…`), so no new Node field |
| R11 | RT-11 (Med) flag queue | Accept: `flock` + one `write()`, 16 KiB maximum, `GapFlag` validation, a rate limit from config (default 60/min/process), and the flag records the effective scopes |
| R12 | RT-12 (High) "human"/"signed" | Threat model: `CanonGuard` is a policy check on HAKF's write paths, not a sandbox. Detection: every snapshot manifest and the ETag carry the Canon sha256, and `validate`/`approve` raise `CanonDrift` against the last ratification record. "Signed" in v0.1.0 means a record made only through a confirmer (in the CLI an interactive TTY prompt, refused without a TTY; in Python an injected callable, with no env backdoor). `agent:*` actors are refused for approve/ratify/dismiss. Cryptographic signing is v0.7.0 |
| R13 | RT-13 (Med) trust in 2 places | Settled with no Tier 0 change: node `trust_state` stays required. It means the template state when the version was staged and is never rewritten. Packets read live trust from the snapshot's ledger copy |
| R14 | RT-14 (High) self-declared authority | Accept: `source_type` comes from connector config per root, never file content. A `decision_record` file needs a `source` ratification record for its sha256, else it ingests as `doc` with a `ratification_missing` flag. Node authority = the authority of the provenance entry grounding the contradicted claim. Lower authority → SKIP + `contradiction_rejected` |
| R15 | RT-15 (Med) secret ingestion | Accept: include globs, a fixed deny list, root confinement, no symlink escape, and a planted-secret test |
| R16 | RT-16 (High) id/path safety | Accept: the regex in §5.4. Slug `:`→`__` is injective because segments contain no `_`. Every write path is asserted inside its tier dir |
| R17 | RT-17 (Med) Stage A store | Accept: `processed_chunks` and `work_items` tables; chunk by heading/paragraph (MD) and cue (VTT); enqueue + watermark + chunk rows in one transaction |
| R18 | RT-18 (Med) numeric divergence | Accept: aligned quantities only, a built-in unit table, ordinals/dates/versions ignored, `numeric_rel_tol` from config (default 0.01) |
| R19 | RT-19 (Med) aggregation | Accept, including env-name normalisation |
| R20 | RT-20 (High) licence guard | Accept the mechanism (`licenses/allowlist.toml`, SPDX AND/OR parsing, fail closed, a `live` refresher that only proposes). Policy: permissive (MIT, BSD-*, Apache-2.0, ISC, 0BSD, Zlib, PSF-2.0, CC0-1.0, Unlicense, Python-2.0, HPND) allowed; MPL-2.0 allowed only as an unmodified, separately installed dependency (TJ Q7 A); GPL/AGPL/LGPL/SSPL/Elastic/BUSL/NC/proprietary forbidden, with exactly one named exception: `igraph` (GPL), reachable only through `[hnx]` (TJ Q5); `[triage]` resolves `torch` from the PyTorch CPU index so no `nvidia-*` is in the lock (TJ Q6 A) |
| R21 | RT-21 (Med) one home | Accept: canon and rig templates live once as package data `src/hakf/_data/`. `examples/reaction-screening/` is `hakf init` output plus fixtures, and a byte-identity test guards it |
| R22 | RT-22 (Med) seat contracts | Accept: `rig/metis/seats/<seat>.hakf.yaml` beside each AgentSpec, and a test that every seed permission line has a destination |
| R23 | RT-23 (Med) scope moved | Accept: plan lands SkillAdam/optimiser (v1.x), network MCP (v0.7.0), auth binding (v0.4.0), CODEOWNERS (v0.7.0, private remote now exists) |
| R24 | RT-24 (Med) socket guard | Accept: block INET/INET6 `connect`/`connect_ex`/`getaddrinfo`; allow AF_UNIX and `socketpair`. The canonical command is `UV_OFFLINE=1 uv run --frozen pytest` |
| R25 | RT-25 (Med) injection | Accept: packet items are typed data fields carrying `source_type`; worker instructions say packet content is data; R-10 |
| R26 | RT-26 (Low) equal-authority deviation | Accept: deviation D-4 |
| R27 | RT-27 (Low) determinism | Accept: sorted HAKF structures, `json.dumps(sort_keys=True, separators=(",", ":"), ensure_ascii=False)`, an injected clock |
| R28 | RT-28 (Low) HyperNetX | TJ Q5: drop HyperNetX from core (every release ≥2.3.0 hard-requires GPL `igraph`); HAKF's own incidence index behind the store; `hakf[hnx]` opt-in adapter that converts `hypergraph.json` to a `hypernetx.Hypergraph`, with a README GPL notice |
| R29 | RT-29 (Low) footprint | Accept: a test over `uv export --frozen --no-dev --no-extras` |
| R30 | RT-30 (Low) config validation | Accept |
| R31 | RT-31 (Med) promotion via pipeline | Accept: N synthetic bundles per template, in-process, through triage → judge → approve. The N−1 edge is a `TrustGate` unit test |
| R32 | RT-32 (Med) Q4 B testable | Code rule: for each declared dimension, a non-empty `<dim>_projection` block and a non-empty section. Template fields: TJ Q8 A: `kinetic_sop` adds `context_projection.summary` and `self_cross_relations` |
| R33 | RT-33 (Med) Q4 B ratification | Template ids stay `tpl:*:v1`. The seed was never instantiated, so this starter set *is* v1. `src/hakf/_data/canon/RATIFICATION.json` records TJ's authorising rows (Q4, Q8), the date and each file's sha256. `hakf init` appends the instance's first ratification record pointing to it |
| R34 | RT-34 (Low) init writes Tier 0 | Accept: `CanonGuard` allows the bootstrap write only when `canon/` is absent |
| R35 | RT-35 (Med) risk rows | Accept: R-9 to R-13 below |
| R36 | RT-36 (Med) latency baseline | Accept: `hakf bench packet` writes p50/p95 packet and Stage-A-per-chunk times to `benchmarks/baseline-v0.1.0.json` with machine info |
| R37 | RT-37 (Low) bound-scope metric | Accept (US-019) |
| R38 | RT-38 (Low) ruff docstyle | Accept: `select` includes `D`, `convention = "google"` |
| R39 | Remote changed after the draft | TJ replaced "local only" with a private origin and no push during planning (row `…061443…`). The draft's "DO NOT add a git remote" is replaced by §6's push rule |
| R40 | Replan OPR.0.1.0.1: the real `uv lock` has operands outside R20 | Lead decision (TJ informed; may overrule): add `MIT-0` (cffi), `CNRI-Python` (regex) and `BSL-1.0` (torch) to `[policy].allowed`. All three are permissive, OSI-approved and non-copyleft, so this widens the permissive list and is not a new exception; `igraph` stays the only one. Also fixed for slice 01: one allowlist entry per locked name+version (exact version, no specifiers); `+cpu` builds are evidenced from the wheel's `METADATA` (`file:<wheel>/METADATA`); a classifier maps to SPDX only through a fixed table of unambiguous classifiers (`pypi:classifier`), and an ambiguous one (`BSD License`, `Other/Proprietary`, bare `GPL`, `Public Domain`, several licence classifiers) needs the LICENSE file. Commit trailer `HACF-Replan-Of: OPR.0.1.0.1` |
| R41 | Replan OPR.0.1.0.7 (audit of slice 10, row `…075430…`): Stage B sets no `matched_ref` on NOVEL_EXTENSION, so §5.9 step 5 cannot build the SOP's next version | Fix in a new slice 16 (`OPR.0.1.0.16`, order 105: after 10, before 11), because slice 07 is audited and no unfinished slice owns Stage B. Rule: a `neutral` NOVEL_EXTENSION carries `matched_ref` = the first retrieved candidate (RRF order, above `min_retrieval`) that has an R18-aligned sentence (token Jaccard ≥ 0.3), with that sentence's `section`; none aligned → `None` (new node); `no_retrieval` → `None`. This narrows the audit's "top retrieved ref above `min_retrieval`": RRF plus the hashing embedder put nearly every node above 0.0, so the literal rule would turn every NOVEL claim into an extension and break §5.9 step 11's new nodes. The curator is unchanged. Slice 15 now depends on 16 and records three constraints: connectors emit no `domain`, so ids are `node:general:…` (the §5.4 connector config gains no `domain` key in v0.1.0); Stage A chunks are single paragraphs, so `Owner:`/`Decision authority:` share the claim's paragraph; the step-5 claim aligns with an SOP sentence and the step-11 sources align with no existing node. No seed changes. Commit trailer `HACF-Replan-Of: OPR.0.1.0.7` |
| R42 | Replan OPR.0.1.0.13 (audit iteration 1, row `…083834…`): slice 13 named `FastMCP` (`from mcp.server.fastmcp import FastMCP`), which does not exist in the locked `mcp` 2.3.0; there `mcp.server.fastmcp` is a stub that raises "FastMCP was renamed to MCPServer" | Lead decision (audit option A): slice 13 names `MCPServer` from `mcp.server.mcpserver` (`MCPServer("hakf")`, `@server.tool()`, `run(transport="stdio")`) in §1, Mini-req 4, Task 3/6 and the proof contract. No lock change and no `mcp<2` pin. The proof contract adds that `tests/unit/test_mcp_stdio.py` must pass with the `[mcp]` extra installed (e.g. `UV_PROJECT_ENVIRONMENT=<scratch venv> uv run --frozen --extra mcp pytest tests/unit/test_mcp_stdio.py`), not only skip offline. Only slice 13 is recompiled; no seed changes. Commit trailer `HACF-Replan-Of: OPR.0.1.0.13` |
| R43 | Replan OPR.0.1.0.15 (audit iteration 1, row `…095120…`): an extension never retires its parent, so the rev-3 packet serves SOP@v1 ("5 kcal/mol", `valid_to` null) beside SOP@v3 ("3 kcal/mol"); and the curator reads `valid_to` from a later clock call than the new version's `valid_from`, so retired and new versions overlap | Lead decision (audit option A): every staged node with a matched parent (extend or supersede) carries the `{ref: X@vN, valid_to}` patch, so at most one version of a logical id is valid at any `as_of` (R8); the patch's `valid_to` is the new version's `valid_from` exactly, with no second clock read and no clamp, and a backwards clock escalates `validity_regression` instead. Option B (the store or packet serves the highest version per id) is rejected: it hides the gap instead of recording the retirement in history. Fix in a new slice 17 (`OPR.0.1.0.17`, node `hakf_curator`, order 145: after 14, before 15), because slice 10 is audited. Slice 15 now depends on 17 and re-runs after it; its text is corrected: req 3 (7) scope is `intra_context` (R8 and the §5.4 field map put the contradicted step in the Context Projection), req 3 (10) is asserted on the whole packet, and its integration files are registered explicitly on `hakf_golden_slice` (no `tests/integration/**` glob, no `--allow-shared`). No seed changes. Commit trailer `HACF-Replan-Of: OPR.0.1.0.15` |
| R44 | Replan OPR.0.1.0.17 (builder halt, row `…095546…`): R43's strict clock rule fails 4 pre-existing tests in `tests/unit/test_curator.py` (`test_higher_authority_supersedes`, `test_resolved_flag_narrows_the_node_scopes`, `test_neutral_claim_extends_the_aligned_node_else_builds_a_new_one`, `test_stale_node_bearing_demotion_is_carried_forward_not_lost`). Their `seed()` publishes the parent with `valid_from` 2026-11-25 (the `node_data` default in `test_provenance.py`), but the `world` fixture clock is `FixedClock(NOW = 2026-06-01)`, so every child's `valid_from` precedes its parent's. The old `max(now, matched.valid_from)` clamp hid this | Lead decision (builder option a): R43 stays strict (a backwards clock escalates `validity_regression` and is never clamped). Slice 17 may correct the fixture dates: `seed()` in `tests/unit/test_curator.py` sets `valid_from` to `T0` (2026-01-01) unless the caller overrides it, so seeded parents have `valid_from` ≤ the fixture clock's `NOW`. This corrects a fixture and weakens no assertion. `test_provenance.py` and its `node_data` stay unedited, so `hacf_touches` is unchanged. Resolve checked this on a scratch worktree of `520b92f` with the builder's curator patch: 4 failed / 416 passed without the `seed()` change, 420 passed / 5 skipped with it. Only slice 17 is recompiled; no seed changes. Commit trailer `HACF-Replan-Of: OPR.0.1.0.17` |
| RM | RT-M01 to RT-M11 | Applied to `HAKF_Living_Master_Plan.md` (its Change Log, 2026-11-25 resolve entry). In v0.1.0: M04 (contract suite, slice 05), M05 (= R36), M07 (frozen protocols = R6), M11 (`schema_version`, slice 13) |

### 5.1 Architecture and deviations from the seed
The architecture follows `HAKF_SPEC.md` §1-§6 except where a deviation says otherwise:
- **D-1. Framework ≠ instance.** The package is the framework. An instance lives at `--root`/`HAKF_ROOT`
  with `canon/ graph/ queue/ config/ rig/`. The repository ships only `examples/reaction-screening/`,
  which is synthetic.
- **D-2. Pluggable and mock by default.** `NLIScorer`, `Judge`, `Embedder` and `NodeSynthesizer` are
  `typing.Protocol`s. The core imports no `torch`, `transformers` or `dspy`.
- **D-3. In-house BM25 and hashing embedder** (numpy). Sentence-transformers is behind `[triage]`.
- **D-4. Equal-authority contradictions escalate** (constitution invariant). The seed spec's §5.2
  "lower/equal" wording is not followed.
- **D-5. Tools are plain functions first.** The MCP stdio binding is a thin `[mcp]` adapter.
- **D-6. Filesystem snapshot isolation** (§5.4 Snapshot). Committing `graph/` to Git is the
  operator's choice.
- **D-7. Versioned node files** (R8), and `supersedes` is compiled only.
- **D-8. Incidence index:** HAKF's own dict-based incidence index (node → edges, edge → nodes, by scope) built from `hypergraph.json`; HyperNetX is an opt-in `[hnx]` adapter only (TJ Q5). Seed §3/§6 named HyperNetX in core; current releases require GPL `igraph`.
- **D-9. Seat files** become OpenRig RigSpec `version: "0.2"` and AgentSpecs, plus `*.hakf.yaml`
  contracts.

### 5.2 Blast radius
Greenfield. There is no ledger (`hyper_ledger.py show` → "no ledger at spec/compiled/architecture.yml"),
so nothing can be measured. Slice 01 initialises the ledger. Every slice then registers its node with
`hyper_ledger.py ensure-node --from-spec <slice SPEC.md> --dimension Module`. Node ids are
`hakf_<area>` and are named in each slice.

### 5.3 Execution order
01 scaffold → 02 models → 03 canon → 04 compiler → 05 store → 06 connectors → 07 triage →
08 judges → 09 trust → 10 curator → 16 triage NOVEL ref (R41) → 11 bootstrap → 12 packets → 13 surface+CLI → 14 rig → 17 extend retires parent (R43) → 15 golden.
Each slice's `depends_on` is authoritative.

### 5.4 Contracts
- **Ids:**
  - Node ids match `^node:[a-z0-9][a-z0-9-]*(:[a-z0-9][a-z0-9-]*)+$`: the first segment after
    `node:` is the domain.
  - Edge ids match `^edge:[a-z0-9][a-z0-9-]*(:[a-z0-9][a-z0-9-]*)*$`.
  - The slug replaces `:` with `__`.
  - A version file is `graph/nodes/<slug>@v<N>.md`.
  - A version reference is `<id>@v<N>`.
- **Node frontmatter:**
  - The seed §4.1 fields, plus `version` (int ≥ 1), `supersedes_version` (int or null),
    `supersedes_dimension` (`context`|`kinetic`, required iff `supersedes_version` is set) and
    `valid_to`.
  - `trust_state` is stamped at staging (R13).
  - Extra fields are allowed only where the template and the model permit them.
- **Snapshot:**
  - The layout is `graph/.snapshots/<rev>/{nodes/,edges/,hypergraph.json,trust_ledger.json,manifest.json}`.
    `manifest.json` = `{revision, base_revision, canon_sha256, bundle_ids, created_at, files:{path: sha256}}`.
  - `graph/.compiled/revision.json` = `{revision, snapshot: ".snapshots/<rev>"}`, replaced with
    `os.replace`.
  - Readers resolve the pointer once per call and never read `graph/nodes/` (the working tree).
  - One writer: `flock(LOCK_EX)` on `graph/.lock` across build, swap and ledger update.
  - fsync the files, the snapshot dir and the parent before the swap, and the parent after it.
  - Keep the last `retain_snapshots` (config, default 3, minimum 2), and never delete the current or
    the previous one.
  - ETag = `sha256(f"{revision}:{canon_sha256}")[:16]`.
- **Bundle:** `graph/.staging/<bundle_id>/{bundle.json, nodes/, edges/}`.
  `bundle.json` = `{bundle_id, base_revision, created_at, actor, nodes:[<id>@v<N>], resolves_flags:[], verdicts:{…}, route}`.
- **Packet:**
  - `{schema_version, revision, etag, effective_scopes, items:[{kind: canon_rule|context_fact|kinetic_step, text, node_id, version, source_type, trust_state, hitl_warning, citations:[{node_id, version, source_id, section_path}]}], truncated, omitted_count}`.
  - On error: `{error: budget_too_small|…, min_budget}`.
  - The token counter is pluggable. The default is `ceil(len(text)/4)` + 10% margin. `min_budget`
    defaults to 256.
- **Flags:**
  - Each line is `{flag_id, ts, kind: gap|patch|contradiction_rejected|ratification_missing, effective_scopes, intent, node_refs[], detail, graph_revision}`.
  - Resolutions follow R1. Notifications are `{ts, kind: hotl_promoted|demoted|…, bundle_id, template_id}`.
- **Trust ledger** (`graph/trust_ledger.json`, copied into each snapshot): per `template_id`, the
  draft's fields plus `unresolved_flags` (derived) and `history[]` (append-only).
- **Judge config:**
  - `<root>/config/judges.yaml` holds `{backend: mock|dspy, judges:[{id, persona, model}]}`.
  - The defaults in `hakf/defaults.py` are `claude-sonnet-5-5`, `claude-opus-5-5` and
    `claude-haiku-5-5`.
  - Override with `HAKF_JUDGE_MODEL__<NAME>`, where `<NAME>` = upper(id without `judge:`) with `-`
    → `_`.
- **Connector config:** `<root>/config/connectors.yaml` holds `{roots:[{path, source_type, acl_scopes, include:[…]}]}`.
  The fixed deny list is `.env*`, `*token*`, `.git/`, `.cache/`, `*.key`, `*.pem`.
- **State store:** `queue/state/connector_state.sqlite`, in WAL mode, with these tables:
  - `cursors(connector_id, key, watermark, updated_at)`;
  - `processed_chunks(chunk_hash PK, connector_id, source_id, first_seen)`;
  - `work_items(id PK, chunk_hash UNIQUE, payload, state, created_at)`.
- **TemplateFillSynthesizer field map (R2):**
  - `id` = the matched node's id, or `node:<domain>:<slug of source title>`;
  - `title` comes from the source's H1 or the matched node;
  - `context_projection.summary` is the first claim sentence (≤ 300 chars);
  - `kinetic_projection.owner_role` and `decision_authority` come from the source's labelled lines
    (`Owner:`, `Decision authority:`) or are inherited from the matched node; if missing, the
    synthesizer raises `SynthesisIncomplete` and the route escalates;
  - `self_cross_relations` is inherited from the matched node, or comes from the template default
    when both dimensions are present (`governs_execution`, context → kinetic);
  - `provenance` comes from the chunk (`source_id`, `source_hash`, `section_path`, `quote_snippet`,
    `snippet_hash`);
  - `acl_scopes` follow R5(d), `decay_rate` is the matched node's or `medium`, `trust_state` follows
    R13, and the Markdown sections come from the claims.

### 5.5 Dependencies
- **Core:** `pydantic>=2.0`, `pyyaml>=6.0`, `jsonschema>=4.0`, `typer>=0.12`, `numpy>=1.26`
  (no `hypernetx`: TJ Q5). No `dspy`.
- **Extras:**
  - `[triage]`: `sentence-transformers>=3.0`, `transformers>=4.48`, `onnxruntime>=1.19`
    , with `torch` pinned to the PyTorch CPU index through `[tool.uv.sources]` (TJ Q6 A).
  - `[judge]`: `dspy>=3.4.1`.
  - `[connectors]`: `watchfiles>=1.0`.
  - `[mcp]`: `mcp`.
  - `[hnx]`: `hypernetx>=2.4`. Opt-in only; it pulls GPL `igraph`, the one named licence exception (TJ Q5). README carries a GPL notice.
- **Dev:** `pytest>=8.0`, `ruff`.
- **Import rule:** no module imported by the core test suite imports an extra. Adapters import their
  extra lazily inside the constructor and raise `MissingExtra("<extra>")`.

### 5.6 Licence verification
- **Draft §5.6 table:** checked on PyPI and HF, 2026-11-25. It is kept in the archived draft.
- **Resolve's own checks** (PyPI JSON, 2026-11-25):
  - `hypernetx` 2.3.0-2.4.3 hard-require `igraph` (GPL);
  - 2.2.0 requires `numpy<2`, `networkx<3`;
  - `certifi` 2026.11.20 is MPL-2.0, and `httpx` requires it;
  - `torch` 2.15.0 requires `nvidia-*-cu13` on Linux.
- **The allowlist is authoritative:** `licenses/allowlist.toml`, reviewed by a person, is the
  authority from slice 01 on.

### 5.7 Configuration and secrets
- No credential is read by any v0.1.0 code path.
- The HF token file, Slack tokens and `.env` values are never read. `local_fs` deny globs back this
  up (R15).
- Later credentials come from the environment at run time and are TJ's to provide (v0.2.0 live
  runs are TJ-run; see the plan).

### 5.8 Offline CI
- The canonical command is `UV_OFFLINE=1 uv run --frozen pytest`.
- `tests/conftest.py` installs the R24 socket guard for every test, except tests marked
  `@pytest.mark.live`, which are skipped unless `HAKF_LIVE=1`.

### 5.9 Golden vertical slice C (TJ, Q1): E2E steps
1. `hakf init` an instance from the example fixtures (synthetic corpus under
   `examples/reaction-screening/sources/`).
2. `hakf bootstrap` → seed bundle (a `kinetic_sop` "reaction-screening protocol" carrying both
   projections and `governs_execution`, a `domain_concept` "fidelity tier", and a `decision_record`
   "adopt two-tier fidelity screening" from a ratified decision source) → human approve → rev 1.
3. A worker calls `assemble_context_packet` with intent "launch Tier-2 DFT on a novel scaffold". No
   rule covers novel scaffolds.
4. The worker calls `flag_knowledge_gap` with `node_refs` = [the SOP], and a flag is appended.
   `kinetic_sop` now has 1 unresolved attributed flag.
5. `local_fs` ingests a transcript (`transcript`, authority 2): "novel scaffolds require human
   review before Tier-2 DFT". Stage A → Stage B gives NOVEL_EXTENSION → the synthesizer builds the
   SOP's next version → the bundle `resolves_flags` the step-4 flag; the prior version gets `valid_to` (R43).
6. Judges + Parent-vs-Candidate → human approve → rev 2. The flag is resolved.
7. A ratified `decision_record` source (authority 4) changes the DFT energy-window threshold
   ("5 kcal/mol" → "3 kcal/mol"). Numeric divergence gives CONTRADICTION. The synthesizer writes
   N+1 with `supersedes_version`, the prior version gets `valid_to` = N+1's `valid_from` (R43), and a compiled `supersedes`
   edge appears.
8. Judges + Parent-vs-Candidate → approve → rev 3.
9. A restricted-scope node exists in the fixture. It never appears for a `public`-bound packet
   (R5, US-019).
10. The repeat packet call returns rev 3 content with the new threshold and the review rule, cited.
11. For each touched template, synthetic bundles are pushed in-process through triage → judge →
    approve until the template's own `min_consecutive_passes`. It promotes, and one fewer does not.
    One HOTL bundle then auto-promotes with a notification (R3).
12. A human edit demotes the template back to HITL.

## 6. Negative Constraints

**Licence and dependencies**
- **DO NOT** licence the repo other than MIT, or add a dependency, weight or copied code outside
  the R20 policy.
- **DO NOT** install, depend on, vendor, copy from or target any of these:
  - `kuzu`;
  - `neo4j`;
  - `markitdown`/`markitdown-ocr`;
  - `apache/opendal` wheels;
  - `guardrails-ai`;
  - `Bespoke-MiniCheck-7B`;
  - `HHEM-2.3`;
  - `modelcontextprotocol/servers-archived`;
  - any `kortix-ai/CompanyOS` code.
- **DO NOT** use `pip install`. Use `uv add` and commit `uv.lock`.

**Tests and secrets**
- **DO NOT** make any required test need network, weights, a GPU or credentials.
- **DO NOT** read, print, log or commit the HF token, Slack tokens or `.env` values.

**Models and thresholds**
- **DO NOT** hard-code a model id outside `hakf/defaults.py`.
- **DO NOT** hard-code a promotion threshold.

**Canon, graph and readers**
- **DO NOT** let an `agent:*` actor, or a call without a confirmer, write Canon, approve, ratify or
  dismiss.
- **DO NOT** let a reader see staging or the working tree, or return anything outside the effective
  scopes.
- **DO NOT** overwrite or delete a node version file. Setting `valid_to` is the one permitted
  in-place change, and it is made in the new snapshot only.
- **DO NOT** auto-merge equal-authority contradictions, or take authority from file content.

**Standalone**
- **DO NOT** import or shell out to OpenRig or HACF from `src/hakf/`, or read the HACF workbench.

**Repository**
- **DO NOT** push, tag remotely, or add another remote. The lead pushes only under TJ's rule (§2).
- **DO NOT** commit confidential or real organisational content. Fixtures are synthetic.
- **DO NOT** build anything listed out of scope in §3.

## 7. Risks & Mitigation

| ID | Risk | Mitigation |
|---|---|---|
| R-1 | Mocks pass where real models fail | Frozen protocols with failure variants (R6). The mock is keyed on decomposed pairs. v0.2.0 runs the live rerun (candidate outputs, human-promoted) |
| R-2 | FS snapshot isolation not crash-safe everywhere | fsync discipline + `os.replace`. Crash-injection and race tests. Windows and network-FS caveats documented |
| R-3 | v0.1.0 is large (15 slices) | Strict order, one slice at a time, each with its own oracle |
| R-4 | Transitive licence surprises | The allowlist fails closed. Resolve already found `igraph`, `certifi` and `nvidia-*` (R20, R28) |
| R-5 | OpenRig spec schema drift | Validate with the installed `rig` and record its version. Skip when it is absent |
| R-6 | Token count heuristic | A pluggable counter with a margin. A real tokenizer can go behind an extra |
| R-7 | Confidential content leaks into the repo | D-1. A guard is planned for v0.4.0. OQ-5 goes to TJ at v0.4.0/v0.5.0 |
| R-8 | `self_cross`/`supersedes` authored by hand | Validator rejects both in edge YAML (US-004) |
| R-9 | ACL is advisory until authenticated callers exist | Scopes bound at launch now (R5e). Authenticated binding at v0.4.0, before any confidential content |
| R-10 | Prompt injection via curated content | Typed data fields + `source_type` (R25). Worker instructions. The real-judge invariant at v0.2.0 |
| R-11 | Canon/approval bypass by a shell-capable agent | Detection via the Canon hash in snapshots/ETag + `CanonDrift`. Confirmer-only records. Signing at v0.7.0 |
| R-12 | Concurrent writers / stale bundles | The single `flock` writer + the `base_revision` check (R9) |
| R-13 | Disk growth (flags, snapshots); secret ingestion | 16 KiB lines + a rate limit. Snapshot retention. Deny globs. `purge` at v0.3.0 |

## 8. Success Metrics
- `UV_OFFLINE=1 uv run --frozen pytest` exits 0, with the golden slice included.
- `uv run ruff check .` and `uv run ruff format --check .` exit 0.
- The `hypergraph.json` sha256 is identical over two compiles.
- 0 out-of-scope items across all golden-slice packet calls, and the bound-scope intersection is
  asserted.
- Promotion happens at exactly 15/20/25, and N−1 does not promote.
- The licence test reports 0 forbidden, 0 unreviewed and 0 disallowed over the whole `uv.lock`. The
  core export has no heavy packages.
- `rig spec validate` and `rig agent validate` pass on `rig/metis/` when `rig` is present.
- Both projections are enforced on `kinetic_sop`.
- `hakf bench packet` writes the baseline file.

## Slices

<!-- BEGIN HACF GENERATED: slices -->
| id | slice | intent |
|---|---|---|
| OPR.0.1.0.1 | slices/01-scaffold-licence | Create the uv-managed MIT hakf package skeleton with ruff/pytest gates, an offline socket guard, CPU-only torch and opt-in [hnx] extras, a committed uv.lock and a fail-closed licence allowlist test over the whole lock. |
| OPR.0.1.0.2 | slices/02-core-models | Define HAKF's Pydantic models, closed id grammar with an injective slug, versioned node-file naming, tier-confined path resolution and an injectable clock. |
| OPR.0.1.0.3 | slices/03-canon | Ship the starter Canon as package data with TJ's Q4 B and Q8 A changes and a ratification record, and implement TemplateRegistry, CanonGuard and the core of hakf init. |
| OPR.0.1.0.4 | slices/04-hypergraph-compiler | Compile node versions and authored edges into a byte-identical hypergraph.json with compiled self_cross and supersedes edges, HAKF's own incidence index and an opt-in [hnx] adapter. |
| OPR.0.1.0.5 | slices/05-snapshot-store | Implement GitMarkdownStore with staging bundles, immutable snapshots behind an atomic pointer swap under a single-writer lock, base-revision checks, ACL and as_of filtered reads, and a reusable store contract suite. |
| OPR.0.1.0.6 | slices/06-connectors-stage-a | Implement the SourceConnector ABC, the SQLite state store, stable chunking with exactly-once Stage A enqueueing, and a confined local_fs connector whose source type and scopes come only from config. |
| OPR.0.1.0.7 | slices/07-triage-stage-b | Implement Stage B triage: BM25 plus hashing-embedder RRF retrieval, claim decomposition, the NLI logits protocol with a seeded mock, temperature, reverse veto and numeric divergence routing, and a [triage] cross-encoder adapter. |
| OPR.0.1.0.8 | slices/08-gates-judges | Implement the provenance gate, deterministic invariants, the fail-closed Judge protocol with MockJudge, JudgeEnsemble aggregation and Parent-vs-Candidate, configurable judge models and a [judge] DSPy adapter. |
| OPR.0.1.0.9 | slices/09-trust-gate | Implement TrustGate's per-template HITL/HOTL ledger with the defined pass, threshold-from-template promotion, all demotion triggers, ROI counters and append-only flag resolutions with attribution. |
| OPR.0.1.0.10 | slices/10-curator | Implement the curator: deterministic node synthesis, source-authority routing, versioned supersession, scope derivation, flag-resolving staging bundles, the human approve path and HOTL auto-promotion. |
| OPR.0.1.0.11 | slices/11-bootstrap | Implement hakf bootstrap: a deterministic corpus census that ranks passages and a capped seed bundle built by the same synthesizer and gates, staged and not promoted. |
| OPR.0.1.0.12 | slices/12-context-packets | Implement ContextCompiler: typed, cited, token-budgeted context packets with Canon first, whole-item truncation, as_of validity, HITL warnings from the snapshot ledger and untrusted-data framing. |
| OPR.0.1.0.13 | slices/13-tool-surface-cli | Expose the seven tool functions with launch-bound scopes and a schema version, a hardened flag queue, an [mcp] stdio adapter, the hakf CLI with TTY-confirmed human verbs, and hakf bench packet. |
| OPR.0.1.0.14 | slices/14-rig-metis | Convert the seed rig/metis sketches into a real OpenRig RigSpec and AgentSpecs shipped as package data, with every seed seat permission preserved in HAKF contracts and validation skipped when rig is absent. |
| OPR.0.1.0.15 | slices/15-golden-slice | Write the synthetic fixtures and example instance and run golden slice C end to end offline, from seed through supersession, ACL, per-template HOTL promotion at its own threshold, auto-promotion and human demotion. |
| OPR.0.1.0.16 | slices/16-triage-novel-ref | Make a Stage B NOVEL_EXTENSION route carry the first retrieved node with an aligned sentence as matched_ref, so the curator extends that node instead of always building a new one. |
| OPR.0.1.0.17 | slices/17-extend-retires-parent | Make every new version of an existing node retire its parent in the same bundle, with the parent's valid_to equal to the new version's valid_from, so at most one version of a logical id is valid at any as_of. |
<!-- END HACF GENERATED: slices -->

## Status

- compiled
