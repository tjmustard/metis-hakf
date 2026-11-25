---
id: OPR.0.2.0.3
slice: 03-discard-carry-forward
mission: release-0.2.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Dedupe carried-forward bundles under a curate-owned sidecar lock, add a human-only hakf discard that refuses bundles carrying demotions, and refuse an empty seed bundle with EmptySeed, all without changing the store ABC."
depends_on: [OPR.0.2.0.2]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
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
- **EmptySeed:** a node-free Day-0 seed bundle cannot lock an instance out.

All of it works without touching the `HypergraphStore` ABC.

Context the builder needs:
- **Authority:** mission `missions/release-0.2.0/SPEC.md` §5.0 R206, R207, D-207; US-213, US-214,
  US-215.
- **Ledger:** node `hakf_curator`.
  - New file: `src/hakf/curate/discard.py`.
  - Also edited: `src/hakf/cli.py` (`hakf_surface`) and `src/hakf/curate/bootstrap.py`
    (`hakf_bootstrap`), only if the `EmptySeed` error class lives there; prefer
    `curate/approve.py`.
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
    revision is > 0.

## 1. The Confidence Mandate

**Score: 9/10.** The lock and record design follows the existing flag/resolution pattern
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
6. **US-215, EmptySeed:** `approve` of a bundle with zero nodes, staged on base revision 0, whose
   manifest route is the seed's (`human`, from bootstrap) raises `EmptySeed`. The revision stays 0.
   - The message names `hakf discard <id> --reason …` and says to run `hakf bootstrap` again.
   - Test: after the discard, a fresh `bootstrap` + `approve` works, because `_pending_for` no
     longer sees the empty seed's escalations.
   - The builder confirms how a seed bundle is distinguishable (route plus `base_revision == "0"`).
     If it is not distinguishable, that is a finding: do not guess.
7. Approving a node-free **demotion/escalation** bundle (not a seed) keeps working as today
   (regression test).

## 3. Implementation Plan (Task List)

- [x] Task 1: write the failing tests: the two-process dedupe, the discard refusals, the
  discard-then-approve refusal, `_pending_for` skipping, EmptySeed, and the escalation bundle
  regression.
- [x] Task 2: `curate/discard.py`: `curate_lock`, `is_discarded`, `discard`, `DiscardRefused`, and
  the record writer.
- [x] Task 3: `curate/approve.py`: carry-forward under the lock with `carry_key` reuse; `EmptySeed`;
  the discard checks in `approve`, `auto_promote` and `_pending_for`.
- [x] Task 4: `cli.py`: the `discard` command and the `judge` DISCARDED line, with CLI tests (no TTY →
  refused).
- [x] Task 5: the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** add a method to `HypergraphStore`, or call `GitMarkdownStore._locked` from curate (H6,
  R207).
- **DO NOT** delete or move a staged bundle directory. Discard is a record (D-207).
- **DO NOT** allow discarding a bundle that carries `events`, under any flag or reason.
- **DO NOT** acquire the curate lock inside a code path that already holds it (`flock` is
  per open-file-description, so a second open would deadlock). Structure the code so each public
  entry point takes it once.
- **DO NOT** use threads for the concurrency test: `flock` is per-process.

## Proof contract

- [x] Two processes give one carried bundle and one demotion (the test passes 20 consecutive runs
  locally; the count is recorded in the report).
- [x] Each discard refusal (agent actor, no confirmer, events, escalations without a reason) is
  tested, and so is idempotence.
- [x] A discarded bundle cannot be approved or auto-promoted and does not block `_pending_for`.
- [x] EmptySeed leaves revision 0, and discard followed by re-bootstrap recovers.
- [x] `tests/unit/test_protocols_frozen.py` still passes.
- [x] The oracle exits 0.

## Source material

- `missions/release-0.2.0/SPEC.md` §5.0 R206, R207; §5.4 "Discard record"
- `src/hakf/curate/approve.py`, `src/hakf/curate/bootstrap.py:208-275`,
  `src/hakf/queue/resolutions.py` (lock pattern), `src/hakf/cli.py` (`approve`, `judge`)

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 2 (`approve.py`'s flag import is already kind-free).
