---
hacf_type: RedTeamReport
target: spec/active/Draft_PRD.md
secondary_target: HAKF_Living_Master_Plan.md (uncommitted edits)
feature: hakf-v0.2.0
base: 6c63702 (tree of f82eb52, plus the sha map in missions/release-0.1.0/NOTES.md)
author: spec-red-team (row qitem-20261125135319-ced53272)
date: 2026-11-25
---

# RedTeam Report: HAKF (Metis) v0.2.0 SuperPRD

**What this is for:** the input to `/hyper-resolve`. Every finding below is numbered. Each one has a
severity, the Draft section it hits, the evidence (file:line, command or ledger id) and a concrete
recommendation. TJ's v0.2.0 answers Q1–Q7 are binding. Where a finding touches one, it attacks the
implementation, not the decision.

## 0. Method and what was verified

- **Read:** the Draft PRD; the plan diff (`git diff HAKF_Living_Master_Plan.md`); `src/hakf/**`
  (nli, triage, judge, judge_dspy, judge_config, trust, approve, bootstrap, resolutions, stage_a,
  mcp_server, store/base, store/git_markdown, templates, defaults, bench, cli); `tests/conftest.py`,
  `tests/unit/test_trust.py`, `tests/unit/test_licences.py`;
  `missions/release-0.1.0/SPEC.md` §5.9; `uv.lock`; `pyproject.toml`; `.gitignore`;
  `licenses/allowlist.toml`.
- **Baseline:** `UV_OFFLINE=1 uv run --frozen pytest -q` gave `443 passed, 4 skipped in 8.97s`, exit 0,
  at the working tree on `feature/hakf-v0.1.0` (HEAD 6c63702).
- **Ledger:** `python3 .agents/scripts/hyper_ledger.py impact --files src/hakf/queue/resolutions.py,licenses/allowlist.toml,tests/live/test_golden_live.py,benchmarks/baseline-v0.2.0.json`
  gave `nodes: [hakf_connectors, hakf_golden_slice, hakf_scaffold]`, and the blast radius covers all
  15 nodes.
- **Lore:** `hyper_lore.py list --json` lists ADR-0001..0008 and STORY-0001..0005. All are PROPOSED with
  `origin: agent`, so none binds under R23. They are cited as context only. There are no CANON or
  REJECTED nodes.
- **Code graph:** `hyper_codegraph.py search` returned `status: stale_index`. I used `grep` and the
  ledger `files:` globs instead.
- **Not done:** I installed nothing and downloaded nothing. I did not read `spec/archive/` or
  `tests/candidate_outputs/`, and I read no credentials.

## 1. Findings summary

