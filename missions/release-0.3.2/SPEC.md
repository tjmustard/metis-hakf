---
id: OPR.0.3.2
mission: release-0.3.2
stage: wip
verified: "2026-11-26 against scaffold (hyper_scope mission create)"
created: "2026-11-26"
intent: "Build HAKF (Metis) v0.3.2, the second test/eval point release: a seeded, deterministic adversarial mutator with six ground-truth-labelled operators and a self-test over chem-cat-opt-v1, offline routing tests for the operators that need no model, a CassetteJudge record/replay wrapper at the frozen Judge protocol that replays by default and fails closed on a miss, and the first enforced offline-time gates, all buildable overnight with recording left to TJ."
depends_on: []
hacf_schema: 1
hacf_type: SuperPRD
hacf_status: compiled
node_id: null
lore_refs: [ADR-0009, ADR-0010, ADR-0012, ADR-0016, ADR-0020, ADR-0021, ADR-0022, ADR-0023, ADR-0025, ADR-0026, ADR-0027, ADR-0028]
hacf_source: {draft: spec/active/Draft_PRD.md}
---

# SuperPRD: HAKF (Metis) v0.3.2 — The adversarial mutator and judge record/replay

## Intent

v0.3.2 is the second test/eval point release (TJ, TE Q1). It ships **no new product behaviour** and **no
`src/` change** (R31-07), except TJ's one-time scoped exception: slice 07 fixes D32-0401 and D32-0402
in `src/hakf/curate/synth.py` and `src/hakf/cli.py` only (R32-30, R32-31). It adds a seeded, deterministic adversarial mutator with six operators whose labels
are computed in code from what HAKF actually does, offline routing tests for the operators that need no model,
a `CassetteJudge` record/replay wrapper at the frozen `Judge` protocol that replays by default and fails closed
on a miss or a tampered file, and the first enforced offline-time gate. Recording real judge calls is TJ's
live step (R1); every build slice is offline, keyless and niced.

- **Base:** the `release-0.3.1` mission-close commit. **Branch:** `feature/hakf-v0.3.2`, cut by the lead from
  that commit. Only the lead pushes. v0.2.0 and v0.3.0 are built but not tagged; their live worktrees
  (`~/PROJECTS/hakf-v0.2.0-live`, `~/PROJECTS/hakf-v0.3.0-live`) are never touched by any seat.
- **What this file is for:** the compiled mission SuperPRD for feature `hakf-v0.3.2`, built by spec-resolve
  (row `qitem-20261126034018-252fd99d`) from the architect's Draft PRD and the red team's report (copies at
  `~/.hacf/metis-hakf-hacf/drafts/release-0.3.2/`). Each slice's `SPEC.md` is its MiniPRD.

## 1. Introduction & Goals

### Problem
v0.3.1 gave HAKF a realistic second instance (`examples/chem-cat-opt-v1/`), the `evals/` skeleton, the Golden 8
and a measured offline baseline (Tier A 91.26 s median, Tier A-fast 3.31 s; `missions/release-0.3.1/NOTES.md`
"Slice 07 timing baseline"). Three gaps remain before the v0.3.3/v0.3.4 evals can mean anything:
1. **No labelled adversarial data.** Labels an LLM writes carry the noise the evals measure.
2. **Judge behaviour cannot be tested offline.** Every offline test uses `MockJudge`; nothing replays what the
   real judges said.
3. **The offline gates only measure.** TE Q4 is "measure, then enforce"; v0.3.2 is where they block.

### Solution overview (v0.3.2)
- **`evals/mutator.py` (`AdversarialMutator`)**: six operators, labels computed from the gold graph, the Canon
  authority table, the template registry or a named operator rule, and checked by `--verify-self-test`.
- **Offline routing tests** (`tests/integration/test_mutation_routing.py`): `MUT-NUM`, `MUT-TEMP`, `MUT-ACL`,
  `MUT-CANON` and the deterministic layer of `MUT-PROV` through the real pipeline with mocks.
- **`evals/cassette.py` (`CassetteJudge`)**: replay by default, fail closed, tamper-evident via a manifest of
  file digests, host-path and secret refusal before every write, prior-run reuse when recording.
- **Enforced offline-time gate**: `uv run python -m evals.time_gate` (§5.4) with exit codes that cannot be
  confused with pytest's, a breach-only load guard, and every number in `config/evals.yaml`.
- **Test hygiene** (test files only): the `test_surface` SIGTERM flake and the `test_context_packets.py:103` pin
  on the operator-editable `config/packet.yaml`.

### Audience
TJ (decides what enforces; records, reviews and promotes cassettes); the v0.3.3/v0.3.4 seats that consume the
mutations and cassettes; the build and audit seats.

## 2. Confidence Mandate

**Score: 9/10.** Every High finding has a decision derived from the code (§5.0), and TJ answered RT-3209 (§2.3).
Held back one point: per-operator case counts and the gate's headroom are only known once slices 03-05 run (R32-24).

### 2.1 TJ's decisions (binding)
- **Resume** (`qitem-20261126032019-8a34fdeee1ea56b6`): v0.3.2 is the adversarial mutator (6 operators,
  self-test) plus DSPy cassette record/replay; "Cassette RECORDING is TJ's live step (small spend). Build the
  offline parts, and send TJ the record step as a runbook with his other live steps." Host: one heavy job at a
  time; Metis CPU work niced.
- **v0.3.2 answers** (`qitem-20261126032908-4041f17289d94561`, TJ: "Q1 A, Q2 A, Q3 A, Q4 A"):
  - Q1 A: "record into tests/candidate_outputs/v0.3.2/<run_id>/cassettes/. TJ promotes the accepted ones to
    tests/fixtures/cassettes/ with a MANIFEST."
  - Q2 A: "golden shadow replay calls only (about 30) under HAKF_LIVE_MAX_USD=5. Mutation cassettes in v0.3.4."
  - Q3 A: "Tier A-fast <= 15 s and Tier A full <= 120 s both enforce. A busy host gives 'unknown' (a distinct
    exit code), never a fail."
  - Q4 A: "the tag waits for TJ's record and promote plus a seat-run offline replay pass. Tags go in order
    (v0.2.0, v0.3.0, v0.3.1 first)." Also: "Add the record step to TJ's live-step runbook with the v0.2.0 and
    v0.3.0 steps."
