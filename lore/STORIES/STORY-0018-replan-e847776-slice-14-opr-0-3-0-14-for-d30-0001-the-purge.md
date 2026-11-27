**Replan e847776: slice 14 (OPR.0.3.0.14) for D30-0001, the purge confirmation on a real terminal (mission release-0.3.0, `HACF-Replan-Of: OPR.0.3.0.9`).**

**What was planned:** `tty_confirm` in `src/hakf/store/purge.py` asked for the purge confirmation on `/dev/tty`. Slice 09 wrote it. The slice 09 tests replaced the confirmer or patched `builtins.open`, so none of them reached a real terminal.

**What forced the replan:**
- **D30-0001:** TJ ran the purge by hand in his own terminal. `--apply` refused on every real terminal. `tty_confirm` opened `/dev/tty` in text `r+` mode, which needs a seekable stream; a terminal is not one, so `io.UnsupportedOperation` (an `OSError`) was raised and `except OSError` turned it into `NotInteractive`.
- The suite passed because no test ran the gate on a pty, so the defect reached TJ's manual run.
- TJ's answer, quoted from row `qitem-20261127194853-8eb7d69dff16683a`: "A: fix in v0.3.0 (Recommended)". He asked for a replan slice through the full sequence, getpass's pattern, a real-pty test, then a merge forward into v0.3.1 and v0.3.2, with the v0.3.0 tag waiting on his purge re-run on a fresh scratch copy.

**What changed:**
- R345 (e847776) added slice 14. It opens `/dev/tty` with `os.open(O_RDWR | O_NOCTTY)`, uses one owning file object and one text wrapper in getpass's layout, and treats only the open failure as `NotInteractive`. Read and write errors, invalid UTF-8 and `KeyboardInterrupt` surface unchanged. EOF is a refusal. The confirmer runs before any lock or write, so a failure leaves the instance untouched.
- The tests run a real pty child with a controlling terminal, a separate result pipe, a 10 s deadline and no sleeps. They cover a right answer, a case-folded right answer, a wrong answer, EOF, invalid UTF-8 and no controlling terminal. The right-answer case fails on the old code. The two tests that patched `builtins.open` now patch `os.open`, so none can reach the real `/dev/tty`.
- A light red team (R346, RT-1401..RT-1409) gave 0 High, 6 Medium and 3 Low findings. Nine were accepted into the slice. RT-1406 is the lead's step at the merge forward, not the slice's.
- ADR-0023 binds v0.3.1 onward, not v0.3.0, so no exception was needed for this slice.
- The fix landed at 29a9af7. The slice 14 proof and the audit followed (0b0efe7, f3bee09, PASS, ledger reconciled).
- TJ re-ran the purge on a fresh scratch copy at f3bee09 and got `purge ... done: revision 0 -> 1`, with the four limit lines printed. The optional wrong-answer refusal was not run. His word is recorded as advisor row `qitem-20261127201458-7332fa4f84adcf2e`: "purge OK".

**What this tells us:** a human gate that reads a terminal must be tested on a real pseudo-terminal. A replaced confirmer tests the callers but does not test the gate. See the linked decision.