| # | Sev | Section | Finding (one line) |
|---|---|---|---|
| RT-201 | **Critical** | §5.5, §7 R-2, T4 | The `[judge]` extra cannot reach Anthropic today. In dspy 3.5.0, `litellm` and `anthropic` are *extras* that the lock does not include. This is known now, not a T4 surprise |
| RT-202 | **Critical** | §5.4 Budget, US-208 | The $5 cap fails open: errored calls (`parse_failure`, `usage_unavailable`) cost money but are never charged, because `JudgeError` has no cost and `EnsembleResult` sums only verdicts |
| RT-203 | **High** | §5.4 Budget | The cap is per meter, not per process. Bootstrap and the Curator each call `build_ensemble`, so the golden run gets one $5 meter per ensemble |
| RT-204 | **High** | §5.4, US-207/208 | Unpriced and unverified models are only refused by `hakf validate`, which the live tests never run. The `HAKF_JUDGE_MODEL__*` env overrides also bypass it. NaN or garbage in `HAKF_LIVE_MAX_USD` disables the cap |
| RT-205 | **High** | US-210, D-205, T4 | "Record, don't assert" cannot work as written. A live judge that escalates at §5.9 step 2 means `approve` refuses (CONFIDENT_ACCEPT only), so steps 3-12 never run |
| RT-206 | **High** | §3 slice 1 F3, D-207 | `hakf discard` can erase pending R4 demotions and escalations (trust laundering). It also races `approve`, and `_pending_for` still sees discarded bundles |
| RT-207 | **High** | §3 slice 1 F2 | "Under the store's writer lock": `_locked()` is private to `GitMarkdownStore` and is not on the `HypergraphStore` ABC. Either approve binds to one store, or H6 breaks |
| RT-208 | **High** | §7 R-2/R-3 | The mitigation "read the wheel source from the uv cache" is impossible. The cache holds only dspy's metadata msgpack, and no dspy or sentence-transformers source is in `archive-v0` |
| RT-209 | **High** | §5.1 D-204, §5.8 | Under `HAKF_LIVE=1` the socket guard is off for every live test, so "HAKF never downloads" for T3 rests only on kwargs. T3/T4 set no `HF_HUB_OFFLINE` |
| RT-210 | **High** | §6, Phase 3 | `tests/candidate_outputs/` is **not** in `.gitignore`. The "never commit" rule depends on discipline |
| RT-211 | **Medium** | §3 slice 1 F1, §5.2 | F1's real edit point is `queue/resolutions.py:18 BLOCKING_KINDS` (node `hakf_connectors`), shared with `approve.py:186`. The Draft's file and node lists omit it |
| RT-212 | **Medium** | §5.2 | The blast radius is mis-stated: `tests/live/**` already belongs to `hakf_scaffold`, `benchmarks/**` to `hakf_golden_slice` and `licenses/**` to `hakf_scaffold`. A new `hakf_live` node would double-claim the glob |
| RT-213 | **Medium** | §5.6, Q4 A | The "exactly that set" pin is underspecified and partly false. The installed numpy 2.5.5 ships only `libscipy_openblas64_*.so` (no separate libgfortran or libquadmath `.so`), and its LICENSE names libgfortran only |
| RT-214 | **Medium** | §8 H6 check | The H6 `git diff` omits `core/models.py` (where `JudgeError`/`JudgeVerdict` live). It also includes `nli.py`, which *will* change (adapter), so it is a human read, not a test |
| RT-215 | **Medium** | §5.4 cost, R-2 | The dspy LM disk cache: a cache hit reports empty usage, which gives `usage_unavailable`, and a "live" rerun is not live. No `cache=False` and no `track_usage` is specified |
| RT-216 | **Medium** | US-211 | The secret check compares only the exact `ANTHROPIC_API_KEY` value. `JudgeError.detail = f"{type}: {exc}"` can carry masked or partial keys from provider exceptions into `verdicts.json` |
| RT-217 | **Medium** | §5.4 live env | "Skip when an input is absent" under `HAKF_LIVE=1` means a typo in `HAKF_NLI_DEV` gives a green T3 with no output |
| RT-218 | **Medium** | §5.4 triage.yaml | The v0.1.0-shape fallback and the deep-merge over defaults are undefined. When both shapes are present, the old top-level `temperature` and `models.<id>.temperature` can disagree |
| RT-219 | **Medium** | §5.4, US-201 | `calibrated` records no model **revision**. T1 re-downloads `main`, so T\* can silently go stale against new weights. `trust_remote_code` and `revision` are not pinned |
| RT-220 | **Medium** | US-203 | A `label_order_suspect` gap: the 0.5–0.8 accuracy band flags nothing, and a suspect run still emits a `proposed_patch` |
| RT-221 | **Medium** | §5.4 prices | "The builder fills prices from Anthropic's published pricing" contradicts "no network" overnight. Every price will be `unverified`, and `validate` only *warns* |
| RT-222 | **Low** | §5.5 | The versions are wrong for the venv: the lock pins torch 2.15.0+cpu and onnxruntime 1.32.0 for py≥3.11 (`.venv` is 3.12). 2.14.1 and 1.23.2 are the py<3.11 fork only |
| RT-223 | **Low** | US-201, §5.4 | Calibration seams: how does an offline test feed synthetic logits through `hakf calibrate nli` with no model? `pair_key` normalises the text, but the split hash uses raw text |
| RT-224 | **Low** | §3 slice 5 | `bench.write_baseline` always writes `BASELINE_RELPATH` (`baseline-v0.1.0.json`). Rerunning `bench packet` for v0.2.0 would overwrite the audited v0.1.0 baseline |
| RT-225 | **Low** | TJ-Q2/Q6 rationale | The cost and time estimates predate Q1 B and ignore the pairwise parent rerun: ~20k pairs × 2 models, and judge calls ≈ (3 seed nodes + 2 versions × 2 for parent) × 3 judges ≈ 21+ |
| RT-226 | **Low** | §5.4 layout | `run_id` scope is undefined: T3 runs two test files, which may give two run dirs. The "transcript" in T4 is not in the layout. "dataset text beyond 0 example pairs" is garbled |
| RT-227 | **Low** | §2 | The confidence text contradicts itself ("Score: 9/10 … becomes 9 once TJ answers") |
| MP-1 | **Medium** | Plan header, v0.1.0 block, Change Log | It is stale: it says "push held on a TJ trailer question" and "closed at `f82eb52`". Per the brief, v0.1.0 is merged (73fac65), tagged and pushed, and f82eb52 was rewritten to 6c63702 |
| MP-2 | **Medium** | Plan v0.2.0 Done-when | Not testable as written: "triaged" has no definition, and "ECE reported" has no pass condition. H6 is not mechanised (RT-214) |
| MP-3 | **Medium** | Plan "Bundled runtime libraries" | It records the false premise from RT-213 as a standing constraint |
| MP-4 | **Low** | Plan v0.2.0 split | The overnight/TJ split is clean except for the price verification (RT-221) and the lock replan (RT-201), which are hidden TJ dependencies |

**Count by severity:** Critical 2 · High 8 · Medium 14 (11 Draft + 3 plan) · Low 7 (6 Draft + 1 plan) — **31 total**.

---

## 2. Draft PRD findings (detail)

