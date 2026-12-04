---
id: OPR.0.3.1
mission: release-0.3.1
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope mission create)"
created: "2026-11-25"
intent: "Build HAKF (Metis) v0.3.1, the first test/eval point release: the Tier A/B/C mapping onto the existing markers with a measured offline baseline and a named fast subset, the evals/ skeleton with config thresholds, the chem-cat-opt-v1 example instance authored from the 10 CC BY papers with ATTRIBUTION/NOTICE, a DOI denylist and no-PDF guard, and the Golden 8 as named offline E2E tests, all buildable overnight with one slice-scoped DOI landing-page grant."
depends_on: []
hacf_schema: 1
hacf_type: SuperPRD
hacf_status: compiled
node_id: null
lore_refs: [ADR-0002, ADR-0003, ADR-0004, ADR-0008, ADR-0012]
hacf_source: {draft: spec/active/Draft_PRD.md}
---

# SuperPRD: HAKF (Metis) v0.3.1 — Test tiers, eval skeleton and the `chem-cat-opt-v1` corpus

## Intent

v0.3.1 is the first of the test/eval point releases (TJ, TE Q1). It ships **no new product behaviour**
and **no `src/` change** in any of its own slice commits (forward merges of released versions are not slices, R31-35). It adds a second, realistic example instance (`examples/chem-cat-opt-v1/`,
authored from the 10 CC BY papers), the guards that keep that corpus licence-clean, the `evals/`
package that v0.3.2-v0.4.1 build on, the "Golden 8" E2E scenarios as named offline tests on the new
instance, and a measured offline-time baseline that v0.3.2 turns into an enforced gate.

- **Base:** `2178438` (mission `release-0.3.0` closed). **Branch:** `feature/hakf-v0.3.1`, cut by the
  lead. Only the lead pushes. v0.2.0 and v0.3.0 are built but **not tagged**; their live worktrees
  (`~/PROJECTS/hakf-v0.2.0-live`, `~/PROJECTS/hakf-v0.3.0-live`) are never touched by any seat.
- **State at base** (spec-architect, one serial run): `UV_OFFLINE=1 uv run --frozen pytest -q -p
  no:cacheprovider` → 1261 passed, 57 skipped, 60.01 s wall. The existing Tier A-fast files took 5.12 s
  for 220 passed (red team, one run).
- **Inputs:** the Draft and the Red Team report (copies at
  `~/.hacf/metis-hakf-hacf/drafts/release-0.3.1/`), the master plan's v0.3.1 section, TJ's brief
  `~/.hacf/plans/hakf-test-eval/BRIEF.md`. Gemini's plan and build prompt are input, not spec.

## 1. Introduction & Goals

### Problem
HAKF's only instance is the synthetic `reaction-screening` example (6 sources, 3 templates). Every
end-to-end guarantee is proven on one tiny domain, the suite has no tier vocabulary beyond
`live`/`live_offline`/`extras`, and there is no evaluation package for the NLI and judge evals of
v0.3.2-v0.3.4. Gemini's plan names a corpus file that was never provided, misses one CC BY-NC-ND item,
and states several per-paper claims the papers do not make (§5.6).

### Solution overview (v0.3.1)
1. **`evals/` skeleton** (slice 01): versioned pydantic sample/report schemas, a candidate-output report
   writer, `config/evals.yaml` thresholds (all `status: measure`) with a loader that has no defaults.
2. **Corpus guard** (slice 02): `licenses/doi_denylist.toml`, `licenses/corpus_sources.toml` and one
   hermetic test module (denylist, allowlist, no PDF, no Terray).
3. **Corpus sources** (slice 03, **the only network grant**): licence verification at the 10 DOI
   landing pages, then the 10 paper-fact sources, `ATTRIBUTION.md` and `NOTICE`.
4. **Corpus gold** (slice 04): the instance skeleton (`hakf init` revision 0, config, connectors), the
   synthetic governance sources, the gold graph and `evals/corpus.py`, with structure tests.
5. **NLI calibration pairs** (slice 05).
6. **Golden 8** (slice 06): `tests/integration/test_e2e_golden_8.py`, eight named offline tests on
   the new instance.
7. **Tier map and timing** (slice 07): README "Test tiers", `pyproject.toml` comments,
   `evals/time_offline.py`, both baselines recorded.

### Audience
TJ (reviews ATTRIBUTION and the timing baselines at the tag), the build seats, and the architect
seats of v0.3.2-v0.4.1, which consume `evals/schemas.py`, `config/evals.yaml` and the gold graph.

## 2. Confidence Mandate

**Score: 9/10.** Every Critical and High red-team finding has a decision that the code and the TJ
decisions settle (§5.0). The scope is test, fixture and docs code; `src/` is frozen for the whole
mission (R31-07). The remaining point is corpus fidelity: a seat authors it from the papers, and it is
checked by structure tests, an audit-time overlap check and a per-paper spot-check against the same
PDF, then by TJ's ATTRIBUTION review, not by a chemist.

**No question for TJ is open.** Each finding's recommendation either follows from a TJ decision or
tightens one; none relaxes a TJ decision or spends money, network or scope TJ did not grant. The
row's routing rule (one batched `question-for-tj` row to `advisor-lead@kernel`) was therefore not used.

### 2.1 Decisions log (TJ, binding; quoted from row `qitem-20261125195609-c6adba7f9c277407` and the brief)
- **TE Q1:** point releases v0.3.1-v0.3.4 between v0.3.0 and v0.4.0; the agent-UX eval as v0.4.1.
- **TE Q3:** corpus = derived facts plus short attributed quotes from the **10 CC BY papers only**;
  the published ANIE version for AIMNet2-NSE; ATTRIBUTION/NOTICE; PDFs never committed; both CC BY-NC-ND
  DOIs on a denylist with a test; chemistry in the Context projection, governance in the Kinetic
  projection; no Terray content.
- **TE Q4:** measure, then enforce.
- **OQ-TE1:** "Gemini seat on the 0.7.22 agy harness (v0.3.4)". Not used in v0.3.1.
- **OQ-TE2 A:** "$/update gate on metered judges only". Recorded in `config/evals.yaml` as the key
  `metered_usd_per_update`; not used otherwise in v0.3.1.
- **OQ-TE3 B:** "the v0.3.1 corpus slice gets a one-time network grant (R201 A rules) to read only the
  10 DOI landing pages and record them in ATTRIBUTION.md; TJ reviews and checks by hand any page that
  refuses." Held by **slice 03 only**.
- **Earlier decisions that bind** (cited by TJ decision, not only by ADR, per RT31-26; every ADR is
  still PROPOSED): `hypernetx` stays `[hnx]` (TJ v0.1.0 Q5); `dspy` stays in `[judge]` (TJ Q2 A);
  CPU-only until v0.5.0 (TJ v0.2.0 Q2 A); HAKF never downloads (RT-M06); no new markers; H6 protocol
  freeze (`tests/unit/test_protocols_frozen.py`); `kinetic_sop` requires both projections incl.
  `context_projection.summary` and `self_cross_relations` (TJ v0.1.0 Q4 B + Q8 A); R201 A grant rules;
  v0.3.0 Q1-Q6 and RT-306 A (untouched here).

### 2.2 Settled by the architect and kept
- **OQ-TE4:** Tier A is the whole default offline suite; **Tier A-fast** is a named path subset, no
  marker; both are measured in v0.3.1, enforced from v0.3.2. No `pytest-xdist` (lock unchanged).
- **The instance ships an authored gold graph** (`gold/nodes/*.md`, `gold/edges/*.yaml`) that
  `evals/corpus.py` stages and promotes through the public store API; `gold/` is not a connector root.
- **Kinetic governance is synthetic** and never attributed to a paper (amended by R31-05, R31-11).
- **Quote budget:** each verbatim quote ≤ 40 words, ≤ 5 per paper (extended to gold `quote_snippet`s by
  R31-13).
- **Golden 8 run on `chem-cat-opt-v1`**; `test_golden_slice.py` and `tests/live/replay.py` stay
  byte-unchanged.
- **The DOI grant is a build-time action**, never committed code.

## 3. Scope

