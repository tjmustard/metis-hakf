---
id: OPR.0.1.0.17
slice: 17-extend-retires-parent
mission: release-0.1.0
status: active
stage: wip
verified: "2026-11-25 against 520b92f (R44 replan: scratch-worktree run of tests/unit)"
created: "2026-11-25"
intent: "Make every new version of an existing node retire its parent in the same bundle, with the parent's valid_to equal to the new version's valid_from, so at most one version of a logical id is valid at any as_of."
depends_on: [OPR.0.1.0.10, OPR.0.1.0.12, OPR.0.1.0.16]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: hakf_curator
parent: null
hacf_touches: [src/hakf/curate/curator.py, tests/unit/test_curator.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, tests/unit], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: An extension retires its parent, with no validity overlap

## Intent

Make every new version of an existing node retire the version it replaces, in the same bundle.
Today only a supersession (`supersedes_version` set) patches `valid_to` onto its parent, so after an
extension (NOVEL_EXTENSION on a matched node) both `X@vN` and `X@vN+1` stay open, and the store and
packet layer serve both. In golden slice C this serves SOP@v1 ("5 kcal/mol", `valid_to` null)
beside SOP@v3 ("3 kcal/mol"): two thresholds for one SOP id. After this slice, at any `as_of`, at
most one version of a logical id is valid (R8, R43).

The second defect is the clock: the retired version's `valid_to` is read from a later clock call
than the new version's `valid_from`, so both versions are valid for that window. After this slice
the retired version's `valid_to` is exactly the new version's `valid_from`.

This is a replan of slice 10 (R43). Slice 10 is audited and is not edited: this slice changes its
code in place. It was itself replanned once (R44): its first build halted because the strict clock
rule failed 4 unit tests whose fixture dates run backwards, and this text now allows that fixture
correction.

Context the builder needs:
- **Authority:** mission `missions/release-0.1.0/SPEC.md`: §5.0 R43 (this change), R44 (the
  fixture-date correction), R8 (stable
  logical id, one version per id at a given `as_of`), R41 (the NOVEL `matched_ref` that makes an
  extension); §5.9 steps 5-7 and 10.
- **Where the defect is:** `src/hakf/curate/curator.py`, the end of `Curator._build`: the
  `valid_to` patch is emitted only when `node.supersedes_version is not None`, with
  `when = max(self.clock.now(), matched.valid_from)`. The new version's `valid_from` was set by the
  synthesizer from an earlier `clock.now()` (`src/hakf/curate/synth.py`, `"valid_from": now`).
