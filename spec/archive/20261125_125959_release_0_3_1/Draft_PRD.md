---
intent: 'Build HAKF (Metis) v0.3.1, the first test/eval point release: the Tier A/B/C mapping onto the existing markers with a measured offline baseline and a named fast subset, the evals/ skeleton with config thresholds, the chem-cat-opt-v1 example instance authored from the 10 CC BY papers with ATTRIBUTION/NOTICE, a DOI denylist and no-PDF guard, and the Golden 8 as named offline E2E tests, all buildable overnight with one slice-scoped DOI landing-page grant.'
hacf_schema: 1
hacf_type: SuperPRD
hacf_status: draft
lore_refs: [ADR-0002, ADR-0003, ADR-0004, ADR-0008, ADR-0012]
---

# SuperPRD: HAKF (Metis) v0.3.1 — Test tiers, eval skeleton and the `chem-cat-opt-v1` corpus

## Intent

v0.3.1 is the first of the test/eval point releases (TJ, TE Q1). It ships no new product behaviour. It
gives HAKF a second, realistic domain instance (`examples/chem-cat-opt-v1/`, authored from 10 CC BY
chemistry papers), the guard rails that keep that corpus licence-clean, the `evals/` package that
v0.3.2-v0.4.1 build on, the "Golden 8" release-blocking E2E scenarios as named offline tests on the new
instance, and a measured offline-time baseline that v0.3.2 turns into an enforced gate.

- **Base:** `2178438` (mission `release-0.3.0` closed). **Branch:** `feature/hakf-v0.3.1`. Only the lead
  commits the mission and pushes. v0.2.0 and v0.3.0 are built but **not tagged**; their live worktrees
  (`~/PROJECTS/hakf-v0.2.0-live`, `~/PROJECTS/hakf-v0.3.0-live`) are never touched. Their release
  commits merge forward into this branch later.
- **State at base (measured by spec-architect, 2026-11-25, this machine, one run):**
  `UV_OFFLINE=1 uv run --frozen pytest -q -p no:cacheprovider` → **1261 passed, 57 skipped in
  60.01 s** wall (user 47.6 s, sys 2.1 s, 82 % CPU, serial). The two slowest tests are both in
  `tests/unit/test_live_replay.py` (10.66 s and 5.27 s, the shadow replay of the golden slice).
- **Source of scope:** the master plan's v0.3.1 section and the shared rules block of the test/eval
  releases; TJ's brief `~/.hacf/plans/hakf-test-eval/BRIEF.md`; the Gemini plan and build prompt beside
  it are input, not spec.

## 1. Introduction & Goals

### Problem
HAKF's only instance is the synthetic `reaction-screening` example (6 sources, 3 templates). Every
end-to-end guarantee is proven on one tiny domain, the test suite has no tier vocabulary beyond
`live`/`live_offline`, and there is no evaluation package to hang the NLI and judge evals of v0.3.2-v0.3.4
on. Gemini's test plan proposes a corpus and a "Golden 8", but the corpus file it names was never
provided, it misses one CC BY-NC-ND item, and several of its per-paper claims are not what the papers say
(§5.6).

### Solution overview (v0.3.1)
1. **`evals/` skeleton** — pydantic report/sample schemas, a candidate-output report writer and
   `config/evals.yaml` thresholds (status `measure`, never enforced in v0.3.1).
2. **Corpus guard** — `licenses/doi_denylist.toml` (both CC BY-NC-ND items),
   `licenses/corpus_sources.toml` (the 10-DOI allowlist), and one test module that fails on a
   denylisted or non-allowlisted DOI under `examples/` or `evals/`, on any tracked `*.pdf`, or on
   Terray content.
3. **`chem-cat-opt-v1` instance** — holds the **only network grant** of the release: first it reads the
   10 DOI landing pages to verify licences at source (TJ, OQ-TE3 B); then it authors the instance:
   derived-fact paper sources with short attributed quotes, synthetic governance sources, a gold
   graph of versioned node files and authored edge files with Context→Kinetic coupling, and
   ATTRIBUTION.md/NOTICE.
4. **NLI calibration pairs** — `evals/fixtures/chem_cat_opt_v1/nli_calibration_pairs.jsonl`, each pair
   citing a gold node id and a source DOI.
5. **Golden 8** — `tests/integration/test_e2e_golden_8.py`, one function per scenario, run on the new
   instance; three are new coverage (32-reader concurrency during a promotion, transitive ACL through an
   `inter` edge, kcal/mol and ee % numeric divergence).
6. **Tier map and timing** — the Tier A/B/C mapping documented in README and `pyproject.toml`
   comments, a named fast subset, and both wall-clock times recorded in the release record (TJ, TE Q4:
   measure, then enforce).

### Audience
TJ (reviews ATTRIBUTION.md and the timing baseline at the tag), the build seats (execute/audit), and the
architect seats of v0.3.2-v0.4.1, which consume `evals/schemas.py`, `config/evals.yaml` and the gold
graph (the mutator mutates it in v0.3.2).

## 2. Confidence Mandate