### RT-201 · Critical · §5.5, §7 R-2, T4: the judge extra cannot reach Anthropic as locked
- **Evidence:**
  - `uv.lock`: `dspy 3.5.0` depends on `anyio, cachetools, certifi, cloudpickle, diskcache, gepa,
    json-repair, jsonschema, orjson, pydantic, pyyaml, regex, requests, tqdm`;
  - `litellm`, `anthropic` and `openai` are **absent** from the lock;
  - dspy's cached metadata (`~/.cache/uv/wheels-v7/pypi/dspy/3.5.0-py3-none-any.msgpack`) declares
    `anthropic>=0.18.0,<1.0.0 ; extra == 'anthropic'` and `litellm>=1.65.8,… ; extra == 'litellm'`;
  - `pyproject.toml`: `judge = ["dspy>=3.4.1"]`, with no extra selected;
  - `DspyJudge.evaluate` calls `self._dspy.LM(f"anthropic/{self.model}")` (`gates/judge_dspy.py`),
    and its `except Exception` turns the resulting ImportError/provider error into
    `JudgeError(kind="other")`.
- **Impact:**
  - T4 will run, every judge will error, and every bundle will escalate;
  - with RT-205, the golden run stops at step 2;
  - the Draft treats this as a contingency to discover at T4 (§5.5). It is a certainty today, and
    T4 is TJ's paid time.
- **Recommendation:**
  - Resolve decides the lock change **now**, as a planned slice with a licence check, not a T4
    replan.
  - Pick `dspy[anthropic]` (adds the `anthropic` SDK, MIT, plus its deps) or `dspy[litellm]`, and
    record which provider prefix dspy 3.5 expects for each.
  - Verify each new package's licence under ADR-0002 rules. litellm's source tree carries an
    `enterprise/` directory under a non-OSS licence, so its wheel contents must be checked before
    admission.
  - This contradicts the Draft's §6 "no package to `uv.lock` without a replan". Make it the replan,
    up front.
  - If TJ prefers no lock change in v0.2.0, T4 must be cut from the tag gate, and the plan's
    Done-when changes. That is a TJ question: route it via `advisor-lead@kernel`.

### RT-202 · Critical · §5.4 Budget, US-208: the cap fails open on errored calls
- **Evidence:**
  - `JudgeError` (`core/models.py`) has no token or cost fields, and H6 forbids adding them;
  - `EnsembleResult` sums `input_tokens`/`cost_usd` over `JudgeVerdict`s only
    (`gates/judge.py`, `verdicts = [o for o in everything if isinstance(o, JudgeVerdict)]`);
  - the Draft charges "after each verdict". A `parse_failure` (the provider answered, money spent),
    a `usage_unavailable`, or a timeout after the provider billed are all spend the meter never
    sees.
- **What-if:**
  - the model keeps returning an unparseable verdict, so 100% of calls are `parse_failure`;
  - the meter stays at $0 and the cap never trips.
- **Recommendation:**
  - The `BudgetMeter` charges **inside `DspyJudge`**, from the provider usage, immediately after the
    LM call returns and **before** parsing, whatever the outcome.
  - If usage is unavailable on a call that reached the provider, charge a **conservative ceiling**:
    `max_tokens × output price + an input estimate`, from the prompt length.
  - Never charge zero.
  - Keep the cost of errored calls in the meter and in `cost.json` (no protocol change needed: the
    meter holds it, not `JudgeError`).
  - Add a test: a stub dspy returns garbage with usage, then asserts that the meter was charged and
    the next call is refused.

### RT-203 · High · §5.4 Budget: one cap per ensemble, not per process
- **Evidence:**
  - `curate/bootstrap.py:237` does `ensemble = ensemble or build_ensemble(load_config(root))`;
  - `cli.py:355` builds another for the Curator;
  - the live golden run exercises both (step 2 bootstrap; steps 5-8 curator);
  - "injected into `build_ensemble`" with "per process" leaves it unclear whether two calls share
    one meter.
- **Recommendation:**
  - Make the meter a process-wide singleton obtained by `get_budget_meter()`, initialised once from
    env or config. Alternatively, require the live test to build one meter and inject it into every
    ensemble.
  - Test: two `build_ensemble` calls share the spent total.
  - State the overshoot bound: the check runs before a call, so spend can exceed the cap by at most
    one call's maximum cost. Size the ceiling from `max_tokens`.

### RT-204 · High · §5.4, US-207/208: the price and cap guards live only in `validate`
- **Evidence:**
  - US-207 checks prices only in `hakf validate`;
  - the live tests (T4) never call `validate`;
  - `resolve_model` (`gates/judge_config.py`) lets `HAKF_JUDGE_MODEL__<NAME>` swap in any model at
    run time;
  - the Draft does not say what `cost_usd` is for an unpriced model at run time.
- **What-if:**
  - `HAKF_LIVE_MAX_USD=abc`: the parse failure is undefined;
  - `HAKF_LIVE_MAX_USD=nan`: `spent >= nan` is always False, so the cap is gone;
  - `HAKF_LIVE_MAX_USD=-1` or `inf`: undefined.