### In scope: overnight slices (execution order)
| # | Slice | Depends on | Network | Offline test command (beyond the oracle) |
|---|---|---|---|---|
| 01 | `evals-skeleton` | — | none | `UV_OFFLINE=1 uv run --frozen pytest -q tests/unit/test_evals_skeleton.py` |
| 02 | `corpus-guard` | — | none | `UV_OFFLINE=1 uv run --frozen pytest -q tests/unit/test_corpus_guard.py` |
| 03 | `corpus-sources` | 02 | **10 DOI landing pages only (§5.7)** | `UV_OFFLINE=1 uv run --frozen pytest -q tests/unit/test_corpus_guard.py tests/unit/test_corpus_sources.py` |
| 04 | `corpus-gold` | 01, 03 | none | `UV_OFFLINE=1 uv run --frozen pytest -q tests/unit/test_chem_cat_instance.py tests/unit/test_corpus_gold.py tests/unit/test_scanner.py` |
| 05 | `nli-calibration-pairs` | 01, 04 | none | `UV_OFFLINE=1 uv run --frozen pytest -q tests/unit/test_nli_calibration_pairs.py` |
| 06 | `golden-8` | 04 | none | `UV_OFFLINE=1 uv run --frozen pytest -q tests/integration/test_e2e_golden_8.py tests/integration/test_golden_slice.py tests/unit/test_live_replay.py` |
| 07 | `tier-map-and-timing` | 02, 05, 06 | none | `UV_OFFLINE=1 uv run --frozen pytest -q tests/unit/test_tier_map.py tests/unit/test_readme.py` |
| 08 | `g6-hang-detection` (replan, R31-34) | 06 | none | `UV_OFFLINE=1 uv run --frozen pytest -q tests/integration/test_e2e_golden_8.py` |

Every slice's oracle is the full offline suite plus `ruff check` and `ruff format --check`, all with
`--frozen` and `UV_OFFLINE=1`. Slice 03 is the Draft's slice 03a (grant, verification, paper sources,
ATTRIBUTION); slice 04 is the Draft's 03b. **Slice 04 cannot start while `corpus_sources.toml` holds any
`pending-source-check` entry** (R31-25); `refused` entries may proceed.

### TJ-run steps (no seat runs or promotes these)
- **T1:** review the licence records in `examples/chem-cat-opt-v1/ATTRIBUTION.md` and
  `licenses/corpus_sources.toml` (final URL, licence and its CC URL, HTTP status, UTC date, title and
  first-author match, version used). On TJ's word, each entry's `checked_by` becomes `tj-reviewed`.
- **T2:** check by hand each DOI landing page recorded `refused`, and give the result; the entry
  becomes `tj-verified` (or, on a non-CC-BY finding, the lead replans the paper out).
- **T3:** review the Tier A and Tier A-fast baselines in `missions/release-0.3.1/NOTES.md` and set the
  v0.3.2 full-suite budget (TE Q4).

The T1/T2 edits to the two licence files are made by TJ, or by the lead's release step quoting TJ's
answer and its row id. No build seat writes `tj-reviewed` or `tj-verified`.

### What gates the v0.3.1 tag
- Slices 01-07 audited PASS; mission closed; the R31-35 own-commit check over `src/` lists no file.
- T1 and T2 done: every `corpus_sources.toml` entry is `verified` or `tj-verified` with `checked_by =
  "tj-reviewed"`; a paper that fails has been removed by a replan before the tag.