- **Why the read layer is not changed (R43, the lead's decision, audit option B rejected):** serving
  only the highest version per id in the store or packet would hide the gap rather than record the
  retirement in history. The store's rule `valid_from <= as_of < valid_to` stays as it is.
- **Why `approve.py` is not touched:** it has no patch logic. Patches travel in the bundle and the
  store applies them at promote (`GitMarkdownStore._apply_patches`), the same path supersession
  already uses.
- **Ledger:** node `hakf_curator` (already registered by slice 10). Run
  `python3 .agents/scripts/hyper_ledger.py ensure-node --from-spec missions/release-0.1.0/slices/17-extend-retires-parent/SPEC.md --dimension Module`
  only if the auditor's reconciliation needs it; do not create a new node.
- **Slice 15 will go red, and that is expected.** `tests/integration/test_golden_slice.py` asserts
  that SOP@v1 is still served at revision 3 ("the finding"). This slice makes that assertion fail.
  Do not edit it: slice 15 owns that file and re-runs after this slice (R43). The oracle below runs
  `tests/unit` only for that reason.
- **The fixture dates (R44):** `seed()` in `tests/unit/test_curator.py` publishes the parent
  with `valid_from` 2026-11-25, the default of `node_data` in `tests/unit/test_provenance.py`.
  The `world` fixture clock is `FixedClock(NOW)` with `NOW` = 2026-06-01, so every child built in
  those tests has a `valid_from` earlier than its parent's. Requirement 3 rightly escalates that,
  and 4 pre-existing tests fail: `test_higher_authority_supersedes`,
  `test_resolved_flag_narrows_the_node_scopes`,
  `test_neutral_claim_extends_the_aligned_node_else_builds_a_new_one` and
  `test_stale_node_bearing_demotion_is_carried_forward_not_lost`. The old
  `max(now, matched.valid_from)` clamp hid this. Correct the fixture, not the rule: see Task 2a.
- **Reusable attempt:** the builder's first curator diff is at
  `/tmp/claude-1000/-home-tjmustard-PROJECTS-hakf/37781279-dadc-44f1-8cc8-aa422ad425fd/scratchpad/slice17-curator.patch`.
  It is a starting point, not a verified deliverable. Check it against requirements 1-3. It may
  be gone (scratch space), and then you write Task 1 from this spec.
- **Push:** never.

## 1. The Confidence Mandate

**Score: 9/10.** The change is one branch in `Curator._build`: emit the existing
`{ref, valid_to}` patch for every staged node with a matched parent, and take its time from the
candidate's `valid_from`. Patches already flow through staging, rebase and promote for
supersession, and `Node` already accepts `valid_to == valid_from`. The one known collision, the backwards fixture dates
in `test_curator.py`, is resolved by R44 and was checked: on a scratch worktree of `520b92f` with the
builder's curator patch, `tests/unit` gave 4 failed / 416 passed without the `seed()` change and
420 passed / 5 skipped with it. The remaining risk is another existing test that relied on the
parent staying open. The constraint below forbids weakening one, so any such test is a finding to
report.

## Mini-requirements

1. **Every new version retires its parent (`Curator._build`):** when a node is staged with a
   `matched` parent (outcome `extend` or `supersede`), the bundle carries exactly one patch
   `{"ref": "<matched id>@v<matched version>", "valid_to": <iso>}` for that parent. The patch has
   exactly the keys `ref` and `valid_to`, as today. A new node (`matched is None`) gets no patch.
   Escalated, rejected or duplicate candidates get no patch, as today (the patch is emitted only
   after the node is staged).
2. **No overlap (the clock fix, both outcomes):** the patch's `valid_to` is the staged node's own
   `valid_from`, exactly: no second `clock.now()` read and no `max(...)`. So for every retired
   parent, `parent.valid_to == child.valid_from`, and no `as_of` sees both.
3. **Clock regression is not clamped:** if the candidate's `valid_from` is earlier than
   `matched.valid_from` (a clock that moved backwards), do not stage the node and do not clamp the
   time. Escalate it with `ctx.escalate(tid, ref, "validity_regression", <detail>, event=False)`
   (a clock fault is not a template demotion trigger).
4. **Supersession is otherwise unchanged:** `supersedes_version`, `supersedes_dimension`, the
   compiled `supersedes` edge, routing and authority rules stay as they are. The only difference for
   a supersede is the `valid_to` value (requirement 2).
5. **The read side is unchanged:** `git_markdown.py` (`_valid`, `_apply_patches`), `context.py`
   and the surface are not edited. After this slice they serve one version per id because history
   now says so.
6. **Determinism:** the same snapshot, work items, scorer and clock give the same bundle, patches
   included.

## 3. Implementation Plan (Task List)

- [x] Task 1: `src/hakf/curate/curator.py`, `Curator._build`: emit the parent patch whenever
  `matched is not None`, with `valid_to = node.valid_from.isoformat()`; add the requirement-3
  regression escalation before the node is staged.
- [x] Task 2a (R44, the fixture correction): in `tests/unit/test_curator.py`, make `seed()` set
  `"valid_from": T0.isoformat()` in its defaults, before `**over`, so a caller's explicit
  `valid_from` still wins. `T0` (2026-01-01) is already defined there and precedes `NOW`. This is
  the only edit to pre-existing test code. It corrects a fixture date and weakens no assertion. Do
  not edit `tests/unit/test_provenance.py` or its `node_data` (other test modules import it), and do
  not change `NOW` or the `world` clock.
- [x] Task 2: `tests/unit/test_curator.py`, with a `FixedClock` that steps (e.g. 1 minute per
  `now()` call) so a second clock read would show:
  - **extend, staged:** a neutral claim aligned with `X@v1` → the bundle's patches are exactly
    `[{"ref": "X@v1", "valid_to": <v2.valid_from>}]`;
  - **extend, promoted and served:** approve that bundle (injected confirmer, human actor) → in the
    new snapshot `X@v1.valid_to == X@v2.valid_from`; the store view at the new revision's `as_of`
    holds only `X@v2`; a `ContextCompiler` packet at that revision has items for `X@v2` and none for
    `X@v1`; the old snapshot's `X@v1` file is
    byte-identical to before;
  - **supersede:** the existing higher-authority case → one patch on `X@v1` with
    `valid_to == v2.valid_from` (not a later clock reading); `supersedes_version`,
    `supersedes_dimension` and section content asserted as today;
  - **new node:** an unaligned claim → no patch;
  - **regression:** a candidate whose `valid_from` precedes its parent's → escalation
    `validity_regression`, no node staged, no patch, no demotion event.
- [x] Task 3: the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** edit any file outside `hacf_touches`; in particular not `synth.py`, `approve.py`,
  `triage.py`, `src/hakf/store/**`, `src/hakf/core/context.py`, or any slice's spec.
- **DO NOT** make the store, the packet compiler or the surface pick the highest version per id
  (R43 rejects that).
- **DO NOT** read the clock again for `valid_to`, and do not clamp it with `max`.
- **DO NOT** add keys to the patch or fields to `Node` or the bundle manifest.
- **DO NOT** delete or weaken an existing test in `tests/unit/`; add tests. The one permitted
  change to pre-existing test code is Task 2a's `seed()` date default (R44). It corrects a fixture
  and changes no assertion. Every assertion and every other fixture stays as it is. If a pre-existing
  unit test still fails after Task 2a because it relied on the parent staying open, stop and report
  it.
- **DO NOT** loosen requirement 3 to make a test pass: no clamp, no tolerance, no skipping the
  check under a test clock.
- **DO NOT** edit `tests/integration/**`; slice 15 owns it and re-runs after this slice.

## Proof contract

- [ ] An extension's bundle carries exactly one `{ref, valid_to}` patch on its parent, with
  `valid_to` equal to the new version's `valid_from`.
- [ ] After approving an extension, the parent has `valid_to == child.valid_from` in the new
  snapshot, is byte-identical in the old one, and the packet and store view at the new revision
  serve only the newest version of that id.
- [ ] A supersession's patch has `valid_to == child.valid_from`; its other behaviour is unchanged.
- [ ] A new node carries no patch; a clock regression escalates `validity_regression` with no node,
  no patch and no demotion event.
- [ ] Every pre-existing test in `tests/unit/` passes with its assertions unedited. The only
  pre-existing test change is `seed()`'s `valid_from` default (Task 2a, R44), and the 4 tests R44
  names pass under the strict rule.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.1.0/SPEC.md`: §5.0 R43, R8, R41; §5.9 steps 5-7 and 10.
- Audit of slice 15, iteration 1 (row `qitem-20261125095120-1ea7e03f`), deviations 2 and 3: the
  findings this slice fixes.
- `missions/release-0.1.0/SPEC.md` §5.0 R44 and builder halt row `qitem-20261125095546-786b1dd1`:
  the fixture-date collision and the lead's option (a).

## Intent visual

N/A: a non-visual slice.

## Status

- compiled

## Dependencies

- Slice 10 (the curator whose code it changes), slice 12 (the `ContextCompiler` the packet test
  uses) and slice 16 (the NOVEL `matched_ref` that makes an extension).
- Order: after slice 14 and before slice 15 (mission order 145). Slice 15 depends on it and re-runs
  after it.
