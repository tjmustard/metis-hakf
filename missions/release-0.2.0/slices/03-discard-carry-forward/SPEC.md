---
id: OPR.0.2.0.3
slice: 03-discard-carry-forward
mission: release-0.2.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Dedupe carried-forward bundles under a curate-owned sidecar lock, add a human-only hakf discard that refuses bundles carrying demotions, and stop an empty seed from locking an instance out (bootstrap refuses only when the graph holds a node), all without changing the store ABC."
depends_on: [OPR.0.2.0.2]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: audit_failed
node_id: hakf_curator
parent: null
hacf_touches: [src/hakf/curate/discard.py, src/hakf/curate/approve.py, src/hakf/curate/bootstrap.py, src/hakf/cli.py, tests/unit/test_curator.py, tests/unit/test_discard.py, tests/unit/test_bootstrap.py, tests/unit/test_cli.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Carry-forward dedupe, a human-only discard, and an empty seed refused

## Intent

Three v0.1.0 follow-ups in curate's approval path:
- **F2:** concurrent stale approvals produce exactly one carried bundle.
- **F3:** a human-only `hakf discard` that can never launder a trust demotion.
- **No seed lockout (R228):** a node-free Day-0 seed bundle cannot lock an instance out. It is
  approved like any other node-free bundle, which applies its demotions. Bootstrap then refuses only
  when the snapshot already holds a node, not when the revision is above 0.

All of it works without touching the `HypergraphStore` ABC.

**Replan (R228, `HACF-Replan-Of: OPR.0.2.0.3`).** The first build (`017502f`) failed audit iteration
1 (row `qitem-20261125143204-de9a1cd8`) on a contradiction in this spec, not on a build defect:
- requirement 3 refuses to discard any bundle with R4 `events`;
- the old requirement 6 told the user to discard an empty seed;
- `bootstrap.py:258` stages a node-free seed only when it has escalations, and `bootstrap.py:317-331`
  adds one R4 event per escalation, so every real empty seed carries events and could be neither
  approved nor discarded.

R228 removes `EmptySeed`. Discard stays exactly as built (RT-206 holds).

**What the next build keeps from `017502f`:** requirements 1-5 and 7 and their tests. That covers:
- `curate_lock`, the `carry_key` dedupe and the two-process test;
- `discard`, `DiscardRefused`, `is_discarded` at all five call sites, the CLI `discard` and the
  `judge` DISCARDED line;
- the audit-accepted deviations D1 (`carry_key` under `verdicts`) and D3 (`discard` returns a
  bool; `--reason` required on the CLI).

**What changes:** requirement 6 only, as follows.
- Delete `EmptySeed`, `_is_seed` and the seed check in `approve`.
- Change bootstrap's `AlreadySeeded` predicate.
- Replace the two empty-seed tests in `tests/unit/test_bootstrap.py`:
  - `test_an_empty_seed_is_refused_and_the_revision_stays_zero`;
  - `test_discarding_an_empty_seed_lets_a_fresh_bootstrap_and_approve_work`, which hand-edits
    `bundle.json` into a shape bootstrap never produces.
- Keep `test_an_empty_bundle_that_is_not_a_seed_still_approves` and `SEED_ACTOR`/`BOOTSTRAP_ACTOR`
  if they are still used; drop D2's seed detection once nothing uses it.

Context the builder needs:
- **Authority:** mission `missions/release-0.2.0/SPEC.md` §5.0 R206, R207, D-207; US-213, US-214,
  US-215; **R228** (the replan).
- **Ledger:** node `hakf_curator`.
  - New file: `src/hakf/curate/discard.py`.
  - Also edited: `src/hakf/cli.py` (`hakf_surface`) and `src/hakf/curate/bootstrap.py`
    (`hakf_bootstrap`; the `AlreadySeeded` predicate, R228).
- **Code facts (read at resolve):**
  - `_carry_forward` (`approve.py:120-147`) acts only on a **node-bearing** bundle that hit
    `RevisionConflict`, through `approve`. Its idempotence is a `carried_to` marker in the stale
    bundle's staging dir.
  - Two processes can both miss the marker and stage two carried bundles, which means a double
    demotion. US-213's "node-free" wording in the Draft was wrong; the race is on node-bearing
    bundles.
  - `_pending_for` iterates `store.list_bundles()`. The store lock is
    `GitMarkdownStore._locked()`, which is private and not on the ABC.
  - The seed bundle is staged by `bootstrap` with `route="human"`. `AlreadySeeded` fires when the
    revision is > 0 (`bootstrap.py:231`).
  - Bootstrap runs only on the Day-0 ledger, where every template is HITL with 0 passes. So an
    empty seed's `escalate`/`reject` events (`trust.demote`) change no state; each appends one
    history line. Approving them is honest and costs nothing.
  - A zero-node revision above 0 also comes from any node-free promote at revision 0, for example
    `record_human_edit`. Today that locks bootstrap out too; R228 removes that lockout as well.

## 1. The Confidence Mandate

**Score: 9/10.** The replan changes only requirement 6. The audit verified requirements 1-5 and 7
as built (two-process test 20/20). R228's two edits were each checked against the code at
`017502f`: the node-free approve path already applies `events` through `_promote`, and the
`AlreadySeeded` check is one line. The lock and record design follows the existing flag/resolution pattern
(`flock` plus one `write()` plus fsync, as in `queue/resolutions.py`), and every touched function
was read. The point held back is the two-process test: it needs `multiprocessing` with a barrier
and a real `GitMarkdownStore` on `tmp_path`. If it proves flaky (a timing-dependent pass), say so
in the report rather than loosening it.

## Mini-requirements

1. **The curate lock (R207):** `curate/discard.py` exports `curate_lock(root)`, a context manager
   over `graph/.staging/.curate.lock`, a separate file, held with `fcntl.flock(LOCK_EX)`.
   - `_carry_forward` runs its marker check, dedupe lookup, `stage_bundle` and marker write
     entirely under it.
   - The dedupe key is `carry_key = sha256(json.dumps(sorted(events + escalations, key=canonical),
     sort_keys=True, separators=(",", ":")))`. It is stored in the carried bundle's manifest.
     Before staging, an existing, not-discarded `carried_forward` bundle with the same `carry_key`
     is reused, and the stale bundle's marker is pointed at it.
2. **US-213:** two processes (`multiprocessing`, a `Barrier(2)`) approve the same stale
   node-bearing bundle with a demotion event. Both get `RevisionConflict` naming the **same**
   carried bundle id. Exactly one `carried_forward` bundle exists. Approving it applies the
   demotion once (the ledger shows a single demotion).
3. **US-214, discard:** `discard(root, bundle_id, actor, confirmer, reason, *, clock, store)`.
   - It calls `require_human(...)` first, so an `agent:*` actor or a missing or declining confirmer
     raises `CanonViolation`.
   - Not staged → `BundleNotFound`.
   - A bundle with R4 `events` (including any `carried_forward` bundle) → `DiscardRefused` ("approve
     it; a demotion cannot be discarded").
   - A bundle with `escalations` and an empty `reason` → `DiscardRefused`.
   - Already discarded → idempotent: no second line.
   - Otherwise it appends `{bundle_id, actor, ts, reason}` to `queue/bundles/discarded.jsonl` under
     the curate lock (`flock` plus one `write()` plus fsync).
4. **`is_discarded(root, bundle_id) -> bool`**, one definition in `curate/discard.py`. It is used by:
   - `approve` and `auto_promote`: a discarded bundle raises `BundleNotFound`;
   - `_pending_for`: discarded bundles are skipped;
   - the `_carry_forward` reuse lookup;
   - CLI `hakf judge <id>`: prints a `DISCARDED` line.

   `approve` re-checks `is_discarded` while holding the curate lock, immediately before `_promote`,
   and keeps holding it through the promote, so a discard cannot land between the check and the
   promote.
5. **CLI:** `hakf discard <bundle_id> --reason <text> [--root]`. It uses the same TTY confirmer
   pattern as `hakf approve` (refused without a TTY) and exits non-zero with the error message on
   refusal.
6. **US-215, no seed lockout (R228):**
   - `approve` has no seed-specific refusal (`EmptySeed` is removed). A node-free seed bundle is
     approved like any node-free bundle: it promotes a new revision with zero nodes, and its R4
     `events` apply through `_promote` (a demotion history line per event in the published trust
     ledger). Its escalations stay in the bundle record.
   - `bootstrap` raises `AlreadySeeded` iff the current snapshot holds **at least one node file**
     (`(ref.path / "nodes").glob("*.md")`, as `approve._promote` reads them), not iff
     `revision > 0`. The message names the node count. The docstring states the rule: seeding
     happens once, into an empty graph.
   - **Test, on the real path:** build a corpus whose every candidate the ensemble escalates (an
     injected escalating ensemble, as the existing bootstrap tests inject ensembles). Then:
     - `bootstrap` stages a node-free seed **with** its events;
     - `discard` of it raises `DiscardRefused`;
     - `approve` returns revision 1;
     - the revision-1 trust ledger has one demotion history line per event;
     - a second `bootstrap` with an accepting ensemble stages a seed on base 1;
     - `approve` of that seed returns revision 2 with nodes;
     - a third `bootstrap` raises `AlreadySeeded`.
   - **Test:** a revision above 0 reached by a node-free `record_human_edit` still lets bootstrap
     run.
   - The existing `test_a_seeded_graph_refuses_bootstrap` keeps passing. If it relies on
     "revision > 0 with no nodes", that is a finding to report, not a test to weaken.
7. Approving a node-free **demotion/escalation** bundle (not a seed) keeps working as today
   (regression test).

## 3. Implementation Plan (Task List)

- [ ] Task 0 (replan): start from `017502f`. Remove `EmptySeed`/`_is_seed` and their two tests,
  and write the requirement-6 tests (failing first on `017502f`).
- [ ] Task 1: the tests for requirements 1-5 and 7 are kept from `017502f`. Re-run them unchanged.
- [ ] Task 2: `curate/discard.py`: `curate_lock`, `is_discarded`, `discard`, `DiscardRefused`, and
  the record writer.
- [ ] Task 3: `curate/approve.py`: carry-forward under the lock with `carry_key` reuse, and the
  discard checks in `approve`, `auto_promote` and `_pending_for` (kept). Remove `EmptySeed`. In
  `curate/bootstrap.py`, the node-count `AlreadySeeded` predicate (R228).
- [ ] Task 4: `cli.py`: the `discard` command and the `judge` DISCARDED line, with CLI tests (no TTY →
  refused).
- [ ] Task 5: the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** add a method to `HypergraphStore`, or call `GitMarkdownStore._locked` from curate (H6,
  R207).
- **DO NOT** delete or move a staged bundle directory. Discard is a record (D-207).
- **DO NOT** allow discarding a bundle that carries `events`, under any flag or reason.
- **DO NOT** acquire the curate lock inside a code path that already holds it (`flock` is
  per open-file-description, so a second open would deadlock). Structure the code so each public
  entry point takes it once.
- **DO NOT** use threads for the concurrency test: `flock` is per-process.
- **DO NOT** relax the discard refusal of bundles carrying `events` to make the seed path work
  (R228; RT-206).
- **DO NOT** hand-edit a staged `bundle.json` in a test to produce a shape bootstrap or the curator
  never produces.
- **DO NOT** let bootstrap run over a snapshot that holds any node.

## Proof contract

- [ ] Two processes give one carried bundle and one demotion (the test passes 20 consecutive runs
  locally; the count is recorded in the report).
- [ ] Each discard refusal (agent actor, no confirmer, events, escalations without a reason) is
  tested, and so is idempotence.
- [ ] A discarded bundle cannot be approved or auto-promoted and does not block `_pending_for`.
- [ ] R228: a real escalation-only seed is refused by discard and approved, which applies its
  demotion history. Bootstrap then re-runs on the zero-node revision and refuses once a node exists.
  A node-free `record_human_edit` revision does not lock bootstrap out.
- [ ] `EmptySeed` is gone (`grep -rn EmptySeed src tests` returns nothing).
- [ ] `tests/unit/test_protocols_frozen.py` still passes.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.2.0/SPEC.md` §5.0 R206, R207, R228; §5.4 "Discard record"
- The audit verdict: row `qitem-20261125143204-de9a1cd8`; the loop record:
  `~/.hacf/metis-hakf-hacf/loops/hacf-loop-03-discard-carry-forward.md`
- `src/hakf/curate/bootstrap.py:231, 258, 317-331`, `src/hakf/gates/trust.py:188-219`
- `src/hakf/curate/approve.py`, `src/hakf/curate/bootstrap.py:208-275`,
  `src/hakf/queue/resolutions.py` (lock pattern), `src/hakf/cli.py` (`approve`, `judge`)

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 2 (`approve.py`'s flag import is already kind-free).