**Score: 9/10.** The scope is small, offline and mostly test/fixture code; the product code it touches
is limited to fixes that a new Golden 8 test proves necessary. The remaining point is the corpus: it is
authored by a seat from 10 papers, and its fidelity is checked by deterministic structure tests plus TJ's
ATTRIBUTION review, not by a chemist.

**No question for TJ is open.** Everything below was either decided by TJ (§2.1) or derived from the
code, the papers and the measurement (§2.2). The row's routing rule (one batched `question-for-tj` row to
`advisor-lead@kernel`) was therefore not used.

### 2.1 Decisions log (TJ, binding)
- **TE Q1** — v0.3.1-v0.3.4 between v0.3.0 and v0.4.0; v0.4.1 for the agent-UX eval.
- **TE Q3** — corpus = derived facts plus short attributed quotes from the **10 CC BY papers only**;
  the published ANIE version for AIMNet2-NSE (`10.1002/anie.202516763`); ATTRIBUTION/NOTICE; PDFs never
  committed; both CC BY-NC-ND DOIs on a denylist with a test; chemistry facts in the Context projection
  only, governance in the Kinetic projection only; no Terray content.
- **TE Q4** — measure, then enforce: Gemini's numbers become config thresholds; a release records a
  baseline, TJ reviews, enforcement starts the next release.
- **OQ-TE3 B** (row `qitem-20261125195609-c6adba7f9c277407`) — the v0.3.1 corpus slice gets a
  one-time network grant under the R201 A rules to read **only** the 10 DOI landing pages and record
  them in ATTRIBUTION.md; TJ reviews and checks by hand any page that refuses.
- **Earlier decisions that bind here:** `hypernetx` stays `[hnx]` (TJ Q5, ADR-0001); `dspy` stays in
  `[judge]` (TJ Q2 A); CPU-only until v0.5.0 (TJ v0.2.0 Q2 A, ADR-0002); HAKF never downloads (RT-M06);
  no new markers — reuse `live`/`live_offline`; H6 protocol freeze (ADR-0012,
  `tests/unit/test_protocols_frozen.py`); `kinetic_sop` requires both projections (TJ Q4 B/Q8 A,
  ADR-0003); ACL intersection visibility, edges need all endpoints (ADR-0008); versioned node files
  (ADR-0004).

### 2.2 Settled by the architect (derived, not asked)
- **OQ-TE4 (fast Tier A subset): settled, no new marker.** The full offline suite is 60.0 s, 4× the
  15 s target, and cutting tests is not an option. So:
  - **Tier A** stays the whole default offline suite. v0.3.1 records its wall-clock time.
  - **Tier A-fast** is a named, path-based subset (no marker): `tests/integration/test_e2e_golden_8.py`,
    the corpus guard, the store contract via `tests/unit/test_git_store.py`, `test_canon.py`,
    `test_context_packets.py`, `test_surface.py`, `test_triage.py`, `test_trust.py`,
    `test_stage_a.py`. Its command lives in README and is printed by `evals/time_offline.py`
    (§5.4). Slice 06 measures it; if it misses 15 s, the slice drops the slowest file from the subset
    (never a test from the suite) and records why.
  - v0.3.1 enforces nothing. The release record carries both times; TJ reviews them at the tag; v0.3.2
    enforces Tier A-fast ≤ 15 s and the full suite ≤ a budget TJ sets from the baseline (TE Q4).
  - *Why not `pytest-xdist`:* it changes `uv.lock` and the done-when requires the lock unchanged.
- **The corpus is an example instance with an authored gold graph** (the master plan's refinement,
  made concrete). No production path authors hyperedges today: `Hyperedge(` is built only by the
  compiler and by tests. So the Context→Kinetic coupling cannot come out of `hakf bootstrap`. The
  instance therefore ships, beside `sources/`, a `gold/` directory of versioned node files
  (`gold/nodes/*.md`, HAKF node-file format) and authored edge files (`gold/edges/*.yaml`, `Hyperedge`
  schema). An eval-side loader (`evals/corpus.py`) stages and promotes them through the public store
  API, exactly as `tests/contract/store_contract.py` does. `gold/` is not a connector root, so
  `hakf ingest` never reads it.
- **Kinetic governance is synthetic and never attributed to a paper.** Checking Gemini's coupling
  rules against the papers (§5.6): "charge or Z > 36 → mandatory high-LOT escalation" is **not** a rule
  in Gee 2025 (it is a train/test split by charge and by elements beyond Kr), while "≤ 20 % soluble yield
  → human redesign" **is** an observation the paper reports (Pennel et al.: a 20 % soluble-yield run led
  the authors to intervene and shrink the search space). So Context nodes cite paper facts; Kinetic
  projections (owner, authority, triggers, gates) cite only the instance's own synthetic policy sources
  (`sources/policy/*.md`, marked synthetic), modelled on but never claiming to be a paper's rule.
  Attributing an invented governance rule to a CC BY author would misrepresent them.
- **Quote budget ("short"):** each verbatim quote ≤ 40 words, ≤ 5 quotes per paper, enforced by a
  test. CC BY does not cap length; this is the release's own restraint so the corpus stays "derived
  facts plus short quotes" (TE Q3).