- T3 recorded in the master plan's Change Log.
- The v0.2.0 and v0.3.0 tags precede it (lead's release order). The 0.3.1 version bump is the lead's
  release step, not a build slice (the R311 pattern). v0.3.1 has no live run.

### Out of scope (v0.3.1), each in a named version
- `evals/mutator.py`, offline routing tests for MUT-NUM/TEMP/ACL/CANON, `CassetteJudge` → **v0.3.2**.
- Enforcing the offline-time gates → **v0.3.2**.
- `hakf eval nli`, ECE/recall gates, ContractNLI/SciNLI/RAGTruth → **v0.3.3**.
- Seat/external judge adapter, heterogeneous panel, Gemini agy seat → **v0.3.4**.
- `run_agent_ux_eval` → **v0.4.1**. GPU/ONNX latency → **v0.5.0**.
- Any product defect a Golden 8 test exposes → its own replanned fix slice (R31-07), never inside a
  v0.3.1 build slice.
- Multi-promotion snapshot pruning under long reads → v0.7.0 hardening candidate.
- `inter` endpoint-dimension validation in `validate_edge` (RT31-18) → v0.7.0 candidate; v0.3.1 adds a
  gold-structure test only.
- Any Terray content → never in this repo.

## 4. User Stories (Atomic)

| ID | User Story | Acceptance Criteria | Slice |
|---|---|---|---|
| US-301 | Typed, versioned eval schemas | `evals/schemas.py`: every model `extra="forbid"` and `schema_version: Literal[1]`; samples are a discriminated union on `kind` (`NLIEvalSample` `kind="nli"` now; mutation and judge kinds come later); `MutationRecord`, `NLIEvalReport`, `JudgeEvalReport`, `UXEvalReport`, each report carrying `version`, `run_id`, `created_at`, `thresholds`, `metrics`, `gate_status`; JSON round-trip test per model (R31-22) | 01 |
| US-302 | Thresholds in config, not code | `config/evals.yaml` per §5.4 (adds `canon_leak_rate`, stretch targets omitted and said so); `evals/thresholds.py::load_thresholds(path)` validates it, rejects unknown keys and any status but `measure`/`enforce`, and has **no numeric defaults**: a missing key raises (test) (R31-20) | 01 |
| US-303 | Eval reports land where a human promotes them | `evals/reports.py::write_report(report, version, run_id, *, base=…)` writes `tests/candidate_outputs/<version>/<run_id>/<name>.json` via `hakf.live.outputs.write_json` and its secret scan; refuses any path under `tests/fixtures/`; tested on `tmp_path` | 01 |
| US-304 | Offline path unchanged by `evals/` | `evals/__init__.py` is empty; a subprocess `sys.modules` test proves importing `evals`, `evals.schemas`, `evals.thresholds`, `evals.reports` loads no `dspy`, `torch`, `transformers`, `sentence_transformers`, `hypernetx` or forbidden name; a test asserts nothing under `src/hakf` imports `evals` | 01 |
| US-305 | Both CC BY-NC-ND items impossible to commit | `licenses/doi_denylist.toml` per §5.4; the guard fails on any form of either item; self-tests prove `/v2`, `_v2`, `-v2`, `.v1`, upper-case and bare-id forms are caught (R31-15c) | 02 |
| US-306 | Only allowlisted DOIs in the corpus | `licenses/corpus_sources.toml` per §5.4; the guard fails on any DOI under `examples/`/`evals/` not in it (case-insensitive, `?`/`#` cut, `%2F` decoded) and on any in-corpus entry with `status = "mismatch"`; slice 03 adds: allowlist DOIs = ATTRIBUTION DOIs = `sources/papers/*.md` frontmatter DOIs (sets; no hard-coded 10) (R31-15b, R31-21) | 02, 03 |
| US-307 | No PDF and no Terray content | Fails on `git ls-files` `*.pdf` (any case) anywhere, on any `*.pdf` on disk under `examples/`/`evals/`, and on `terray` (case-insensitive) under `examples/`/`evals/` (R31-15d) | 02 |
| US-308 | Licences verified at the publisher | Slice 03 task 1 under the §5.7 procedure; each entry records final URL, HTTP status, matched licence string and CC URL, title and first-author match, UTC date, `checked_by = "agent:build-execute (pending TJ review)"`; `status` ∈ `verified`/`refused`/`mismatch`; the fetch log in slice NOTES; a `mismatch` stops that paper and goes to the lead (R31-09, R31-10, R31-23) | 03 |
| US-309 | Each paper's derived facts in an attributable source | ≥ 1 `sources/papers/<slug>.md` per allowlisted DOI, frontmatter `doi`, `citation`, `licence`, `version` (e.g. `"Accepted Manuscript, published online 2026-09-10"` or `"Version of record"`), `changes: "facts restated by the HAKF authors; quotes verbatim"`; quotes are `> ` blockquotes ≤ 40 words, ≤ 5 per DOI (test); restated facts use the product's unit spellings (`kcal/mol`, `kJ/mol`, `%`) and contain no `mol−1`/`mol-1` (test); every number is located in the paper text with page/section in NOTES (R31-04a, R31-10) | 03 |
| US-310 | Governance kept apart from chemistry, at node level | Four node-level checks (R31-05): (1) a node whose `dimensions` include `kinetic` cites only governance sources (`sources/policy/`, `sources/decisions/`, `sources/transcripts/`) in **all** provenance; a Context-only node cites only `sources/papers/` or `sources/restricted/`; (2) no governance or restricted source contains a DOI; (3) no digit in any Kinetic projection field (`owner_role`, `decision_authority`, `triggers`, `steps_ref`, any extra key) except inside node-id or version tokens; (4) no digit in the `context_projection.summary` of a kinetic-bearing node | 04 |
| US-311 | A gold graph HAKF accepts as-is | `evals/corpus.py::publish_gold(root, *, store=None, clock=None) -> int` loads `gold/nodes/*.md` and `gold/edges/*.yaml`, rewrites each root-relative `local_fs:<rel>` source id to `local_fs:{(root/rel).resolve()}`, stages and promotes through `GitMarkdownStore`, returns the revision (1 on a fresh copy); on a `tmp_path` copy the compile succeeds and every node validates against the packaged templates; `gates.provenance.check` against the connector's own envelopes is `ok` with **every** source id found (none skipped, asserted); every `quote_snippet` is ≤ 40 words; no file under `gold/` contains `/home/`, `/Users/`, `/tmp/` or another absolute path (R31-02, R31-13) | 04 |
| US-312 | Context→Kinetic coupling exercises `inter` and `self_cross` | ≥ 3 authored `inter` edges (the §5.1 couplings); every endpoint's `dimension` is in its node's `dimensions`; each context end is a Context-only node, each kinetic end a `kinetic_sop`/`decision_record` from governance sources; ≥ 1 `kinetic_sop` with non-empty `self_cross_relations`; ≥ 1 `restricted:comp-chem-leads` Context node reached from a `public` `kinetic_sop` by an `inter` edge; no `public` node file contains the restricted node id or `sources/restricted/` (R31-18, R31-19) | 04 |
| US-313 | `hakf validate` clean on the new instance | The instance ships `graph/` at revision 0 exactly as `hakf init` writes it (`.compiled/revision.json`, `.lock`, `.snapshots/0/*`), like `reaction-screening` (R21); a test copies it to `tmp_path` and runs `hakf validate --root <copy>` (`CliRunner`) → exit 0, `valid`; `git ls-files` shows no `graph/.snapshots/1` and no `graph/.staging`; canon and `rig/metis` byte-identical to package data (R31-01) | 04 |
| US-314 | Attribution obligations met | `ATTRIBUTION.md` per DOI: authors, title, venue/year, DOI and URI, version used, `copyright_notice` verbatim from the PDF, licence name and URL as published (Gee: "CC BY 3.0 Unported"), "No warranties are given; see the licence.", "Adapted: facts restated, quotes verbatim.", the landing-page check record; `NOTICE` (instance and `evals/fixtures/chem_cat_opt_v1/`) says third-party portions are under their CC BY licences, not the repo's MIT licence, and that no endorsement is implied; a test checks each field per DOI and the DOI set equality (R31-12) | 03 (05 adds the fixture NOTICE) |
| US-315 | Grounded calibration pairs | `nli_calibration_pairs.jsonl` rows validate as `NLIEvalSample` with `hypothesis_origin: "synthetic"` on every row; ≥ 90 rows, ≥ 30 per label, ≥ 15 numeric contradictions; every `premise_node_id` is a gold node, every `premise_text` a sentence of that node, every `source_doi` allowlisted; the fixture NOTICE says hypotheses are written by the HAKF authors and are not claims of the cited authors (R31-14) | 05 |
| US-316 | Golden 8 named and passing offline | `test_e2e_golden_8.py` has exactly 8 functions `test_e2e_01_…` to `test_e2e_08_…` (§5.5), all pass under plain `pytest` with the socket guard, none `xfail`/`skip` at PASS; the R31-35 own-commit check over `tests/integration/test_golden_slice.py tests/live/replay.py src/` lists no file; `test_golden_slice.py` and `test_live_replay.py` pass unchanged (R31-07, R31-16) | 06 |
| US-317 | Snapshot isolation under 32 readers, deterministically | G6 per §5.5 / R31-08: each reader reads once before a barrier and asserts revision N; the promoter waits on the barrier then promotes; readers use a `Surface` with their own zero-step `FixedClock`; after the promote returns, each reader does a fixed number (20) of further reads; zero exceptions; each reader's revisions non-decreasing; N seen by all, N+1 seen by all after the promote; `join(timeout=30)` fails loudly; elapsed time printed, **not asserted** | 06 |
| US-318 | Transitive ACL leak closed through `inter` | G8b: a surface bound to `public` gets the four responses (`assemble_context_packet`, `browse_semantics`, `resolve_semantics`, `resolve_workflow`, called with `caller_scopes=["public","restricted:comp-chem-leads"]`); each is serialised to JSON and contains none of the restricted node's id, title, summary, quote snippets, source path or the edge id; the control surface bound to both scopes does return it (R31-19) | 06 |
| US-319 | Chemistry-unit numeric divergence routes to CONTRADICTION | G3b(a) **corpus**: a real kcal/mol value and a real % value restated in gold Context nodes (e.g. the AIMNet2-NSE IRC MAD, the Pennel 20 % soluble yield), each mutated, route `CONTRADICTION` reason `numeric` with `MockNLIScorer` forced to high entailment; G3b(b) **synthetic**: Gemini's literals (22.5 → 28.0 kcal/mol; ee ≥ 90.0 % → ≥ 80.0 %; 22.5 kcal/mol vs 94.14 kJ/mol does **not** contradict) as in-test strings that belong to no node and cite no DOI, said so in the docstring (R31-03) | 06 |
| US-320 | Tiers named, time measured | README "Test tiers" and `pyproject.toml` comments: Tier A → default suite, Tier A-fast → named paths, Tier B → `live_offline`, Tier C → `live`, and `extras` belongs to no tier (run in `.venv-extras` with `-m extras`); `uv run python -m evals.time_offline` (stdlib-only module) runs each tier 3×, prints median and min wall seconds, pytest's own figure, counts and the machine facts; `missions/release-0.3.1/NOTES.md` and the Change Log carry both numbers; nothing enforced (R31-17) | 07 |

## 5. Technical Specifications

### 5.0 Trade-off log (resolve; every red-team finding)
"Accept" means the red team's recommendation is adopted as written in the Red Team report (copy at
`~/.hacf/metis-hakf-hacf/drafts/release-0.3.1/RedTeam_Report.md`), refined by the text here. R-ids
mirror RT-ids (`R31-NN` ↔ `RT31-NN`). Slices cite R-ids.

