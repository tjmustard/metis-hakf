**Replan of OPR.0.3.1.6, R31-34 (mission release-0.3.1, from the slice 07 audit finding and TJ's advisor row; commit 90c660f, HACF-Replan-Of OPR.0.3.1.6).**

**What was planned:** G6, the 32-reader snapshot-isolation test in the Golden 8 file, joined each reader thread with `join(timeout=30)` and used `Barrier(timeout=30)`, as US-317 specified.

**What forced the replan:**
- Those timeouts were a hidden wall-clock bound on a test that normally takes 40-56 s. Under CPU contention, reader-0 was still running at 39.13 s, so G6 failed with no defect present.
- The audit found the flake in slice 07's run, and it matched the slice 06 audit row.

**What changed:**
- A new test-only slice 08 (`g6-hang-detection`) replaces the bound. A thread counts as progressing only when it completes a stage (the pre-barrier read, passing the barrier, each post-promote read, or the promote returning). Reads inside the wait-for-promote loop do not count.
- The main thread polls and fails only when no stage has completed for `STALL_S = 120` s while threads are still alive. The failure message names each live thread and its last stage.
- The barrier has no timeout, a failing thread calls `barrier.abort()`, and threads are daemon threads, so a real deadlock fails the test and pytest still exits.
- US-317's assertions stand. Slice 06 is unchanged. No `src/` diff (R31-07). The run time is still never asserted.

**Lesson:** a timeout on a test is a bound on total time, and under load it measures the machine, not the code. Bound the absence of progress instead.
