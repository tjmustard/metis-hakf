---
id: OPR.0.2.0.10
slice: 10-judge-provider-lock
mission: release-0.2.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Record that dspy 3.5.0 already reaches Anthropic natively (no lock change, R232), pin that route in the live preflight, and raise the [judge] dspy floor to the verified 3.5.0 if the lock diff is one specifier line."
depends_on: [OPR.0.2.0.4, OPR.0.2.0.7, OPR.0.2.0.9]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: hakf_scaffold
parent: null
hacf_touches: [pyproject.toml, uv.lock, src/hakf/live/preflight.py, tests/unit/test_live_preflight.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Judge provider: no lock change; pin dspy 3.5.0's native Anthropic route in the preflight and the floor

## Intent

Record that the `[judge]` extra **already** reaches Anthropic as locked. dspy 3.5.0 routes
`anthropic/…` natively through its vendored `lm15`, so no provider package enters the lock (R232).
Make that fact checked rather than assumed:
- the live preflight proves an `anthropic/` LM can be built without `litellm` or the `anthropic`
  SDK;
- the `dspy` floor in `[judge]` moves to the verified version, if the lock change is metadata-only.

**Replan R232 (`HACF-Replan-Of: OPR.0.2.0.10`).** The first build of this slice halted at task 1,
before any lock change (row `qitem-20261125153130-1f93c09c`). RT-201's premise, "`[judge]` cannot
reach Anthropic as locked", is false for dspy 3.5.0. Resolve had accepted it from the cached
package metadata alone, which lists `anthropic` and `litellm` as extras and says nothing about
routing. The lead ruled: no lock change. That keeps TJ's intent ("T4 stays on the v0.2.0 tag gate")
by the narrower path. Tasks 2-5 of the first version (the extra, `uv lock` additions, allowlist
entries) are **dropped**. Task 1's evidence is kept, below.

Context the builder needs:
- **Authority:** mission `missions/release-0.2.0/SPEC.md` §5.0 R201, **R232**, R208; TJ's grant
  (row `qitem-20261125152416-0aafef068fc23309`): "Confirm in dspy 3.5.0's source which extra
  serves anthropic/ models … Stop with no lock change if any package fails. T4 stays on the v0.2.0
  tag gate."
- **Ledger:** node `hakf_scaffold` (`pyproject.toml`, `uv.lock`). Also edited: `src/hakf/live/preflight.py`
  and `tests/unit/test_live_preflight.py` (`hakf_live`, slice 9's code; slice 9's spec is audited
  and unchanged).
- **Evidence from the first build** (dspy 3.5.0 wheel, read in a scratch dir):
  - `dspy/_vendor/lm15/providers/anthropic.py` exists;
  - `dspy/clients/engines/lm15_engine.py:69` (`_model_string`) maps `anthropic/<m>` to
    `anthropic:<m>`;
  - no `import anthropic`/`import litellm` on the core client path. litellm is only the optional
    `engine="litellm"` backend (`dspy/clients/lm.py:171, 306`);
  - in a scratch env from the **unchanged** lock (`uv sync --frozen --extra judge`, neither SDK
    installed), `dspy.LM("anthropic/claude-haiku-4-5", cache=False, max_tokens=64)` resolved to
    provider `anthropic` (`AnthropicLM`), and `check_dspy()` returned `[]`;
  - `JUDGE_PROVIDER_PREFIX = "anthropic/"` is correct.
- **Lock facts:** `uv.lock` pins `dspy 3.5.0`. The `[judge]` requirement is recorded at
  `uv.lock:1119` as `{ name = "dspy", marker = "extra == 'judge'", specifier = ">=3.4.1" }`. Whether
  3.4.1 has native `lm15` routing is **unverified**.

## 1. The Confidence Mandate

**Score: 9/10.** The routing fact is verified from source and empirically, from the unchanged lock.
The preflight addition is a small extension of audited code, with stub tests. The point held back
is the floor change. `uv lock` must rewrite only the one specifier line. If it re-resolves anything
else, the floor change is reverted (requirement 3), and the slice still lands with the preflight
pin.

## Mini-requirements

1. **R232 evidence** is recorded in the slice report (the file:line list above), re-checked by the
   builder against the scratch wheel.
2. **The preflight pin:** `hakf.live.preflight.check_dspy()` additionally verifies the native route.
   - It constructs `dspy.LM(JUDGE_PROVIDER_PREFIX + "preflight-probe", cache=False, max_tokens=1)`.
     Construction only, no request; inside `try`, reporting any exception by type name only.
   - It reports `"anthropic/ route needs litellm"` if constructing it newly imported `litellm`
     (compare `sys.modules` before and after).
   - It reports `"anthropic/ route needs the anthropic SDK"` if it newly imported `anthropic`.
   - It never reads, prints or requires `ANTHROPIC_API_KEY`. If construction raises only because a
     key is absent, that is **not** a mismatch: detect it by exception type/message from dspy's code
     as read in the wheel, and record the rule in the report.
   - **Stub tests** in `tests/unit/test_live_preflight.py`:
     - a stub dspy whose `LM` imports nothing → `[]`;
     - a stub whose `LM` construction inserts `litellm` into `sys.modules` → the litellm message;
     - the same for `anthropic`;
     - a stub whose `LM` raises → a type-only message, with no exception text that could carry a key.
3. **The floor (in scope, under TJ's slice-10 grant for `uv lock`):**
   - Set `judge = ["dspy>=3.5.0"]` in `pyproject.toml`, the version whose native route is verified.
   - Then run `uv lock --offline`. If that cannot resolve, run `uv lock` (network, covered by the
     grant), **without** `--upgrade`.
   - The `uv.lock` diff must be exactly the one specifier line (`>=3.4.1` → `>=3.5.0`). Any other
     change means: revert `pyproject.toml` and `uv.lock` to HEAD, keep the floor at `>=3.4.1`, and
     report it. The slice still lands with requirements 1-2.
   - No allowlist change: no package is added.
4. **Re-verification** in a scratch env outside the repo (`UV_PROJECT_ENVIRONMENT=<scratch> uv sync
   --frozen --extra judge`, network under the grant if the env is gone): the updated `check_dspy()`
   prints `[]`. Record the output.
5. The offline suite passes, and `uv.lock` is unchanged apart from requirement 3's single line.

## 3. Implementation Plan (Task List)

- [x] Task 1 (first build, `7bcd319`): read dspy 3.5.0's LM client and record the route. Done:
  native `lm15`, no extra needed.
- [x] Task 2: the `check_dspy` native-route check and its stub tests (failing first).
- [x] Task 3: the floor change and the `uv lock` diff check (revert rule).
- [x] Task 4: the scratch-env `check_dspy()` re-verification. Then the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** add `dspy[anthropic]`, `dspy[litellm]` or any package to `uv.lock` or the allowlist
  (R232; lead's ruling).
- **DO NOT** change `JUDGE_PROVIDER_PREFIX` (verified correct).
- **DO NOT** install anything into the repo `.venv`. Use network only for requirement 3's `uv lock`
  fallback and requirement 4's scratch sync.
- **DO NOT** read, set or print `ANTHROPIC_API_KEY`, or make any request.
- **DO NOT** run `uv lock --upgrade` or accept a lock diff beyond the one specifier line.

## Proof contract

- [ ] The R232 evidence (file:line) is recorded and re-checked.
- [ ] `check_dspy` reports a litellm or SDK dependency of the `anthropic/` route (stub tests), and
  the real dspy 3.5.0 in a scratch env gives `[]`.
- [ ] The floor is `>=3.5.0` with a one-line `uv.lock` diff, or it is reverted with the reason
  recorded.
- [ ] No package added; the allowlist is unchanged.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.2.0/SPEC.md` §5.0 R201, R232
- The builder's halt report: row `qitem-20261125153130-1f93c09c`
- `src/hakf/live/preflight.py:43-66`, `pyproject.toml:29`, `uv.lock:792-795, 1119`,
  `src/hakf/defaults.py:43`

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 7 (`JUDGE_PROVIDER_PREFIX`) and slice 9 (`check_dspy`). Slice 4 is no longer relevant
  (no allowlist change), but the dependency is kept as recorded.
- Slice 11 depends on it (the runbook's T4 command needs no new extra).
