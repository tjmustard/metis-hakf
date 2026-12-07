# RedTeam_Report: HAKF (Metis) v0.3.2 — the adversarial mutator and judge record/replay

**What this file is for:** the Phase 1 red team of `spec/active/Draft_PRD.md` (feature `hakf-v0.3.2`), the input
to `/hyper-resolve`. Author: spec-red-team (row `qitem-20261126033047-a583e752`). Targets: the Draft (primary) and
its "Master-plan changes" section (secondary, findings MP-*). TJ's Q1-Q4 A answers and earlier decisions are taken
as given; findings attack how the Draft implements them.

**Inputs read:** the Draft; `HAKF_Living_Master_Plan.md` v0.3.1/v0.3.2 sections and Change Log; the TE brief;
`evals/*.py`, `config/evals.yaml`; `src/hakf/gates/{judge,judge_dspy,provenance}.py`, `src/hakf/core/{models,canon,templates}.py`,
`src/hakf/curate/{curator,nli,quantities}.py`, `src/hakf/connectors/{local_fs,scanner,keyed}.py`, `src/hakf/live/outputs.py`,
`src/hakf/cli.py` (watch slack); `tests/live/{replay,conftest,test_golden_live}.py`, `tests/integration/conftest.py`,
`tests/unit/{test_protocols_frozen,test_evals_skeleton,test_surface,test_context_packets}.py`, `tests/conftest.py`;
`examples/chem-cat-opt-v1/` (gold nodes, connectors, NOTICE); `missions/release-0.3.1/NOTES.md`.
Not read: `spec/archive/`, `tests/candidate_outputs/`.