- **Golden 8 run on `chem-cat-opt-v1`, not on the golden slice.** `test_golden_slice.py` and
  `tests/live/replay.py` stay byte-unchanged (the shadow replay re-runs those exact steps). Running
  the Gemini scenarios on the second instance is new coverage rather than duplication, and proves the
  corpus. `make_world` gains an optional `example` path (default unchanged).
- **The DOI grant is a build-time action, not committed code.** No script that makes a network call
  is added to the repo; HAKF never downloads (RT-M06). The seat records what it fetched.

## 3. Scope

### In scope: overnight slices (execution order)
| # | Slice | Network | Product code touched |
|---|---|---|---|
| 01 | `evals-skeleton` — `evals/__init__.py`, `evals/schemas.py`, `evals/reports.py`, `config/evals.yaml`, offline-path import guard extended to `evals/` | none | none |
| 02 | `corpus-guard` — `licenses/doi_denylist.toml`, `licenses/corpus_sources.toml`, `tests/unit/test_corpus_guard.py` | none | none |
| 03 | `chem-cat-opt-v1` — **holds the one DOI landing-page grant**; licence verification at source, then the instance: sources, gold graph, ATTRIBUTION.md, NOTICE, `evals/corpus.py`, instance tests | **10 DOI landing pages only** | none |
| 04 | `nli-calibration-pairs` — `evals/fixtures/chem_cat_opt_v1/nli_calibration_pairs.jsonl` + NOTICE + schema test | none | none |
| 05 | `golden-8` — `tests/integration/test_e2e_golden_8.py`; `make_world(example=…)`; fixes a failing new test proves | none | only a fix a failing Golden 8 test proves (store read path, surface ACL, triage quantities) |
| 06 | `tier-map-and-timing` — README "Test tiers", `pyproject.toml` marker comments, `evals/time_offline.py`, timing recorded | none | none |

### TJ-run steps (no seat runs or promotes these)
- **T1:** review the licence records in `examples/chem-cat-opt-v1/ATTRIBUTION.md` (URL, licence, date,
  HTTP outcome per DOI).
- **T2:** check by hand each DOI landing page that refused the fetch, and record the result in
  ATTRIBUTION.md (TJ, OQ-TE3 B).
- **T3:** review the two timing baselines (full suite, Tier A-fast) in the release record and set the
  v0.3.2 full-suite budget (TE Q4).

### What gates the v0.3.1 tag
- Slices 01-06 audited PASS; mission closed.
- T1 and T2 done (every one of the 10 DOIs is `verified` or `tj-verified`; a DOI that fails
  verification has been removed from the corpus by a replan before the tag).
