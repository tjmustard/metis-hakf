# PROOF - OPR.0.3.1.8 G6 hang detection that does not depend on host speed

> A slice is not done until this file maps every `## Proof contract` item of its SPEC.md to
> evidence under `proof/`. Add each C1 artifact with `hyper_spec.py proof`, which writes the
> artifact's header and lists it under "Artifacts"; never place evidence by hand.

## What this proves

Builder evidence (hyper-execute). Raw logs, run script and the injection harness are outside the repository, in
`~/.hacf/metis-hakf-hacf/data/g6-slice08/`.

**Two code states.** The *pre-fix* code is the first G6 rewrite, never committed. The *final* code adds the release of
the polling readers on a stall (see "Pre-fix to final"). No commit exists for the pre-fix state;
`g6-prefix-reconstructed.py` was rebuilt from the final file by reversing the three fix hunks.

| Proof contract item | Evidence |
|---|---|
| `src`, `uv.lock`, `pyproject.toml` unchanged; diff confined to G6 | `git diff a7dd5a5 -- src uv.lock pyproject.toml` is empty; every `git diff -U0` hunk of the test file is inside the G6 function; 8 `test_e2e_0N_` tests |
| No `join(timeout=30)`, no barrier timeout, daemon threads, `STALL_S = 120` | The other timeouts in G6 are the 0.002 s event wait and the 0.5 s join poll |
| 10x quiet and 10x contended | Quiet: 10/10 on **final** code. Contended: 10/10 on **pre-fix** code only (see caveats) |
| Deadlock injection (a), (b) | Both pass on **final** code; (a) exceeded the bound on pre-fix code |
| Slice command and oracle exit 0 | On final code, niced: slice command exit 0 (8 passed, 83.50 s); `pytest -q` exit 0 (1435 passed, 57 skipped, 247.22 s); `ruff check .` exit 0; `ruff format --check .` exit 0 |

### Quiet runs, final code

Command (`runs.sh quiet`): `UV_OFFLINE=1 timeout 900 nice -n 19 uv run --frozen pytest -q -s -p no:cacheprovider
tests/integration/test_e2e_golden_8.py::test_e2e_06_snapshot_isolation_under_32_readers`. The script waited while
another heavy job ran. Load from other jobs still varied.

| run | start (Z) | load1 at start | elapsed s | max_gap_s | exit |
|---|---|---|---|---|---|
| 1 | 09:10:12 | 1.82 | 53.22 | 11.32 | 0 |
| 2 | 09:11:26 | 1.78 | 73.65 | 9.86 | 0 |
| 3 | 09:15:43 | 5.65 | 76.66 | 13.08 | 0 |
| 4 | 09:59:40 | 5.22 | 53.50 | 10.39 | 0 |
| 5 | 10:00:50 | 3.01 | 69.65 | 7.31 | 0 |
| 6 | 10:06:45 | 2.42 | 53.70 | 10.67 | 0 |
| 7 | 10:07:40 | 2.12 | 54.29 | 10.76 | 0 |
| 8 | 11:00:43 | 3.61 | 60.24 | 10.41 | 0 |
| 9 | 11:05:36 | 4.54 | 52.40 | 10.46 | 0 |
| 10 | 11:06:30 | 3.20 | 52.72 | 9.61 | 0 |

### Contended runs, pre-fix code (2026-11-26 03:57Z to 04:57Z)

`runs.sh contended`: one `nice -n 19 python3 -c 'while True: pass'` per core (20), same pytest command. The loop was
stopped while the script waited for other jobs. `load1 at start` was read after the loop (re)started.
Busy processes left afterwards: 0.

| run | start (Z) | load1 at start | elapsed s | max_gap_s | exit |
|---|---|---|---|---|---|
| 1 | 03:57:07 | 3.07 | 46.97 | 2.38 | 0 |
| 2 | 04:43:50 | 1.54 | 39.03 | 2.53 | 0 |
| 3 | 04:44:30 | 14.45 | 39.83 | 1.84 | 0 |
| 4 | 04:45:14 | 22.89 | 43.14 | 4.39 | 0 |
| 5 | 04:45:54 | 29.58 | 39.15 | 3.00 | 0 |
| 6 | 04:46:37 | 31.50 | 42.25 | 2.46 | 0 |
| 7 | 04:48:02 | 30.05 | 83.62 | 9.68 | 0 |
| 8 | 04:54:42 | 2.84 | 38.56 | 2.37 | 0 |
| 9 | 04:55:22 | 15.93 | 39.93 | 3.32 | 0 |
| 10 | 04:56:01 | 22.07 | 38.15 | 2.08 | 0 |

