---
id: OPR.0.3.2.7
slice: 07-kinetic-body-and-watch-stop
mission: release-0.3.2
status: active
stage: wip
verified: "2026-11-26 against scaffold (hyper_scope slice create)"
created: "2026-11-26"
intent: "Under TJ's one-time scoped exception to ADR-0023, keep the matched node's Kinetic Projection body (and any superseding claim) on a new version by updating, restoring or appending only the Owner/Decision authority lines in synth.py _kinetic, and stop hakf watch slack from a signal by a plain flag instead of Event.set in cli.py, turning the two D32-0401 strict xfails into regression tests."
depends_on: [OPR.0.3.2.6]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: hakf_curator
parent: null
hacf_touches: [src/hakf/curate/synth.py, src/hakf/cli.py, tests/unit/test_curator.py, tests/unit/test_surface.py, tests/integration/test_mutation_routing.py, missions/release-0.3.2/NOTES.md]
hacf_oracle: [[nice, "-n", "10", env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: [ADR-0023, ADR-0028]
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Keep the Kinetic Projection body on a new version; stop the watcher by a flag

## Intent

Fix two product defects found by v0.3.2's own tests, under **TJ's one-time, scoped exception to ADR-0023 /
R31-07** (mission §5.0 R32-30, R32-31). Everything else in v0.3.2 still changes no `src/` file.

TJ's decision, quoted (advisor row `qitem-20261126195134-c24c136be114e911`):
- D32-0401: **"Scoped exception in v0.3.2 (Recommended)"**: one replanned slice changes only
  `src/hakf/curate/synth.py` `_kinetic` (keep the section body, append or update the Owner/Authority lines)
  plus its unit tests; the 2 strict xfails become regression tests; fixed before the v0.3.2 tag.
- D32-0402: **"Yes, include it (Recommended)"**: the one-line `watch_slack` signal-handler fix
  (`src/hakf/cli.py:652`, a flag the poll loop sees) in the same slice, with its own test.
- The exception covers only these two `src/` changes; ADR-0023 stays CANON otherwise.

Context the builder needs:
- **Authority:** mission §5.0 R32-30..R32-32; NOTES "Slice 04 mutation routing" (D32-0401, repro);
  `missions/release-0.1.0/SPEC.md` §5.4 (the synthesizer field map: sections come from the claims; no rewrite
  of the Kinetic Projection is named); the slice 01 handoff and audit rows for D32-0402
  (`qitem-20261126133333-ccd13c19`, `qitem-20261126133757-acb52894`); the slice 07 light red team (copy at
  `~/.hacf/metis-hakf-hacf/drafts/release-0.3.2/slice07/RedTeam_Report.md`, RT-0701..RT-0709, disposed in R32-32).
- **Ledger:** `hakf_curator` (`src/hakf/curate/synth.py`), plus `hakf_surface` (`src/hakf/cli.py`). No new
  file, no new import beyond the standard library, no contract change (`Node`, `Judge`, `PacketItem`,
  `Workflow` are unchanged).
- **`<base>`** in this slice is the sha on this slice's PROGRESS `executing - Start <sha>` line: the head
  when execute starts, after slice 06's audit commit.
- **Offline test command:** `nice -n 10 env UV_OFFLINE=1 uv run --frozen pytest -q tests/unit/test_curator.py
  tests/unit/test_surface.py tests/unit/test_context_packets.py tests/integration/test_mutation_routing.py
  tests/integration/test_e2e_golden_8.py tests/integration/test_golden_slice.py
  tests/integration/test_cassette_golden_offline.py tests/integration/test_cassette_replay.py`. No network,
  no keys. (`test_cassette_replay.py` skips until TJ promotes cassettes; that skip is expected.)
- **Tier A budget (lead, slice 06 audit):** the full suite measured 114.19 s on a quiet host against the
  120 s Tier A bound. Keep the new tests fast:
  - reuse one published copy per module where the slice 04 harness does;
  - add no golden runs;
  - put the full-suite wall time before and after in NOTES.

## 1. The Confidence Mandate

**Score: 9/10.** Both defects have a named line, a repro and a test that already fails for the right reason.
Resolve prototyped the req 2 rule in a scratch clone at `c783842` (never in the repo; reverted). With it:
- the two strict xfails XPASS;
- `test_cassette_golden_offline.py` passes with `FULL_CALLS_DIGEST` and `FULL_IDS_DIGEST` unchanged;
- Golden 8, the golden slice, the curator and the packet tests pass.

Held back: a builder's implementation can differ from the prototype. Req 11 makes a digest move a stop,
never an edit.

## Mini-requirements

1. **D32-0401 root cause.** `TemplateFillSynthesizer._kinetic` ends with
   `sections[KINETIC_SECTION] = f"Owner: {owner}\nDecision authority: {authority}"`. It runs after `_replace`
   / `_append` have edited the sections, so it throws away the matched node's procedure body and any
   superseding claim placed there. The gold v1 Kinetic Projection bodies hold procedure bullets and **no**
   Owner/Authority lines; owner and authority live in the `kinetic_projection` front matter.
2. **D32-0401 fix (inside `_kinetic`; no new helper in `synth.py`).** Compute `owner` / `authority` exactly as
   today (labelled line in the source, else the prior projection; `SynthesisIncomplete` when missing). Let
   `body = sections.get(KINETIC_SECTION, "")` (already edited by `_replace` / `_append`) and
   `before = matched.sections.get(KINETIC_SECTION, "")` (empty with no match). Then:
   - **Empty body**, meaning the key is missing or `not body.strip()` (a new node, or a whitespace-only
     section): write the two lines exactly as today. New-node output is byte-identical
     (`test_labelled_lines_fill_the_kinetic_projection` stays green).
   - **Non-empty body**, handled per label (Owner with `_OWNER_RE`, then Decision authority with `_AUTH_RE`):
     - **update:** if `body` has a matching line, replace the value of the **first** matching line in place,
       keeping its bullet prefix and position. Later duplicates are left as they are.
     - **restore (RT-0701):** else, if `before` had a matching line (so `_replace` removed it), append
       `<Label>: <value>`.
     - **append:** else, if the source states that label with a value different from the prior projection's
       (or there is no prior), append `<Label>: <value>`.
     - **otherwise** leave the body alone. A source stating the prior value adds nothing.
     - Appended lines go at the end of the body, each joined by a single `\n`, Owner before Decision
       authority.
   - Return value unchanged: `{**prior, "owner_role": owner, "decision_authority": authority}`.
   - No other function in `synth.py` changes. `supersedes_dimension == "kinetic"` for a claim `_replace`
     put in the Kinetic Projection is correct, because the superseded sentence was there. Keep it.
3. **D32-0401: the seven affected kinetic nodes** (NOTES). For the `MUT-TEMP` higher cases (the delta file is
   the claim plus a newline, with no labelled lines), version 2's Kinetic Projection must equal:
   - `descriptor-reliability-sop`, `transition-state-signoff-sop` (RT-0705): an expected body written as a
     **literal** in the test: version 1's gold bullets, with the claim
     (`mutated_node(case).provenance[-1].quote_snippet`, the mutator's data) in place of the bullet it
     contradicts. Every other bullet is byte-identical to v1. The expected value must not be computed with
     `_sentences`, `_overlap` or any other synth helper.
   - `campaign-review-sop`, `cheap-first-screening-decision`, `human-signoff-retained-decision`,
     `level-of-theory-escalation-sop`, `validation-standards-sop`: version 1's body byte for byte (their
     claim lands in the Context Projection).

   This is one new test in `test_mutation_routing.py`. NOTES record the before and after for all seven.
4. **D32-0401 unit tests (`tests/unit/test_curator.py`).** Each test synthesizes against a matched kinetic node:
   - (a) the body keeps its numbered steps after an `_append`;
   - (b) a superseding claim replaces its sentence and the rest of the body survives;
   - (c) a source `Owner:` with a new value updates an existing Owner line in place, and is appended with a
     single `\n` when the body has none;
   - (d) a source stating the prior values leaves the body byte-identical;
   - (e) (RT-0701) the matched body is `Owner: X\nDecision authority: Y`, the claim contradicts the Owner line
     so `_replace` takes it, and the source has **no** labelled line. The result has the claim plus an
     `Owner: X` line;
   - (f) a whitespace-only matched body gets the two lines.
5. **D32-0401 packet effect (state it, pin it).** `context.py` emits one `kinetic_step` for owner/authority
   from the front matter, plus one per **numbered** line of the Kinetic Projection (`_STEP_RE`); MCP
   `_workflow` uses the same `_steps`. The gold bodies are `-` bullets, so their packet items are the same
   before and after. A body with numbered steps lost them on version 2 before the fix, and the
   owner/authority lines are never numbered. Pinned by `test_context_packets.py::
   test_kinetic_items_carry_owner_authority_and_each_step` (unchanged) and by a new test in
   `test_curator.py`: v2 of a numbered-step node, compiled into a packet, still yields each step as a
   `kinetic_step`.
6. **D32-0401 regression tests (RT-0708).** In `tests/integration/test_mutation_routing.py`:
   - Remove the **one** `@pytest.mark.xfail(strict=True, ...)` marker (it covers 2 cases) from
     `test_mut_temp_superseding_claim_is_in_the_new_version`. Keep its body and its `CLAIM_LOST` selection.
   - Drop the now-dead `if case.case_id not in CLAIM_LOST:` guard in the main `MUT-TEMP` test, so every
     supersede case asserts its claim is in v2's sections. This strengthens the test.
   - Reword the `CLAIM_LOST` comment to "the cases whose superseding claim lands in the Kinetic Projection
     (D32-0401, fixed in slice 07)".
   - No other line of that file changes, except req 3's new test.
7. **D32-0402 root cause.** `watch_slack` installs `lambda _n, _f: stop.set()` for SIGINT/SIGTERM.
   `threading.Event.set` takes the Event's condition lock. A Python-level handler runs in the main thread
   between bytecodes, so it can run while that same thread holds the lock inside `stop.wait()` in
   `SlackWatcher.run` (`slack.py:798`). The handler then blocks on a non-reentrant lock and the watcher hangs.
8. **D32-0402 fix (cli.py only; `slack.py` unchanged).** The handler only sets a plain attribute.
   - The stop object is `_WatchStop`, a small `threading.Event` subclass private to `cli.py`, so
     `SlackWatcher`'s type is unchanged. It has:
     - `requested: bool = False`;
     - `wait(timeout)`, which calls `super().wait(timeout)` unless `requested` is set, then returns
       `self.requested or super().is_set()`;
     - `is_set()`, which returns the same.
   - Nothing calls `Event.set` from the handler, so the poll loop sees the flag when its current `wait`
     returns: within one `WATCH_POLL_S`.
   - Restore the previous handlers exactly as today.
   - **Why a class, not one line (RT-0707):** `slack.py` is outside the exception, and its loop reads only
     the stop object's `wait`. The flag can reach the loop only through that object. NOTES say this.
9. **D32-0402 tests (`tests/unit/test_surface.py`, RT-0704).** Neither test depends on the race window.
   - (a) Monkeypatch `cli.SlackWatcher` with a wrapper that records the stop object it is given, and set
     that instance's `set` attribute to a function that raises. Monkeypatch `signal.signal` to record the
     installed handler, and set `cli.WATCH_POLL_S` small, as the existing signal tests do.
     - From the fake client's tick, call the recorded handler directly.
     - `hakf watch slack` must exit 0, with the client closed and no more than two further ticks.
     - On the old code the handler's `set` raises inside the tick: red for the right reason. On the new code
       it passes.
   - (b) The existing `test_a_signal_stops_the_watcher_closes_the_client_and_exits_0` (a delivered
     SIGINT/SIGTERM) and the child-process test pass unchanged.
10. **NOTES.** Under a new "Slice 07" heading:
    - TJ's exception, quoted;
    - both root causes;
    - why D32-0402 is a private subclass, not one line (req 8);
    - the seven-node table (req 3);
    - the cassette digests before and after (req 11);
    - the scope check output (req 12).
11. **Cassette digests (RT-0702).** `DspyJudge` sends `candidate.model_dump_json()`, which includes the
    sections, so a changed v2 body could change judge payloads.
    - Expected and measured on resolve's prototype: `FULL_CALLS_DIGEST` and `FULL_IDS_DIGEST` in
      `tests/integration/test_cassette_golden_offline.py` do **not** move.
    - If either moves, **STOP** and hand back to the lead with the failing test output. Never edit either
      constant. The lead tells TJ before R1 recording.
12. **Scope check (RT-0703).** A proof artifact runs a check at HEAD against `<base>` and records its output:
    - `git diff --stat <base> -- src/` lists exactly `src/hakf/curate/synth.py` and `src/hakf/cli.py`;
    - every new-side line of `git diff -U0 <base> -- src/hakf/curate/synth.py` lies inside the `_kinetic`
      `FunctionDef` (`lineno`..`end_lineno`, by `ast` at HEAD);
    - every new-side line of the same diff for `src/hakf/cli.py` lies inside `watch_slack` or the `_WatchStop`
      `ClassDef`.
    - A deletion-only hunk counts by its new-side position.
    - No new helper may be added to `synth.py`. `_WatchStop` is the only new top-level name in `cli.py`.

## 3. Implementation Plan (Task List)

- [x] Task 1: req 4 unit tests (red), then the `_kinetic` fix (req 2); the curator suite green.
- [x] Task 2: req 6 (remove the one xfail marker, drop the dead guard) and req 3; `test_mutation_routing.py`
  green with no xfail.
- [x] Task 3: req 5 packet test; req 11 cassette tests (digests unchanged, or stop).
- [x] Task 4: req 9(a) (red for the right reason), then the cli.py fix (req 8); `test_surface.py` green,
  including the existing signal tests.
- [x] Task 5: req 12 scope check; NOTES (req 10); the slice command, then the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** change any `src/` file other than `src/hakf/curate/synth.py` (`_kinetic` only) and
  `src/hakf/cli.py` (`watch_slack` and the new `_WatchStop` only). This is the whole of TJ's exception.
- **DO NOT** change `src/hakf/connectors/slack.py`, `src/hakf/core/context.py`, `src/hakf/mcp_server.py`,
  any model, any template, `examples/`, `evals/`, `tests/fixtures/` or `uv.lock`.
- **DO NOT** edit `FULL_CALLS_DIGEST`, `FULL_IDS_DIGEST` or any other pinned digest or expected output to make
  a test pass. A moved digest is a stop for the lead (req 11). The Golden 8 and golden-slice tests pass
  unchanged.
- **DO NOT** touch ADR-0023 or any lore file. **DO NOT** write CHANGELOG or release notes (the scribe's, at
  mission close).
- **DO NOT** weaken an assertion of `test_mutation_routing.py`. Only the xfail marker and the dead guard go.
- **DO NOT** use the network, a key, a real NLI model or a real judge.

## Proof contract

- [ ] The 2 former strict xfail cases pass as plain tests; `test_mutation_routing.py` reports 0 xfailed and
  every supersede case asserts its claim in v2.
- [ ] Req 3: version-2 Kinetic Projection asserted for all seven nodes against literals or v1.
- [ ] Req 4 (a)-(f), 5 and 9(a) tests pass. The existing signal tests, the packet test, the Golden 8 and the
  golden-slice tests pass unchanged.
- [ ] `test_cassette_golden_offline.py` passes with `FULL_CALLS_DIGEST` and `FULL_IDS_DIGEST` unchanged
  (`git diff <base> -- tests/integration/test_cassette_golden_offline.py` is empty).
- [ ] Req 12 scope check passes and its output is in proof. `git diff <base> -- uv.lock examples/
  tests/fixtures/ src/hakf/connectors/` is empty.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.3.2/SPEC.md` §5.0 R32-30..R32-32; `missions/release-0.3.2/NOTES.md` "Slice 04
  mutation routing"; `missions/release-0.3.2/slices/04-mutation-routing/proof/04-qa.md`
- `missions/release-0.1.0/SPEC.md` §5.4 (synthesizer field map)
- `src/hakf/curate/synth.py` (`synthesize`, `_kinetic`, `_replace`, `_append`), `src/hakf/core/context.py`
  (`_steps`, the `kinetic_step` items), `src/hakf/mcp_server.py` (`_workflow`), `src/hakf/gates/judge_dspy.py`
  (`evaluate`, the payload)
- `src/hakf/cli.py` (`watch_slack`), `src/hakf/connectors/slack.py` (`SlackWatcher.run`, read only)
- `tests/unit/test_curator.py`, `tests/unit/test_surface.py`, `tests/unit/test_context_packets.py`,
  `tests/integration/test_mutation_routing.py`, `tests/integration/test_cassette_golden_offline.py`

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 06 (serial build loop; see R32-30 for why not slice 04).