- **Earlier decisions that bind:** TE Q1-Q4 and OQ-TE1-3 (`qitem-20261125195609-c6adba7f9c277407`); dspy in
  `[judge]` (Q2 A), hypernetx in `[hnx]`, CPU-only (v0.2.0 Q2 A), `HAKF_LIVE_MAX_USD=5` (v0.2.0 Q6 A), offline
  CI default; H6 (`tests/unit/test_protocols_frozen.py` passes unchanged); **R31-07** (v0.3.1 resolve, the
  lead's binding rule: no slice in a test/eval point release changes `src/`; a failing new test stops the
  slice with `xfail(strict=True, reason="<defect id>")`, NOTES and the lead). ADR-0023 records R31-07 and is
  CANON (TJ approved it, 2026-11-26); R31-07 is the source (RT-3219).
- **Scoped exception to ADR-0023 / R31-07** (`qitem-20261126195134-c24c136be114e911`, after slice 04 found D32-0401 and slice 01 found
  D32-0402):
  - D32-0401: "Scoped exception in v0.3.2 (Recommended)": one replanned slice changes only
    `src/hakf/curate/synth.py` `_kinetic` (keep the section body, append or update the Owner/Authority lines)
    plus its unit tests; the 2 strict xfails become regression tests; fixed before the v0.3.2 tag.
  - D32-0402: "Yes, include it (Recommended)": the one-line `watch_slack` signal-handler fix
    (`src/hakf/cli.py:652`, a flag the poll loop sees) in the same slice, with its own test.
  - "The exception covers only those two src/ changes. ADR-0023 stays CANON otherwise." The curator
    provenance gap (R32-14) stays in v0.3.4. Slice 07 holds it (R32-30..R32-32).

### 2.2 Settled by the architect and kept
- No new pytest markers; recording is `live`, everything else is Tier A.
- `MutationRecord` (v0.3.1) is unchanged; mutation cases are a new `MutationSample` member of the `EvalSample`
  union.
- Mutated cases are generated, not committed; a pinned seed-0 digest proves determinism.

### 2.3 RT-3209: TJ's answer (stale cassettes after the tag)
**TJ: "RT-3209 C"** (asked on `qitem-20261126034918-4f873953e24f30bb`; answered via advisor-lead on
`qitem-20261126035055-f11439f0c8f21b2d`, ~04:10Z 11-26): "In ordinary runs, a stale cassette manifest skips with
'stale manifest: re-record (TJ R1)'. With HAKF_CASSETTE_STRICT=1, set by the mission-close and tag checklists, it
fails. While the manifest matches the inputs, a miss or a changed file always fails."

## 3. Scope

### In scope: overnight slices (execution order; one at a time)

| # | Slice | Node | Touches (no `src/`, except 07: R32-30) |
|---|---|---|---|
| 01 | `test-hygiene` | `hakf_surface` (+ `hakf_context_compiler`, `hakf_connectors` test files) | `tests/unit/test_surface.py`, `tests/unit/test_context_packets.py`, `tests/unit/test_scanner.py` (CPU-time bound) |
| 02 | `gates-enforce` | `hakf_evals` | `evals/thresholds.py`, `evals/time_offline.py`, `evals/time_gate.py`, `config/evals.yaml`, `tests/unit/test_tier_map.py`, `tests/unit/test_time_gate.py`, `tests/unit/test_evals_skeleton.py`, README "Test tiers" |
| 03 | `mutator` | `hakf_evals` | `evals/mutator.py`, `evals/schemas.py`, `examples/chem-cat-opt-v1/NOTICE`, `evals/fixtures/chem_cat_opt_v1/NOTICE`, `tests/unit/test_mutator.py` |
| 04 | `mutation-routing` | `hakf_evals` | `tests/integration/test_mutation_routing.py` |
| 05 | `cassette-judge` | `hakf_evals` | `evals/cassette.py`, `tests/conftest.py` (env unset only), `tests/unit/test_cassette.py`, `tests/integration/test_cassette_golden_offline.py` |
| 06 | `cassette-record-and-runbook` | `hakf_live` | `tests/live/test_record_cassettes.py`, `tests/live/conftest.py`, `tests/integration/test_cassette_replay.py`, `tests/fixtures/cassettes/README.md`, README "Judge cassettes" |
| 07 | `kinetic-body-and-watch-stop` | `hakf_curator` (+ `hakf_surface`) | `src/hakf/curate/synth.py` (`_kinetic` only), `src/hakf/cli.py` (`watch_slack` and `_WatchStop` only), `tests/unit/test_curator.py`, `tests/unit/test_surface.py`, `tests/integration/test_mutation_routing.py` (remove the xfail marker and the dead guard; add the 7-node check), `missions/release-0.3.2/NOTES.md` |

Offline test command per slice (every one: no network, no keys, niced): stated in each slice's Intent; the
oracle of every slice is `nice -n 10 env UV_OFFLINE=1 uv run --frozen pytest -q`, `ruff check`,
`ruff format --check`.