### Deadlock injection, final code

`deadlock.sh`, in a scratch copy of the tracked files outside the repository (the log shows `hakf` imported from the
copy's `src/`): `HANG=<a|b> PYTHONPATH=<plugin>:<copy>/src:<copy> timeout 400 nice -n 19 .venv/bin/python -m pytest -q
-p no:cacheprovider -p hang_plugin tests/integration/test_e2e_golden_8.py::test_e2e_06_snapshot_isolation_under_32_readers`.
Time to fail is measured from the stall start (call end minus the reported stall) to process exit; the bound is 135 s.

| case | injected block | exit | reported stall s | stall start to exit s | block to exit s | message names |
|---|---|---|---|---|---|---|
| a | `World.approve` | 1 | 120.1 | 121.3 | 121.3 | `promoter` and the 32 readers, each `last stage: passed the barrier` |
| b | `reader-7`, second `Surface.resolve_workflow` | 1 | 120.5 | 120.7 | 167.7 | only `reader-7 (last stage: passed the barrier)` |

In (b) the other threads kept completing stages for about 47 s after the block, so the stall starts then.

Pre-fix code: (a) exit 1, stall reported at 120.2 s, **145.8 s from block to exit** (over the bound). (b) exit 1,
120.3 s, 168.7 s from block to exit (stall start not measured). Logs: `deadlock-[ab]-prefix.log`.

### Pre-fix to final

```diff
--- g6-prefix-reconstructed.py	2026-11-26 04:09:16.093610346 -0800
+++ tests/integration/test_e2e_golden_8.py	2026-11-26 00:17:16.679672393 -0800
@@ -356,6 +356,7 @@
 
     barrier = threading.Barrier(READERS + 1)  # no timeout: the stall check bounds every wait
     promoted = threading.Event()
+    abandoned = threading.Event()  # set on a stall, so the polling readers stop and pytest can exit
     errors: dict[str, BaseException] = {}
     seen: dict[int, list[int]] = {i: [] for i in range(READERS)}
     first: dict[int, int] = {}
@@ -373,6 +374,8 @@
             last_stage[threading.current_thread().name] = stage
 
     def read_once(surface: Surface, i: int) -> None:
+        if abandoned.is_set():
+            raise RuntimeError("G6 abandoned after a stall")
         packet = surface.assemble_context_packet("descriptor reliability for screening")
         flow = surface.resolve_workflow(DESCRIPTOR_SOP)
         seen[i] += [packet.revision, flow.revision]
@@ -429,9 +432,12 @@
                 for t in threads
                 if t.is_alive()
             ]
-        assert not hung or stalled < STALL_S, (
-            f"stall: no stage completed for {stalled:.1f} s; live threads: {', '.join(hung)}"
-        )
+        if hung and stalled >= STALL_S:
+            abandoned.set()
+            promoted.set()  # wakes the readers' poll; their next read raises
+            raise AssertionError(
+                f"stall: no stage completed for {stalled:.1f} s; live threads: {', '.join(hung)}"
+            )
     elapsed = time.perf_counter() - started
     print(  # reported, never asserted
         f"G6 elapsed {elapsed:.2f}s with {READERS} readers, max_gap_s {progress['max_gap_s']:.2f}"
```

## Artifacts

- proof/08-qa.md - qa PASS: G6 10/10 under all-core contention on final f2156f2 (max_gap_s <=6.67 vs STALL_S 120); deadlock a/b fail naming the thread within 135 s

## Residue / caveats

- **No contended run exists on the final code.** The re-run waited behind an `eta-rxncat` UMA job and HACF test runs,
  and the lead said to hand off (message to build-execute, 2026-11-26 12:08Z). The auditor rules on whether the pre-fix
  10/10 carries over; if not, the audit re-runs it (`runs.sh contended <log>`).
- The fix is not purely on the failure path: a passing run now also creates `abandoned` and checks
  `abandoned.is_set()` (false) at the top of every `read_once`. The other changes run only on a stall.
- The final slice command and oracle ran niced while the `eta-rxncat` UMA job was using about 16 cores.
- "Quiet" means no other job was detected at the start of a run; load1 at start was 1.8 to 5.7.
- In case (a) the promoter stays blocked; its daemon thread ends with the process.