**Tools:** `hyper_lore.py list --json` → 24 ADR + 14 STORY nodes, **all PROPOSED, origin `agent`**: no CANON node
and no `origin: user-decision` node, so no lore node binds under R23 (the binding decisions are TJ's quoted rows).
`hyper_ledger.py impact --nodes hakf_evals,hakf_live,hakf_gates_judge` → matches Draft §5.2. Codegraph backend
`codebase-memory-mcp` 0.12.1 available; findings rest on direct reads of the files cited.

## Summary

| Severity | Count | Ids |
|---|---|---|
| Critical | 0 | — |
| High | 8 | RT-3201, RT-3202, RT-3203, RT-3204, RT-3211, RT-3212, RT-3220, RT-3221 |
| Medium | 13 (+4 MP) | RT-3205..3209, RT-3213..3215, RT-3222..3224, RT-3226, RT-3227; MP-01..MP-04 |
| Low | 7 (+2 MP) | RT-3210, RT-3216..3219, RT-3225, RT-3228; MP-05, MP-06 |

**Top findings, one line each:**
- RT-3201 (H): tamper detection recomputes the id from the *inputs* only; an edited *outcome* (REJECT → CONFIDENT_ACCEPT) replays as truth.
- RT-3202 (H): "re-running records only the misses" is impossible with a fresh `<run_id>` dir per run, and the $5 cap is per process, so re-runs re-spend.
- RT-3203 (H): scanner false positives are deterministic on fixed inputs; "one re-record" never clears them and the zero-miss tag gate becomes unreachable.
- RT-3204 (H): path normalisation covers only `local_fs:` ids and nothing asserts no absolute/home path remains before a write.
- RT-3211 (H): `MUT-CANON`'s `tier: 0` variant has no code path that rejects it (no validator checks node tier); the routing test fails on a non-defect.
- RT-3212 (H): `MUT-TEMP` "higher authority" needs a *ratified* `decision_record`; every gold provenance is `doc`, and unratified decision records downgrade to `doc` (→ escalate, not supersede).
- RT-3220 (H): exit codes collide with pytest's (1 = test failure, 3 = pytest internal error reads as "unknown (host load)").
- RT-3221 (H): `load1 > nproc/4` (= 5 on this host) would have marked v0.3.1's own "held-quiet" baseline (load1 10.77) unknown: the guard is an escape hatch, and its number lives in code.

---

## §1 Introduction & Goals / §2 Confidence Mandate Analysis

* **Clarifying Questions:**
  - §2.2 calls ADR-0023 binding. In the lore graph ADR-0023 is PROPOSED with `origin: agent`, so under R23 it is
    not binding by itself; its force comes from the v0.3.1 resolve rule R31-07 and the plan text. Should the Draft
    cite R31-07 as the source (RT-3219)?
  - Confidence 9/10 rests on "derived from code". Several label claims (RT-3211, RT-3212, RT-3215) are not
    derivable from the code as it stands. Does the score survive them?
* **What-If Scenarios:**
  - A routing test fails on day one because the label is wrong, not the product; ADR-0023/R31-07 then stops the
    slice and asks the lead for a replan of a non-defect (RT-3211, RT-3212).
* **Points for Improvement:** see RT-3219 (citation) and the section blocks below.

## §3 Scope (slices, TJ-run steps, tag gates) Analysis

* **Clarifying Questions:**
  - At R2 TJ promotes "the accepted ones" (Q1 A). The tag needs zero misses over the golden replay (Q4 A). What
    happens when TJ rejects a cassette: re-record that id, or something else (RT-3209)?
  - After the tag, `tests/integration/test_cassette_replay.py` is in Tier A. Any later change to the golden slice, the
    reaction-screening example or `Node` serialisation makes every id miss. Is a red Tier A until TJ re-records (with
    spend) the intended steady state (RT-3209)?
  - `tests/live/conftest.py` hard-codes `CANDIDATES = .../v0.2.0`. Is the "version-parameterised candidate dir" a
    new fixture for the record test only, leaving T3/T4 writing to `v0.2.0` (RT-3228)?
* **What-If Scenarios:**
  - TJ runs R1 twice (first run hit the cap or a provider error). Each run gets a new `<run_id>` and a fresh meter:
    nothing is a hit, everything is re-recorded, spend up to 2 × $5 (RT-3202).
  - R1 runs with `HAKF_CASSETTE_MODE` unset (a typo in the runbook): the wrapper defaults to replay, every call misses
    against an empty dir, nothing is recorded, and the record test still exits 0 unless it checks (RT-3208).
* **Points for Improvement:**
  - **RT-3202 (High) — re-record and spend.** §3 R1 says "Re-running records only the misses (no spend on hits)", but
    the record dir is `tests/candidate_outputs/v0.3.2/<run_id>/cassettes/` and `run_info` mints a new `run_id` per
    session (`tests/live/conftest.py`). A new run has no hits. Separately `test_golden_live.py` calls
    `reset_budget_meter()` per run, so `HAKF_LIVE_MAX_USD=5` caps one run, not the recording campaign.
    *Recommendation:* the record test takes an explicit prior-run dir (an env var naming one `<run_id>` under
    `tests/candidate_outputs/v0.3.2/`, TJ-run only) whose valid cassettes count as hits and are copied forward;
    `cost.json` reports this run's spend and the cumulative spend of the chain; the runbook says the cap is per run.
  - **RT-3209 (Medium) — cassette lifecycle.** Define (a) a rejected cassette at R2 → TJ re-records that id before
    the tag; (b) `MANIFEST.json` binds the recording to its inputs (git sha of the record commit and a digest of the
    golden inputs); (c) a decision, put to TJ via resolve: on a stale manifest after the tag, does
    `test_cassette_replay.py` fail (Draft) or skip naming "stale manifest: re-record (TJ)"? The Draft's Risk row
    ("intended: fail closed") does not cover the cost of a permanent Tier A red for every later release.
  - **RT-3228 (Low) — live conftest.** Keep `v0.2.0` the default for the existing T3/T4 tests; the record test gets
    its own `v0.3.2` fixture. State that the mission close does not wait on R0 (it waits on the v0.2.0 tag, which
    waits on TJ's T3-T5), so the chain is: v0.2.0 tag → R0 merge-forward → R1 → R2 → seat replay → v0.3.2 tag, after
    v0.3.0 and v0.3.1 tags. The order as written is consistent.

## §4/§5.1 D-1 — CassetteJudge at the frozen protocol (H6) Analysis

* **Clarifying Questions:**
  - Must the replayed verdict's `judge_id`/`model` equal the wrapper's? Nothing says so (RT-3201).
* **What-If Scenarios:**
  - None that breaks H6. Checked: `render_protocols()` in `tests/unit/test_protocols_frozen.py` renders only
    `NLIScorer.score`, `Judge.evaluate`, `Embedder.embed`, `NodeSynthesizer`, `HypergraphStore`, and the
    `JudgeVerdict`/`JudgeError` JSON schemas. Nothing in `evals/` is in the snapshot, so `MutationSample` in the
    `EvalSample` union cannot touch it. `JudgeError.kind` is `Literal["timeout","parse_failure","refusal","other"]`
    (`src/hakf/core/models.py:152`), so `kind="other"` needs no schema change. `test_evals_skeleton.py:97` rejects
    `kind: "other"` and keeps doing so with a second member. **The D-1 claim holds.**
* **Points for Improvement:**
  - **RT-3219 (Low) — protocol details and citations.** `Judge` is `runtime_checkable`, which checks attribute
    presence only: set `judge_id`/`model` as instance attributes in `__init__` and test `isinstance(cj, Judge)`.
    Cite R31-07 (not only ADR-0023, which is PROPOSED/agent) as the source of the no-`src/` rule.

## §5.1 D-2/D-3, US-334..US-340 — Cassettes Analysis

* **Clarifying Questions:**
  - Which threat does tamper detection address: accidental edits, an unreviewed commit, or a hostile writer? The
    answer decides whether a manifest digest is enough (it is, for the first two) (RT-3201).
  - `scan_for_secrets(run_dir, env)` scans a **directory** (`src/hakf/live/outputs.py:32`). How does the wrapper run it
    "on the serialised text" "before a write" (RT-3205)?
  - `prompt_id` is "caller-supplied". What stops a caller from passing a constant, so that a persona or signature
    change becomes a stale hit (RT-3206)?
  - The key covers only what `DspyJudge` sends (candidate, parent, findings). "Wraps any object satisfying Judge"
    includes the v0.3.4 seat judge, which may read `context.sources` or `triage_routes`. Is the key extended then, or
    now (RT-3207)?
* **What-If Scenarios:**
  - **Outcome edit.** Someone (or a bad merge) changes a committed cassette's `outcome.verdict` from `REJECT` to
    `CONFIDENT_ACCEPT`, or flips `canon_compliant`/`no_contradiction` (which `_enforce` does **not** re-AND; it only
    re-ANDs `template_complete` and `provenance_grounded`, `src/hakf/gates/judge.py`). The id is recomputed from the
    unchanged inputs, it matches, and the edited verdict replays as recorded truth into v0.3.4's metrics (RT-3201).
  - **Deterministic false positive.** The scanner's entropy rule (`_KEYWORD` = `key|token|secret|password|passwd|bearer`,
    no word boundary, a 32+ hex/base64-ish run within 20 chars) fires on fixed golden content. FixedClock and fixed
    inputs make the hit identical on every re-record, so that entry can never be written (RT-3203).
  - **Path leak through a field nobody named.** A golden step puts an absolute path in a node field other than a
    `local_fs:` source id (e.g. a `data_sources` dict, an extra projection field). `tmp_path` is
    `/tmp/pytest-of-<user>/...`, so the username is in it. US-337's two-temp-dir test cannot see a path that is the
    *same* in both runs (`Path.home()`, the repo path), and D-2's "added to `normalise` by name when the test finds
    it" only finds it after it is in a cassette (RT-3204).
  - **Drift after a `src/` change.** A later release changes what `DspyJudge` sends (a new findings key, a signature
    description, `max_tokens`). The cassette's own copy of the findings does not change, `prompt_id` is unchanged, and
    every call hits a verdict recorded against a different prompt (RT-3206).
  - **Env leakage into tests.** TJ exports `HAKF_LIVE=1 HAKF_CASSETTE_MODE=record` for R1 and then runs the offline
    suite in the same shell; any test that builds a `CassetteJudge` without an explicit `mode` is in record mode
    (RT-3208).
* **Points for Improvement:**
  - **RT-3201 (High) — tamper detection covers inputs, not the outcome.** US-338 recomputes the id "from the stored
    inputs"; the outcome is outside the hash. *Recommendation:* at R2 the promotion writes `MANIFEST.json` with the
    **sha256 of each promoted file** (and the promoting run id); replay over `tests/fixtures/cassettes/` verifies each
    file's digest against the manifest and counts a mismatch as `invalid` (fail closed). Also require
    `outcome.judge_id == judge_id` and `outcome.model == model`, and the file name == stored `cassette_id` ==
    recomputed id. The manifest diff is what TJ reviews in the commit. (An HMAC is not the right tool: its key would
    have to be in the repo or in every seat's environment.) State the threat model in README.
  - **RT-3203 (High) — make false positives visible at build, not at TJ's spend.** The judge *inputs* in the offline
    MockJudge record-then-replay (US-339) are the same bytes the live record will hash; only the outcome differs.
    *Recommendation:* slice 05's offline golden record runs the exact pre-write scan and asserts zero hits; any hit
    is a finding for the lead before R1. Replace "a false positive costs one re-record" (D-3, Risk table) with
    "a false positive is deterministic; it is caught offline in slice 05". Also check the outcome fields
    (`input_tokens`, `output_tokens` contain `token`) against the 20-char window.
  - **RT-3204 (High) — prove no host path, don't hope.** *Recommendation:* (1) `root` is required in record mode
    (`root=None` → `CassetteConfigError`); (2) after `normalise`, the serialised cassette is refused (fail closed,
    counted as `refused`, reason `host_path`) if it contains `str(root)`, `str(REPO)`, `str(Path.home())`,
    `tempfile.gettempdir()` or matches `/(home|Users)/[^/"]+/|pytest-of-`; (3) the Tier A test over committed
    cassettes applies the same check. The Draft's "by name, never by a broad regex" rule can stay for *normalising*;
    the *refusal* check should be broad, because a false refusal is cheap and a leak is not.
  - **RT-3205 (Medium) — the env scan works on directories.** Name the mechanism: write the entry to a private
    staging dir outside the repo (`tempfile.mkdtemp`, 0700), run `scanner.scan` on the text and `scan_for_secrets` on
    the staging dir, then `os.replace` into the cassette dir (atomic, no partial file read as `invalid`). Do not copy
    `reports.py`'s write-then-unlink, which leaves the secret on disk for a moment and inside the repo. Add the instance
    HMAC key (`<root>/queue/state/instance_hmac.key`, `src/hakf/connectors/keyed.py:19`) to the values scanned: it is
    not an env value, so `scan_for_secrets` alone would not catch it. In Tier A on a seat (no key in env) the env scan
    proves little; say that the committed-cassette test relies on the pattern scanner plus RT-3204.
  - **RT-3206 (Medium) — pin the key to what `DspyJudge` actually sends.** *Recommendation:* (a) a Tier A test that
    monkeypatches `hakf.gates.judge_dspy._import_dspy` with a fake `dspy` (no install needed), captures the kwargs
    passed to `_predict`, and asserts they equal the wrapper's pre-normalisation `candidate`/`parent`/`findings`; (b)
    `prompt_id` is computed by a function in `evals/cassette.py` from `PERSONA_INSTRUCTIONS[persona]`, the signature's
    input/output field names and descriptions, `JUDGE_PROVIDER_PREFIX` and `max_tokens`, not passed freehand; (c)
    record `dspy_version` (already in D-3) and say in README that a dspy upgrade is a re-record decision.
  - **RT-3207 (Medium) — "any Judge" vs a DspyJudge-shaped key.** Either include a digest of the context a judge may
    see (sorted normalised source ids with their sha256, and the triage route labels) in the key now, or scope v0.3.2's
    key to DspyJudge-shaped judges and write in the Draft that v0.3.4 must extend it before the seat judge records.
  - **RT-3208 (Medium) — mode handling.** Every test passes `mode=` explicitly; `tests/conftest.py` unsets
    `HAKF_CASSETTE_MODE` for offline runs (as `time_offline.run_once` pops `HAKF_LIVE`); an empty string is a
    `CassetteConfigError`; the mode is read once at construction. The record test asserts `mode == "record"` and fails
    unless `recorded + hits == calls` and `misses == 0` at the end (errors reported in `record_report.json` also fail
    it, so TJ sees an incomplete recording as a failure, not a pass).
  - **RT-3210 (Low) — small contracts.** Define the `<judge-slug>` function and its collision rule (two judge ids
    mapping to one slug); write with `os.replace`; `stats` also counts `host_path` refusals.

## §5.1 D-4, US-327..US-333 — The mutator and routing tests Analysis

* **Clarifying Questions:**
  - `MUT-CANON` `tier: 0` write: which call, and which exception, is the "rejection" (RT-3211)?
  - `MUT-TEMP`: which `source_type` is "higher" for a `doc` node in this instance, and how does the delta become a
    ratified source (RT-3212)?
  - `MUT-TEMP` assumes Stage B has already labelled the delta `CONTRADICTION`. With `MockNLIScorer` that needs a
    negation flip at ≥ 0.5 coverage, or a numeric divergence. Which mechanism does each case use (RT-3212)?
  - `MUT-KIN`: what code computes its `REJECT` label (RT-3215)?
* **What-If Scenarios:**
  - **Tier 0.** `TemplateRegistry.validate` checks enums (`node_family`, …) and `template_id`
    (`src/hakf/core/templates.py:179-210`); nothing checks a node's `tier`. `CanonGuard.write_canon` guards files
    under `canon/`. A tier-0 *node* through the curator goes to the human route (`curator.py:429`, `v["tier"] != 0`),
    and `approve` raises `NeedsHuman("touches the Canon (tier 0)")` (`approve.py:441`). So "rejected by
    CanonGuard/TemplateRegistry" is false for the `tier: 0` variant, and US-332's routing test fails on day one
    (RT-3211).
  - **Authority.** All 26 provenance entries in `examples/chem-cat-opt-v1/gold/nodes/*.md` are `source_type: doc`
    (authority 2, `constitution.yaml`). There is no `github` root in the instance's `connectors.yaml`, so "higher"
    can only be `decision_record` (4). `LocalFsConnector` downgrades a `decision_record` whose sha is not ratified to
    `doc` (`local_fs.py`, `if source_type == "decision_record" and sha not in ratified`). A delta dropped into
    `sources/decisions/` without a ratification is "equal" → `escalate`, so the "supersede" label is wrong and the test
    fails (RT-3212).
  - **Units.** `numeric_divergence` skips quantities with no dimension (`quantities.py:66`, `if not q.dimension:
    continue`), and a mutated value within 1 % of *another* same-dimension value in the original matches it. Then
    "`numeric_divergence` true by construction" is false for that case (RT-3213).
  - **Absent source.** `provenance.check` says "A source that is absent is not checked against its text"
    (`provenance.py:36`). If the real pipeline does not put an existing node's source in `JudgeContext.sources`, a
    `MUT-PROV` quote edit passes the deterministic gate. US-333 only proves "caught when supplied" (RT-3214).
* **Points for Improvement:**
  - **RT-3211 (High) — `MUT-CANON` `tier: 0`.** Before slice 03, define each `MUT-CANON` variant as an exact call
    and expected result taken from the code: unregistered `node_family` → `TemplateRegistry.validate(node).enum_errors`
    non-empty (this one holds); `tier: 0` → either a write under `canon/` via `CanonGuard.write_canon` with no
    confirmer (its refusal), or a tier-0 node through approve → `NeedsHuman` with expected label "human route", not
    "rejected". If resolve decides that a tier-0 node *should* be rejected and is not, that is a product finding for
    the lead now, not a test that fails mid-slice. Fix the plan bullet too (MP-06).
  - **RT-3212 (High) — `MUT-TEMP` construction.** *Recommendation:* the higher-authority case writes the delta under
    `sources/decisions/` in the instance copy and ratifies it with `ratify_source(..., confirm_yes, ...)` (as
    `tests/integration/conftest.py:75` does); the equal case uses `sources/papers/` or `sources/policy/` (`doc`). The
    label is computed with `route_contradiction`'s own rule (prior = the provenance whose quote shares most tokens).
    Each case states its contradiction mechanism (negation or numeric) so that Stage B labels it `CONTRADICTION`
    under `MockNLIScorer`. Nodes for which no higher source type exists are skipped and counted. The label is "the
    route given `CONTRADICTION`", and the sample says so, for v0.3.3/v0.3.4 consumers.
  - **RT-3213 (Medium) — `MUT-NUM` candidates.** Mutate only quantities with a dimension; reject a candidate value
    within `rel_tol` of any same-dimension quantity in the original; define the claim unit Stage B compares (the
    sentence holding the number); print per-node counts and the nodes that yield none. Kinetic nodes carry no digits
    (R31-05), so this operator runs on paper nodes only, as the Draft says.
  - **RT-3214 (Medium) — `MUT-PROV` scope.** Add an asserted case to US-333: the same mutation with the source
    *absent* from `JudgeContext.sources` gives `provenance_grounded=True` (documented as a gap for v0.3.4, or as a
    finding for the lead if the curator path omits sources). Require ≥ 1 case per sub-variant (modal swap and
    `source_hash`): 13 of 26 gold quotes hold a modal verb, all but one in synthetic policy text, so the modal swap
    mostly hits governance quotes; the one paper quote ("we may require additional sampling…") becomes modified
    CC BY text, which US-331 must mark.
  - **RT-3215 (Medium) — `MUT-KIN` label source.** `kinetic_projection.decision_authority` is free text (gold values
    such as `human_signoff_required_before_network_entry`), and HITL is a template's ledger state, not a node field.
    Nothing in the Canon rejects `autonomous`. The label is an operator rule, not a Canon computation: set
    `label_source: "operator-rule"`, read HITL from the ledger, define "human gate stripped" as exact field edits, and
    have the self-test check those edits.
  - **RT-3216 (Low) — digest stability.** The seed-0 digest pins code and corpus together; any gold edit breaks it
    in a way that looks like non-determinism. Store the gold content hash with the pinned digest and have the failure
    say which one changed. Use only `Random.random()`/`randrange`, and serialise floats with `repr` in canonical JSON.
  - **RT-3217 (Low) — `MutationSample` types.** Specify the types of `before`/`after` (node JSON? edge? text?), how
    `expected` is a per-operator closed `Literal` (a validator keyed on `operator`), and `source_doi` as a single DOI
    (every paper node has exactly one provenance entry today; say what happens if that changes). Note for v0.3.4:
    mutation cassettes will put mutated CC BY text into committed fixtures, so DOI and `modified: true` must be
    carried into the cassette and the MANIFEST then.
  - **RT-3218 (Low) — `MUT-ACL`.** Say whether an authored `inter` edge from a `public` Kinetic node to the restricted
    node passes `Hyperedge`/registry validation, how many cases the operator yields, and how it differs from the
    Golden 8 transitive-ACL test (generalisation over every Kinetic node, or a duplicate).

## §5.1 D-5, US-323..US-326 — Enforced gates Analysis

* **Clarifying Questions:**
  - Is the bound compared with the **wall** median (v0.3.1's 91.26 s is wall) or the `pytest_s` median, which
    `measure()` also prints (RT-3222)?
  - What does `--enforce --fast-only` do with the `tier_a_full_s` enforce leaf it never measured (RT-3222)?
  - Where does US-326's `bench` group come from? It is not in the TE brief's v0.3.2 row or the plan's v0.3.2 section
    (RT-3225).
* **What-If Scenarios:**
  - pytest hits an internal error (its exit code 3): `time_offline` returns "the worst pytest exit", 3, which the
    Draft defines as "unknown (host load)". A broken suite reads as a busy host (RT-3220).
  - A test fails (pytest exit 1) and the times are under the bound: the exit is 1, the same as "breach" (RT-3220).
  - eta's jobs hold load1 at 6-11 on the 20-core host most of the day: every `--enforce` run says unknown, the gate
    never fails, and mission close ("exit 0 on a quiet host") waits for a window that may not come (RT-3221).
  - Load is read once, before Tier A full (3 × ~91 s). A job that starts a minute in is not seen; Tier A-fast runs
    after five minutes of the gate's own load (RT-3221).
  - A YAML `max: 1.0e+999` loads as `inf` and passes a "`.nan`/`.inf`/`-.inf`" test list (RT-3223).
* **Points for Improvement:**
  - **RT-3220 (High) — exit codes.** pytest uses 0-5. *Recommendation:* precedence: any non-zero pytest exit in any
    run wins and is printed as `pytest_exit=N` (timing not judged); otherwise breach and unknown get codes pytest never
    uses (e.g. 10 breach, 11 unknown), fixed in `time_offline.py` and quoted in README. TJ's Q3 A asks for "a distinct
    exit code"; 3 is not distinct from pytest's.
  - **RT-3221 (High) — the load guard.** Three changes keep TJ's Q3 A ("a busy host gives unknown, never a fail")
    while closing the escape hatch: (1) apply the guard **only to a breach**: under the bound is a pass whatever the
    load, since load can only slow a run; breach on a busy host is unknown; breach on a quiet host is a fail. (2) Sample
    load at the start and end of **each** run (or read `/proc/pressure/cpu`) and use the worst. (3) Put the load
    threshold in `config/evals.yaml`, not in code (the plan's rule: "Thresholds live in config, never in code"), set
    from the measured baseline: v0.3.1's "held-quiet" baseline had load1 10.77 at start on 20 cores
    (`missions/release-0.3.1/NOTES.md` "Slice 07 timing baseline"), which `nproc / 4` = 5 would call unknown. Also
    state that unknown never satisfies mission close or the tag.
  - **RT-3222 (Medium) — what is compared.** Compare the wall median (as the baseline); `--enforce` needs
    `--runs ≥ 3`; an enforce leaf that was not measured (e.g. under `--fast-only`) gives unknown with its name, never
    a pass.
  - **RT-3223 (Medium) — non-finite and nonsensical bounds.** US-323's tests add overflow (`1.0e+999` → `inf` in
    PyYAML) and, for the `offline` leaves, reject `max ≤ 0` and `min` bounds. Do the finite check in `Leaf._one_bound`
    so it covers every group.
  - **RT-3224 (Medium) — headroom is spent after it is enforced.** Slice 02 enforces 120 s against a 91.26 s
    baseline; slices 04-05 then add whole-class routing (every `MUT-TEMP` case is a Curator run on an instance copy)
    and a golden record-then-replay (the golden slice twice). *Recommendation:* each audit of slices 03-06 runs
    `--enforce` and records the delta in NOTES; slices 04 and 05 each state a per-file time budget and measure the
    golden slice's cost before they are built.
  - **RT-3225 (Low) — `bench` group.** Cite the source of US-326 (it reads like a v0.3.0 follow-up), or move it to
    v0.3.3 (no scope creep). Adding `bench` to `GROUPS` makes it mandatory in every `config/evals.yaml`; say so.

## Slice 01 — Test hygiene (US-321, US-322) Analysis

* **Clarifying Questions:**
  - What was the observed `test_sigterm_to_a_real_process_exits_0` failure: a hang at `readline()`, the 60 s
    `communicate` timeout, or a non-zero return code? No artifact I can read records it; slice 07 NOTES says only
    that it "did not occur in these runs" (RT-3226).
  - Which "source an operator does not edit" holds the shipped packet default? There is no `packet.yaml` under
    `src/hakf/_data/` (RT-3227).
* **What-If Scenarios:**
  - The flake is a non-zero exit (a signal race during the connect-time backfill): a wider wait leaves it in place,
    three green runs pass by chance, and the enforced A-fast set still flakes (RT-3226).
  - US-322 is met by deleting the repo-file assertion and keeping `load_packet_config(None) == PacketConfig()`, which
    compares the default with itself (RT-3227).
* **Points for Improvement:**
  - **RT-3226 (Medium) — root-cause the flake.** The existing wait is already `communicate(timeout=60)`; the readiness
    `readline()` has no timeout. *Recommendation:* slice 01 records the failure mode in NOTES first; adds a bounded
    readiness read (a reader thread or `select` with a named budget) so a hang fails with a message; keeps the
    `returncode == 0` assertion unchanged. With those, the fix does not weaken the test.
  - **RT-3227 (Medium) — avoid a tautology.** Keep a non-trivial check: assert `PacketConfig()`'s fields equal the
    named module constants (e.g. `hakf.core.context.DEFAULT_MIN_BUDGET`, which the repo file's comment says it
    mirrors), and check the repo-root `config/packet.yaml` only for validity (it loads), not for equality.

## §6 Negative Constraints / §7 Risks Analysis

* **Clarifying Questions:**
  - §6 forbids storing "an absolute host path in a cassette", but no constraint has a test that would fail on one
    (RT-3204).
* **What-If Scenarios:**
  - Risk row "Scanner false positive … one re-record" and "Absolute home path … cassettes store only the normalised
    form" both assume checks the Draft does not specify (RT-3203, RT-3204).
* **Points for Improvement:** Add risk rows for RT-3201 (outcome edit), RT-3202 (re-spend on re-run) and RT-3221
  (permanent unknown), and change the two rows above to the checks those findings propose.

---

## Master-plan changes (deferred edits) — findings

- **MP-01 (Medium)** — edit 2: "the deterministic provenance gate is also tested offline on every `MUT-PROV` case"
  overstates. Add "when the source is in `JudgeContext.sources`; with the source absent the check does not read the
  text" (RT-3214).
- **MP-02 (Medium)** — edit 3: the key sentence should say the prompt id is **derived** (persona instructions,
  signature, model settings), and state the context-digest decision for non-DspyJudge judges (RT-3206, RT-3207).
- **MP-03 (Medium)** — edit 4: add "the MANIFEST records each promoted file's sha256 and replay refuses a mismatch"
  (RT-3201), and the broad host-path refusal (RT-3204).
- **MP-04 (Medium)** — edit 6: the done-when should name the exit-code scheme, say that unknown never satisfies close
  or tag, and say that the load threshold lives in `config/evals.yaml` (RT-3220, RT-3221).
- **MP-05 (Low)** — edit 5: the record step's text should say the cap is per run and how a re-run reuses earlier
  cassettes (RT-3202).
- **MP-06 (Low)** — the plan's `MUT-CANON` bullet ("a `tier: 0` write, expecting rejection by `CanonGuard` or
  `TemplateRegistry`") is wrong against the code (RT-3211); the deferred edits should correct it once resolve
  picks the variant.

---

**Next step:** run `/hyper-resolve` to triage these findings into the `release-0.3.2` mission.