- **Recommendation:**
  - `DspyJudge` refuses before the provider call, with `JudgeError(kind="other", detail="unpriced_model")`,
    when its resolved model has no price.
  - Parse the cap strictly: a finite float `> 0`, else a hard error at meter construction (the live
    test fails and does not skip).
  - `unverified: true` prices must not be usable live without an explicit `HAKF_ACCEPT_UNVERIFIED_PRICES=1`
    set by TJ (see RT-221).
  - Tests cover each of these.

### RT-205 · High · US-210, D-205, T4: the live golden run cannot "record divergence" past a gate
- **Evidence:**
  - mission §5.9 steps 2, 6 and 8 each need a human `approve`;
  - `approve._check_accepted` refuses any node whose verdict is not `CONFIDENT_ACCEPT`
    (`curate/approve.py`), and `_aggregate` escalates on any `JudgeError` or `ESCALATE`;
  - with real judges (or RT-201's errors), step 2 can fail, and steps 3-12 depend on rev 1;
  - the same holds for step 5: a live NLI SKIP instead of NOVEL_EXTENSION gives no SOP version, so
    step 6 has nothing to approve;
  - step 11's "one fewer does not promote" assertions are route-dependent, and the Draft does not
    say whether step 11 uses live NLI.
- **Recommendation:**
  - Choose and specify one of these:
    - **shadow mode** (recommended): the mock scorer and judges drive state through all 12 steps, as
      offline. At each Stage B and judge point, the live scorer and judges also run on the same
      inputs, and their outputs are recorded in `route_diff.json`/`verdicts.json`. The divergence
      record is then complete and the run always finishes.
    - **live-drive with stop-and-record**: the run stops at the first gate that the live outcome
      blocks and records `stopped_at_step`. That is honest but gives a partial diff.
  - State step 11's scorer explicitly.
  - Recompute the spend for the chosen mode (RT-225).

### RT-206 · High · §3 slice 1 F3, D-207: discard launders trust and races approve
- **Evidence:**
  - node-free bundles carry R4 demotion `events` and `escalations`, and `_carry_forward` moves stale
    events into a `carried_forward` bundle (`curate/approve.py:120-147`);
  - discarding that bundle makes its demotions vanish, so a template that should drop to HITL keeps
    its HOTL status;
  - `_pending_for` (`approve.py:150`) iterates `store.list_bundles()`, the store-level list, which
    still contains discarded bundles. A discarded bundle with escalations would keep blocking HOTL,
    the opposite failure;
  - discard appends to `discarded.jsonl` with no stated lock, so `approve` can read "not discarded"
    and promote after the record lands.
- **Recommendation:**
  - `discard` **refuses** a bundle that carries `events` (R4 demotions), or first carries them forward
    (reuse F2), so a demotion can never be discarded.
  - Escalations may be discarded only with a non-empty `reason`, which is recorded.
  - Discard and approve share one lock (RT-207). Approve re-checks the discard log under that lock.
  - Define `is_discarded(root, id)` once, and use it in `approve`, `auto_promote`, `_pending_for`,
    `cli list`, the MCP surface and `bench`.
  - Test: discard a bundle with a demotion event, then the call refuses or the demotion still
    applies.
  - Also specify that EmptySeed (US-215) tells the user to `hakf discard` the empty seed. Otherwise
    its escalations block the next bootstrap's auto-promote via `_pending_for`.

### RT-207 · High · §3 slice 1 F2: "under the store's writer lock" vs H6
- **Evidence:**
  - the lock is `GitMarkdownStore._locked()` (`store/git_markdown.py`), a private method;
  - the `HypergraphStore` ABC (`store/base.py`) exposes only
    `current/read/stage_bundle/promote/list_bundles`;
  - `approve.py` is typed against the ABC (`_open_store(... store: HypergraphStore | None)`);
  - `stage_bundle` itself does not take the lock (checked in `git_markdown.py`), so nesting would not
    deadlock today, but `flock` is per open-file-description, and a future `stage_bundle` that locks
    would.
- **Recommendation:**
  - Use a **curate-owned sidecar lock**: `graph/.staging/.curate.lock`, `fcntl.flock`, a separate
    file, held by `_carry_forward`, `discard` and the discard check in `approve`.
  - The dedupe key is the sha256 of the canonical JSON of the sorted `events + escalations`.
  - Do not touch the ABC, and do not reach into `_locked`.
  - The two-process test (US-213) uses `multiprocessing` with a barrier, not threads (flock is
    per-process).

### RT-208 · High · §7 R-2/R-3: the uv-cache mitigation is not available
- **Evidence:**
  - `find ~/.cache/uv/archive-v0 -maxdepth 3 -name dspy -o -name sentence_transformers` finds
    nothing;
  - the only dspy artefact is the metadata msgpack;
  - `.venv` has neither package;
  - the overnight build has no network, so R-2/R-3 cannot be "pinned from the wheel source".
- **Recommendation:**
  - Pin the stub tests to what HAKF **passes**: kwargs, `track_usage`, `cache=False`.
  - Add a **live preflight** to T3/T4 (the first live assertion) that introspects the real
    `CrossEncoder.__init__` signature and `dspy.LM`/`Prediction.get_lm_usage`. It fails loudly with
    the mismatch, before any spend.
  - State plainly in the slice reports that these two facts stay unverified until TJ's run.
  - The §2 confidence should drop accordingly.

### RT-209 · High · D-204, §5.8: the "never downloads" barrier for live tests
- **Evidence:**
  - `tests/conftest.py:51-57` lifts the socket guard for every `live` test when `HAKF_LIVE=1`;
  - the T3 command sets `UV_OFFLINE=1` (uv only), not `HF_HUB_OFFLINE`;
  - the T4 command sets neither;
  - `huggingface_hub` reads `HF_HUB_OFFLINE` at import time, so a fixture that sets it after import
    is too late.
- **Recommendation:**
  - Add a second marker, `live_offline` (calibration, triage bench), that keeps the socket guard
    **on**, so "no download" is enforced, not assumed.
  - For T4, which needs network for Anthropic only, set `HF_HUB_OFFLINE=1` and
    `TRANSFORMERS_OFFLINE=1` in the runbook command, and assert them at test start (fail, not skip,
    when unset).
  - Pass `trust_remote_code=False` explicitly in the adapter and pin it in the stub test (RT-219).

### RT-210 · High · §6, Phase 3: candidate outputs are not ignored by git
- **Evidence:** `.gitignore` has no `tests/candidate_outputs/` entry, and the HACF-managed block
  does not add one.
- **Impact:** one `git add -A` by any seat commits live verdicts, costs and run metadata, against the
  §6 rule and the Phase-3 human gate.
- **Recommendation:**
  - Slice 6 adds `tests/candidate_outputs/` to `.gitignore`.
  - Also add a test asserting `git check-ignore tests/candidate_outputs/x` succeeds.
  - Consider rejecting `HAKF_NLI_DEV` paths inside the repo root (a dev file under the tree is one
    `git add` from redistribution of CC BY-SA text).

### RT-211 · Medium · slice 1 F1, §5.2: F1 edits a file the Draft does not list
- **Evidence:**
  - the kind filter is `BLOCKING_KINDS = frozenset({"gap", "patch", "contradiction_rejected"})` at
    `queue/resolutions.py:18`, used by `unresolved_flags` (line 78) and by
    `approve._attributed_resolving` (`approve.py:186`);
  - `queue/**` is node `hakf_connectors`;
  - `test_trust.py:150` is confirmed: `flag("f4", "ratification_missing", ["n1"])  # does not block`.
- **No regression today:**
  - `stage_a._flag_unratified` emits `ratification_missing` with **no** `node_refs`, and the MCP
    `_flag` accepts only `gap|patch`;
  - so R-8's "behaviour unchanged until a producer attaches refs" holds.
- **Recommendation:**
  - Name `queue/resolutions.py` and `hakf_connectors` in slice 1.
  - Change the rule in **one** place (drop the kind check, keep the `resolved` check). Both the
    count and the resolving-subtraction then move together.
  - Add a test that `_attributed_resolving` counts a resolving `ratification_missing` flag with refs,
    so the ledger arithmetic stays balanced.

### RT-212 · Medium · §5.2: the blast radius and node ownership are mis-stated
- **Evidence:** the ledger `files:` globs: `hakf_scaffold` owns `tests/live/**` and `licenses/**`;
  `hakf_golden_slice` owns `benchmarks/**`.
- **Impact:**
  - the Draft's file list omits `queue/resolutions.py`, `licenses/allowlist.toml`,
    `tests/unit/test_licences.py`, `.gitignore`, `pyproject.toml` (RT-201) and `config/prices.yaml`;
  - the `impact` run above puts `hakf_core_models` and `hakf_scaffold` in the radius, which the
    Draft omits;
  - a new `hakf_live` node claiming `tests/live/*` double-owns the glob.
- **Recommendation:**
  - Re-run `hyper_ledger.py impact --files` with the full list.
  - Either put `src/hakf/live/**` alone in `hakf_live` and leave `tests/live/**` with `hakf_scaffold`,
    or move the glob explicitly in the same slice.

### RT-213 · Medium · §5.6, Q4 A: the bundled-runtime pin has no defined observable
- **Evidence:**
  - in `.venv` (py3.12, numpy 2.5.5), `numpy.libs/` contains only `libscipy_openblas64_-4b78795a.so`;
  - `ldd` shows only libc, libm and libpthread, so there is no separate `libgfortran`/`libquadmath` `.so`;
  - numpy's `LICENSE.txt` (line 131) bundles a "GCC runtime library libgfortran" notice, and does not
    mention libquadmath;
  - the lock has 3 numpy and 3 scipy versions, one per Python fork, and darwin wheels differ
    (libgcc_s);
  - scipy is not installed, so its set is unverified here.
- **Recommendation:**
  - Honour TJ's Q4 A (accept and record), but define the pin as: for each locked numpy/scipy
    **version**, the set of third-party runtime notices named in that wheel's licence file, recorded
    per allowlist entry.
  - The test compares the allowlist notes against a committed table, not against a live wheel
    (offline).
  - The builder fills the table from wheels it can inspect, and marks the rest
    `pending TJ review`, as for Q5.
  - Fix the "exactly libgfortran + libquadmath" wording.

### RT-214 · Medium · §8, D-201: H6 is not mechanically verifiable as specified
- **Evidence:**
  - `JudgeError`/`JudgeVerdict` live in `core/models.py`, which is absent from the §8 `git diff`
    path list;
  - `nli.py` will change (the adapter is in the same file), so the diff is never empty, and "no
    change to a protocol signature" is a human judgement.
- **H6 itself holds as designed:**
  - `kind="other"` + `detail` stays inside the closed `Literal` (`core/models.py:152`);
  - discard as a Tier 2 record adds no ABC method.
  - The cost of that design is that `detail` strings become a de-facto API: `budget_exceeded`,
    `usage_unavailable`, `unpriced_model`.
- **Recommendation:**
  - Add `tests/unit/test_protocols_frozen.py`. It snapshots `inspect.signature` of `NLIScorer.score`,
    `Judge.evaluate`, `Embedder.embed`, `NodeSynthesizer.*`, the `HypergraphStore` abstract methods,
    and `JudgeError.model_json_schema()`/`JudgeVerdict.model_json_schema()`, against a committed JSON.
  - Define the reserved `detail` values as module constants, and have consumers match on prefixes.

### RT-215 · Medium · §5.4 cost, R-2: the dspy cache and usage tracking
- **Evidence:**
  - `dspy` is locked with `diskcache` (lock deps), so the LM cache is on by default;
  - `DspyJudge` builds `dspy.LM(...)` with no `cache` argument;
  - usage in dspy 3.x is surfaced via `track_usage`/`Prediction.get_lm_usage()`, which the Draft does
    not name.
- **What-if:** TJ re-runs T4. Cached responses come back with empty usage, so every verdict becomes
  `usage_unavailable` → JudgeError, and the "live" rerun is actually a replay that also writes prompts
  to `~/.dspy_cache`.
- **Recommendation:**
  - The adapter passes `cache=False` and enables usage tracking.
  - The stub test pins both.
  - The live preflight (RT-208) verifies the usage path.

### RT-216 · Medium · US-211: the secret check is too narrow
- **Evidence:** `DspyJudge` puts `f"{type(exc).__name__}: {exc}"` into `JudgeError.detail`, which is
  written to `verdicts.json`. Provider and client exceptions can echo partial or masked keys and
  request metadata. An exact-value comparison misses `sk-ant-…XXXX`.
- **Recommendation:**
  - Redact `detail` at construction: strip anything matching the key's first or last 6 characters
    and `sk-[A-Za-z0-9_-]{8,}`.
  - Have the post-run check scan for any ≥8-character substring of every env value whose name
    matches `*KEY*|*TOKEN*|*SECRET*`, comparing in memory and never printing.
  - Truncate `detail` to a fixed length.

### RT-217 · Medium · §5.4 live env: skip-on-missing under `HAKF_LIVE=1`
- **Recommendation:**
  - When `HAKF_LIVE=1` and a live test is selected, a missing input (dev file, weights,
    `ANTHROPIC_API_KEY`) **fails** with a named reason.
  - Skipping is reserved for `HAKF_LIVE` unset.
  - Otherwise, T3's evidence can be a green run that produced nothing.

### RT-218 · Medium · §5.4 triage.yaml: shape migration and merge semantics
- **Evidence:** `load_triage_config` deep-copies `TRIAGE_DEFAULTS` and merges the file over it
  (`curate/triage.py:58-78`).
- **Impact:**
  - once defaults use the new shape, a v0.1.0 file (top-level `nli.temperature`) merged over them
    has **both** shapes, and the Draft does not say which wins;
  - a user file listing one model also inherits the default's second model.
- **Recommendation:**
  - Specify the rules:
    - if top-level `nli.temperature`/`label_order` exist and `nli.models` is absent in the **file**
      (not the merged result), map them to `nli.model`'s entry;
    - if both are in the file, it is a `hakf validate` error;
    - `models` replaces, and does not merge.
  - Add tests for each case.

### RT-219 · Medium · §5.4, US-201: the weights revision is not pinned
- **Recommendation:**
  - Add `revision: <commit sha>` per `nli.models.<id>` entry, passed to `CrossEncoder` alongside
    `local_files_only=True`, `token=False` and `trust_remote_code=False`.
  - `calibrated` records `model_revision`.
  - `hakf validate` warns when `calibrated.model_revision != revision`.
  - T1 downloads that revision (`hf download … --revision`).
  - Without this, a later `hf download` silently changes the weights under a fitted T\*.

### RT-220 · Medium · US-203: label-order detection holes
- **Recommendation:**
  - Evaluate all 6 permutations every run, and report each one's accuracy.
  - Set `label_order_suspect` when the configured order is not the arg-max permutation by a margin
    (e.g. 0.05). Drop the fixed 0.5/0.8 band.
  - When suspect: exit 3, **no `proposed_patch`**, and T\* reported as invalid. A T\* fitted under
    wrong labels is meaningless.

### RT-221 · Medium · §5.4 prices: verification is impossible overnight
- **Recommendation:**
  - Say so. The overnight builder writes the three default entries as `unverified: true` with
    `source: null`.
  - Add T0 (TJ): confirm the prices (or accept unverified) before T4.
  - The live preflight refuses unverified prices unless TJ sets an explicit override (RT-204).
  - Pricing for `claude-*-5-5` must not come from a model's memory.

### RT-222 · Low · §5.5: wrong lock versions
- **Evidence:** the lock forks by Python version. For py≥3.11 on Linux it pins `torch 2.15.0+cpu` and
  `onnxruntime 1.32.0`. The Draft's `2.14.1`/`1.23.2` are the py<3.11 fork. `.venv` is 3.12.
- **Recommendation:** cite the fork, or say "the locked CPU torch".

### RT-223 · Low · US-201, §5.4: calibration seams
- **Recommendation:**
  - Define how offline tests drive the CLI: `--scorer mock` with a logits table, or an internal
    `fit_temperature(logits, labels)` function tested directly and a thin CLI tested via a fake
    scorer.
  - Use one canonical text form for the split hash (reuse `pair_key`'s normalisation, or say raw).
  - Fix the synthetic test's sample size and seed (e.g. n=5000, seed 0) so "within 0.1" is not flaky.
  - Specify dedupe: identical pairs with conflicting gold labels across MNLI/SNLI.

### RT-224 · Low · §3 slice 5: the baseline path
- **Evidence:** `bench.write_baseline` writes `BASELINE_RELPATH` (v0.1.0) unconditionally.
- **Recommendation:** add a `--out` (or versioned) path, and keep `baseline-v0.1.0.json`
  byte-identical (test).

### RT-225 · Low · Q2/Q6 rationale: the estimates predate Q1 B and pairwise
- **Recommendation:**
  - Recompute the T3 work: ~19.6k pairs × 2 models on CPU. Set `batch_size` and `max_length` in
    config, because ModernBERT's 8k context drives memory.
  - Recompute the T4 calls: `JudgeEnsemble.run` re-judges the parent when one is given, so steps
    6 and 8 cost 2× per node.
  - Put both estimates in the runbook.

### RT-226 · Low · §5.4 layout
- **Recommendation:**
  - Make `run_id` session-scoped (one dir per pytest invocation).
  - Add `transcript.jsonl` to the layout or drop it from T4.
  - Replace "dataset text beyond 0 example pairs" with "no dataset text".

### RT-227 · Low · §2: the confidence text contradicts itself
- **Recommendation:** fix the arithmetic. Given RT-201/202/205/208, a fair pre-resolve score is 7/10.

---

## 3. Section analyses (per the skill)

### §1 Introduction & Goals Analysis
* **Clarifying Questions:** Is "nothing in v0.2.0 needs network … to build or test" still true once
  RT-201 forces a lock change? (Building is fine, but `uv lock` needs network, so that slice needs TJ
  or a network grant.)
* **What-If Scenarios:** The overnight build closes slices 1-7, and T4 then fails on the missing
  provider. The tag is blocked on work nobody planned (RT-201).
* **Points for Improvement:** Name the lock change as a known prerequisite of T4 in the problem
  statement.

### §2 Confidence Mandate Analysis
* **Clarifying Questions:** Which of R-2/R-3 can be verified offline at all, given RT-208?
* **What-If Scenarios:** The confidence is taken at face value, and resolve skips the R-2 decision.
* **Points for Improvement:** RT-227. Downgrade until RT-201/208 are resolved.

### §3 Scope Analysis
* **Clarifying Questions:**
  - Does `discard` act on carried bundles?
  - Who discards an empty seed (RT-206)?
  - Which node owns `src/hakf/live/`?
  - Is step 11 on live NLI?
* **What-If Scenarios:**
  - Discard erases a demotion (RT-206).
  - Two curators race the carry-forward (RT-207).
  - A typo'd dev path gives a green T3 (RT-217).
* **Points for Improvement:** RT-206, RT-207, RT-211, RT-213, RT-217. Add a T0 (TJ price check)
  and the lock-change slice.

### §4 User Stories Analysis
* **Clarifying Questions:**
  - US-208: "the call that would start after metered spend ≥ C". Is spend metered per process or
    per ensemble (RT-203)?
  - US-210: what happens when a gate blocks (RT-205)?
* **What-If Scenarios:**
  - US-211 passes while a partial key sits in `verdicts.json` (RT-216).
  - US-206 passes while errored calls go unmetered (RT-202).
* **Points for Improvement:**
  - Add US stories for:
    - unpriced at run time (RT-204);
    - cap parsing (RT-204);
    - discard-with-events refused (RT-206);
    - the frozen-protocol snapshot (RT-214);
    - `.gitignore` (RT-210);
    - `cache=False` (RT-215).

### §5 Technical Specifications Analysis
* **Clarifying Questions:**
  - Which dspy provider extra?
  - What is the merge rule for triage.yaml (RT-218)?
  - What is the weights revision (RT-219)?
* **What-If Scenarios:**
  - `HAKF_LIVE_MAX_USD=nan` (RT-204).
  - The weights are re-downloaded at a new revision (RT-219).
  - A cached dspy response (RT-215).
  - A socket opened during T3 (RT-209).
* **Points for Improvement:** RT-201–RT-209, RT-212–RT-226.

### §6 Negative Constraints Analysis
* **Clarifying Questions:** "DO NOT add any package to `uv.lock` without a replan". Will resolve
  pre-authorise the RT-201 replan?
* **What-If Scenarios:** "DO NOT commit candidate outputs" with no `.gitignore` (RT-210).
* **Points for Improvement:**
  - Add the following constraints:
    - DO NOT charge zero for a provider call that returned;
    - DO NOT run a live judge with an unpriced or unverified model;
    - DO NOT discard a bundle carrying R4 events;
    - DO NOT set `trust_remote_code=True`.

### §7 Risks Analysis
* **Clarifying Questions:** R-2's mitigation depends on a cache that is empty (RT-208). What is the
  real mitigation?
* **What-If Scenarios:** R-1 (mocks pass, real models fail) cannot close if the live run dies at
  step 2 (RT-205).
* **Points for Improvement:**
  - Make R-2 a fact plus a slice (RT-201).
  - Add the following risks:
    - R-10, the cap fails open (RT-202/203/204);
    - R-11, trust laundering via discard (RT-206);
    - R-12, weights drift under T\* (RT-219).

### §8 Success Metrics Analysis
* **Clarifying Questions:** Who judges "no change to a protocol signature"?
* **What-If Scenarios:** The `git diff` shows the `nli.py` adapter changes, and the reviewer waves
  them through, including an accidental `score()` change.
* **Points for Improvement:**
  - RT-214: a snapshot test.
  - Add "`.gitignore` covers candidate outputs".
  - Add "the meter charged every provider call".

---

## 4. Master Living Plan findings

### MP-1 · Medium · Header, v0.1.0 block, Change Log: the v0.1.0-done record is stale
- **Evidence:**
  - the plan says "Closed at `f82eb52`" and "The push is held on a TJ trailer question (row
    `…084729…`)";
  - per the lead's brief, v0.1.0 is merged to `main` (73fac65), tagged `v0.1.0` and pushed, and TJ
    approved a message-only rewrite (f82eb52 → 6c63702, sha map in
    `missions/release-0.1.0/NOTES.md`);
  - I verified that `git diff --stat f82eb52 6c63702` touches only `NOTES.md` (+6).
- **What is accurate:**
  - "17 slices, all audited";
  - 443/4, which I reproduced;
  - "15 nodes, all clean".
- **Recommendation:**
  - Record the rewrite, the merge, the tag and the push, with shas.
  - Cite `6c63702` as the v0.1.0 base, and keep `f82eb52` only as "pre-rewrite".
  - Drop "push held".

### MP-2 · Medium · v0.2.0 Done-when is not testable as written
- **Recommendation:**
  - "Triaged": each `route_diff.json` divergence has a Change Log line naming the claim hash,
    mock→live route and a disposition (`accept-live` | `threshold-v0.5.0` | `bug`).
  - "T\* fitted": a TJ-applied T\* exists in `config/triage.yaml` for `-base`, with
    `calibrated.model_revision` set, `ece_after ≤ ece_before` and `label_order_suspect: false`.
  - H6: the snapshot test from RT-214 passes.
  - The live golden run completed all 12 steps (in shadow mode, RT-205), or recorded `stopped_at_step`
    with TJ's sign-off.

### MP-3 · Medium · The "Bundled runtime libraries" constraint states a false premise
- **Recommendation:** reword it per RT-213. TJ's acceptance stands, but it should cover "the
  third-party runtime notices each locked numpy/scipy wheel declares", not a fixed two-library set.

### MP-4 · Low · The overnight/TJ split hides two TJ dependencies
- **Evidence:**
  - the split is otherwise clean: T1-T5 are TJ's, and slices 1-7 are offline;
  - but price verification (RT-221) and the provider lock change (RT-201: `uv lock` needs network
    and a licence check) are TJ- or grant-dependent and are not listed.
- **Recommendation:** add T0 (prices) and name the lock replan's owner and when it runs.
- **Follow-up placement is otherwise sensible:**
  - `domain` key → v0.3.0;
  - multi-paragraph chunks → v0.4.0;
  - model synthesizer and real Embedder → v0.4.0;
  - ONNX/GPU and threshold retuning → v0.5.0;
  - allowlist review → v0.8.0 gate.

---

## 5. Next step

Run `/hyper-resolve` to triage these findings into the v0.2.0 mission. Two items need a decision
before slices compile:
- **RT-201:** the provider lock change, which is plausibly a TJ question (lock change in v0.2.0, or
  cut T4 from the tag gate);
- **RT-205:** shadow mode vs stop-and-record.
