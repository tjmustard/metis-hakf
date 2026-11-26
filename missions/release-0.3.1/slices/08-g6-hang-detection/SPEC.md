---
id: OPR.0.3.1.8
slice: 08-g6-hang-detection
mission: release-0.3.1
status: active
stage: wip
verified: "2026-11-26 against scaffold (hyper_scope slice create)"
created: "2026-11-26"
intent: "Replace G6's per-thread join(timeout=30) with progress-based stall detection so the 32-reader snapshot-isolation test passes under CPU contention yet still fails loudly and boundedly on a real deadlock, changing only the G6 test function."
depends_on: [OPR.0.3.1.6]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: hakf_golden_slice
parent: null
hacf_touches: [tests/integration/test_e2e_golden_8.py, missions/release-0.3.1/NOTES.md]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: G6 hang detection that does not depend on host speed

## Intent

Make the deadlock check in G6 (`test_e2e_06_snapshot_isolation_under_32_readers`) independent of host
speed. Today every thread is joined with `join(timeout=30)`. That is a hidden bound on total run time,
and the test normally takes 40-56 s. Under CPU contention reader-0 was still running at 39.13 s, so G6
failed with no defect present. Replace that check with progress-based stall detection (R31-34). Keep
every snapshot-isolation assertion US-317 makes, and still fail loudly, within a bounded time, on a
real deadlock. This is a test-only replan of OPR.0.3.1.6, which is audited and stays unchanged.

Context the builder needs:
- **Authority:** TJ (advisor row `qitem-20261126032019-8a34fdeee1ea56b6`); the lead's row
  `qitem-20261126032124-f3ce10ee0f25398b`; mission `SPEC.md` §5.0 R31-34 (the rule), R31-08, R31-07;
  US-317.
- **Finding:** slice 07's audit row `qitem-20261126010407-ca2f396f` and slice 06's audit row
  `qitem-20261125225515-828258f6`.
- **Ledger:** `hakf_golden_slice` (the Golden 8 file).
- **Offline test command:** `UV_OFFLINE=1 uv run --frozen pytest -q tests/integration/test_e2e_golden_8.py`.

## 1. The Confidence Mandate

**Score: 9/10.** The change stays inside one test function. The behaviour it tests is already audited
and unchanged, and the new check is proven both ways: it stays green under contention, and it fails on a
deadlock you inject. Held back: a contended host is not a deterministic thing to reproduce. The
120 s stall window is roughly 100× the longest normal gap between stages, and the contended runs record
the largest gap they actually saw, so the margin is measured and not assumed.

## Mini-requirements

1. **Stage progress (R31-34).** Inside the G6 function, keep a lock-guarded record of the last
   completed stage for each thread and a global monotonic "last progress" timestamp
   (`time.monotonic()`). A stage is completed by:
   - the reader's pre-barrier read;
   - passing `barrier.wait()`;
   - each of the 20 post-promote reads (`EXTRA_READS`);
   - the reader finishing;
   - for the promoter: passing the barrier, `world.approve` returning, finishing.

   Reads in the `while not promoted.wait(...)` loop do **not** count as progress, so a promoter that
   hangs while readers keep polling is still detected. Track the largest gap seen between two stage
   completions (`max_gap_s`).
2. **Join by stall, not by total time.** Replace the per-thread `join(timeout=30)` with a loop that, while
   any thread is alive, joins in short polls of about 0.5 s. The loop fails only when no stage has
   completed for `STALL_S = 120` s (a local constant in the function). When it fails, the assertion
   message names each live thread with its last stage and the stall length. Start the threads with
   `daemon=True` so that a deadlocked thread cannot stop pytest from exiting.
3. **Barrier.** Use `threading.Barrier(READERS + 1)` with **no timeout**. Any thread that catches an
   exception calls `barrier.abort()` before recording the error, so the others fail fast with
   `BrokenBarrierError` and do not wait for the stall window.
