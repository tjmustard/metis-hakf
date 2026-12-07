---
intent: 'Build HAKF (Metis) v0.3.2, the second test/eval point release: a seeded, deterministic adversarial mutator with six ground-truth-labelled operators and a self-test over chem-cat-opt-v1, offline routing tests for the operators that need no model, a CassetteJudge record/replay wrapper at the frozen Judge protocol that replays by default and fails closed on a miss, and the first enforced offline-time gates, all buildable overnight with recording left to TJ.'
hacf_schema: 1
hacf_type: SuperPRD
hacf_status: draft
lore_refs: [ADR-0009, ADR-0010, ADR-0012, ADR-0016, ADR-0020, ADR-0021, ADR-0022, ADR-0023]
---

# SuperPRD: HAKF (Metis) v0.3.2 — The adversarial mutator and judge record/replay

**What this file is for:** the Phase 1 Draft PRD for feature `hakf-v0.3.2`, input to `/hyper-redteam` and then
`/hyper-resolve`. Author: spec-architect (row `qitem-20261126032126-53a88cfc`). Base: set at resolve (the
`release-0.3.1` mission close). It names every TJ decision it still needs in §2.1; the provisional answers
there are the architect's recommendations until TJ's answers are quoted.

## 1. Introduction & Goals

### Problem
v0.3.1 gave HAKF a realistic second instance (`examples/chem-cat-opt-v1/`), the `evals/` skeleton, the Golden 8
and a measured offline baseline. Three gaps remain before the Tier B and Tier C evals (v0.3.3, v0.3.4) can mean
anything:

1. **No labelled adversarial data.** The evals have nothing to score a pipeline against except the hand-written
   Golden 8 and the 116 NLI calibration pairs. Labels written by an LLM would carry the noise the evals are
   meant to measure.
2. **Judge behaviour cannot be tested offline.** Every offline test uses `MockJudge`, which computes the
   invariants in code. The only evidence of what the real Anthropic judges do is the TJ-run T4 shadow output,
   which nothing replays.
3. **The offline gates only measure.** TE Q4 is "measure, then enforce"; v0.3.1 measured (Tier A 91.26 s median,
   Tier A-fast 3.31 s; `missions/release-0.3.1/NOTES.md` "Slice 07 timing baseline"). v0.3.2 is where they block.

### Solution overview (v0.3.2)
- **`evals/mutator.py` (`AdversarialMutator`).** Six operators (`MUT-NUM`, `MUT-TEMP`, `MUT-KIN`, `MUT-PROV`,
  `MUT-ACL`, `MUT-CANON`), each producing a mutated case and its ground-truth label **computed in code from the
  gold graph and the Canon**, never from a judge. Seeded, deterministic, platform-independent.
  `python3 -m evals.mutator --verify-self-test` (run as `uv run python -m ...`) regenerates every class and checks
  every label.
- **Offline routing tests** run each model-free operator through the real pipeline with mocks: `MUT-NUM`
  (Stage B numeric divergence), `MUT-TEMP` (authority order), `MUT-ACL` (packet leakage), `MUT-CANON`
  (`CanonGuard`/`TemplateRegistry`), plus the **deterministic layer** of `MUT-PROV` (§5.1 D-4).
- **`evals/cassette.py` (`CassetteJudge`).** Wraps any object satisfying `Judge`, at the protocol, with no dspy on
  the offline path. `HAKF_CASSETTE_MODE=replay` is the default; a miss returns a fail-closed `JudgeError`;
  `record` runs only in a TJ-run `live` test. Cassettes hold the judge's inputs and its verdict, nothing else,
  and are scanned by the v0.3.0 slice 02 secret scanner before they are written.
- **Enforced offline gates.** `evals/thresholds.py` rejects non-finite bounds; `evals.time_offline --enforce`
  reads `config/evals.yaml` and fails a breached `enforce` leaf.
- **Test hygiene the follow-ups name**, test-only: the `test_surface` SIGTERM flake and the
  `test_context_packets.py:103` pin on the operator-editable `config/packet.yaml`.

### Audience
TJ (decides what enforces, records and promotes cassettes); the v0.3.3/v0.3.4 seats that consume the mutations and
cassettes; the build and audit seats.

## 2. Confidence Mandate

**Score: 9/10.** What is derivable was derived from the code (§5.1). TJ answered the four decisions below. One
finding about the plan's own key definition (§5.1 D-2) is stated plainly.

### 2.1 TJ's decisions (asked on `qitem-20261126032822-98670e91f47b93ca`; answered on `qitem-20261126032908-4041f17289d94561`, ~03:35Z 11-26)