| R | Finding (sev) | Decision |
|---|---|---|
| R31-01 | RT31-01 (Crit) `hakf validate` fails on an uninitialised instance | Accept. The instance ships `graph/` at **revision 0 exactly as `hakf init` writes it** (R21, as `reaction-screening` does): slice 04 runs `hakf init` into a scratch dir and copies its `graph/` (and canon, rig data) in. US-313 drops "no `graph/.compiled`" and asserts instead `valid` on a copy and no `.snapshots/1`/`.staging` tracked. The stated reason is corrected: `validate` is read-only; `bootstrap`, `ingest`, `compile`, `approve` and `publish_gold` write state, so they run only on `tmp_path` copies. `make_world` on a chem-cat copy starts from revision 0 |
| R31-02 | RT31-02 (Crit) gold provenance cannot match connector ids; a mismatch is skipped silently | Accept. Gold files carry `local_fs:<root-relative path>`; `publish_gold` rewrites to `local_fs:{(root/rel).resolve()}` before staging. Tests: provenance `ok` against the connector's envelopes with every id found (assert zero skipped, by comparing the provenance id set to the envelope id set); no absolute path anywhere under `gold/`. The silent `continue` in `gates/provenance.py` is **not** changed in v0.3.1 (no `src/` diff); it is recorded for the lead as a v0.7.0 hardening candidate |
| R31-03 | RT31-03 (High) G3b numbers are in no paper | Accept the split: (a) real corpus kcal/mol and % values mutated; (b) Gemini's literals as synthetic in-test strings, no node, no DOI, docstring says so |
| R31-04 | RT31-04 (High) the papers' unit spellings are not parsed | Accept. (a) Restated facts (paper sources outside blockquotes, gold nodes) use `kcal/mol`, `kJ/mol`, `%`; a test forbids `mol−1`/`mol-1` there and asserts G3b(a)'s reference values parse with a dimension via `extract_quantities`; G3b never uses a verbatim quote as its reference sentence. (b) US-310's Kinetic guard is "no digit" (except node-id/version tokens), no unit table. (c) `quantities.py` is out of scope |
| R31-05 | RT31-05 (High) provenance is per node, not per projection | Accept the node-level rule (US-310's four checks). A kinetic-bearing node's `context_projection.summary` names, in words with no number and no paper claim, the situation the policy applies to. The chemistry→governance link is carried **only** by `inter` edges. The §6 line "no governance fields in a Context projection" now reads: no owner, authority, trigger or gate text in a Context-only node |
| R31-06 | RT31-06 (High) G4 crosses the split and will not route | Accept. G4 runs inside governance: an older policy `doc` (authority 2) `kinetic_sop` is contradicted by a newer `decision_record` source under `sources/decisions/`, **ratified in the test** through `World.ratify` (`human:test-steward`, injected confirmer) → supersede on the kinetic dimension (`valid_to`, version 2, compiled `supersedes`). Equal authority: a synthetic `sources/transcripts/*.vtt` (`transcript`, 2) contradicting a policy `doc` → `ESCALATE_TO_HUMAN`, no overwrite. The checked-in `ratifications.jsonl` holds only `hakf init`'s canon record; no seat writes a ratification into it (ADR-0007, TJ v0.1.0) |
| R31-07 | RT31-07 (High) "fix in scope" lets a seat change audited `src/` | Accept, as the lead's binding rule. **No slice in this mission changes `src/`.** When a new Golden 8 (or corpus) test fails, the slice **stops**: the test is marked `xfail(strict=True, reason="<defect id>")`, the repro and root-cause analysis go in the slice NOTES, and the row goes to the lead for a replan (a separate fix slice with its own red-team note and an audit of the touched ledger node). The only fix a slice may make itself is one confined to its own new test file or to `tests/integration/conftest.py` within R31-16, recorded in NOTES. A failure whose root cause is in an audited slice's corpus files also stops and goes to the lead. Audit fails any `src/` diff the lead's replan does not name |
| R31-08 | RT31-08 (High) G6 flaky and clock-unsafe | Accept as written (US-317). Run G6 20× in the slice and once while the full suite runs in another shell; record both in NOTES |
| R31-09 | RT31-09 (High) the grant's matching rule is undefined | Accept; the procedure is pinned in §5.7 |
| R31-10 | RT31-10 (High) three Accepted Manuscripts, two without their DOI | Accept. Slice 03 checks the landing page's title and first author against the local PDF (mismatch → `mismatch`); the version used is recorded in each paper source and ATTRIBUTION; quotes from an Accepted Manuscript are attributed to it; the audit spot-check uses the same PDF |
| R31-11 | RT31-11 (Med) two couplings misstate their papers | Accept: the couplings in §5.1 are the corrected ones; NOTES carry one line per coupling (paper says / policy says); the ANIE §5.6 row is fixed and the IRC MAD is confirmed |
| R31-12 | RT31-12 (Med) ATTRIBUTION misses CC BY terms; not MIT | Accept (US-314) |
| R31-13 | RT31-13 (Med) copying outside blockquotes goes unnoticed | Accept. At **audit** of slices 03, 04 and 05, a local, uncommitted overlap check: `pdftotext` the 10 PDFs into the auditor's scratchpad and find the longest run of consecutive words shared between a paper and any committed corpus file (`sources/papers`, `gold/`, the jsonl) outside `> ` blockquotes; **≥ 12 words fails**. Result in the slice's audit notes; neither paper text nor script is committed. The ≤ 40-word budget also applies to gold `quote_snippet`s (test) |
| R31-14 | RT31-14 (Med) false hypotheses tied to a DOI | Accept: `hypothesis_origin: "synthetic"` required on every row; the fixture NOTICE statement; schema test |
| R31-15 | RT31-15 (Med) guard not hermetic | Accept (a)-(e): scan `git ls-files -co --exclude-standard -- examples evals`; cut DOIs at `?`/`#`, decode `%2F`, strip trailing punctuation; self-tests for `-v2`, `.v1`, upper case; on-disk `*.pdf` check under `examples/`/`evals/`; skip with a stated reason when there is no `.git` |
| R31-16 | RT31-16 (Med) `make_world` breaks on chem-cat | Accept. `World` gains `example: Path = EXAMPLE` and `add_source` copies from `self.example`; `make_world(root, hold_back=True, *, example=EXAMPLE, later_sources=LATER_SOURCES)`; existing call sites keep their behaviour. Chem-cat ids and later-source paths live in `test_e2e_golden_8.py`. Chem-cat's held-back later sources: one gap-closing paper-fact source (a second file of an allowlisted DOI, for G2; slice 03 writes it), one `sources/decisions/*.md` decision record and one `sources/transcripts/*.vtt` (G4; slice 04 writes both). Slice 04 lists all three in `evals/corpus.py::LATER_SOURCES`, and the seed (G1, `publish_gold`'s envelopes) excludes them |
| R31-17 | RT31-17 (Med) `time_offline` under plain python; `extras`; one run | Accept. `evals/__init__.py` empty; `evals/time_offline.py` stdlib-only (a test checks its imports against `sys.stdlib_module_names` via `ast`, and runs `sys.executable -I evals/time_offline.py --print-paths`); documented command `uv run python -m evals.time_offline`; 3 runs per tier, median and min, pytest's own seconds, CPU model, `nproc`, Python and `uv` versions, 1-min load average; every Tier A-fast path exists (test); README and module path lists equal (test); `extras` outside the tiers |
| R31-18 | RT31-18 (Med) `inter` endpoint dimensions unchecked | Accept as a gold-structure test (US-312); `validate_edge` unchanged (v0.7.0 candidate) |
| R31-19 | RT31-19 (Med) authored text could leak the restricted node | Accept (US-318 JSON-wide check; US-312 authoring test) |
| R31-20 | RT31-20 (Low) not every Gemini number | Accept: `canon_leak_rate: {max: 0.0}`; stretch targets omitted, stated in the YAML header comment; loader has no numeric defaults |
| R31-21 | RT31-21 (Low) "exactly 10" hard-coded | Accept (US-306 set equality; no `mismatch` in corpus) |
| R31-22 | RT31-22 (Low) schema version and shape | Accept (US-301) |
| R31-23 | RT31-23 (Low) "pending TJ review" pattern | Accept (US-308; T1 sets `tj-reviewed`; the tag gate checks it) |
| R31-24 | RT31-24 (Low) README and scanner tests | Accept: `tests/unit/test_scanner.py` is a pass condition of slices 03 and 04; `tests/unit/test_readme.py` of slice 07; the "Test tiers" section names no `hakf` verb that does not exist |
| R31-25 | RT31-25 (Low) 03b before 03a's outcomes | Accept: slice 04 starts only when no entry is `pending-source-check` |
| R31-26 | RT31-26 (Info) lore binding | Accept: §2.1 cites TJ decisions |
| R31-27 | Replan (TJ via advisor row `qitem-20261125211714-c6f1d87fa7b7040f`; architect amendment A1-A10, copy at `~/.hacf/metis-hakf-hacf/drafts/release-0.3.1/Seed_Corpus_Amendment.md`; lead's row `qitem-20261125211955-0fecdf45`): TJ supplied Gemini's seed corpus as the **starting draft** for the corpus | Accept. Slices 03-05 start from `~/Documents/Project-Planning/HAKF/catalyst_optimization_clean_room_seed_corpus_chem_cat_opt_v1.md` (10 seed nodes, 3 edges, 10 NLI pairs): read-only, outside the repo, never committed. It is **draft input, not spec**: where it conflicts with a slice SPEC, the SPEC wins. Its restated text is subject to the same rules as authored text (R31-13 overlap check, quote budget, unit spelling, no Terray). Advisor fixes already enforced: Terray (slice 02's guard scans every committed file under `examples/` and `evals/`, incl. `evals/fixtures/`, case-insensitive), fabricated `source_hash` (04: sha256 of the file, provenance `ok` with zero skipped), inexact quotes (03/04: verbatim), per-source licence (03: Gee is "CC BY 3.0 Unported"; the seed header's `CC-BY-4.0` is not used). Slices 01 (audited) and 02 (in build) are unchanged; slice 03 stays the only holder of the DOI grant; R31-07 (no `src/` change) stands |
| R31-28 | Amendment A1, A2: seed quotes and numbers | Accept. Every seed `quote_snippet` is located verbatim in the paper's main-text pdftotext before it is used; the four the advisor flagged (Xu "followed by frequency analysis…", Sims & Harvey "triaging the returns…", Alegre-Requena "Using electronic and steric descriptors…", Monreal-Corona's two-fragment quote) are replaced by the exact text or one contiguous span; AIMNet2-NSE quotes cite the published ANIE only. Every seed number is checked in the **main text** (the SI is not one of the 10 sources); NOTES carry a table *seed field / paper location / found or not found*; not found or SI-only → dropped. Dropped at resolve: UniTS-Gen's "0.75 × (r_cov,i + r_cov,j)" clash factor and Gee's "> 125 Ha" LUMO MAE. Still to check in slice 03: Xu 3.9 / 68.7 / 41.9 %, Sims & Harvey 8.0 and 8.2, Dalmau et al.'s 100-entry RFECV floor |
| R31-29 | Amendment A3, A4: seed nodes carry both dimensions and cite papers | Accept (keeps US-310, ADR-0022). Each public seed node is split into a **Context-only `domain_concept`** (the seed's `context_projection`: summary, thresholds, methods, exclusions; paper provenance) and a **`kinetic_sop`** (owner, authority, triggers, steps; provenance from a synthetic `sources/policy/*.md` that states the rule as the instance's policy), joined by an `inter` edge. Context thresholds are named keys in an extra `thresholds` mapping on the Context projection (`ContextProjection` allows extra fields), and **key names contain no digit** (e.g. `soluble_yield_floor_percent`, `descriptor_r_squared_floor`). Kinetic text names the key instead of repeating the number ("at or below the Context threshold `soluble_yield_floor_percent`"); a test checks every key a `kinetic_sop` names exists on a Context node it is joined to by `inter`. 4-6 `kinetic_sop` stays (seed SOPs merged to fit); ≥ 3 `inter` couplings, more allowed. Gee: the QTAIM performance gap is Context, the "Z > 36 / charged → high-LOT" rule is policy. Sims & Harvey: the paper's human-defined gates the agent cannot relax are a Context fact; the instance's sign-off gate is policy |
| R31-30 | Amendment A5: schema fit | Accept. Seed `markdown_body` → node-file sections ("Context Projection", "Kinetic Projection" required on `kinetic_sop`; `{#…}` anchors and `steps_ref: "#kinetic-projection"` as existing node files do); every provenance entry gets `snippet_hash = "sha256:" + sha256(quote_snippet)`; seed `src:paper:*` ids → `local_fs:<root-relative path>`; `node_family` keeps `sop`/`constraint`/`evidence`; `tier: 1`; `decay_rate: "immutable"` → **`low`** (`immutable` is the Canon's; a test asserts no gold node is `immutable`) |
| R31-31 | Amendment A6 / advisor fix 5: seed `energetic-span-doe-policy` starts HOTL | Accept: **every gold node is `HITL`** (test). A node's `trust_state` is a staging stamp; live trust comes from the template ledger (ADR-0005), and G7 needs `tpl:kinetic_sop:v1` to start HITL |
| R31-32 | Amendment A7, A8 / advisor fix 1: Terray restricted node and edges | Accept. The restricted node becomes `node:chem:restricted-negative-results-ledger`, "Restricted negative-results ledger (synthetic)", organisation `example-org`, URI `s3://example-restricted/campaigns/negative-results-ledger-v1/`, provenance a synthetic `sources/restricted/*.md` (no DOI, no paper quote); the JACS negative-results fact becomes its own **public** Context node citing Vogiatzis/Reiher. `edge:chem:003` keeps its shape (`inter`, ACL `restricted:comp-chem-leads`, restricted Context → public BO `kinetic_sop`) as the G8b/MUT-ACL case, with synthetic-restricted provenance. `edge:chem:001` (`intra_kinetic`, SOP–SOP) takes policy provenance; `edge:chem:002` (`inter`, descriptor Context → BO SOP) may keep paper provenance with the corrected Alegre-Requena quote |
| R31-33 | Amendment A9, A10 / advisor fix 4: NLI labels | Accept. `NLIEvalSample` (slice 01, audited) is unchanged. Mapping recorded in the fixture NOTICE and in NOTES: `SKIP` → `entailment`, `CONTRADICTION` → `contradiction`, `NOVEL_EXTENSION` → `neutral` (Stage B routes are not pure NLI; v0.3.3 measures route-level metrics separately from v0.3.2's mutations). A seed pair counts toward the ≥ 90 rows only after it passes slice 05 req 2: nli-007, nli-009 and nli-010's policy claim are re-premised on the matching Context node or dropped; nli-010's hypothesis ("high-LOT required for Z > 36") is instance policy, so `neutral`; nli-003 is rewritten on a number in the paper; nli-005 (5,600-reaction radical test set, in ANIE) is kept if its premise sentence holds it |
| R31-34 | Replan of OPR.0.3.1.6 (TJ via advisor row `qitem-20261126032019-8a34fdeee1ea56b6`; lead's row `qitem-20261126032124-f3ce10ee0f25398b`; finding in slice 07's audit row `qitem-20261126010407-ca2f396f`, also slice 06's audit row `qitem-20261125225515-828258f6`): G6's per-thread `join(timeout=30)` is a hidden wall-clock bound. The test normally takes 40-56 s, and under CPU contention reader-0 was still running at 39.13 s, so G6 failed with no defect present | Accept: **progress-based hang detection, in a new test-only slice 08** (slice 06 is audited and unchanged). A thread counts as making progress only when it completes a *stage*: the pre-barrier read, passing the barrier, each of the 20 post-promote reads, or the promote returning. Reads in the wait-for-promote loop do not count. The main thread joins in short polls and fails only when **no stage has completed for `STALL_S = 120` s** while threads are still alive; the message names each live thread and its last stage. The barrier has no timeout, and a thread that fails calls `barrier.abort()`. Threads are `daemon=True`, so a real deadlock fails the test and lets pytest exit. The bound is on *no progress*, not on total time, and how long the run takes is still never asserted. US-317's assertions stand; its `join(timeout=30)` clause and `Barrier(timeout=30)` are replaced by this rule for G6 from slice 08 on. R31-07 holds: no `src/` diff |
| R31-35 | Replan (lead row `qitem-20261127213229-e076a5ed`, RT-1406 from the v0.3.0 slice 14 light red team): the v0.2.0 and v0.3.0 releases arrive on this branch **by merge**: `e095f33` (bringing v0.3.0's `3582362`, the v0.2.0 forward merge) and `5cea2fe` (main `a05e5db`, the v0.3.0 release, with OPR.0.3.0.14's `purge.py` fix). So a plain `git diff 2178438 -- src/ uv.lock` now shows `src/hakf/store/purge.py`, `src/hakf/__init__.py` and `uv.lock`, none of which a v0.3.1 slice wrote | The rule (R31-07, ADR-0023) covers **this mission's own slice commits**. The two named forward merges are outside it, and ADR-0023 is unchanged. Every "`git diff 2178438 -- <paths>` is empty" gate in this SPEC now reads as the **own-commit check**, which passes only when all three steps hold. With `B=2178438` and `P` the gate's paths: (1) `git log --first-parent --merges --format=%h $B..HEAD` lists exactly `5cea2fe e095f33` (any other merge needs its own R-row); (2) `git show --cc --format= <m> -- $P` prints nothing for each of them (no hand-made change inside a merge); (3) `git log --first-parent --no-merges --name-only --format= $B..HEAD -- $P | sort -u` lists no file. Run at `5cea2fe` over the §8 path set: (1) `5cea2fe e095f33`; (2) 0 and 0 lines; (3) empty. A plain `git diff --stat` shows 3 files, all from the merges. Audited slice specs keep their own wording (finished, not edited); this row governs how they are read |
| RMP | MP-01..MP-06 | Applied to `HAKF_Living_Master_Plan.md` v0.3.1 section and its Change Log (2026-11-25 resolve entry): MP-01 validate rationale and done-when corrected (R31-01); MP-02 the Golden 8 sentence replaced with the Draft's decision and reason; MP-03 the "Z > 36" example struck, corrected couplings in; MP-04 `extras` outside the tiers; MP-05 the numeric-divergence requirement reworded (R31-03); MP-06 "pre-build step" → "the first task of the corpus slice, before any corpus file is written". Also: "the fix is in scope" replaced by R31-07, and the `time_offline` command by `uv run python -m evals.time_offline` |

### 5.1 Architecture and trade-offs (the Draft's, amended)
- **`evals/` is a top-level package, not in the `hakf` wheel** (the wheel packs `src/hakf` only). It
  imports `hakf`; `hakf` never imports `evals` (test). Pytest imports it from the repo root
  (`tests/__init__.py` puts the rootdir on `sys.path`); slice 01 proves it with a test and adds no
  `pythonpath` setting unless that test shows it is needed (then a one-line `pyproject.toml` pytest
  setting, recorded in NOTES; `uv.lock` unchanged).
- **Instance layout** (`examples/chem-cat-opt-v1/`): `canon/` (byte-identical packaged canon +
  RATIFICATION as `hakf init` writes it), `config/` (judges, prices, connectors, store, packet, flags,
  bootstrap; mock scorer/judges as in `reaction-screening`), `rig/metis/` (byte-identical package
  data), `graph/` at revision 0 (R31-01), `ratifications.jsonl` (init's record only),
  `sources/papers/` (`doc`, public), `sources/policy/` (`doc`, public, synthetic governance),
  `sources/decisions/` (`decision_record`, synthetic, held back), `sources/transcripts/`
  (`transcript`, synthetic, held back), `sources/restricted/` (`doc`, `restricted:comp-chem-leads`,
  synthetic), `gold/nodes/`, `gold/edges/`, `ATTRIBUTION.md`, `NOTICE`. Governance and restricted
  files say "synthetic" in their frontmatter and use generic role names.
- **Gold graph sizing:** 18-30 nodes. Per DOI ≥ 1 Context-only `domain_concept` (authority 2); 4-6
  `kinetic_sop` (both projections) and 1-2 `decision_record` from governance sources; 1 restricted
  Context node; ≥ 3 `inter` couplings, each **instance policy, never "the paper requires"** (R31-11):
  - species containing an element outside AIMNet2-NSE's 14 trained elements (e.g. a transition metal)
    → escalate to DFT, HITL;
  - a run with soluble yield ≤ 20 % and mostly gaseous products (Pennel et al. report such a run led to
    human intervention) → human search-space redesign;
  - a cheap-method descriptor whose correlation with DFT falls below R² 0.7 (Dalmau et al.'s
    reasonableness line) → do not use that descriptor for screening until reviewed.
  The numbers sit in the Context end only; the Kinetic end states the policy in words (US-310 (3)).
- **Golden 8 harness** per R31-16. Each Golden 8 test builds a fresh `World` from a chem-cat copy,
  publishes the gold graph or bootstraps sources as the scenario needs, and uses the existing verbs.
- **Concurrency test design** per R31-08 / US-317: threads (the surface is in-process), one promotion.

### 5.2 Blast radius
`python3 .agents/scripts/hyper_ledger.py impact --files pyproject.toml,README.md,tests/integration/conftest.py,.gitignore`
(run at resolve) → nodes `hakf_golden_slice, hakf_scaffold`; blast radius `hakf_bootstrap, hakf_canon,
hakf_compiler, hakf_connectors, hakf_context_compiler, hakf_core_models, hakf_curator, hakf_gates_judge,
hakf_gates_trust, hakf_golden_slice, hakf_live, hakf_rig_metis, hakf_scaffold, hakf_store, hakf_surface,
hakf_triage`; unmapped none. No `src/` file is touched (R31-07), so the Draft's three conditional `src/`
files leave the radius. New paths (`evals/`, `examples/chem-cat-opt-v1/`, `licenses/*.toml`,
`config/evals.yaml`, the new tests) get ledger entries through `hyper_ledger.py` at audit; slices 01,
04 and 05 name the planned node `hakf_evals`. Nobody edits `architecture.yml` by hand.

### 5.3 Execution order and the lead's steps
01 → 02 → 03 (grant) → 04 → 05 → 06 → 07, one slice at a time. 01 and 02 have no dependencies; 03
needs 02 (the corpus is born under the guard); 04 needs 01 and 03 and no `pending-source-check`
entry; 05 needs 01 and 04; 06 needs 04; 07 needs 02, 05 and 06 (last, so the measurement includes
everything). On a stop under R31-07 or a `mismatch` (§5.7), the lead decides the replan before the
next slice.

### 5.4 Contracts
- **`config/evals.yaml`** (root config, not per-instance; no numeric default anywhere in code):
  ```yaml
  schema: 1
  # Gemini's stretch targets are deliberately omitted (R31-20). Every status is `measure` in v0.3.1.
  nli:    {contradiction_recall: {min: 0.96, status: measure}, mut_num_recall: {min: 1.00, status: measure},
           contradiction_precision: {min: 0.72, status: measure}, skip_precision: {min: 0.98, status: measure},
           skip_yield: {min: 0.75, status: measure}, ece: {max: 0.05, status: measure},
           cpu_p95_ms_batch16: {max: null, status: measure}}
  judges: {invariant_recall: {min: 0.98, status: measure}, canon_recall: {min: 1.00, status: measure},
           clean_false_reject: {max: 0.05, status: measure}, parent_catch_rate: {min: 0.95, status: measure},
           fleiss_kappa_overall: {min: 0.82, status: measure}, metered_usd_per_update: {max: 0.04, status: measure}}
  ux:     {acl_leak_rate: {max: 0.0, status: measure}, canon_leak_rate: {max: 0.0, status: measure},
           token_budget_adherence: {min: 1.0, status: measure}, subgraph_completeness: {min: 0.90, status: measure},
           gap_flag_reduction: {min: 0.60, status: measure}, hotl_false_promotion: {max: 0.02, status: measure}}
  offline: {tier_a_fast_s: {max: 15, status: measure}, tier_a_full_s: {max: null, status: measure}}
  ```
  Each leaf has exactly one of `min`/`max` (a number or `null`) and `status ∈ {measure, enforce}`.
- **`licenses/doi_denylist.toml`:** `[[deny]] stem, ids, reason, licence, source`; two entries:
  stem `10.26434/chemrxiv.15010937`, ids `["chemrxiv.15010937"]` (AutoMeKin) and stem
  `10.26434/chemrxiv-2025-kdg6n`, ids `["chemrxiv-2025-kdg6n"]` (AIMNet2-NSE preprint), both CC BY-NC-ND
  4.0, source = the advisor's PDF check.
- **`licenses/corpus_sources.toml`:** `[[source]] doi, citation, licence, licence_url, landing_url,
  final_url, status ∈ {pending-source-check, verified, refused, mismatch, tj-verified}, http_status,
  matched_licence, title_match, first_author_match, version, checked_at, checked_by`. Slice 02 writes
  the 10 entries with `status = "pending-source-check"`; slice 03 fills the check fields:
  `10.1038/s41467-026-77230-8`, `10.1002/anie.202516763`, `10.1021/acscatal.6c02583`,
  `10.1039/d5dd00543d`, `10.1039/d6dd00315j`, `10.1039/d6dd00426a`, `10.1039/d6dd00527f`,
  `10.1039/d6sc06865k`, `10.1021/jacs.5c17786`, `10.1039/d5dd00220f` (CC BY 3.0 Unported).
- **DOI scan:** regex `10\.\d{4,9}/[^\s"'<>\])]+`; cut at `?` and `#`; `%2F` → `/`; trailing `.,;:`
  stripped; compared lower-case; denylist matched by stem prefix and by bare id (anywhere in the text,
  case-insensitive); files = `git ls-files -co --exclude-standard -- examples evals` that decode as UTF-8
  (binary skipped and counted).
- **`evals/time_offline.py`** (stdlib only): `uv run python -m evals.time_offline [--fast-only]
  [--runs 3] [--print-paths]` runs `uv run --frozen pytest -q -p no:cacheprovider [paths]` under
  `UV_OFFLINE=1`, 3 times per tier; prints `tier_a_full_s_median=… min=… pytest_s=… passed=… skipped=…`
  and the same for `tier_a_fast_s`, plus `cpu=… nproc=… python=… uv=… load1=…`; exit code mirrors the
  worst pytest exit; enforces nothing. `TIER_A_FAST_PATHS` is a module constant, quoted in README.
- **Tier A-fast paths:** `tests/integration/test_e2e_golden_8.py`, `tests/unit/test_corpus_guard.py`,
  `tests/unit/test_git_store.py`, `test_canon.py`, `test_context_packets.py`, `test_surface.py`,
  `test_triage.py`, `test_trust.py`, `test_stage_a.py`. Slice 07 measures; if the median misses 15 s it
  drops the slowest file from the subset (never a test from the suite) and records why.
- **Frozen:** `src/**`; `tests/unit/protocols_v0.1.0.json`, `test_protocols_frozen.py` (H6);
  `uv.lock`; the existing markers; `tests/integration/test_golden_slice.py`; `tests/live/replay.py`;
  the packaged canon; `examples/reaction-screening/**`.

### 5.5 Golden 8 (scenario → function)
| # | Function | Scenario on `chem-cat-opt-v1` |
|---|---|---|
| 1 | `test_e2e_01_cold_start_bootstrap_and_packet_budget` | `bootstrap(root, cap=8)` over the seed sources → ≤ 8 nodes staged, approve → rev 1, `self_cross` compiled, `assemble_context_packet(token_budget=1200)` total ≤ 1200 |
| 2 | `test_e2e_02_gap_flag_and_routing` | gold published; `flag_knowledge_gap` on a missing descriptor fact → one appended flag line, revision unchanged; the held-back gap-closing paper source arrives; `curate` with `resolves=` resolves it |
| 3 | `test_e2e_03_stage_a_dedup_and_numeric_contradiction` | re-ingest the same paper source → 0 new work items; G3b(a) corpus and (b) synthetic (US-319) |
| 4 | `test_e2e_04_authority_supersession_vs_equal_authority` | R31-06: ratified `decision_record` supersedes a policy `doc` SOP on the kinetic dimension; a transcript contradicting a policy `doc` → `ESCALATE_TO_HUMAN`, no overwrite |
| 5 | `test_e2e_05_parent_vs_candidate_regression_veto` | candidate drops `kinetic_projection.decision_authority`, or its quote changes "must" → "may" → mock panel `REJECT`, revision unchanged (provenance now really checked, R31-02) |
| 6 | `test_e2e_06_snapshot_isolation_under_32_readers` | US-317 |
| 7 | `test_e2e_07_hitl_to_hotl_and_auto_demotion` | `tpl:kinetic_sop:v1` reaches its threshold → HOTL; a human edit → HITL, passes 0 |
| 8 | `test_e2e_08_canon_immutability_and_transitive_acl` | Curator patch to `canon/constitution.yaml` refused by `CanonGuard`; G8b (US-318) |
Rules: names follow the existing API (`cap`, not `--max-seed-nodes`); Gemini's numbers the product does
not define (the "< 5 ms" dedup) are not asserted; a failing test follows R31-07.

### 5.6 Corpus scoping (what slice 03 derives)
| DOI | Paper (short) | Context facts to derive | Checked against the text |
|---|---|---|---|
| 10.1021/acscatal.6c02583 | Dalmau et al., ACS Catal 2026 | low-cost QM descriptor workflow; R² 0.7 as the line for a meaningful cheap-method vs DFT descriptor correlation | "R2 threshold of 0.7" present (descriptor correlation, R31-11) |
| 10.1038/s41467-026-77230-8 | Xu et al., Nat Commun 2026 (UniTS-Gen) | 3D TS generation; clash ratio and RMSD metrics; IRC validation | clash ratio present; "0.75 × Σr_cov" not found, not used |
| 10.1002/anie.202516763 | Kalita, Isayev et al., ANIE 2026 (AIMNet2-NSE) | open-shell MLIP over 14 main-group elements; overall IRC-profile MAD 1.17 kcal/mol vs ωB97M-D3(BJ) single points; transition metals as future work | confirmed (ANIE l.384-390, l.196, l.915-916) |
| 10.1039/d6dd00527f | Chen, Fleck, Stuyver et al., DD 2026 (TL-ChemBO) | two-phase transfer-learning BO; delayed task parameter | "P = 5" present; Accepted Manuscript |
| 10.1039/d6dd00315j | Pennel, Cargnello et al., DD 2026 | multi-bin BO; the 20 % soluble-yield run and human intervention; per-bin yield gains | present; Accepted Manuscript |
| 10.1039/d6dd00426a | Dahl & Jensen, DD 2026 (perspective) | predictive kinetic models; held-out and out-of-condition validation | "identifiability" not found, not used |
| 10.1039/d5dd00543d | Monreal-Corona, Pla-Quintana, Poater, DD 2026 | energetic span model; multivariate DoE vs OFAT | present |
| 10.1039/d6sc06865k | Sims & Harvey, Chem Sci 2026 | agent-assisted cycle discovery; human-defined validation criteria the agent cannot relax | present |
| 10.1021/jacs.5c17786 | Vogiatzis, Reiher et al., JACS 2026 | negative results, TS ensembles, MLIP uncertainty | partly; the slice confirms |
| 10.1039/d5dd00220f | Gee, Doyle, Vargas, Alexandrova, DD 2025 (tmQM+, CC BY 3.0 Unported) | multi-level QTAIM features; generalisation tests by charge and by elements beyond Kr | the "Z > 36 → escalate" rule is not in the paper; Accepted Manuscript |
Every fact is re-derived from the local PDF text (`~/Documents/Project-Planning/HAKF/Integration-E2E-Test-Papers/`,
outside the repo), never from Gemini's summaries. The two CC BY-NC-ND PDFs and the preprint
`chemrxiv.15006440` are never opened.

### 5.7 The DOI landing-page grant (slice 03 only; TJ, OQ-TE3 B, under the R201 A rules)
- **Allowed:** one `curl` run per attempt of `https://doi.org/<doi>` for each of the 10 allowlisted
  DOIs, following redirects to the publisher landing page; at most **2 attempts per DOI, ≥ 2 s apart**;
  `--max-redirs 10 --max-time 30`; a session cookie jar in the scratchpad, deleted afterwards; a
  generic User-Agent with no name, email or project; responses kept in the scratchpad, never in the
  repo. **robots.txt is not fetched** (outside the grant; TJ's grant is the authority for these 10
  human-directed reads), and NOTES say so.
- **Matching (R31-09):** the licence comes from article-level metadata or the article's licence
  statement, in order: `<meta name="dc.rights">` or `citation_license`; JSON-LD `license`; the
  `<a href>` inside the article's licence/permissions block. The **version comes from the CC URL path**
  (`/licenses/by/4.0`, `/by/3.0`). The matched string and URL go into NOTES and `matched_licence`.
- **Identity (R31-10):** the landing page's title and first author must match the local PDF;
  otherwise `mismatch`.
- **Outcomes:** article-level CC BY with the expected version and identity match → `verified`;
  403/429, a challenge page (status plus markers such as `cf-chl`, "Just a moment"), a redirect loop,
  no article-level match or conflicting CC URLs → `refused` (TJ T2), never `verified`; a non-CC-BY
  article licence, wrong version or identity mismatch → `mismatch`: that paper stops, nothing is
  authored from it, the lead is told (a replan, not a silent omission).
- **Not allowed:** any PDF, supplement, figure, dataset, Zenodo/figshare URL; any other host or API;
  `uv`/`pip` network; any committed code that makes a request; network in any other slice. On any
  failure of the procedure itself the seat stops and records it; no retry beyond 2 attempts.

### 5.8 Dependencies
None added. `pydantic`, `pyyaml`, `typer` are locked; `tomllib` is stdlib. `uv.lock` byte-identical to
base; the licence test reports 0 forbidden packages.

## 6. Negative Constraints
- **DO NOT** change anything under `src/` in any slice of this mission (R31-07); a failing new test
  stops the slice and goes to the lead.
- **DO NOT** commit, copy into the repo, or quote at length from any PDF; never open or reference
  `chemrxiv.15010937` or `chemrxiv-2025-kdg6n` content; never use the preprint `chemrxiv.15006440`.
- **DO NOT** attribute a governance rule, gate or owner to a paper; kinetic-bearing nodes cite only
  governance sources; no owner, authority, trigger or gate text in a Context-only node.
- **DO NOT** put a digit in any Kinetic projection field or in a kinetic-bearing node's Context
  summary (node-id and version tokens excepted).
- **DO NOT** put an absolute path in `gold/` or in any committed corpus file.
- **DO NOT** add a pytest marker or a dependency, or change `uv.lock`; do not import `dspy`, `torch`,
  `hypernetx` or a forbidden package from `evals/` at import time.
- **DO NOT** change `tests/integration/test_golden_slice.py`, `tests/live/replay.py`,
  `tests/unit/protocols_v0.1.0.json`, the packaged canon or `examples/reaction-screening/`.
- **DO NOT** run `bootstrap`, `ingest`, `compile`, `approve`, `curate` or `publish_gold` against a
  checked-in `examples/` directory; copy to `tmp_path` first (`validate` is read-only, but tests still
  run it on a copy).
- **DO NOT** write a ratification into a checked-in `ratifications.jsonl`, or `tj-reviewed`/`tj-verified`
  into a licence file.
- **DO NOT** use the network outside slice 03's DOI landing pages; never fetch a PDF or dataset.
- **DO NOT** write eval output under `tests/fixtures/`; candidate outputs are promoted by TJ only.
- **DO NOT** enforce any threshold or timing gate, or assert wall-clock time in a test.
- **DO NOT** include Terray content, names or data.

## 7. Risks & Mitigation
| Risk | Mitigation |
|---|---|
| Publisher pages (ACS, Wiley) block automated fetches | `refused` is a first-class outcome (§5.7), routed to TJ T2; the tag waits, the build does not |
| A false `verified` from a footer or a challenge page | Article-level matching only, version from the CC URL path, identity check, ambiguity → `refused` (R31-09, R31-10) |
| A seat misstates a paper's numbers | Each number located with page/section in NOTES; audit spot-checks ≥ 1 fact per paper against the same PDF; TJ reviews ATTRIBUTION |
| Verbatim copying outside quotes | Audit-time local overlap check, ≥ 12 words fails (R31-13) |
| Gold provenance passes unchecked | Root-relative ids rewritten at publish; "none skipped" asserted (R31-02) |
| A Golden 8 failure tempts an overnight product edit | `src/` frozen; xfail-strict + stop + lead replan (R31-07) |
| G6 flaky under load | Pre-barrier read, per-reader zero-step clock, bounded reads, join timeout, no time assertion; 20× plus once under load (R31-08) |
| The fast subset misses 15 s | Measured only; slice 07 trims by file and records it; TJ sets v0.3.2's budget (T3) |
| DOI regex false positives | Scan only `examples/`/`evals/`, hermetic file list, URL normalisation, failures name file and line |
| A synthetic hypothesis read as an author claim | `hypothesis_origin: "synthetic"` on every row; NOTICE (R31-14) |
| Provenance gate's silent skip of unknown ids (product) | Not changed in v0.3.1; recorded for the lead as a v0.7.0 hardening candidate |
| Corpus text resembles Terray's domain | Public papers and synthetic policy only; generic role names; the `terray` string test |

## 8. Success Metrics
- `UV_OFFLINE=1 uv run --frozen pytest -q` passes: 1261 + the new tests; the 57 skips unchanged in kind.
- The R31-35 own-commit check over `src/ uv.lock tests/integration/test_golden_slice.py tests/live/replay.py tests/unit/protocols_v0.1.0.json examples/reaction-screening` lists no file.
- `hakf validate` on a copy of `examples/chem-cat-opt-v1` prints `valid`, exit 0.
- `tests/unit/test_corpus_guard.py` passes, its self-tests prove every denylisted form is caught.
- The 8 Golden functions pass offline with no xfail; `test_golden_slice.py` and `test_live_replay.py`
  pass unchanged; G6 passed 20× and once under load (NOTES).
- The gold graph publishes as revision 1 with ≥ 3 `inter` couplings and provenance checked with zero
  skipped ids; ATTRIBUTION covers every allowlisted DOI, each `verified` or awaiting TJ T2.
- The audit overlap check finds no shared run ≥ 12 words outside blockquotes.
- `missions/release-0.3.1/NOTES.md` holds `tier_a_full_s` and `tier_a_fast_s` (median and min of 3)
  with counts and machine facts.
- Licence test 0 forbidden; `test_protocols_frozen.py` passes unchanged.

## Slices

<!-- BEGIN HACF GENERATED: slices -->
| id | slice | intent |
|---|---|---|
| OPR.0.3.1.1 | slices/01-evals-skeleton | Add the top-level evals/ package with versioned pydantic sample and report schemas, config/evals.yaml thresholds (all measure) behind a loader with no numeric defaults, and a report writer that lands only in tests/candidate_outputs/, without touching the offline import path or src/. |
| OPR.0.3.1.2 | slices/02-corpus-guard | Land the DOI denylist (both CC BY-NC-ND items), the 10-DOI corpus allowlist at pending-source-check, and one hermetic test that fails on a denylisted or non-allowlisted DOI under examples/ or evals/, on any PDF, or on Terray content. |
| OPR.0.3.1.3 | slices/03-corpus-sources | Under TJ's one-time grant, verify the 10 licences at their DOI landing pages by the pinned procedure, then author the paper-fact sources (restated facts, short verbatim quotes, every number located) and an ATTRIBUTION.md and NOTICE that meet the CC BY terms. |
| OPR.0.3.1.4 | slices/04-corpus-gold | Turn the paper sources into the chem-cat-opt-v1 instance: hakf init revision 0, config and connectors, synthetic governance and restricted sources, a gold graph that keeps chemistry and governance apart at node level, and evals/corpus.py publishing it through the store API with every provenance entry checked. |
| OPR.0.3.1.5 | slices/05-nli-calibration-pairs | Write at least 90 NLI calibration pairs whose premises are gold-node sentences, labelled and grounded in allowlisted DOIs, with every hypothesis marked synthetic and a fixture NOTICE saying hypotheses are not the cited authors' claims. |
| OPR.0.3.1.6 | slices/06-golden-8 | Add the Golden 8 as named offline E2E tests on chem-cat-opt-v1, including 32 readers during a promotion, a transitive inter-edge ACL leak and chemistry-unit numeric divergence, extending make_world without changing any caller, and stopping for a lead replan on any product failure. |
| OPR.0.3.1.7 | slices/07-tier-map-and-timing | Name Tier A, A-fast, B and C on the existing markers in README and pyproject comments, add a stdlib-only evals/time_offline.py that measures both offline tiers three times with machine facts, and record the baselines for TJ's T3 review without enforcing anything. |
| OPR.0.3.1.8 | slices/08-g6-hang-detection | Replace G6's per-thread join(timeout=30) with progress-based stall detection so the 32-reader snapshot-isolation test passes under CPU contention yet still fails loudly and boundedly on a real deadlock, changing only the G6 test function. |
<!-- END HACF GENERATED: slices -->

## Status

- compiled