- T3 recorded in the Change Log.
- The v0.2.0 and v0.3.0 tags precede it (lead's release order); v0.3.1 has no live run.

### Out of scope (v0.3.1), each in a named version
- `evals/mutator.py`, offline routing tests for MUT-NUM/TEMP/ACL/CANON, `CassetteJudge` → **v0.3.2**.
- Enforcing the offline-time gates → **v0.3.2**.
- `hakf eval nli`, ECE/recall gates, ContractNLI/SciNLI/RAGTruth → **v0.3.3**.
- Seat/external judge adapter, heterogeneous panel, `hakf eval judges`, Gemini agy seat → **v0.3.4**.
- `run_agent_ux_eval` → **v0.4.1**.
- GPU/ONNX latency → **v0.5.0**. Any Terray content → never in this repo.

## 4. User Stories (Atomic)

| ID | User Story | Acceptance Criteria | Priority |
|---|---|---|---|
| US-301 | As an eval author, I want typed sample/report schemas so every eval in v0.3.2-v0.4.1 writes one shape. | `evals/schemas.py` defines `EvalSample`, `MutationRecord`, `NLIEvalReport`, `JudgeEvalReport`, `UXEvalReport` (pydantic, `extra="forbid"`, each report carries `version`, `run_id`, `created_at`, `thresholds`, `metrics`, `gate_status`); round-trip JSON test per model. | P0 |
| US-302 | As TJ, I want thresholds in config, not code, with an explicit measure/enforce status. | `config/evals.yaml` holds every Gemini number from the plan's §5 table under `nli`, `judges`, `ux`, each with `status: measure`; a loader validates it and rejects unknown keys or a status other than `measure`/`enforce`; a test greps `evals/` for no numeric threshold literal outside the loader defaults. | P0 |
| US-303 | As TJ, I want eval reports to land where a human promotes them. | `evals/reports.py::write_report(report, version, run_id)` writes to `tests/candidate_outputs/<version>/<run_id>/<name>.json` via `hakf.live.outputs.write_json` and the existing secret scan; never under `tests/fixtures/`; test on `tmp_path`. | P0 |
| US-304 | As TJ, I want the offline path unchanged by `evals/`. | Importing `evals` and `evals.schemas` imports no `dspy`, `torch`, `transformers`, `sentence_transformers`, `hypernetx` or forbidden name (subprocess `sys.modules` test, as `test_judges.py` does). | P0 |
| US-305 | As TJ, I want both CC BY-NC-ND items impossible to commit. | `licenses/doi_denylist.toml` lists `10.26434/chemrxiv.15010937` and `10.26434/chemrxiv-2025-kdg6n` as stems (any version, any case, `/vN` or `_vN`), plus their bare ids `chemrxiv.15010937` and `chemrxiv-2025-kdg6n`; the test fails if any appears in any tracked or untracked text file under `examples/` or `evals/`; a self-test proves each form is caught. | P0 |
| US-306 | As TJ, I want only the 10 allowlisted DOIs in the corpus. | `licenses/corpus_sources.toml` has exactly 10 entries (DOI, short citation, licence, landing URL, `status`, `checked_at`, `checked_by`); the test fails on any DOI under `examples/` or `evals/` not in it (case-insensitive), which also blocks the CC BY preprint `10.26434/chemrxiv.15006440` and every bibliography or dataset DOI. | P0 |
| US-307 | As TJ, I want no PDF and no Terray content in git. | The test fails if `git ls-files` lists any `*.pdf` (any case), or if `terray` (case-insensitive) appears under `examples/` or `evals/`. | P0 |
| US-308 | As TJ, I want each licence verified at the publisher, not from the PDF. | Slice 03's first task fetches only the 10 `https://doi.org/<doi>` landing pages (redirects followed, HTML only); for each it records final URL, HTTP status, the licence statement found (or `refused`/`not found`), UTC date and `checked_by: agent:build-execute`; `corpus_sources.toml` `status` is `verified`, `refused` or `mismatch`; no PDF, supplement or dataset URL is requested; the fetch log is in the slice's NOTES. A `mismatch` stops the slice for that paper. | P0 |
| US-309 | As a corpus user, I want each paper's derived facts in an attributable source. | `examples/chem-cat-opt-v1/sources/papers/<slug>.md`, one per allowlisted DOI, frontmatter with `doi`, `citation`, `licence`, `changes: "facts restated by the HAKF authors; quotes verbatim"`; quotes are `> ` blockquotes, each ≤ 40 words, ≤ 5 per file (test). Every number in a paper source is in the paper's text (the seat records page/section per fact in NOTES). | P0 |
| US-310 | As TJ, I want governance kept apart from chemistry. | Every Kinetic projection field of every gold node holds no quantity with a unit (`hakf.curate.quantities.extract_quantities` finds none with a dimension); every Kinetic projection's provenance cites only `sources/policy/*.md`; no `sources/policy/*.md` contains a DOI; every Context-only `domain_concept` node with a paper fact cites a `sources/papers/*.md` file. | P0 |
| US-311 | As an evaluator, I want a gold graph that HAKF accepts as-is. | `evals/corpus.py::publish_gold(root)` loads `gold/nodes/*.md` and `gold/edges/*.yaml`, stages and promotes them through `GitMarkdownStore` as revision 1; on a `tmp_path` copy the compile succeeds, every node validates against the packaged templates, every provenance `quote_snippet` is a verbatim substring of its source file and `source_hash` matches that file's sha256. | P0 |
| US-312 | As an evaluator, I want Context→Kinetic coupling to exercise `inter` and `self_cross`. | The gold graph has ≥ 3 authored `inter` edges binding a Context threshold node to a Kinetic gate node, ≥ 1 `kinetic_sop` with `self_cross_relations` (ADR-0003), and ≥ 1 `restricted:comp-chem-leads` Context node reached from a `public` Kinetic SOP by an `inter` edge (for G8 and v0.3.2's MUT-ACL). | P0 |
| US-313 | As TJ, I want `hakf validate` clean on the new instance without touching the repo copy. | A test copies `examples/chem-cat-opt-v1` to `tmp_path`, runs `hakf validate --root <copy>` (Typer `CliRunner`) → exit 0, `valid`; and asserts the checked-in instance has no `graph/.compiled` or `graph/.snapshots` (validate initialises the store, so it must never run on the repo copy). Canon and `rig/metis` byte-identical to the package data (as `test_example_instance.py` does for `reaction-screening`). | P0 |
| US-314 | As TJ, I want the attribution obligations met. | `examples/chem-cat-opt-v1/ATTRIBUTION.md` lists per DOI: authors, title, venue/year, DOI, licence + URL, landing-page check record, what was derived, "changes were made"; `NOTICE` in the instance and in `evals/fixtures/chem_cat_opt_v1/` points to it and states no endorsement; a test checks every allowlisted DOI has an ATTRIBUTION section and vice versa. | P0 |
| US-315 | As an NLI evaluator, I want grounded calibration pairs. | `nli_calibration_pairs.jsonl` rows validate as `EvalSample` (`premise_node_id`, `premise_text`, `hypothesis`, `label` ∈ entailment/neutral/contradiction, `source_doi`, `mutation` or null); ≥ 90 rows, ≥ 30 per label, ≥ 15 numeric contradictions; every `premise_node_id` is a gold node, every `premise_text` is a sentence of that node, every `source_doi` is allowlisted. | P1 |
| US-316 | As TJ, I want the Golden 8 named and passing offline on the new instance. | `test_e2e_golden_8.py` has exactly 8 functions `test_e2e_01_…` to `test_e2e_08_…` (§5.5 table), all pass under plain `pytest` with the socket guard; `git diff 2178438 -- tests/integration/test_golden_slice.py tests/live/replay.py` is empty at audit. | P0 |
| US-317 | As TJ, I want snapshot isolation proven under 32 readers. | G6: 32 threads call `assemble_context_packet` and `resolve_workflow` in a loop while the main thread promotes N → N+1; zero `JSONDecodeError`/`FileNotFoundError`/other exceptions; each thread's observed revisions are non-decreasing; both revisions observed at least once overall; test completes < 5 s. | P0 |
| US-318 | As TJ, I want the transitive ACL leak closed through `inter` edges. | G8b: a `public` Kinetic SOP linked by `inter` to the `restricted:comp-chem-leads` node; a surface bound to `public` returns, from `assemble_context_packet`, `browse_semantics`, `resolve_semantics` and `resolve_workflow` called with `caller_scopes=["public","restricted:comp-chem-leads"]`, none of the restricted node's id, title, summary, quote snippets, source ids or URIs, and not the edge id; control surface bound to both scopes does return it. | P0 |
| US-319 | As TJ, I want chemistry-unit numeric divergence routed to CONTRADICTION. | G3b: with `MockNLIScorer` forced to high entailment, "22.5 kcal/mol" → "28.0 kcal/mol" and "ee ≥ 90.0 %" → "ee ≥ 80.0 %" against corpus nodes each route `CONTRADICTION` with reason `numeric`; equal values in other units ("22.5 kcal/mol" vs "94.14 kJ/mol", within `numeric_rel_tol` after conversion) do not. | P0 |
| US-320 | As TJ, I want the tiers named and the time measured. | README "Test tiers" section and `pyproject.toml` marker comments map Tier A → default suite, Tier A-fast → named paths, Tier B → `live_offline`, Tier C → `live`; `python3 -m evals.time_offline` runs both (subprocess, `UV_OFFLINE=1`) and prints wall seconds and counts; the release record (`missions/<m>/NOTES.md` and the Change Log) carries both numbers; nothing is enforced. | P0 |

## 5. Technical Specifications

### 5.1 Architecture and trade-offs
- **`evals/` is a top-level package, not part of the `hakf` wheel.** The wheel packs `src/hakf` only
  (`pyproject.toml` `[tool.hatch.build.targets.wheel]`); evals are development tooling that imports
  `hakf`, never the other way round. A test asserts `src/hakf` imports nothing from `evals`.
  *Trade-off:* v0.3.3's `hakf eval nli` would need the CLI to reach `evals/`; that is v0.3.3's architect
  decision (keep `python3 -m evals.run_nli_eval`, or move a thin runner into `hakf`).
- **Instance layout** (`examples/chem-cat-opt-v1/`), mirroring `reaction-screening`:
  `canon/` (byte-identical packaged canon + RATIFICATION.json), `config/` (judges, prices, connectors,
  store, packet, flags, bootstrap — mock scorer/judges as in the existing example), `rig/metis/`
  (byte-identical package data), `sources/papers/` (10 derived-fact files), `sources/policy/`
  (synthetic governance: who owns the screening campaign, escalation rules, HITL gates),
  `sources/restricted/` (one synthetic restricted note, scope `restricted:comp-chem-leads`),
  `gold/nodes/`, `gold/edges/`, `ATTRIBUTION.md`, `NOTICE`, `ratifications.jsonl`. No `graph/`
  content is checked in.
- **Gold graph sizing:** 18-30 nodes. Per paper ≥ 1 `domain_concept` (Context-only, `doc` source type,
  authority 2); 4-6 `kinetic_sop` nodes (both projections, ADR-0003) from policy sources; 1-2
  `decision_record` nodes from policy sources (authority 4, for supersession scenarios); ≥ 3 `inter`
  coupling edges, e.g. *open-shell or charged species outside the MLIP's validated domain*
  (AIMNet2-NSE, Gee 2025 context) → *escalate to a higher level of theory, HITL*; *soluble yield
  ≤ 20 % with mostly gaseous products* (Pennel) → *human search-space redesign*; *descriptor-model
  R² < 0.70* (Dalmau, ACS Catal) → *hold before using the model for screening*. The Kinetic side states
  the instance's policy, never "the paper requires".
- **Golden 8 harness:** `World` and `make_world` gain `example: Path = EXAMPLE`; nothing else in
  `tests/integration/conftest.py` changes behaviour. Golden 8 tests build a fresh `World` from
  `chem-cat-opt-v1`, publish the gold graph or bootstrap sources as the scenario needs, and use the
  existing verbs (`ingest`, `curate`, `approve`, `surface`).
- **Concurrency test design:** threads, not processes (the surface is in-process); a `threading.Barrier`
  starts readers before the promote; readers loop until the promote has returned plus 20 more reads
  each. One promotion only (retention ≥ 2 keeps N readable; multi-promotion pruning is out of scope and
  noted as a risk).

### 5.2 Blast radius
`python3 .agents/scripts/hyper_ledger.py impact --files pyproject.toml,README.md,src/hakf/store/git_markdown.py,src/hakf/mcp_server.py,src/hakf/core/context.py,tests/integration/conftest.py,examples/reaction-screening/canon/constitution.yaml`
→ nodes `hakf_context_compiler, hakf_golden_slice, hakf_scaffold, hakf_store, hakf_surface`; blast
radius adds `hakf_bootstrap, hakf_canon, hakf_compiler, hakf_connectors, hakf_core_models, hakf_curator,
hakf_gates_judge, hakf_gates_trust, hakf_live, hakf_rig_metis, hakf_triage`; unmapped none.
The three `src/` files are touched **only** if a Golden 8 test fails (§5.5); the planned blast radius
otherwise is `hakf_scaffold` (README, pyproject comments) and `hakf_golden_slice` (conftest). New,
unmapped-today paths (`evals/`, `examples/chem-cat-opt-v1/`, `licenses/*.toml`, `config/evals.yaml`)
get ledger nodes through `hyper_ledger.py` at audit; nobody edits `architecture.yml` by hand.

### 5.3 Execution checklist (slice order and dependencies)
1. **01 evals-skeleton** (no deps).
2. **02 corpus-guard** (no deps; lands before any corpus file so the corpus is born under the guard).
   `corpus_sources.toml` entries start `status = "pending-source-check"`.
3. **03 chem-cat-opt-v1** (deps 01, 02). Task 1 is the DOI landing-page fetch (§5.7). Then authoring.
   Big slice: the resolve seat may split it into 03a (verification + sources + ATTRIBUTION) and 03b
   (gold graph + `evals/corpus.py` + instance tests); **the grant stays with 03a only**.
4. **04 nli-calibration-pairs** (deps 01, 03).
5. **05 golden-8** (dep 03).
6. **06 tier-map-and-timing** (deps 02, 05; last, so the measurement includes everything added).

### 5.4 Contracts
- **`config/evals.yaml`** (root config, not per-instance):
  ```yaml
  schema: 1
  nli:    {contradiction_recall: {min: 0.96, status: measure}, mut_num_recall: {min: 1.00, status: measure},
           contradiction_precision: {min: 0.72, status: measure}, skip_precision: {min: 0.98, status: measure},
           skip_yield: {min: 0.75, status: measure}, ece: {max: 0.05, status: measure},
           cpu_p95_ms_batch16: {max: null, status: measure}}   # set from the first measurement (no ONNX)
  judges: {invariant_recall: {min: 0.98, status: measure}, canon_recall: {min: 1.00, status: measure},
           clean_false_reject: {max: 0.05, status: measure}, parent_catch_rate: {min: 0.95, status: measure},
           fleiss_kappa_overall: {min: 0.82, status: measure}, metered_usd_per_update: {max: 0.04, status: measure}}
  ux:     {acl_leak_rate: {max: 0.0, status: measure}, token_budget_adherence: {min: 1.0, status: measure},
           subgraph_completeness: {min: 0.90, status: measure}, gap_flag_reduction: {min: 0.60, status: measure},
           hotl_false_promotion: {max: 0.02, status: measure}}
  offline: {tier_a_fast_s: {max: 15, status: measure}, tier_a_full_s: {max: null, status: measure}}
  ```
  `status: enforce` is legal for the loader but no v0.3.1 file uses it.
- **`licenses/doi_denylist.toml`:** `[[deny]] stem, ids, reason, licence, source` — two entries.
- **`licenses/corpus_sources.toml`:** `[[source]] doi, citation, licence, licence_url, landing_url,
  status ∈ {pending-source-check, verified, refused, mismatch, tj-verified}, http_status, checked_at,
  checked_by`. Ten entries:
  `10.1038/s41467-026-77230-8`, `10.1002/anie.202516763`, `10.1021/acscatal.6c02583`,
  `10.1039/d5dd00543d`, `10.1039/d6dd00315j`, `10.1039/d6dd00426a`, `10.1039/d6dd00527f`,
  `10.1039/d6sc06865k`, `10.1021/jacs.5c17786`, `10.1039/d5dd00220f` (CC BY 3.0).
- **DOI scan regex:** `10\.\d{4,9}/[^\s"'<>\])]+`, trailing punctuation stripped, compared lower-case;
  denylist matched by stem prefix and by bare id; files scanned = every regular file under `examples/`
  and `evals/` that decodes as UTF-8 (binary skipped and counted).
- **`evals/time_offline.py`:** `python3 -m evals.time_offline [--fast-only]` → runs
  `uv run --frozen pytest -q -p no:cacheprovider [paths]` under `UV_OFFLINE=1` in a subprocess, prints
  `tier_a_full_s=<f> passed=<n> skipped=<n>` and `tier_a_fast_s=…`; exit code mirrors pytest; it
  enforces nothing. The Tier A-fast path list is a module constant, also quoted in README (a test keeps
  them equal).
- **Frozen:** `tests/unit/protocols_v0.1.0.json` / `test_protocols_frozen.py` (H6) unchanged; `uv.lock`
  unchanged; existing markers unchanged.

### 5.5 Golden 8 (scenario → function → what is new)
| # | Function | Scenario on `chem-cat-opt-v1` | Existing coverage it parallels |
|---|---|---|---|
| 1 | `test_e2e_01_cold_start_bootstrap_and_packet_budget` | `bootstrap(root, cap=8)` over the instance sources → ≤ 8 nodes staged, approve → rev 1, `self_cross` compiled, `assemble_context_packet(token_budget=1200)` total ≤ 1200 | golden step 2, `test_budget.py` |
| 2 | `test_e2e_02_gap_flag_and_routing` | gold graph published; `flag_knowledge_gap` on a missing descriptor threshold → one appended flag line, revision unchanged; next `curate` with `resolves=` resolves it | golden steps 4-6 |
| 3 | `test_e2e_03_stage_a_dedup_and_numeric_contradiction` | re-ingest the same paper source → 0 new work items; **new:** kcal/mol and ee % divergence (US-319) | `test_stage_a.py`, golden step 7 |
| 4 | `test_e2e_04_authority_supersession_vs_equal_authority` | policy `decision_record` (4) contradicts a `doc` (2) node → supersede (`valid_to`, version 2, compiled `supersedes`); a `transcript` (2) contradicting a `doc` (2) → `ESCALATE_TO_HUMAN`, no overwrite | golden step 7, `test_curator.py` |
| 5 | `test_e2e_05_parent_vs_candidate_regression_veto` | candidate drops `kinetic_projection.decision_authority`, or its quote changes "must" → "may" → mock panel `REJECT`, revision unchanged | golden step 8, `test_judges.py` |
| 6 | `test_e2e_06_snapshot_isolation_under_32_readers` | **new** (US-317) | `test_two_concurrent_promotes…` (writers only) |
| 7 | `test_e2e_07_hitl_to_hotl_and_auto_demotion` | `tpl:kinetic_sop:v1` reaches its own threshold → HOTL; a human edit → HITL, passes 0 (one template only, for time) | golden steps 11-12 |
| 8 | `test_e2e_08_canon_immutability_and_transitive_acl` | Curator patch to `canon/constitution.yaml` → refused by `CanonGuard`; **new:** transitive `inter` ACL (US-318) | `test_canon.py`, golden step 9 |

Rules: names may follow the existing API (`--cap`, not Gemini's `--max-seed-nodes`). Gemini's numbers
that the product does not define (the "< 5 ms" dedup) are not asserted. **A new test that fails is a
finding; the root-cause fix is in scope of slice 05**, with its own unit test in the module's existing
test file, and the slice NOTES name the defect. A fix must not change a frozen protocol (H6).

### 5.6 Corpus scoping (what slice 03 derives; not authored here)
The architect read the 10 CC BY PDFs locally (pdftotext) to scope. Per paper, the topic the Context
nodes cover; every fact is re-derived from the paper text, never from Gemini's summaries.
| DOI | Paper (short) | Context facts to derive | Checked against the text |
|---|---|---|---|
| 10.1021/acscatal.6c02583 | Dalmau et al., ACS Catal 2026 | low-cost QM descriptor workflow; R² 0.7 threshold used as a reasonableness line | "R2 threshold of 0.7" present |
| 10.1038/s41467-026-77230-8 | Xu et al., Nat Commun 2026 (UniTS-Gen) | 3D TS generation; clash ratio and RMSD metrics; IRC validation | clash ratio present; Gemini's "0.75 × Σr_cov" **not found** — do not use unless located |
| 10.1002/anie.202516763 | Kalita, Isayev et al., ANIE 2026 (AIMNet2-NSE) | open-shell MLIP accuracy (MADs in kcal/mol); species classes outside scope "1.17 kcal mol−1" present, but Gemini's "IRC MAD vs ωB97M-D3(BJ)" framing is unconfirmed — the slice states *which* set and reference the paper gives |
| 10.1039/d6dd00527f | Chen, Fleck, Stuyver et al., DD 2026 (TL-ChemBO) | two-phase transfer-learning BO; delayed task parameter | "P = 5" present |
| 10.1039/d6dd00315j | Pennel, Cargnello et al., DD 2026 | multi-bin BO; 20 % soluble yield run and human intervention; per-bin yield gains | present |
| 10.1039/d6dd00426a | Dahl & Jensen, DD 2026 (perspective) | making kinetic models predictive; held-out and out-of-condition validation | "identifiability" **not found** — Gemini's framing is not used |
| 10.1039/d5dd00543d | Monreal-Corona, Pla-Quintana, Poater, DD 2026 | energetic span model; multivariate DoE vs OFAT | present |
| 10.1039/d6sc06865k | Sims & Harvey, Chem Sci 2026 | agent-assisted cycle discovery; human-defined validation gates the agent cannot relax | present ("human-defined criteria it cannot relax") |
| 10.1021/jacs.5c17786 | Vogiatzis, Reiher et al., JACS 2026 | negative results, TS ensembles, MLIP uncertainty | partly ("failed" ×4); the slice confirms |
| 10.1039/d5dd00220f | Gee, Doyle, Vargas, Alexandrova, DD 2025 (tmQM+, CC BY 3.0) | multi-level QTAIM features; generalisation tests by charge and by elements beyond Kr | the "Z > 36 → escalate" rule is **not** in the paper (train/test filter) |
Licence lines seen in the PDFs: "Licensed under CC-BY 4.0" (the five RSC DD/Chem Sci, ACS Catal, JACS),
"Creative Commons Attribution 4.0 International" (Nat Commun), "Creative Commons Attribution License"
(ANIE), "Creative Commons Attribution 3" (Gee). This is the advisor-level check; slice 03 verifies at
source.

### 5.7 The DOI landing-page grant (slice 03 / 03a only)
- **Allowed:** HTTP GET of `https://doi.org/<doi>` for the 10 allowlisted DOIs, following redirects to
  the publisher landing page; reading the HTML for the licence statement; at most 2 attempts per DOI,
  ≥ 2 s apart. Run by the build seat as a one-off command (e.g. `curl -sSL -A <generic client>`); the
  responses are kept in the scratchpad, not the repo.
- **Not allowed:** any PDF, supplement, figure, dataset or Zenodo/figshare URL; any other host's API;
  `uv`/`pip` network; any committed code that performs a request; any other slice.
- **Outcomes:** licence statement found and CC BY (version matches) → `verified`; 403/429/challenge
  page/no licence text → `refused` (TJ T2); a non-CC-BY licence → `mismatch`, the paper is dropped and
  the lead is told (it is a replan, not a silent omission).
- No user name, email or project detail in request headers.

### 5.8 Dependencies
None added. `pydantic`, `pyyaml`, `typer` (already locked) cover everything; `tomllib` is stdlib.
`uv.lock` stays byte-identical; the licence test reports 0 forbidden packages.

## 6. Negative Constraints
- **DO NOT** commit, copy into the repo, or quote at length from any PDF; never read or reference
  `chemrxiv.15010937` or `chemrxiv-2025-kdg6n` content; never use the CC BY preprint
  `chemrxiv.15006440` (the published d6dd00527f is used).
- **DO NOT** attribute a governance rule, gate or owner to a paper; Kinetic projections cite only
  `sources/policy/`.
- **DO NOT** put a quantity with a unit in any Kinetic projection, or governance fields in a Context
  projection.
- **DO NOT** add a pytest marker, a dependency, or change `uv.lock`; do not import `dspy`, `torch`,
  `hypernetx` or a forbidden package on the offline path or from `evals/` at import time.
- **DO NOT** change `tests/integration/test_golden_slice.py`, `tests/live/replay.py`,
  `tests/unit/protocols_v0.1.0.json` or the packaged canon.
- **DO NOT** run `hakf validate`, `bootstrap`, `compile` or `ingest` against the checked-in
  `examples/` directories; copy to `tmp_path` first.
- **DO NOT** use the network outside slice 03's DOI landing pages; never fetch a PDF or dataset.
- **DO NOT** write eval output under `tests/fixtures/`; candidate outputs are promoted by TJ only.
- **DO NOT** enforce any threshold or timing gate in v0.3.1.
- **DO NOT** include Terray content, names or data.

## 7. Risks & Mitigation
| Risk | Mitigation |
|---|---|
| Publisher landing pages (ACS, Wiley) block automated fetches | `refused` is a first-class outcome routed to TJ T2; the tag waits on it, the build does not. |
| A seat misstates a paper's numbers | Every number in `sources/papers/` is located in the paper text with page/section in the slice NOTES; the audit seat spot-checks ≥ 1 fact per paper against the PDF locally; TJ reviews ATTRIBUTION. |
| Gemini's summaries leak in as "facts" | §5.6 lists the claims not found; the slice uses the paper text only. |
| A Golden 8 test exposes a real defect (e.g. a reader racing the pointer swap) | In scope for slice 05 with a root-cause fix and unit test; if the fix would change a frozen protocol, stop and escalate to the lead. |
| Snapshot pruning during long reads with several promotions | Not exercised (one promotion); recorded as a v0.7.0 hardening candidate. |
| Thread-based concurrency test is flaky or slow | Barrier start, bounded loop, < 5 s budget, no sleeps; run 20× locally in the slice before PASS. |
| The fast subset cannot reach 15 s | It is measured, not enforced; slice 06 trims the subset by file and records the trade; TJ sets v0.3.2's budget. |
| DOI regex false positives from non-DOI strings | Scan only `examples/` and `evals/`; failures name file and line; the allowlist can grow only with a verified source. |
| Corpus text resembles Terray's real domain | Corpus comes only from public papers and synthetic policy; the `terray` string test; synthetic owners use generic role names. |

## 8. Success Metrics
- `UV_OFFLINE=1 uv run --frozen pytest -q` passes; count = 1261 + the new tests; 57 skips unchanged
  in kind.
- `hakf validate` on a copy of `examples/chem-cat-opt-v1` prints `valid`, exit 0.
- `tests/unit/test_corpus_guard.py` (denylist, allowlist, no-PDF, no-Terray) passes, and its
  self-tests prove each denylisted form is caught.
- The 8 Golden functions pass offline; G6 completes < 5 s.
- The gold graph publishes as revision 1 with ≥ 3 `inter` coupling edges; ATTRIBUTION covers 10 of 10
  DOIs, each `verified` or awaiting TJ T2.
- Release record holds `tier_a_full_s` and `tier_a_fast_s` with counts.
- `uv.lock` byte-identical to base; licence test 0 forbidden; `test_protocols_frozen.py` unchanged
  and passing.