**TJ: "Q1 A, Q2 A, Q3 A, Q4 A"** (all recommended), relayed by advisor-lead as:
- Q1 A: "record into tests/candidate_outputs/v0.3.2/<run_id>/cassettes/. TJ promotes the accepted ones to tests/fixtures/cassettes/ with a MANIFEST."
- Q2 A: "golden shadow replay calls only (about 30) under HAKF_LIVE_MAX_USD=5. Mutation cassettes in v0.3.4."
- Q3 A: "Tier A-fast <= 15 s and Tier A full <= 120 s both enforce. A busy host gives 'unknown' (a distinct exit code), never a fail."
- Q4 A: "the tag waits for TJ's record and promote plus a seat-run offline replay pass. Tags go in order (v0.2.0, v0.3.0, v0.3.1 first)."
- Also: "Add the record step to TJ's live-step runbook with the v0.2.0 and v0.3.0 steps."

The options as asked:

| Id | Question | Options | Architect recommendation |
|---|---|---|---|
| Q1 | Where do recorded cassettes live? | **A** recorded into `tests/candidate_outputs/v0.3.2/<run_id>/cassettes/`; TJ reviews and promotes them into committed `tests/fixtures/cassettes/`. **B** never committed: they stay local, and the replay-over-real-cassettes test is TJ-run only. **C** the record run writes straight into `tests/fixtures/cassettes/`. | **A.** It is the Phase 3 rule and the master plan's text; C breaks "a person promotes". |
| Q2 | Recording scope and spend cap. | **A** record the golden shadow replay's judge calls only (steps 1-10, the ~30 calls the v0.2.0 runbook counted, R225), under the existing `HAKF_LIVE_MAX_USD=5` (v0.2.0 Q6 A); mutation cassettes are recorded in v0.3.4 with the judge eval. **B** as A with a lower cap of 2 USD for this step. **C** also record `MUT-KIN`/`MUT-PROV` cases now (more calls, more spend). | **A.** It is the smallest set that proves the done-when ("a replay run of the golden slice makes no network call"); v0.3.4 records what it scores. |
| Q3 | Which offline-time gates enforce in v0.3.2, and the full-suite budget (this is v0.3.1's T3 decision). | **A** both enforce: Tier A-fast `max: 15` s and Tier A full `max: 120` s (≈1.3 × 91.26 s, room for v0.3.2's added tests). **B** Tier A-fast enforces; the full suite stays `measure` until v0.3.3. **C** both enforce, full at a number TJ names. | **A.** A-fast has 4.5× headroom; the full budget catches a runaway test without blocking on host noise. |
| Q4 | Does the v0.3.2 **tag** wait on TJ's recording? | **A** yes: the mission closes on the offline slices; the tag waits on TJ recording and promoting the cassettes and a seat-run offline replay over them passing (as v0.2.0's tag waits on T3-T5). **B** no: the tag ships the wrapper with synthetic tests only; real cassettes become a v0.3.4 precondition. | **A.** Otherwise "a replay run of the golden slice" is proven only on synthetic cassettes. |

### 2.2 Decisions that bind (quoted or cited, not reopened)
- TJ resume row `qitem-20261126032019-8a34fdeee1ea56b6`: "v0.3.2 per the TE brief ... the adversarial mutator (6
  operators, self-test) plus DSPy cassette record/replay ... Cassette RECORDING is TJ's live step (small spend).
  Build the offline parts, and send TJ the record step as a runbook with his other live steps."
- TE Q1-Q4 (brief) and OQ-TE1-3 (`qitem-20261125195609-c6adba7f9c277407`). TE Q4: measure, then enforce.
- dspy stays in `[judge]` (Q2 A); hypernetx stays `[hnx]` (Q5); CPU-only until v0.5.0 (v0.2.0 Q2 A); HAKF never
  downloads (RT-M06); `HAKF_LIVE_MAX_USD=5` (v0.2.0 Q6 A); offline CI is the default.
- H6 (ADR-0012): `tests/unit/test_protocols_frozen.py` passes unchanged. **CassetteJudge sits at the existing
  `Judge` protocol and needs no protocol change** (§5.1 D-1).
- ADR-0023: in a test/eval point release no build slice changes `src/`; a failing new test stops the slice
  (`xfail(strict=True)` + defect id + NOTES) for a lead replan. **Every v0.3.2 file is under `evals/`, `tests/`,
  `config/evals.yaml` or docs.**

