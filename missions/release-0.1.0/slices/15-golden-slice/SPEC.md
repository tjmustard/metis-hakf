---
id: OPR.0.1.0.15
slice: 15-golden-slice
mission: release-0.1.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Write the synthetic fixtures and example instance and run golden slice C end to end offline, from seed through supersession, ACL, per-template HOTL promotion at its own threshold, auto-promotion and human demotion."
depends_on: [OPR.0.1.0.13, OPR.0.1.0.14, OPR.0.1.0.16, OPR.0.1.0.17]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: audit_failed
node_id: hakf_golden_slice
parent: null
hacf_touches: ["examples/**", tests/integration/conftest.py, tests/integration/test_golden_slice.py, tests/integration/test_cli_smoke.py, tests/unit/test_example_instance.py, "benchmarks/**", spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Golden vertical slice C: reaction-screening fidelity escalation, end to end offline

## Intent

Write the synthetic public fixtures and the checked-in example instance. Then run TJ's golden slice
C end to end, offline, with mocks:
- seed → packet → gap flag → transcript NOVEL_EXTENSION → approve → ratified decision-record
  numeric CONTRADICTION → supersession → approve;
- ACL holds for a restricted node, and the repeat packet comes from the new revision;
- per-template HOTL promotion at exactly its own threshold through the real pipeline, then HOTL
  auto-promotion and human demotion.

Context the builder needs:
- **Authority:** mission `missions/release-0.1.0/SPEC.md`: §5.9 (the 12 steps, authoritative), §5.0
  R1, R3, R5, R21, R31, R41, R43; US-018, US-019; §8.
- **Fixtures:** they are **synthetic**, written from public textbook knowledge, with no Terray or
  confidential content.
- **Ids are `node:general:…` (R41).** Connectors emit no `domain`, the §5.4 connector config has no
  `domain` key, and `general` is the specified default. Expect `node:general:<slug>` for every
  synthesized node; do not add a `domain` key or hand-write ids.
- **Stage A chunks are single paragraphs (slice 06, R41).** In every fixture, keep `Owner:` and
  `Decision authority:` lines in the same paragraph as the claim and steps they govern, so the
  template choice and kinetic projection see them.
- **Re-run after slice 17 (R43).** Iteration 1 was built before slice 17 and failed audit on
  (10): SOP@v1 stayed open beside v3, and the test narrowed (10) to the v3 items and asserted v1's
  presence "as the finding". Slice 17 makes every new version retire its parent with
  `valid_to` = the child's `valid_from`. Re-run the whole slice against it: that assertion must
  flip to v1's absence, and (10) is asserted on the whole packet (requirement 3).
- **Ledger:** node `hakf_golden_slice` (depends on `hakf_surface`, `hakf_rig_metis`). The three
  integration files are registered **explicitly** on it: `tests/integration/conftest.py`,
  `tests/integration/test_golden_slice.py`, `tests/integration/test_cli_smoke.py`. Do not claim
  `tests/integration/**` (it overlaps `hakf_rig_metis`'s `tests/integration/test_rig_metis.py`) and
  do not use `--allow-shared` (R43). Register it with
  `python3 .agents/scripts/hyper_ledger.py ensure-node --from-spec missions/release-0.1.0/slices/15-golden-slice/SPEC.md --dimension Module`.
- **Push:** never.

## 1. The Confidence Mandate

**Score: 9/10.** Every component the slice exercises is specified and tested in slices 01-14. This
slice adds only fixtures and orchestration. Human steps use an injected confirmer (`lambda s: True`,
actor `human:test-steward`), never a TTY bypass. Step 11 makes 60 in-process approvals (15 + 20 +
25). With 3 retained snapshots and small fixtures it finishes in seconds. If it is over 60 s on the
build machine, report the timing, and do not cut the count.

## Mini-requirements

1. **Fixture corpus** under `examples/reaction-screening/sources/` (synthetic):
   - `docs/screening-protocol.md` (root `doc`, scopes `["public"]`): an SOP with `Owner:`,
     `Decision authority:`, numbered steps (including "Run Tier-2 DFT on candidates within 5
     kcal/mol of the best Tier-1 energy"), and a context paragraph defining the fidelity tiers.
   - `docs/fidelity-tiers.md` (`doc`, public): a domain concept.
   - `decisions/adopt-two-tier.md` (root `decision_record`, public, **ratified** in the test through
     `ratify_source`): an earlier decision with both projections.
   - `transcripts/2026-11-10-rd-sync.vtt` (root `transcript`, public): "novel scaffolds require
     human review before Tier-2 DFT".
   - `decisions/tighten-window.md` (`decision_record`, ratified): "…within 3 kcal/mol…".
   - `restricted/leadership-budget.md` (root `doc`, scopes `["restricted:leadership"]`): one
     restricted fact.
2. **R21, `examples/reaction-screening/`** = `hakf init` output, plus `config/connectors.yaml`
   mapping the roots above, plus the sources. `tests/unit/test_example_instance.py` asserts its
   `canon/` and `rig/metis/` are byte-identical to the package data.
3. **`tests/integration/test_golden_slice.py`** copies the example to `tmp_path` and runs §5.9 steps
   1-12 in-process (`FixedClock` stepping 1 minute). It asserts:
   - **(2)** revision 1 holds one each of `kinetic_sop` (with both projections and a
     `compiled:self_cross` edge), `domain_concept` and `decision_record`;
   - **(3-4)** the packet has no review rule; the flag with `node_refs` = [SOP] exists, and
     `unresolved_flags(kinetic_sop) == 1`;
   - **(5)** Stage B routes the transcript claim NOVEL_EXTENSION with `matched_ref` = the SOP (R41:
     write the fixture text so that the SOP is the first retrieved candidate with a sentence whose
     token Jaccard with the claim is ≥ 0.3, e.g. a Tier-2 DFT step sharing "scaffolds", "review",
     "Tier-2" and "DFT"; the claim must stay neutral, not entailed, under the mock scorer), and the bundle `resolves_flags` the
     flag;
   - **(6)** after approve: revision 2, the flag resolved, `unresolved_flags == 0`, and the ETag
     changed exactly once; in revision 2, `SOP@v1.valid_to == SOP@v2.valid_from` (R43);
   - **(7)** the decision claim routes CONTRADICTION `reason: numeric`; authority 4 > 2 →
     `SOP@v3` (or the next version) with `supersedes_version`, a `valid_to` on the prior version in
     the new snapshot equal to the new version's `valid_from` (R43), and a `compiled:supersedes`
     edge with scope `intra_context` (R8: the contradicted step sentence sits in the Context
     Projection; the §5.4 kinetic projection holds only `owner_role`/`decision_authority`);
   - **(8)** Parent-vs-Candidate passes and revision 3 is published;
   - **(9)** with the surface bound to `{"public"}` and `caller_scopes = ["public", "restricted:leadership"]`,
     no item cites the restricted node; bound to `{"restricted:leadership", "public"}`, it is visible;
   - **(10)** the repeat packet has revision 3, contains "3 kcal/mol" and the review rule, and every
     item is cited. Asserted on the **whole packet**, not only the v3 items: no item contains
     "5 kcal/mol", and no item cites any SOP version but the newest (`SOP@v3`). Every logical id
     appears in the packet at one version only;
   - **(11)**, parametrised over the 3 templates: synthetic sources generated per template are
     pushed through Stage A → Stage B → synthesize → judges → `approve`:
     - after `min_consecutive_passes − 1` passes the state is HITL; after one more, HOTL;
     - the thresholds are read from the loaded templates (15/20/25), not literals;
     - then one more all-HOTL bundle goes through `auto_promote` without `approve`, and one
       notification is written;
   - **(12)** `record_human_edit` demotes the template to HITL, with history appended.
4. **The CLI smoke** `tests/integration/test_cli_smoke.py`: `hakf init`, `validate` and `status` on
   a tmp root through `CliRunner`, all exit 0. `approve` without a TTY → non-zero.
5. **The full suite:** `UV_OFFLINE=1 uv run --frozen pytest` exits 0. `hakf bench packet` run once on
   the example writes `benchmarks/baseline-v0.1.0.json`, which is committed.

## 3. Implementation Plan (Task List)

- [x] Task 1: write the 6 source files (synthetic). Generate `examples/reaction-screening/` with
  `hakf init`, and add `config/connectors.yaml`.
- [x] Task 2: `tests/integration/conftest.py`: the fixture instance copy, `FixedClock`, the
  confirmer, the helper that runs one source through the pipeline.
- [x] Task 3: `test_golden_slice.py`, steps 1-10 as separate test functions sharing a
  module-scoped instance (in order), or one test with labelled sections.
- [x] Task 4: the step 11-12 parametrised test with a synthetic source generator: N distinct
  definitions or SOPs with unique terms, so each routes NOVEL_EXTENSION to a new node of that
  template (R41: no sentence of a generated source may reach token Jaccard 0.3 with any existing
  node sentence, else it extends that node).
- [x] Task 5: `test_example_instance.py` and `test_cli_smoke.py`.
- [x] Task 6: run the full oracle and `hakf bench packet`, commit the baseline, then `ensure-node`.
- [x] Task 7 (R43, re-run after slice 17): correct (7) to `intra_context` if the test does not
  already assert it; add the (6) and (7) `valid_to` equalities; rewrite (10) over the whole packet
  and flip the "v1 still served" assertion to v1's absence; change no fixture text unless the
  re-run needs it; re-run the full oracle; re-register the node with the explicit integration
  files above.

## 4. The Negative Space (Constraints)

- **DO NOT** call `TrustGate` directly to count passes in step 11, or hand-write N+1 node files.
  Everything goes through the pipeline (R31).
- **DO NOT** use real organisational, Terray or confidential content.
- **DO NOT** add a TTY or confirmer bypass to make tests pass. Inject the confirmer.
- **DO NOT** use the network, model weights or credentials.

## Proof contract

- [ ] `UV_OFFLINE=1 uv run --frozen pytest tests/integration/test_golden_slice.py` → exit 0,
  covering all 12 §5.9 steps.
- [ ] Revisions go 1 → 2 → 3. The gap flag is unresolved before revision 2 and resolved after.
- [ ] The numeric contradiction supersedes non-destructively: the prior version is byte-identical in
  the old snapshot, has only `valid_to` added in the new one, and gets a compiled `supersedes` edge
  with scope `intra_context`.
- [ ] Each new SOP version retires its parent with `valid_to` = the child's `valid_from` (R43), and
  the revision-3 packet serves only `SOP@v3`: no item anywhere contains "5 kcal/mol".
- [ ] The restricted node never appears for a public-bound surface, even when the caller asks for
  restricted scopes.
- [ ] Each template promotes at exactly its own threshold (15/20/25 from the files), not one
  earlier. A HOTL bundle auto-promotes with a notification. A human edit demotes.
- [ ] The example instance's Canon and rig are byte-identical to the package data.
- [ ] `UV_OFFLINE=1 uv run --frozen pytest`, `uv run ruff check .` and `uv run ruff format --check .`
  → exit 0. `benchmarks/baseline-v0.1.0.json` is committed.

## Source material

- `missions/release-0.1.0/SPEC.md`: §5.9, §5.0 R1, R3, R5, R21, R31, R41, R43; US-018, US-019; §8.
- Audit of this slice, iteration 1 (row `qitem-20261125095120-1ea7e03f`): deviations 1, 2, 3, 5.
- Seed `HAKF_SPEC.md` §4.1 example node (reference only).

## Intent visual

N/A: a non-visual slice.

## Status

- compiled

## Dependencies

- Slices 13 (surface/CLI) and 14 (rig), which transitively cover slices 01-14, slice 16 (the
  NOVEL_EXTENSION `matched_ref` that step 5 needs, R41) and slice 17 (an extension or supersession
  retires its parent with no overlap, R43; this slice re-runs after it).