4. **Keep US-317's assertions, unchanged in meaning:**
   - zero exceptions (`errors == {}`);
   - `promoted_to == [n + 1]`;
   - every first read is N;
   - each reader's revisions are non-decreasing and lie in `{n, n + 1}`;
   - every reader's last read is N+1;
   - the store ends at N+1.

   Keep each thread's own `Surface` on a zero-step `FixedClock`, the event-wait loop and the 20 extra
   reads. Print `elapsed` and `max_gap_s`, and **assert neither**. Update the docstring to say that the
   hang bound is "no stage completed for `STALL_S` s", not a bound on total run time.
5. **Proof the check still catches a deadlock** (uncommitted harness, result in PROOF). Write a throwaway
   pytest plugin or conftest in the builder's scratchpad, outside the repo. It monkeypatches the product
   so that one call blocks forever on a `threading.Event`. Run G6 under it **twice**:
   - (a) `World.approve` blocks: the promoter hangs while the readers poll;
   - (b) one reader's `Surface.resolve_workflow` blocks after the barrier.

   Each run must fail with the stall message naming the right thread, and pytest must exit, within
   `STALL_S` + 15 s of the stall starting. Record the command, the exit code, the time to fail and the
   message. Nothing from this harness is committed, and no `src/` file is touched.
6. **Contended runs.** Start a niced busy loop on every core, for example
   `for i in $(seq $(nproc)); do nice -n 19 python3 -c 'while True: pass' & done`, then run G6
   **10×** under it. Kill the loop afterwards and check that no busy process is left. All 10 must pass.
   Also run G6 10× on a quiet host. Record each run's pass/fail, `elapsed` and `max_gap_s` in PROOF,
   and add one summary line to `missions/release-0.3.1/NOTES.md` under `## Slice 08 G6 hang detection`.

## 3. Implementation Plan (Task List)

- [ ] Task 1: Rewrite G6's thread bookkeeping, barrier and join loop (reqs 1-4).
- [ ] Task 2: Run the slice command, then G6 10× quiet and 10× contended (req 6).
- [ ] Task 3: Run the deadlock-injection proof, cases (a) and (b) (req 5).
- [ ] Task 4: Record the results in PROOF and NOTES; run the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** change anything under `src/` (R31-07), `uv.lock` or `pyproject.toml`.
- **DO NOT** edit anything in `tests/integration/test_e2e_golden_8.py` outside the G6 function. No new
  `test_` function and no new module-level name: the file keeps exactly the 8 `test_e2e_0N_` tests
  (US-316).
- **DO NOT** assert any wall-clock time, total or per stage. `STALL_S` is a liveness bound on *no
  progress* and is the only timeout in G6, apart from the 0.002 s event wait and the join poll.
- **DO NOT** use `sleep` for synchronisation. Do not weaken, drop or `xfail` a US-317 assertion, and do
  not lower `READERS` or `EXTRA_READS`.
- **DO NOT** touch slice 06's SPEC, PROGRESS or PROOF, `spec/active/` or `HAKF_Living_Master_Plan.md`.
- **DO NOT** commit the deadlock harness or the busy-loop script.

## Proof contract

- [ ] `git diff a7dd5a5 -- src uv.lock pyproject.toml` is empty. The diff to
  `tests/integration/test_e2e_golden_8.py` is confined to the G6 function.
- [ ] G6 contains no `join(timeout=30)` and no `Barrier(..., timeout=...)`. Its threads are daemon
  threads, and its only progress-bound constant is `STALL_S = 120`.
- [ ] G6 passed 10× quiet and 10× under the all-core niced busy loop, with each run's `elapsed` and
  `max_gap_s` recorded.
- [ ] Deadlock injection (a) and (b) each failed with the stall message naming the right thread, and
  pytest exited within `STALL_S` + 15 s. The command, exit code and time are recorded.
- [ ] The slice command and the oracle exit 0.

## Source material

- `missions/release-0.3.1/SPEC.md` §5.0 R31-07, R31-08, R31-34; §5.5; US-316, US-317
- `tests/integration/test_e2e_golden_8.py::test_e2e_06_snapshot_isolation_under_32_readers`
- Audit rows `qitem-20261126010407-ca2f396f` (slice 07) and `qitem-20261125225515-828258f6` (slice 06)

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 06 (OPR.0.3.1.6, audited): the G6 function this slice rewrites.