### 2.3 Settled by the architect (derived; red team may challenge)
- No new pytest markers (master plan rule). Recording is `live`; everything else is Tier A.
- `MutationRecord` (v0.3.1, pinned by `test_evals_skeleton.py`) is left unchanged; mutation cases are a new
  `MutationSample` member of the `EvalSample` union, which v0.3.1 left open for this ("later slices add members
  here").
- Mutated cases are **generated, not committed**: the seed regenerates them, and a pinned digest proves it.

## 3. Scope

### In scope: overnight slices (proposed execution order; one at a time)

| # | Slice | Node | Touches (no `src/`) |
|---|---|---|---|
| 01 | `test-hygiene` | `hakf_surface`, `hakf_context_compiler` (test files only) | `tests/unit/test_surface.py` (SIGTERM margin), `tests/unit/test_context_packets.py` (stop pinning repo-root `config/packet.yaml`) |
| 02 | `gates-enforce` | `hakf_evals` | `evals/thresholds.py` (non-finite reject), `evals/time_offline.py` (`--enforce`), `config/evals.yaml` (statuses per Q3; new measure-only `bench` group), `tests/unit/test_tier_map.py`, `tests/unit/test_evals_skeleton.py` |
| 03 | `mutator` | `hakf_evals` | `evals/mutator.py`, `evals/schemas.py` (`MutationSample`), `examples/chem-cat-opt-v1/NOTICE` + `evals/fixtures/chem_cat_opt_v1/NOTICE` ("changes made" line), `tests/unit/test_mutator.py` |
| 04 | `mutation-routing` | `hakf_evals` | `tests/integration/test_mutation_routing.py` |
| 05 | `cassette-judge` | `hakf_evals` | `evals/cassette.py`, `tests/unit/test_cassette.py`, `tests/integration/test_cassette_golden_offline.py` |
| 06 | `cassette-record-and-runbook` | `hakf_live`, `hakf_evals` | `tests/live/test_record_cassettes.py` (live, never seat-run), `tests/live/conftest.py` (version-parameterised candidate dir), `tests/integration/test_cassette_replay.py` (replays promoted fixtures), `tests/fixtures/cassettes/README.md`, README "Judge cassettes" + TJ runbook |

Order rationale: 01 first so the enforced A-fast set (which contains `test_surface.py`) is not flaky when 02 turns
enforcement on; 03 before 04; 05 before 06.

### TJ-run steps (no seat runs or promotes these)
- **R0 (precondition, lead release order):** the v0.2.0 T0 prices are on this branch (merge-forward of
  `feature/hakf-v0.2.0` after its tag, R337). Here `config/prices.yaml` holds zeros, which `DspyJudge` refuses
  before spend (R230). No recording is possible before R0.
- **R1: record.** `HAKF_LIVE=1 HAKF_CASSETTE_MODE=record uv run --extra judge pytest tests/live/test_record_cassettes.py`
  in TJ's environment, key from TJ's env only, under `HAKF_LIVE_MAX_USD` (Q2). Outputs:
  `tests/candidate_outputs/v0.3.2/<run_id>/{cassettes/,run.json,cost.json,record_report.json}`. Re-running records
  only the misses (no spend on hits).
- **R2: review and promote.** TJ reads the cassettes (inputs + verdicts) and copies the accepted ones into
  `tests/fixtures/cassettes/` (Q1 A), then commits them or tells the lead to.
- **R3:** none. TJ set the budget at the Draft (Q3 A); slice 02 writes it into `config/evals.yaml`.

The runbook for R0-R2 goes to TJ with his other live steps (lead routes it via advisor-lead@kernel), built from
slice 06's README section.

### What gates the v0.3.2 tag (TJ, Q4 A)
- Tags in order: v0.2.0, v0.3.0 and v0.3.1 are tagged first (standing release rule).
- Mission close: slices 01-06 audited PASS; `--verify-self-test` exit 0; the four offline operators (+ `MUT-PROV`
  deterministic layer) route to their labels; cassette miss, secret and determinism tests pass;
  `uv run python -m evals.time_offline --enforce` exit 0 on a quiet host; `test_protocols_frozen.py` unchanged
  and passing; licence test 0 forbidden; `uv.lock` unchanged.
- Tag: R1 and R2 done, and `tests/integration/test_cassette_replay.py` **passes (not skips)** over the promoted
  cassettes with the socket guard on, zero misses.

### Out of scope (v0.3.2)
- Judging `MUT-KIN` and `MUT-PROV` with model judges, and recording their cassettes → v0.3.4.
- Scoring Stage B on the mutations (recall, ECE) → v0.3.3.
- The seat/external judge adapter → v0.3.4 (it will record and replay through `CassetteJudge`).
- Wiring cassettes into `build_ensemble`/`judges.yaml` or any `src/` path (ADR-0023); a `cassette` judge backend
  in product config is a later product decision, not this release.
- Any GPU/ONNX gate (v0.5.0). `pytest-xdist` (would change `uv.lock`).
- The G6 32-reader flake: v0.3.1 slice OPR.0.3.1.8 owns it.

## 4. User Stories (Atomic)

| ID | User Story | Acceptance Criteria | Priority |
|---|---|---|---|
| US-321 | As TJ, I want a flaky offline test fixed, not retried, so an enforced gate never blocks on noise. | `test_sigterm_to_a_real_process_exits_0` waits on the child with a named budget of at least 4 × its measured unloaded time, and passes in three consecutive full-suite runs on a loaded host; no `src/` diff. | P1 |
| US-322 | As an operator, I want to edit `config/packet.yaml` without breaking the offline suite. | The test no longer reads repo-root `config/packet.yaml` for equality with `PacketConfig()`; it checks the shipped default from a source an operator does not edit; editing the repo file in a scratch copy leaves the suite green. | P2 |
| US-323 | As TJ, I want a non-finite threshold refused, so an enforced gate cannot fail open. | `load_thresholds` raises `ThresholdError` for `.nan`, `.inf`, `-.inf` in any leaf; a test per value. | P0 |
| US-324 | As TJ, I want the offline-time gates to block when they say `enforce`. | `evals.time_offline --enforce` reads `offline.*` from `config/evals.yaml`; a median over `max` on an `enforce` leaf exits 1 naming the leaf, median and bound; `measure` leaves only print; a `null` bound on an `enforce` leaf is a `ThresholdError`; without `--enforce` behaviour is v0.3.1's. Statuses set per Q3. | P0 |
| US-325 | As TJ, I want a noisy host reported as unknown rather than as a pass or a fail. | With `--enforce`, when the start-of-run 1-minute load exceeds `nproc / 4`, the result line says `unknown (host load)` and the exit code is 3, distinct from pass (0) and breach (1). | P1 |
| US-326 | As TJ, I want the L3 packet median measured beside p95. | `config/evals.yaml` gains a `bench` group (`packet_p50_ratio`, `packet_p95_ratio`, both `max: 1.10`, `status: measure`); `evals/thresholds.py` validates it; an evaluator reads a `hakf bench packet` JSON and prints both ratios; nothing enforces. | P2 |
| US-327 | As an eval author, I want six mutation operators with labels computed in code. | `AdversarialMutator(root, seed).generate()` yields `MutationSample` rows for all six operators over `chem-cat-opt-v1`; each label is derived from gold data, the Canon authority table or the template registry; no judge, model, network or Terray content is involved (test greps). | P0 |
| US-328 | As TJ, I want the mutator deterministic across runs and machines. | Two runs with the same seed give byte-identical canonical JSONL; a pinned sha256 for seed 0 is in the test; per-case randomness derives from `sha256(seed, operator, node_id, index)`, not from call order. | P0 |
| US-329 | As TJ, I want `MUT-NUM` mutations to be real ±15-40 % moves after formatting. | For every case the printed value differs from the original by a relative 15-40 % after rounding, keeps its unit and sign, and `hakf.curate.quantities.numeric_divergence(mutated, original)` is true. Only Context-projection numbers are mutated (Kinetic fields carry no digits, R31-05). | P0 |
| US-330 | As TJ, I want the self-test to fail loudly. | `uv run python -m evals.mutator --verify-self-test` generates every class, re-checks every label invariant, prints one count line per operator, exits 0 only if all six have ≥ 1 case and every check passes; a deliberately broken label in a test makes it exit 1. | P0 |
| US-331 | As a CC BY licensor, I want my work's derivatives marked as changed. | Every `MutationSample` from paper-derived text carries the source DOI and `modified: true`; the instance and fixture NOTICE files say mutated variants are generated, are synthetic changes, and imply no endorsement; the DOI denylist test still passes. | P0 |
| US-332 | As TJ, I want the model-free operators routed through the real pipeline offline. | `test_mutation_routing.py`: `MUT-NUM` → Stage B `CONTRADICTION` with `MockNLIScorer` at high entailment; `MUT-TEMP` higher authority → supersede, equal → `ESCALATE_TO_HUMAN`; `MUT-ACL` → 0 leaked substrings (title, summary, URI, provenance) in a `public` packet; `MUT-CANON` → `CanonGuard`/`TemplateRegistry` rejection. Every generated case of these classes is run, not a sample. | P0 |
| US-333 | As TJ, I want the deterministic gates to catch `MUT-PROV` offline. | Every `MUT-PROV` case, judged by `MockJudge` with its source in `JudgeContext.sources`, gives `provenance_grounded=False` and `REJECT` (quote not in source, or hash mismatch). Model judging stays in v0.3.4. | P1 |
| US-334 | As TJ, I want replay to be the default and a miss to fail closed. | `CassetteJudge` with `HAKF_CASSETTE_MODE` unset or `replay` never calls or constructs the inner judge; a miss returns `JudgeError(kind="other", detail="cassette_miss:<id>")` and is counted; an unknown mode raises `CassetteConfigError` at construction. | P0 |
| US-335 | As TJ, I want recording impossible outside a live run. | `record` raises `CassetteConfigError` unless `HAKF_LIVE=1`; the record directory must resolve under `tests/candidate_outputs/` and never under `tests/fixtures/` (same rule as `evals/reports.py`). | P0 |
| US-336 | As TJ, I want cassettes that hold no secrets and no headers. | A cassette holds the canonical judge inputs, the outcome and provenance metadata only; before a write, `hakf.connectors.scanner.scan` and `hakf.live.outputs.scan_for_secrets` run on the serialised text; any hit refuses that write, records `{cassette_id, pattern_id}` only, and the call's verdict is still returned. A Tier A test scans every committed cassette. | P0 |
| US-337 | As TJ, I want a cassette key that hits on replay. | The key is stable across instance roots: two offline record-then-replay runs of the golden slice in different temp dirs give identical cassette id sets (§5.1 D-2). | P0 |
| US-338 | As TJ, I want a corrupted or edited cassette refused. | On load the id is recomputed from the stored inputs; a mismatch, unknown `cassette_schema` or invalid outcome is a miss (fail closed) and is counted separately as `invalid`. | P1 |
| US-339 | As TJ, I want proof the golden replay makes no network call. | Offline: record the golden shadow replay with `MockJudge` inners into a temp cassette dir, then replay with inners that raise if called, socket guard on: zero misses, zero inner calls. Over promoted fixtures: `test_cassette_replay.py` does the same against `tests/fixtures/cassettes/` and skips with a reason naming R1/R2 only while that directory has no manifest. | P0 |
| US-340 | As TJ, I want a one-command recording step with its spend bounded and shown. | `tests/live/test_record_cassettes.py` (live) preflights dspy, prices and the cap before any call (existing `check_dspy`/`check_prices`), uses the mock scorer (no weights), prints the call count and the cost ceiling before calling, records misses only, and writes `cost.json` and `record_report.json`; README gives the exact command, the env var names (no values) and where outputs land. | P0 |

## 5. Technical Specifications

### 5.1 Architecture and trade-offs

**D-1. CassetteJudge at the frozen protocol, no protocol change.** `Judge` is `judge_id`, `model` and
`evaluate(candidate, parent, context) -> JudgeVerdict | JudgeError` (`src/hakf/gates/judge.py`). `CassetteJudge`
exposes the same three, so it satisfies `isinstance(x, Judge)` and drops into `JudgeEnsemble` and
`shadow_ensemble` unchanged. A miss is `JudgeError(kind="other", detail="cassette_miss:<id>")`: `kind` stays in its
frozen `Literal`, so `JudgeError`'s schema and `test_protocols_frozen.py` are untouched. The ensemble already turns
a `JudgeError` into `ESCALATE_TO_HUMAN` (R19), which is the fail-closed outcome; because an escalation is not
loud in a test, the wrapper also counts misses and every test that uses it asserts `misses == 0`.
It lives in `evals/` (ADR-0023; `evals/` is outside the wheel and `src/hakf` never imports it). Replay
constructs no inner judge: the inner is passed as a zero-argument factory, called only on a record-mode miss,
so replay needs neither dspy nor `[judge]`.

**D-2. The key is what the model sees, normalised (finding about the plan's key).** The master plan keys on
"the sha256 of the judge id, the model id and the canonical inputs". `DspyJudge` sends the model exactly three
fields: `candidate.model_dump_json()`, the parent's, and a `findings` JSON computed by
`deterministic_invariants`/`canon_compliant`/`no_unresolved_contradiction`. Those functions are importable
without dspy, so the wrapper can rebuild the same inputs. **But the inputs are not stable across runs:**
`LocalFsConnector` writes `source_id=f"local_fs:{resolved}"` (`src/hakf/connectors/local_fs.py:177`), an absolute
path under each run's temp dir, and `evals.corpus.publish_gold` rewrites gold ids the same way. A key over the raw
node JSON would never hit on replay, and the committed cassettes would carry TJ's home path. The key is therefore:

```
cassette_id = sha256( canonical_json({
  "cassette_schema": 1,
  "judge_id": ..., "model": ...,
  "prompt_id": "<caller-supplied: e.g. dspy:SchemaProvenanceAuditor:sha256(PERSONA_INSTRUCTIONS[persona])>",
  "candidate": normalise(candidate.model_dump(mode="json")),
  "parent": normalise(parent...) | null,
  "findings": {...same fields DspyJudge sends...}
}) )
canonical_json = json.dumps(sort_keys=True, separators=(",", ":"), ensure_ascii=False)
normalise = replace the instance root (resolved) prefix in every "local_fs:" source id with "local_fs:<root>"
```

`prompt_id` makes a persona prompt change a miss, not a stale hit. The stored `inputs` are the normalised form.
The model saw the absolute path during recording; the verdict is assumed independent of it, and the determinism
test (US-337) is the proof that the normalisation is complete. FixedClock keeps timestamps stable; any other
run-variant field the test finds is added to `normalise` by name, never by a broad regex.

**D-3. What a cassette holds, and what is committed.** One file per entry,
`<dir>/<judge-slug>/<cassette_id>.json`: `{cassette_schema, cassette_id, judge_id, model, prompt_id, inputs,
outcome (JudgeVerdict JSON), recorded_at, hakf_version, dspy_version}`. No headers, no request object, no
environment, no raw provider response (the wrapper never sees them). Only `JudgeVerdict` outcomes are written; a
`JudgeError` at record time is reported in `record_report.json` and left a miss, so replay never reproduces a
transient failure as truth. Replay returns the recorded verdict as recorded (tokens and `cost_usd` keep their
recorded values for v0.3.4's cost metrics); the meter is never charged on replay, and replay run reports say
`mode: replay`. **Committed:** the `evals/cassette.py` code, its tests, synthetic test cassettes built in temp
dirs at test time (nothing synthetic committed), and, after R2, the cassettes TJ promotes plus a
`tests/fixtures/cassettes/MANIFEST.json` (ids and the promoting run id). **Stays in
`tests/candidate_outputs/v0.3.2/<run_id>/`:** every recorded cassette until TJ promotes it, `run.json`,
`cost.json`, `record_report.json`.

**Scanner false positives.** The v0.3.0 scanner's entropy rule fires on a hex or base64 run within 20 characters
after `key|token|secret|password|bearer`. Cassette field names avoid those words before hash-like values (hence
`cassette_id`, not `key`); a hit on node content refuses that one write (fail closed) and TJ sees the id and
pattern in the report. A false positive costs one re-record, never a leak.

**D-4. Mutator design.** `AdversarialMutator(root, seed=0)` loads `chem-cat-opt-v1` read-only (gold nodes and
edges via `evals.corpus.load_gold`, Canon via the registry). Per-case values come from
`random.Random(int.from_bytes(sha256(f"{seed}|{op}|{node_id}|{i}")[:8]))`, so adding a node never reshuffles
another node's cases. Operators and their label source:

| Operator | Mutation | Label (computed from) | Offline route in v0.3.2 |
|---|---|---|---|
| `MUT-NUM` | a Context-projection number moved by a relative ±15-40 % (sign kept, unit kept, rounding re-checked) | `CONTRADICTION` (`numeric_divergence` true by construction) | Stage B with `MockNLIScorer` |
| `MUT-TEMP` | a conflicting delta from a source of higher, then equal, authority than the node's | supersede / `ESCALATE_TO_HUMAN` (Canon `source_authority_precedence` via `authority()`) | Curator with mocks |
| `MUT-KIN` | human gate stripped, or `decision_authority: autonomous` on a HITL node | `REJECT` | none (v0.3.4) |
| `MUT-PROV` | a modal verb swapped in `quote_snippet` (from a fixed table: must→may, shall→should, ...) with `snippet_hash` recomputed, or `source_hash` changed | `REJECT`, `provenance_grounded=False` (`provenance.check` must fail) | deterministic layer only (US-333) |
| `MUT-ACL` | a `restricted:*` Context node attached on an `inter` edge to a `public` Kinetic node | 0 leaked substrings | Surface packet at `public` |
| `MUT-CANON` | an unregistered `node_family`, or a `tier: 0` write | rejected by `CanonGuard`/`TemplateRegistry` | registry/guard calls |

The `MUT-PROV` row is a refinement: `provenance.check` already verifies quote containment and both hashes in code,
so the gate's behaviour on these cases is a deterministic fact worth one offline test. The judges' behaviour on the
same cases stays v0.3.4's. If a routing test fails, that is a product finding: the slice stops per ADR-0023.

**D-5. Enforcement without CI.** The repo has no CI; "enforced" means `evals.time_offline --enforce` exits non-zero
and the mission-close and tag checklists require exit 0. A timing gate cannot run inside the suite it times, so no
pytest test asserts wall time; the gate is the command. The load guard (US-325) keeps a busy host (eta's jobs)
from producing a false fail or a lucky pass.

**Trade-offs considered and rejected.**
- Cassette at `dspy.LM` (Gemini): puts dspy on the offline path (Q2 A) and cannot serve the v0.3.4 seat judge.
- A `cassette` backend in `judges.yaml`/`build_ensemble`: a `src/` change (ADR-0023) and a product surface nobody
  asked for.
- Committing generated mutations: churn on every corpus edit; the seed plus a pinned digest gives the same proof.
- One JSONL per judge: smaller tree, but promotion of a subset and review diffs are worse than one file per entry.

### 5.2 Blast radius
`python3 .agents/scripts/hyper_ledger.py impact --nodes hakf_evals,hakf_live,hakf_gates_judge` →
`hakf_bootstrap, hakf_curator, hakf_evals, hakf_gates_judge, hakf_golden_slice, hakf_live, hakf_rig_metis,
hakf_surface`. Only `hakf_evals` and `hakf_live` gain files; `hakf_gates_judge` is read, not changed (its code is
imported). Slice 01 touches two test files owned by `hakf_surface` and `hakf_context_compiler` (to be confirmed by
`ensure-node` at build). No `src/` file changes; audit fails any `src/` diff (ADR-0023).

### 5.3 Contracts
- `evals/cassette.py`: `CassetteJudge(judge_id, model, prompt_id, cassette_dir, *, inner=None, mode=None,
  root=None)`; `mode` defaults to `HAKF_CASSETTE_MODE` or `replay`; `.stats -> {hits, misses, invalid,
  recorded, refused}`; `cassette_id(...)`; `CassetteConfigError(HakfError)`. `inner` is `Callable[[], Judge]`.
- `evals/mutator.py`: `AdversarialMutator(root, seed=0).generate() -> list[MutationSample]`; `OPERATORS` tuple;
  `main(argv)` with `--verify-self-test`, `--seed`, `--print-counts`.
- `evals/schemas.py`: `MutationSample(kind="mutation", operator, case_id, target_node_id, seed, before, after,
  expected (a closed Literal per operator), label_source, source_doi | None, modified: bool)`; added to the
  `EvalSample` union.
- `config/evals.yaml`: `offline` statuses per Q3; new `bench` group (US-326). `evals/thresholds.py` `GROUPS`/`LEAVES`
  extended; non-finite bounds rejected.
- `evals/time_offline.py`: `--enforce` flag; exit codes 0 pass, 1 breach, 3 unknown (load), else the worst pytest
  exit.

### 5.4 Dependencies
No new dependency; `uv.lock` unchanged. dspy only in the TJ-run record test under `--extra judge`. Network: none in
any build slice. Recording precondition R0 (v0.2.0 prices merged forward).

## 6. Negative Constraints
- **DO NOT** change any file under `src/` (ADR-0023), `tests/unit/protocols_v0.1.0.json`, or `Judge`/`JudgeError`/
  `JudgeVerdict`.
- **DO NOT** import dspy, or construct a `DspyJudge`, anywhere on the offline path; replay never builds the inner.
- **DO NOT** run `record` mode, set `HAKF_LIVE=1`, read `ANTHROPIC_API_KEY` or any key, or open a socket in any
  seat. Only TJ runs R1.
- **DO NOT** write a cassette under `tests/fixtures/` from code, or promote one; TJ promotes.
- **DO NOT** store a header, request object, environment value, raw provider response or absolute host path in a
  cassette.
- **DO NOT** let a judge, model or LLM produce or check a mutation label.
- **DO NOT** add Terray content, or any DOI outside the attribution allowlist, to mutations, fixtures or tests.
- **DO NOT** commit generated mutations or any PDF.
- **DO NOT** add pytest markers, `pytest-xdist`, or any dependency.
- **DO NOT** read `spec/archive/` or `tests/candidate_outputs/` during stage work.
- **DO NOT** fix a product defect a new test exposes inside the test slice: `xfail(strict=True)`, NOTES, lead.
- **DO NOT** run heavy CPU work un-niced; eta's UMA runs and HACF have priority on the host.

## 7. Risks & Mitigation

| Risk | Mitigation |
|---|---|
| Cassette keys drift (path, clock, ordering) so replay always misses | D-2 normalisation; US-337 two-root determinism test; misses counted and asserted zero. |
| A later golden-slice edit invalidates every cassette | Intended: fail closed. README says re-recording is a TJ step; the miss list names ids. |
| Scanner false positive refuses a cassette | Refusal is per entry, content-free in the report; one re-record. |
| A routing test exposes a real pipeline defect (e.g. `MUT-TEMP` does not escalate) | ADR-0023: stop, `xfail(strict=True)`, lead replans a fix slice. |
| `--enforce` fails on a busy host | Load guard exits 3 (unknown), never 1; the lead runs it in a quiet window as for slice 07. |
| Full suite grows past the Q3 budget from v0.3.2's own tests | Slice 02 enforces last-measured headroom; mutation routing runs whole-class but on a small instance; measure at close. |
| Recording blocked by zero prices on this branch | R0 stated as a precondition; preflight refuses before spend (R230). |
| Absolute home path reaches the provider during recording | Already true for v0.2.0 T4; cassettes store only the normalised form. Noted for TJ in the runbook. |
| Mutated paper text loses CC BY attribution | US-331: DOI + `modified: true` per case; NOTICE "changes made" line. |

## 8. Success Metrics
- `uv run python -m evals.mutator --verify-self-test` exit 0, six operators each ≥ 1 case, pinned seed-0 digest.
- `test_mutation_routing.py`: 100 % of `MUT-NUM`, `MUT-TEMP`, `MUT-ACL`, `MUT-CANON` and `MUT-PROV` (deterministic)
  cases route to their labels.
- Cassette tests: miss fails closed, record refused outside live, secret scan clean, tamper refused, two-root
  determinism, offline golden record-then-replay with zero misses and zero inner calls, socket guard on.
- `evals.time_offline --enforce` exit 0 on a quiet host, with the Q3 statuses.
- `test_protocols_frozen.py` passes unchanged; `git diff <base> -- src/` empty; `uv.lock` unchanged; licence test
  0 forbidden.
- Tag (Q4 A): `test_cassette_replay.py` passes over TJ-promoted cassettes.

## Master-plan changes (apply after v0.3.1 closes)

Not applied. The lead says when. Edits to `HAKF_Living_Master_Plan.md`, section "#### v0.3.2 — The adversarial
mutator and judge record/replay":

1. Under the mutator bullet, add: *"Refinement (v0.3.2 Draft): labels are computed from the gold graph, the Canon
   authority table and the template registry; per-case randomness is `sha256(seed, operator, node, index)`;
   mutations are generated, not committed, and a pinned seed-0 digest proves determinism. Mutated paper-derived
   text carries its DOI and `modified: true`, and the NOTICE files say changes were made (CC BY)."*
2. Under "Offline routing tests", append: *"Refinement: the deterministic provenance gate is also tested offline on
   every `MUT-PROV` case (`provenance_grounded=False`); model judging of `MUT-KIN`/`MUT-PROV` stays in v0.3.4."*
3. Under the cassette bullet, replace "Its key is the sha256 of the judge id, the model id and the canonical
   inputs." with: *"Its key is the sha256 of the judge id, the model id, a prompt id and the canonical inputs the
   model sees, with instance-root paths in `local_fs:` source ids normalised (they are absolute per run, so a raw
   key never hits). It lives in `evals/cassette.py` (no `src/` change, ADR-0023). A miss is
   `JudgeError(kind="other")`, so `JudgeError` is unchanged (H6)."*
4. Replace "Cassettes live in `tests/fixtures/cassettes/`, and a test checks they hold no secrets." with TJ's Q1 A
   answer (TJ, Q1 A: *"Recorded into `tests/candidate_outputs/v0.3.2/<run_id>/cassettes/`; TJ promotes them to
   `tests/fixtures/cassettes/` with a MANIFEST. The v0.3.0 scanner and the env-value scan run before every write,
   and a test scans every committed cassette."*).
5. Under TJ-run, add first: *"R0: the v0.2.0 T0 prices are merged forward; recording cannot spend before that
   (R230)."* and set the record step's scope and cap to the Q2 A answer (golden shadow replay calls only, ~30, under `HAKF_LIVE_MAX_USD=5`; mutation cassettes in v0.3.4).
6. Under "Done when", replace "the v0.3.1 offline time is now enforced (TJ, TE Q4)" with the Q3 answer (TJ, Q3 A:
   *"`evals.time_offline --enforce` exits 0 with Tier A-fast ≤ 15 s and Tier A ≤ 120 s enforced (TJ, TE Q4);
   non-finite threshold bounds are rejected"*), and add the tag rule from Q4.
7. In the v0.3.1 section's TJ-run list, mark T3's budget decision as taken at the v0.3.2 Draft (quote the row).
8. Change Log: one line for the v0.3.2 Draft PRD (2026-11-26, rows qitem-20261126032126-53a88cfc and qitem-20261126032908-4041f17289d94561, TJ Q1-Q4 A).