### TJ-run steps (no seat runs or promotes these)
- **R0 (precondition, the lead's release order):** v0.2.0's T0 prices are merged forward onto
  `feature/hakf-v0.3.2` (after the v0.2.0 tag, R337). Until then `config/prices.yaml` holds zeros and
  `DspyJudge` refuses before spend (R230): no recording is possible before R0. The mission close does not
  wait on R0.
- **R1: record.** `HAKF_LIVE=1 HAKF_CASSETTE_MODE=record uv run --extra judge pytest
  tests/live/test_record_cassettes.py`, key from TJ's environment only, under `HAKF_LIVE_MAX_USD` (5, per run).
  A re-run after a cap hit or a provider error sets `HAKF_CASSETTE_PRIOR_RUN=<run_id>` so the earlier run's
  valid cassettes count as hits and are copied forward (R32-02). Outputs:
  `tests/candidate_outputs/v0.3.2/<run_id>/{cassettes/,run.json,cost.json,record_report.json}`.
- **R2: review and promote.** TJ reads the cassettes (inputs and verdicts), copies the accepted ones into
  `tests/fixtures/cassettes/`, runs `uv run python -m evals.cassette manifest tests/fixtures/cassettes --run-id
  <run_id>` (writes `MANIFEST.json` only), and commits or tells the lead to. A rejected cassette is re-recorded
  (R1 with the prior run) before the tag.
- The runbook for R0-R2 is slice 06's README section; the lead routes it to TJ via advisor-lead@kernel with the
  v0.2.0 and v0.3.0 live steps (TJ, Q4 A).

### What gates the v0.3.2 tag (TJ, Q4 A)
- Tags in order: v0.2.0, v0.3.0 and v0.3.1 first. Chain: v0.2.0 tag → R0 merge-forward → R1 → R2 →
  seat-run replay → v0.3.2 tag.
- **Mission close:** slices 01-07 audited PASS; `uv run python -m evals.mutator --verify-self-test` exit 0;
  the routing tests pass; cassette miss, tamper, host-path, secret and determinism tests pass;
  `uv run python -m evals.time_gate` exit **0** (unknown, exit 11, never satisfies close); `test_protocols_frozen.py`
  unchanged and passing; licence test 0 forbidden; the R32-33 own-commit check lists nothing under `uv.lock` and exactly
  `src/hakf/cli.py` and `src/hakf/curate/synth.py` under `src/`, inside `_kinetic`, `watch_slack` and `_WatchStop` (slice 07
  scope check, R32-30..R32-32); `test_mutation_routing.py` has no xfail; `FULL_CALLS_DIGEST` and
  `FULL_IDS_DIGEST` unchanged.
- **Tag:** R1 and R2 done; `HAKF_CASSETTE_STRICT=1 uv run --frozen pytest tests/integration/test_cassette_replay.py`
  **passes, not skips**, over the promoted cassettes with the socket guard on: zero misses, zero invalid; and
  `evals.time_gate` exit 0.

### Out of scope (v0.3.2), each in a named version
- Judging `MUT-KIN`/`MUT-PROV` with model judges and recording their cassettes → v0.3.4.
- Scoring Stage B on the mutations (recall, ECE) → v0.3.3.
- The seat/external judge adapter, and extending the cassette key to the context it reads (R32-07) → v0.3.4.
- A `cassette` backend in `judges.yaml`/`build_ensemble` or any `src/` path (R31-07) → a later product decision.
- The packet p50 `bench` group (Draft US-326) → removed from v0.3.2 (R32-25); it stays a follow-up for TJ.
- Any GPU/ONNX gate (v0.5.0); `pytest-xdist` (changes `uv.lock`).
- The G6 32-reader flake: v0.3.1 slice OPR.0.3.1.8 owns it.

## 4. User Stories (Atomic)

The Draft's US-321..US-340, amended by §5.0. US-326 is removed (R32-25). Changed text is marked.

| ID | User Story | Acceptance Criteria (as compiled) | Slice |
|---|---|---|---|
| US-321 | Flaky offline test fixed, not retried. | **(R32-26)** NOTES record the observed failure mode first; the readiness read is bounded (reader thread or `select`, named budget) and fails with a message on a hang; `communicate` keeps a named budget ≥ 4 × the measured unloaded time; `returncode == 0` unchanged; three consecutive green full-suite runs on a loaded host; no `src/` diff. | 01 |
| US-322 | Edit `config/packet.yaml` without breaking the suite. | **(R32-27)** `PacketConfig()`'s fields equal the named module constants (e.g. `hakf.core.context.DEFAULT_MIN_BUDGET`); repo-root `config/packet.yaml` is checked only for validity (it loads); editing it in a scratch copy leaves the suite green. | 01 |
| US-323 | Non-finite threshold refused. | **(R32-23)** `load_thresholds` raises `ThresholdError` for `.nan`, `.inf`, `-.inf` and `1.0e+999` in any leaf (check in `Leaf._one_bound`); `offline` leaves also reject `max ≤ 0` and any `min`. A test per value. | 02 |
| US-324 | Offline-time gates block when they say `enforce`. | **(R32-20, R32-22)** `evals.time_gate` reads `offline.*`; compares the **wall** median of ≥ 3 runs; breach on an `enforce` leaf exits 10 naming leaf, median, bound; `measure` leaves print only; a `null` bound on an `enforce` leaf is a `ThresholdError`; any non-zero pytest exit wins and is printed `pytest_exit=N`. Statuses per Q3 A. `evals.time_offline` keeps v0.3.1's behaviour. | 02 |
| US-325 | Noisy host reported as unknown. | **(R32-21)** A breach while the worst sampled `load1 / nproc` (start and end of each run) exceeds `offline.busy_load1_per_cpu.max` prints `unknown (host load)` and exits 11; under the bound is a pass whatever the load; an `enforce` leaf not measured (e.g. `--fast-only`) is unknown with its name. | 02 |
| US-327 | Six operators, labels computed in code. | As Draft, with label sources per §5.3 (R32-11, R32-12, R32-15). | 03 |
| US-328 | Deterministic across runs and machines. | As Draft, plus **(R32-16)** the pinned digest is stored with the gold content hash and the failure says which changed; only `random()`/`randrange`; floats serialised with `repr`. | 03 |
| US-329 | `MUT-NUM` moves are real ±15-40 %. | As Draft, plus **(R32-13)** only quantities with a dimension; a candidate within `rel_tol` of any same-dimension quantity in the original is rejected; the compared claim unit is the sentence holding the number; per-node counts printed. | 03 |
| US-330 | Self-test fails loudly. | As Draft (six operators each ≥ 1 case; a broken label exits 1); also checks `MUT-KIN` field edits (R32-15) and ≥ 1 case per `MUT-PROV` and `MUT-CANON` sub-variant. | 03 |
| US-331 | CC BY derivatives marked as changed. | As Draft. | 03 |
| US-332 | Model-free operators routed offline. | **(R32-11, R32-12, R32-18)** `MUT-NUM` → `CONTRADICTION`; `MUT-TEMP` higher (ratified `decision_record`) → supersede, equal (`doc`) → `ESCALATE_TO_HUMAN`; `MUT-ACL` → 0 leaked substrings in a `public` packet, every public Kinetic node; `MUT-CANON` `family` → `enum_errors` non-empty, `tier0_node` → `human` where its tier-1 control routes `hotl_auto` (template HOTL in the copy), and the HOTL approve path raises `NeedsHuman`, `canon_write` → `CanonViolation`. Every generated case is run. | 04 |
| US-333 | Deterministic gate catches `MUT-PROV`. | As Draft, plus **(R32-14)** the same mutation with the source absent from `JudgeContext.sources` asserts `provenance_grounded=True` (a documented gap), and NOTES say whether the curator path supplies sources. | 04 |
| US-334 | Replay default, miss fails closed. | As Draft, plus **(R32-08)** empty-string mode is a `CassetteConfigError`; mode read once at construction. | 05 |
| US-335 | Recording impossible outside a live run. | As Draft, plus **(R32-04)** `root` is required in record mode. | 05 |
| US-336 | No secrets, no headers. | **(R32-03, R32-05)** staging write outside the repo (0700), `scanner.scan` on the text, `scan_for_secrets` on the staging dir with the instance HMAC key value added, then `os.replace`; a hit refuses that write, records `{cassette_id, pattern_id}`, the verdict is still returned. The offline golden record asserts **zero** hits. A Tier A test scans every committed cassette. | 05 |
| US-337 | Key that hits on replay. | As Draft (two-root determinism), plus **(R32-06)** a fake-dspy test proves the key inputs equal what `DspyJudge` sends, and `prompt_id` is derived, not passed. | 05 |
| US-338 | Corrupted or edited cassette refused. | **(R32-01)** file name == stored `cassette_id` == recomputed id; `outcome.judge_id/model` == the wrapper's; unknown schema or invalid outcome; and, over a directory with a `MANIFEST.json`, each file's sha256 matches the manifest. Any failure is a miss counted `invalid`. | 05 |
| US-339 | Golden replay makes no network call. | As Draft; over promoted fixtures a stale manifest skips, and fails under `HAKF_CASSETTE_STRICT=1` (TJ, RT-3209 C). | 05, 06 |
| US-340 | One-command recording, spend bounded and shown. | As Draft, plus **(R32-02, R32-08)** prior-run reuse, `cost.json` with this run's and the chain's cumulative spend, cap stated per run; the test fails unless `mode == "record"`, `recorded + hits == calls`, `misses == 0` and no error in `record_report.json`. | 06 |

## 5. Technical Specifications

### 5.0 Trade-off log (resolve; every red-team finding)
"Accept" means the red team's recommendation is adopted as written in its report (copy at
`~/.hacf/metis-hakf-hacf/drafts/release-0.3.2/RedTeam_Report.md`), refined by the text here. `R32-NN` ↔ `RT-32NN`.
Slices cite R-ids.

