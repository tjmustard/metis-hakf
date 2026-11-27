## Context
v0.3.0's purge confirmation (`tty_confirm`) shipped broken: it opened `/dev/tty` in text `r+` mode, which needs a seekable stream, so it raised on every real terminal and refused (D30-0001). Every test replaced the confirmer or patched `builtins.open`, so no test reached a terminal, and the README said so. TJ found it in his manual run.

## Decision
A human gate that reads from a terminal is tested on a real pseudo-terminal: `os.openpty()` with the slave as the child's controlling terminal, a result pipe separate from the pty, a bounded deadline and no sleeps. The tests cover a right answer, a wrong answer and no controlling terminal, and one of them must fail on the broken code. A replaced confirmer still tests the callers, but it does not count as testing the gate. No test may open the real `/dev/tty` of the process running pytest.

## Consequences
Catches open-mode and controlling-terminal defects offline, before TJ's manual run. It costs a POSIX-only test module that skips cleanly elsewhere.