| R | Finding (sev) | Decision |
|---|---|---|
| R32-01 | RT-3201 (High) tamper check covers inputs, not the outcome | Accept. `MANIFEST.json` = `{manifest_schema: 1, promoting_run_id, record_git_sha, golden_inputs_digest, files: {<relpath>: sha256}}`, written only by TJ's `python -m evals.cassette manifest <dir> --run-id <id>` at R2 (a seat runs it only on `tmp_path`). Replay over a dir with a manifest verifies every file's sha256 (mismatch, missing or extra file → `invalid`). Every load also requires file name == stored `cassette_id` == recomputed id and `outcome.judge_id`/`model` == the wrapper's. Threat model (README): accidental edits and unreviewed commits; not a hostile writer (an HMAC key would have to live in the repo or every seat's env). The manifest diff is what TJ reviews in the commit |
| R32-02 | RT-3202 (High) re-run cannot reuse; cap is per run | Accept. `HAKF_CASSETTE_PRIOR_RUN=<run_id>` names one earlier run under `tests/candidate_outputs/v0.3.2/`; its cassettes that pass every R32-01 load check are copied forward and count as hits (no spend). The cap stays per run (the product meter, no `src/` change); `cost.json` has `run_usd` and `chain_usd` (this run plus the prior run's `chain_usd`), and the record test prints both and the per-run ceiling before the first call. Runbook says the cap is per run |
| R32-03 | RT-3203 (High) scanner false positives are deterministic | Accept. Slice 05's offline golden record runs the exact pre-write scan on the exact bytes and asserts zero hits; a hit is a finding for the lead before R1, not a re-record. Cassette field names avoid `key|token|secret|password|passwd|bearer` before any hash-like value; the test also checks the outcome's `input_tokens`/`output_tokens` against the 20-character window. D-3's and the Risk table's "one re-record" become "caught offline in slice 05" |
| R32-04 | RT-3204 (High) host paths beyond `local_fs:` | Accept as written: `root` required in record mode; after `normalise`, a serialised cassette containing `str(root)`, `str(REPO)`, `str(Path.home())`, `tempfile.gettempdir()` or matching `/(home|Users)/[^/"]+/` or `pytest-of-` is refused (`refused`, reason `host_path`); the Tier A committed-cassette test applies the same check. Normalising stays by name; refusal is broad |
| R32-05 | RT-3205 (Med) env scan works on directories | Accept as written (private staging dir via `tempfile.mkdtemp`, 0700, outside the repo; `os.replace`; instance HMAC key value from `<root>/queue/state/instance_hmac.key` added to the scanned values when present; README says on a keyless seat the committed-cassette test relies on the pattern scanner and R32-04) |
| R32-06 | RT-3206 (Med) `prompt_id` is freehand | Accept (a) fake-dspy kwargs test via `hakf.gates.judge_dspy._import_dspy`, (b) `prompt_id = dspy_prompt_id(persona)` in `evals/cassette.py` from `PERSONA_INSTRUCTIONS[persona]`, the signature's field names and descriptions, `JUDGE_PROVIDER_PREFIX` and `max_tokens`, (c) `dspy_version` recorded; a dspy upgrade is a re-record decision (README) |
| R32-07 | RT-3207 (Med) "any Judge" vs a DspyJudge-shaped key | Scope v0.3.2's key to DspyJudge-shaped judges (candidate, parent, findings). Written into README and the plan: v0.3.4 must extend the key (normalised source ids with sha256, triage route labels) before the seat judge records. No speculative context digest now |
| R32-08 | RT-3208 (Med) mode handling | Accept as written (every test passes `mode=`; `tests/conftest.py` unsets `HAKF_CASSETTE_MODE` and `HAKF_CASSETTE_PRIOR_RUN` for offline runs; empty string → `CassetteConfigError`; read once at construction; record-test completeness assertions) |
| R32-09 | RT-3209 (Med) stale manifest after the tag | **TJ: C** (§2.3): skip when stale, fail under `HAKF_CASSETTE_STRICT=1`. Also accepted now: (a) a rejected cassette at R2 is re-recorded before the tag; (b) the manifest binds `record_git_sha` and `golden_inputs_digest` (sha256 over the canonical normalised key inputs of every golden call, computed offline with `MockJudge` inners) |
| R32-10 | RT-3210 (Low) small contracts | Accept: `judge_slug(judge_id) = re.sub("[^a-z0-9]+", "-", judge_id.lower()).strip("-") + "-" + sha256(judge_id)[:8]` (no collisions by construction); `os.replace`; `stats` has `refused_host_path` and `refused_secret` |
| R32-11 | RT-3211 (High) `MUT-CANON` `tier: 0` has no rejecting path | **Test-side label that matches what HAKF does; no `src/` change, no TJ question.** Sending a tier-0 node to a human is the designed behaviour (Canon changes are human-only), not a defect. Three sub-variants: `family` (unregistered `node_family`) → `TemplateRegistry.validate(node).enum_errors` non-empty, label `rejected`; `tier0_node` → with the template driven to HOTL in the `tmp_path` copy (as G7 does) and a unanimous `CONFIDENT_ACCEPT` from `MockJudge`, a tier-1 control of the same node routes `hotl_auto` while the tier-0 case routes `human` (`curator.py:429`), and the HOTL approve path raises `NeedsHuman("...touches the Canon (tier 0)")` (`approve.py:441`), label `human_route` (the tier check runs only on the HOTL path, so without the control the test could not tell tier 0 from an ordinary HITL route); `canon_write` → `CanonGuard.write_canon` with no confirmer raises `CanonViolation`, label `rejected`. The plan bullet is corrected (MP-06) |
| R32-12 | RT-3212 (High) `MUT-TEMP` "higher" needs a ratified decision record | Accept. Higher: the delta is written under `sources/decisions/` in the `tmp_path` instance copy and ratified there with `ratify_source` and an injected confirmer (as `tests/integration/conftest.py:75` and G4 do; the checked-in `ratifications.jsonl` is never written) → supersede. Equal: `sources/policy/` (`doc`) → `ESCALATE_TO_HUMAN`. The label is computed with `route_contradiction`'s own rule (prior = the provenance whose quote shares most tokens). Each case names its contradiction mechanism (`negation` or `numeric`) so Stage B labels it `CONTRADICTION` under `MockNLIScorer`. Nodes with no higher source type are skipped and counted. `expected` reads "route given CONTRADICTION" in `label_source` |
| R32-13 | RT-3213 (Med) `MUT-NUM` candidates | Accept as written (US-329) |
| R32-14 | RT-3214 (Med) `MUT-PROV` absent source | Accept as written (US-333); ≥ 1 case per sub-variant (`modal_swap`, `source_hash`); the one paper modal quote is marked per US-331. If the curator path omits sources, that is a finding for the lead in slice 04 NOTES, not a fix |
| R32-15 | RT-3215 (Med) `MUT-KIN` label source | Accept as written: `label_source: "operator-rule"`; HITL read from the template ledger; "human gate stripped" = exact field edits listed in the slice; self-test checks those edits |
| R32-16 | RT-3216 (Low) digest stability | Accept as written |
| R32-17 | RT-3217 (Low) `MutationSample` types | Accept: `before`/`after: dict[str, Any]`, shape per operator: `{"nodes": [Node JSON], "edges": [Hyperedge JSON]}` (only the changed objects); `expected` validated by a `model_validator` keyed on `operator` against a closed table (§5.3); `source_doi: str | None` is the single DOI of the mutated node's paper provenance; more than one paper provenance raises in the mutator (stated, not silently picked). Note for v0.3.4: DOI and `modified: true` carry into mutation cassettes and their MANIFEST |
| R32-18 | RT-3218 (Low) `MUT-ACL` | Accept: one case per public Kinetic node (count printed); the authored `inter` edge must pass `Hyperedge` and registry validation (asserted); it generalises G8b (one fixed edge) to every public Kinetic node |
| R32-19 | RT-3219 (Low) protocol details, citations | Accept: `judge_id`/`model` set as instance attributes in `__init__`; `isinstance(cj, Judge)` tested; R31-07 cited (§2.1) |
| R32-20 | RT-3220 (High) exit codes collide with pytest's | Accept. Precedence: any non-zero pytest exit in any run → that code, printed `pytest_exit=N`, timing not judged; else breach **10**, unknown **11**, pass **0**; argparse usage errors stay 2 before any run; a `ThresholdError` exits **12**. Constants in `evals/time_gate.py`, quoted in README; a test pins them |
| R32-21 | RT-3221 (High) load guard is an escape hatch, number in code | Accept all three: (1) guard applies only to a breach; (2) `load1` sampled at start and end of each run, worst used; (3) the threshold is `offline.busy_load1_per_cpu: {max: 0.75, status: enforce}` in `config/evals.yaml` (0.75 × 20 cores = 15, above v0.3.1's "held-quiet" start of 10.77 and below the 24.31 seen under an eta job); the leaf must be `enforce` with a finite `max` or the gate exits 12. Unknown never satisfies mission close or the tag |
| R32-22 | RT-3222 (Med) what is compared | Accept as written (wall median; `--runs ≥ 3`; unmeasured enforce leaf → unknown with its name) |
| R32-23 | RT-3223 (Med) non-finite and nonsensical bounds | Accept as written (US-323) |
| R32-24 | RT-3224 (Med) headroom spent after enforcing | Accept. Each audit of slices 03-06 runs `nice -n 10 uv run python -m evals.time_gate` and records the medians and the delta from slice 02's run in NOTES (an 11 is recorded as unknown with load, never as a pass). Slices 04 and 05 state per-file budgets (04: ≤ 20 s; 05: ≤ 15 s, wall, measured alone) and measure one golden-slice run before writing the whole-class loop |
| R32-25 | RT-3225 (Low) `bench` group has no source | **Removed from v0.3.2** (US-326 dropped). Its only source is the follow-up "FOR TJ ... consider adding a p50 ratio" (`~/.hacf/metis-hakf-hacf/followups.md`), a suggestion TJ has not taken, and adding a group makes it mandatory in every `config/evals.yaml`. It stays a follow-up for TJ |
| R32-26 | RT-3226 (Med) root-cause the SIGTERM flake | Accept as written (US-321) |
| R32-27 | RT-3227 (Med) avoid a tautology | Accept as written (US-322) |
| R32-28 | RT-3228 (Low) live conftest | Accept: `CANDIDATES` (v0.2.0) stays the default for T3/T4; the record test gets its own `v0.3.2` fixture; chain in §3 |
| R32-29 | Resolve finding (not in the red team): `evals/time_offline.py` is pinned stdlib-only by `tests/unit/test_tier_map.py` (an `ast.walk` over **every** import, R31-17), but `--enforce` must read `config/evals.yaml` through `evals.thresholds` (pydantic, PyYAML) | The enforcing entry point is a new `evals/time_gate.py` (`uv run python -m evals.time_gate [--fast-only] [--runs N]`), which imports `evals.thresholds` and calls `evals.time_offline`'s measurement functions. `time_offline.py` stays stdlib-only and gains only a structured per-run result with start/end `load1`. The Draft's "`evals.time_offline --enforce`" reads `evals.time_gate` everywhere; TJ's Q3 A is unchanged in substance |
| R32-30 | Replan (TJ, `qitem-20261126195134-c24c136be114e911`): D32-0401, found by slice 04: `synth.py` `_kinetic` overwrites the Kinetic Projection with the Owner/Authority lines, dropping the procedure body and the superseding claim (2 strict xfails; 5 more nodes' section rewritten) | **TJ's one-time scoped exception to ADR-0023 / R31-07**, quoted: "Scoped exception in v0.3.2 (Recommended)"; "The exception covers only those two src/ changes. ADR-0023 stays CANON otherwise." New slice 07 (`OPR.0.3.2.7`), which depends on `OPR.0.3.2.6`, not `.4`: the build loop is serial and slice 06 was in flight. It shares no files with 06, so the order costs nothing. `_kinetic` keeps the body: an empty or whitespace-only body gets the two lines; the first existing labelled line is updated in place; a labelled line that `_replace` removed is restored; a line is appended only when the source states a new value. The 2 xfails become plain regression tests; the 7 nodes' v2 sections are asserted. hacf_touches: `src/hakf/curate/synth.py`, `src/hakf/cli.py`, `tests/unit/test_curator.py`, `tests/unit/test_surface.py`, `tests/integration/test_mutation_routing.py` (marker and dead guard removed, assertions kept; the slice 04 spec is not changed), `missions/release-0.3.2/NOTES.md`. The release notes (scribe, mission close) quote the exception. Lore: a PROPOSED decision node records the exception against ADR-0023, which is not edited |
| R32-31 | Replan (TJ, same row): D32-0402, found by slice 01 (`qitem-20261126133333-ccd13c19`, confirmed by its audit `qitem-20261126133757-acb52894`): the `watch_slack` SIGINT/SIGTERM handler calls `threading.Event.set`, which can block on the Event's lock held by the same thread in `stop.wait()` (`slack.py:798`) | TJ, quoted: "Yes, include it (Recommended)". In slice 07: The handler sets a plain `requested` attribute on `_WatchStop`, a `cli.py`-private `threading.Event` subclass whose `wait` and `is_set` also read it. The stop lands within one `WATCH_POLL_S`. It is a small class rather than TJ's "one line" because `slack.py` is outside the exception and its loop reads only the stop object; NOTES and the release notes say so. The test records the stop instance and patches its `set` to raise, so it fails for the right reason on the old code and has no race window. The delivered-signal tests stay |
| R32-32 | Slice 07 light red team (RT-0701..RT-0709; copy at `~/.hacf/metis-hakf-hacf/drafts/release-0.3.2/slice07/RedTeam_Report.md`) | All nine are **accepted** and written into slice 07. **RT-0701 (High):** if the matched v1 body had an Owner or Authority line that `_replace` removed, it is restored with the current value; req 4(e) pins this with no labelled line in the source. **RT-0702 (High), decided:** the digests must **not** move. Resolve prototyped the req 2 rule in a scratch clone at `c783842` and reverted it; the repo was not touched. `test_cassette_golden_offline.py` passed (6 passed, 1 skipped) with `FULL_CALLS_DIGEST` and `FULL_IDS_DIGEST` unchanged. The 2 xfails XPASSed, and Golden 8, the golden slice, the curator and the packet tests passed. So no move is planned. A builder who sees either digest move stops and hands back; it never edits them. The lead tells TJ before R1. Both cassette test files are in the slice command. **RT-0703:** `<base>` is the slice's `executing - Start <sha>`. Proof adds a hunk check: every `src/` change lies inside `_kinetic`, `watch_slack` or `_WatchStop` by `ast` line range. No new synth helper is allowed. **RT-0704:** test 9(a) records the stop instance via a `cli.SlackWatcher` wrapper and shadows its `set`, with `WATCH_POLL_S` small. **RT-0705:** the two supersede nodes' expected bodies are test literals, not computed with synth helpers. **RT-0706:** a single `\n` separator, the first matching line only, and empty means missing or whitespace-only. **RT-0707:** the subclass is explained in NOTES and the release notes, and §2.1 now says ADR-0023 is CANON. **RT-0708:** there is one marker covering 2 cases, and the dead `CLAIM_LOST` guard is dropped as a strengthening. **RT-0709:** NOTES.md is added to the §3 row |
| R32-33 | Replan (lead row `qitem-20261127213229-e076a5ed`, RT-1406 from the v0.3.0 slice 14 light red team): released versions arrive on this branch **by merge**: `4cd0e80` (v0.3.1 carrying the v0.2.0 forward merge), `478a115` (the v0.3.1 close-out), `7d8c764` (v0.3.1 carrying the v0.3.0 release `a05e5db`, with OPR.0.3.0.14's `purge.py` fix) and `6d96dc3` (v0.3.1's R31-35, mission text only) and `a15bd13` (the v0.3.1 close-out `d68909a`, ledger only) and `48aedf6` (`main` carrying the v0.3.1 release `d8c385e`). So a plain `git diff d8ae0d6 -- src/ uv.lock` also shows `src/hakf/store/purge.py`, `src/hakf/__init__.py` and `uv.lock`, none of which a v0.3.2 slice wrote | The mission-close `src/` and `uv.lock` gates (§3, §7; R31-07, ADR-0023, and TJ's scoped exception R32-30, R32-31) cover **this mission's own slice commits**. The six named forward merges are outside them, and ADR-0023 and ADR-0028 are unchanged. `<base>` is `d8ae0d6`, the v0.3.1 mission close. The **own-commit check** passes only when all three steps hold, with `B=d8ae0d6` and `P="src/ uv.lock"`: (1) `git log --first-parent --merges --format=%h $B..HEAD` lists exactly `48aedf6 a15bd13 6d96dc3 7d8c764 478a115 4cd0e80`. Any later merge into this branch (of a `feature/hakf-v0.3.1` tip or of `main`) must be appended to this list in the same commit, or in the next, before the check is run; (2) `git show --cc --format= <m> -- $P` prints nothing for each of them (no hand-made change inside a merge); (3) `git log --first-parent --no-merges --name-only --format= $B..HEAD -- $P | sort -u` lists exactly `src/hakf/cli.py` and `src/hakf/curate/synth.py` (slice 07, `2b3c967`), nothing under `uv.lock`. Slice 07's hunk check (inside `_kinetic`, `watch_slack`, `_WatchStop`) applies to those own commits. Audited slice specs keep their wording (finished, not edited); this row governs how they are read. The v0.3.2 release commit (the version bump, as for every earlier release) is outside this rule: its change under `src/` and `uv.lock` is the `__version__` line in `src/hakf/__init__.py` and the `hakf` self-entry in `uv.lock`, and step (3) lists those two files for that one commit only |
| RMP | MP-01..MP-06 | Accept all six; applied with the Draft's deferred edits 1-8 after the lead's go (the plan is not edited before v0.3.1 closes) |

### 5.1 Architecture and trade-offs (the Draft's D-1..D-5, amended)
- **D-1 kept.** `CassetteJudge` sits at the frozen `Judge` protocol; a miss is `JudgeError(kind="other",
  detail="cassette_miss:<id>")`; replay never constructs the inner judge (a zero-argument factory, called only on
  a record-mode miss). It lives in `evals/` (outside the wheel; `src/hakf` never imports it).
- **D-2 kept, with R32-04, R32-06, R32-07.** The key is the sha256 of the canonical JSON of
  `{cassette_schema: 1, judge_id, model, prompt_id, candidate, parent, findings}` with `local_fs:` instance-root
  prefixes normalised to `local_fs:<root>`; `prompt_id` is derived; refusal on any remaining host path is broad.
- **D-3 kept, with R32-01, R32-02, R32-03, R32-05.** One file per entry at `<dir>/<judge_slug>/<cassette_id>.json`
  holding `{cassette_schema, cassette_id, judge_id, model, prompt_id, inputs, outcome, recorded_at,
  hakf_version, dspy_version}`; only `JudgeVerdict` outcomes are written; replay returns the verdict as
  recorded and never charges the meter.
- **D-4 kept, with R32-11..R32-18.** Labels per §5.3.
- **D-5 amended by R32-20..R32-22, R32-29.** The gate is the command `evals.time_gate`; no pytest test asserts
  wall time.
- **Rejected** (Draft): cassette at `dspy.LM`; a `cassette` backend in `build_ensemble`; committing generated
  mutations; one JSONL per judge. Also rejected here: a `src/` change for `MUT-CANON` (R32-11; the product
  already routes tier 0 to a human); a cumulative spend cap (R32-02; needs a `src/` meter change, and the
  per-run cap plus the shown chain total meets TJ's Q2 A).

### 5.2 Blast radius
`python3 .agents/scripts/hyper_ledger.py impact --nodes hakf_evals,hakf_live,hakf_gates_judge` →
`hakf_bootstrap, hakf_curator, hakf_evals, hakf_gates_judge, hakf_golden_slice, hakf_live, hakf_rig_metis,
hakf_surface` (run by resolve, matches the Draft). Only `hakf_evals` and `hakf_live` gain files;
`hakf_surface` and `hakf_context_compiler` change one test file each (slice 01); `hakf_gates_judge`,
`hakf_curator`, `hakf_canon` and `hakf_core_models` are imported, not changed. Each build runs `ensure-node`
for the files it adds through `hyper_ledger.py`; no seat edits `architecture.yml` by hand.

### 5.3 Execution order and the lead's steps
01 → 02 → 03 → 04 → 05 → 06, one slice at a time, each depending on the one before (01 first so the enforced
A-fast set, which contains `test_surface.py`, is stable when 02 enforces; 03 before 04; 05 before 06; serial so
each audit measures the gate with every earlier test in, R32-24). On a
stop under R31-07 the lead decides the replan before the next slice.

### 5.4 Contracts
- **`evals/schemas.py`**: `MutationSample(kind="mutation", schema_version=1, operator, variant, case_id,
  target_node_id, seed, before, after, expected, label_source, mechanism: str | None, source_doi: str | None,
  modified: bool)`, `extra=forbid`, in the `EvalSample` union. `expected` per operator (validator):

  | operator | variants | expected | label_source |
  |---|---|---|---|
  | `MUT-NUM` | `numeric` | `CONTRADICTION` | `quantities.numeric_divergence` |
  | `MUT-TEMP` | `higher`, `equal` | `supersede`, `ESCALATE_TO_HUMAN` | `canon.source_authority_precedence + route_contradiction rule (given CONTRADICTION)` |
  | `MUT-KIN` | `gate_stripped`, `autonomous_on_hitl` | `REJECT` | `operator-rule` |
  | `MUT-PROV` | `modal_swap`, `source_hash` | `REJECT` (`provenance_grounded=False`) | `provenance.check` |
  | `MUT-ACL` | `restricted_inter` | `no_leak` | `surface packet ACL` |
  | `MUT-CANON` | `family`, `tier0_node`, `canon_write` | `rejected`, `human_route`, `rejected` | `TemplateRegistry.validate`, `curator route + approve NeedsHuman`, `CanonGuard.write_canon` |
- **`evals/mutator.py`**: `AdversarialMutator(root, seed=0).generate() -> list[MutationSample]`; `OPERATORS`;
  `main(argv)` with `--verify-self-test`, `--seed`, `--print-counts`; exit 0 / 1.
- **`evals/cassette.py`**: `CassetteJudge(judge_id, model, prompt_id, cassette_dir, *, inner=None, mode=None,
  root=None)`; `.stats -> {hits, misses, invalid, recorded, refused_secret, refused_host_path}`;
  `cassette_id(...)`, `normalise(...)`, `judge_slug(...)`, `dspy_prompt_id(persona)`, `golden_inputs_digest(...)`;
  `CassetteConfigError(HakfError)`; `main(argv)` with `manifest <dir> --run-id <id>` (TJ-run at R2).
  Env: `HAKF_CASSETTE_MODE` (`replay` default | `record`), `HAKF_CASSETTE_PRIOR_RUN`, `HAKF_CASSETTE_STRICT`.
- **`evals/thresholds.py`**: finite check in `Leaf._one_bound`; `offline` leaves `tier_a_fast_s`,
  `tier_a_full_s`, `busy_load1_per_cpu`; `GROUPS` unchanged.
- **`config/evals.yaml`**: `offline: {tier_a_fast_s: {max: 15, status: enforce}, tier_a_full_s: {max: 120,
  status: enforce}, busy_load1_per_cpu: {max: 0.75, status: enforce}}`; every other leaf unchanged.
- **`evals/time_offline.py`**: stdlib-only, v0.3.1 CLI and exit behaviour unchanged; adds a structured run
  result with `load1_start`/`load1_end`.
- **`evals/time_gate.py`**: `main(argv)`, `--fast-only`, `--runs N` (default 3, minimum 3); exits 0 / 10 / 11 /
  12 or the pytest exit (R32-20).

### 5.5 Dependencies
No new dependency; `uv.lock` unchanged. dspy only in the TJ-run record test under `--extra judge` (the
slice 05 fake-dspy test needs no install). Network: none in any build slice. R0 precedes R1.

## 6. Negative Constraints
- **DO NOT** change any file under `src/` (R31-07) other than slice 07's `src/hakf/curate/synth.py` `_kinetic` and
  `src/hakf/cli.py` `watch_slack` / `_WatchStop` (TJ's scoped exception, R32-30, R32-31), `tests/unit/protocols_v0.1.0.json`, or
  `Judge`/`JudgeError`/`JudgeVerdict`.
- **DO NOT** import dspy, or construct a `DspyJudge`, on the offline path; replay never builds the inner.
- **DO NOT** run `record` mode, set `HAKF_LIVE=1`, read `ANTHROPIC_API_KEY` or any key, or open a socket in any
  seat. Only TJ runs R1.
- **DO NOT** write a cassette or a `MANIFEST.json` under `tests/fixtures/` from a seat; TJ promotes (R2).
- **DO NOT** store a header, request object, environment value, raw provider response or host path in a
  cassette (R32-04 refuses it).
- **DO NOT** let a judge, model or LLM produce or check a mutation label.
- **DO NOT** add Terray content, or a DOI outside the attribution allowlist, to mutations, fixtures or tests.
- **DO NOT** write the checked-in `ratifications.jsonl`; ratify only in `tmp_path` copies (R32-12).
- **DO NOT** commit generated mutations or any PDF.
- **DO NOT** add pytest markers, `pytest-xdist`, or any dependency; **DO NOT** import a non-stdlib module in
  `evals/time_offline.py` (R32-29).
- **DO NOT** read `spec/archive/` or `tests/candidate_outputs/` during stage work.
- **DO NOT** fix a product defect a new test exposes inside the test slice: `xfail(strict=True)`, NOTES, lead.
- **DO NOT** run heavy CPU work un-niced; eta's UMA runs and HACF have host priority.

## 7. Risks & Mitigation

| Risk | Mitigation |
|---|---|
| Cassette keys drift so replay always misses | D-2 normalisation; two-root determinism test; misses counted and asserted zero |
| An edited outcome replays as truth | R32-01 manifest digests, id and judge checks; TJ reviews the manifest diff |
| A re-run of R1 re-spends | R32-02 prior-run reuse; chain total shown; cap per run, stated |
| Scanner false positive blocks a cassette forever | R32-03: found offline in slice 05, before any spend |
| A host path reaches a committed cassette | R32-04 broad refusal at write and in the Tier A test |
| A later golden edit invalidates every cassette | Tier A skips naming the re-record step; mission close and tag fail (`HAKF_CASSETTE_STRICT=1`, TJ RT-3209 C) |
| A routing label is wrong, not the product | R32-11, R32-12: labels taken from the code's actual paths before the slice is built |
| A routing test exposes a real defect | R31-07: stop, `xfail(strict=True)`, lead replans |
| The gate never fails because the host is always busy | R32-21: guard only on breach; threshold in config above the measured quiet start |
| A broken suite reads as a busy host | R32-20: pytest exit wins; 10/11/12 are not pytest codes |
| New tests spend the 120 s headroom | R32-24: every audit of 03-06 runs the gate and records the delta |
| Recording blocked by zero prices | R0 precondition; preflight refuses before spend (R230) |
| Mutated paper text loses CC BY attribution | US-331 DOI + `modified: true`; NOTICE "changes made" |

## 8. Success Metrics
- `uv run python -m evals.mutator --verify-self-test` exit 0, six operators each ≥ 1 case, every sub-variant
  ≥ 1 case, pinned seed-0 digest with the gold hash.
- `test_mutation_routing.py`: 100 % of `MUT-NUM`, `MUT-TEMP`, `MUT-ACL`, `MUT-CANON` and `MUT-PROV`
  (deterministic) cases route to their labels.
- Cassette tests: miss fails closed; record refused outside live and without `root`; tamper (outcome edit,
  manifest mismatch, rename) refused; host path refused; zero scanner hits on the offline golden record;
  two-root determinism; offline golden record-then-replay with zero misses and zero inner calls, socket guard on.
- `uv run python -m evals.time_gate` exit 0 at mission close with Tier A-fast ≤ 15 s and Tier A ≤ 120 s enforced.
- `test_protocols_frozen.py` passes unchanged; the R32-33 own-commit check: `uv.lock` none, `src/` slice 07's
  two files only, inside its named functions (R32-30..R32-33); licence test 0 forbidden.
- Tag (Q4 A): `HAKF_CASSETTE_STRICT=1` replay over TJ-promoted cassettes passes, zero misses, zero invalid.

## Slices

<!-- BEGIN HACF GENERATED: slices -->
| id | slice | intent |
|---|---|---|
| OPR.0.3.2.1 | slices/01-test-hygiene | Root-cause and bound the test_surface SIGTERM flake, bound the scanner ReDoS test on CPU time instead of wall time, and stop test_context_packets pinning the operator-editable config/packet.yaml to PacketConfig(), changing test files only and keeping every assertion meaningful. |
| OPR.0.3.2.2 | slices/02-gates-enforce | Reject non-finite threshold bounds, set Tier A-fast <= 15 s and Tier A <= 120 s to enforce with the load threshold in config/evals.yaml, and add evals/time_gate.py whose breach and unknown exit codes cannot collide with pytest's, keeping evals/time_offline.py stdlib-only. |
| OPR.0.3.2.3 | slices/03-mutator | Add a seeded, platform-independent AdversarialMutator over chem-cat-opt-v1 with six operators whose labels are computed in code from the gold graph, the Canon, the template registry or a named operator rule, a MutationSample schema, a loud --verify-self-test, and CC BY changes-made marking. |
| OPR.0.3.2.4 | slices/04-mutation-routing | Route every generated MUT-NUM, MUT-TEMP, MUT-ACL and MUT-CANON case and the deterministic layer of MUT-PROV through the real pipeline with mocks, asserting each reaches its computed label and stopping for the lead on any product failure. |
| OPR.0.3.2.5 | slices/05-cassette-judge | Add CassetteJudge at the frozen Judge protocol that replays by default, fails closed on a miss or a tampered file, refuses secret or host-path writes, keys on what DspyJudge sends with paths normalised, and proves an offline golden record-then-replay with zero misses, inner calls and scanner hits. |
| OPR.0.3.2.6 | slices/06-cassette-record-and-runbook | Give TJ a preflighted, spend-bounded recording test with prior-run reuse, a replay test over TJ-promoted cassettes whose stale-manifest behaviour follows TJ's RT-3209 C (skip when stale, fail under `HAKF_CASSETTE_STRICT=1`), and the README runbook for R0-R2, with no seat ever recording, promoting or reading a key. |
| OPR.0.3.2.7 | slices/07-kinetic-body-and-watch-stop | Under TJ's one-time scoped exception to ADR-0023, keep the matched node's Kinetic Projection body (and any superseding claim) on a new version by updating, restoring or appending only the Owner/Decision authority lines in synth.py _kinetic, and stop hakf watch slack from a signal by a plain flag instead of Event.set in cli.py, turning the two D32-0401 strict xfails into regression tests. |
<!-- END HACF GENERATED: slices -->

## Status

- compiled
