---
id: OPR.0.3.0.14
slice: 14-purge-tty-confirm
mission: release-0.3.0
status: active
stage: wip
verified: "2026-11-27 against scaffold (hyper_scope slice create)"
created: "2026-11-27"
intent: "Make hakf purge --apply's confirmation work on a real terminal (D30-0001): tty_confirm opens /dev/tty with os.open(O_RDWR | O_NOCTTY) in getpass's layout, flushes the prompt before reading, maps only the open failure to NotInteractive, and is proven on a real pseudo-terminal."
depends_on: [OPR.0.3.0.12]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: hakf_store
parent: null
hacf_touches: [src/hakf/store/purge.py, tests/conftest.py, tests/unit/test_purge.py, tests/unit/test_purge_tty.py, README.md, missions/release-0.3.0/NOTES.md]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [env, "UV_OFFLINE=1", "UV_PROJECT_ENVIRONMENT=.venv-extras", uv, run, "--frozen", "--extra", slack, "--extra", github, pytest, "-q", "-m", extras], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Make the purge confirmation work on a real terminal (D30-0001)

## Intent

`hakf purge … --apply` always refuses on a real terminal.
- `tty_confirm` opens `/dev/tty` with `open(..., "r+", encoding="utf-8")`.
- Text-mode `r+` builds a `BufferedRandom`, which needs a seekable stream. A tty is not seekable, so
  `io.UnsupportedOperation` (an `OSError`) is raised.
- The `except OSError` around the open turns it into `NotInteractive`.

TJ found it in his manual purge test (Change Log 2026-11-27). The tests only ever used a replaced confirmer
or a patched `builtins.open`, so they could not see it.

TJ's decision, quoted (advisor row `qitem-20261127194853-8eb7d69dff16683a`):
**"A: fix in v0.3.0 (Recommended)"**:
- a replan slice on `feature/hakf-v0.3.0` through the full sequence;
- getpass's pattern (`O_RDWR | O_NOCTTY`, separate read and write wrappers) with a narrowed except;
- a real-pty test;
- then a merge forward into v0.3.1 and v0.3.2.

The v0.3.0 tag waits on TJ's purge re-run on a fresh scratch copy. ADR-0023 binds test/eval releases from
v0.3.1 on, not v0.3.0, so this needs no exception (mission §5.0 R345). The light red team (RT-1401..RT-1409)
is disposed in R346.

**Out of scope:** the merge forward into v0.3.1 and v0.3.2, and the scoping of those missions' `src/` gates
(RT-1406). That is the lead's next step after this slice is audited. This slice edits no v0.3.1 or v0.3.2
file.

Context the builder needs:
- **Authority:** mission §2.1 (the D30-0001 row), §5.0 R345, R346; R328 (the harness refusal), R303 (the watch
  lock), D-302 (purge); the Change Log line of 2026-11-27.
- **Ledger:** `hakf_store` (`src/hakf/store/purge.py`). Standard library only (`io`, `os`; `pty`, `termios`,
  `select`, `socket` in tests). No contract change: `tty_confirm(summary, expected) -> bool` and
  `PlanConfirmer` keep their signatures.
- **`<base>`** is the sha on this slice's PROGRESS `executing - Start <sha>` line.
- **Offline test command:** `UV_OFFLINE=1 uv run --frozen pytest -q tests/unit/test_purge.py
  tests/unit/test_purge_tty.py tests/unit/test_purge_crash.py tests/unit/test_cli.py`. POSIX only; no network,
  no keys.

## 1. The Confidence Mandate

**Score: 9/10.** The defect has one line, a pty repro and a known-good stdlib pattern (`getpass.unix_getpass`).
The red team confirmed:
- the root cause;
- that the confirmer runs before every lock and write;
- that `start_new_session` runs `setsid` before the child's code.

Held back: pty end-of-output and hangup behaviour differs across kernels. Req 6 bounds every read and the
child's life, so a kernel difference fails a test with a message rather than hanging it.

## Mini-requirements

1. **Open (the narrowed except).** `fd = os.open("/dev/tty", os.O_RDWR | os.O_NOCTTY)`. Only an `OSError`
   from this call becomes `NotInteractive(NOT_INTERACTIVE)` (`from None`, as today). That covers `ENXIO` (no
   controlling terminal), `ENOENT` and `EACCES`. Nothing after the open is inside that `except`.
2. **Layout: getpass's actual code (RT-1402).** CPython's `unix_getpass` uses one owning raw stream and one
   text wrapper over it, not two wrappers. The slice follows that code, because it is the pattern TJ named
   (R346):
   - `raw = io.FileIO(fd, "w+")` owns the fd.
     - If constructing it raises, call `os.close(fd)` and re-raise.
     - After it exists, nothing calls `os.close(fd)`.
   - `stream = io.TextIOWrapper(raw, encoding="utf-8", errors="strict")`. If constructing it raises, close
     `raw` and re-raise.
   - No `BufferedRandom`, no text `r+`/`w+` open, no `seek`/`tell`.
   - **No wrapper is left to garbage collection.** `stream` and `raw` are both closed explicitly before
     `tty_confirm` returns or raises. That covers right, wrong and EOF answers and every exception, so no
     finalizer can later flush onto a reused fd number.
   - **A flush error never masks the original exception.**
     - On a normal return, `stream.close()` runs and a close-time flush error propagates (no exception is
       in flight).
     - When an exception is in flight, `stream.close()` runs with a close-time `OSError` suppressed, then
       `raw.close()` runs (idempotent), and the original exception propagates unchanged.
     - `TextIOWrapper.close` closes its buffer even when its flush raises, and the slice relies on that.
   - The builder may use two wrappers only if every property above holds, both are closed explicitly
     (read wrapper first, then write wrapper), and the fd is closed after both.
3. **Prompt order (RT-1401).** The summary is written, then the prompt, then `stream.flush()` is called
   **explicitly**, and only then is the answer read. The prompt has no newline, so line buffering alone
   would not show it.
4. **Exceptions after the open surface unchanged.** `tty_confirm` catches nothing after the open except
   the suppressed close-time error in req 2.
   - `OSError` from a write or read (`EIO` after a hangup, `BrokenPipeError`) propagates.
   - `UnicodeDecodeError` from an answer that is not UTF-8 propagates.
   - `KeyboardInterrupt` propagates.
   - EOF (an empty `readline`) is not an error. It is an empty answer and returns `False`.
   - None of these are `NotInteractive`. `apply` calls the confirmer before any lock or write (the one
     earlier write, the instance key's creation on first use, happens today too). So a first run is
     unchanged and a resumed run's journal is as it was, asserted by tree equality, as
     `test_the_default_confirmer_needs_a_dev_tty` does.
   - The CLI's `_run` does not map them: the user sees the exception and exit 1. That is the intended
     "surface, not hide". NOTES say so.
5. **Unchanged.** These stay the same:
   - the summary line and the prompt text `"Type the first 12 characters of the plan sha to apply it: "`;
   - the order summary → prompt → flush → read;
   - `.strip().lower()` on the answer, and `hmac.compare_digest`;
   - the 12-character rule (`plan_sha[:12]`, in `apply`);
   - the harness refusal (`AGENT_ENV_VARS`, R328) and the watch-lock refusal (R303).

   No other function in `purge.py` changes. The only other allowed line is a module-level `import io` (and
   `import errno` if used) in the import block (RT-1403). No other `src/` file changes.
6. **Real-pty tests (`tests/unit/test_purge_tty.py`, new).** These do not replace the confirmer.
   - **Child.** `master, slave = os.openpty()`. The child runs `[sys.executable, "-c", snippet]` through
     `subprocess.Popen` with `start_new_session=True` (no `preexec_fn`), stdin/stdout/stderr on `slave`,
     and `pass_fds` for a separate result pipe.
     - The snippet's first line is `fcntl.ioctl(0, termios.TIOCSCTTY, 0)`, which makes the pty the
       controlling terminal (RT-1405 c).
     - It then checks that `os.open("/dev/tty", ...)` succeeds and closes it, and calls
       `hakf.store.purge.tty_confirm("summary", "abcdef012345")`.
     - It writes one JSON line to the result pipe: `{"ok": <bool>}` or `{"exc": "<type name>"}`, plus the
       `/proc/self/fd` count before and after the call. The pty carries only the prompt and the typed
       answer.
   - **Parent.**
     - (a) Close the parent's copy of `slave` right after `Popen` (RT-1405 a).
     - Read `master` with `select` against one **deadline** (10 s for the whole case), wait for the prompt
       text, then write the answer.
     - (b) On Linux, treat `OSError(EIO)` from reading `master` as end of output, not as a test error
       (RT-1405 b).
     - (e) Read the result pipe after `proc.wait(timeout=<remaining>)`. If the deadline passes, or the
       child exits early, fail with the bytes read so far. A `finally` kills and reaps the child and closes
       `master` and both pipe ends.
     - No `time.sleep`, no retries, no `flaky` marker.
   - **Cases:**
     - (a) `abcdef012345\n` → `True`;
     - (b) `ABCDEF012345\n` → `True`;
     - (c) `nope\n` → `False`;
     - (d) EOF (`\x04` at line start) → `False`;
     - (e) bytes `b"\xff\n"` → `UnicodeDecodeError`;
     - (f) a child with `start_new_session=True`, stdio on pipes and **no** `TIOCSCTTY` → `NotInteractive`.
     - In (a)-(e) the fd count after equals the count before (req 2, no leak).
   - **Regression:** case (a) is the D30-0001 regression test. On the old `open(..., "r+")` code it reports
     `NotInteractive`. The builder runs it once against `<base>`'s `purge.py` before the fix and puts that
     failing output in proof.
   - **Skip (RT-1405 d):** skip the module cleanly when `termios` or `os.openpty` is missing, **or** when
     `os.openpty()` raises `OSError` at import time (containers without devpts). Tier A offline tests: no
     `live` or `extras` marker.
7. **In-process unit tests, no terminal (`tests/unit/test_purge.py`).**
   - **Rewrite** `test_the_default_confirmer_needs_a_dev_tty`: patch `hakf.store.purge.os.open` to raise
     `OSError(errno.ENXIO)` for `/dev/tty` → `NotInteractive`, with the tree unchanged.
   - **Replace** `test_tty_confirm_compares_what_was_typed` (it patched `builtins.open`) with
     `socket.socketpair()`, not a pipe (RT-1407):
     - patch `os.open` to return a dup of one end's fd;
     - type into the other end, and read the prompt back from it;
     - assert the three answers and that the prompt arrived before the read (req 3).
   - **Masking test (req 2):** on the socketpair, patch `hakf.store.purge.io.TextIOWrapper` with a subclass
     whose `readline` raises `OSError(errno.EIO)` and whose close-time `flush` raises `OSError(errno.EPIPE)`.
     `tty_confirm` raises the **EIO** error, and both the wrapper and the raw stream report `closed`.
8. **The hang guard is suite-wide (RT-1404).** Add an autouse fixture to **`tests/conftest.py`** that wraps
   `os.open`. It delegates every other path to the real call, and for `/dev/tty` raises
   `AssertionError("a test reached the real /dev/tty")`.
   - A test's own `monkeypatch` of `os.open` takes precedence, since it is applied after the fixture.
   - Child processes are unaffected.
   - Pin it with one test that calls `purge.tty_confirm("s", "x")` with no patch and expects that
     `AssertionError`, not a hang.
   - No other fixture in `tests/conftest.py` changes.
9. **End to end through the CLI (add it if it runs cleanly, RT-1408).** Use the req 6 harness in a tmp
   instance built by `test_purge.py`'s world helpers.
   - The child runs `[sys.executable, "-c", "from hakf.cli import app; app()", "purge", "source", <id>,
     "--root", <tmp>, "--apply", "--plan-sha", <sha>]`. There is no `hakf/__main__.py`.
   - Its env is `os.environ` minus `AGENT_ENV_VARS`, minus every `HAKF_*`, minus every name containing
     `KEY`, `TOKEN` or `SECRET`.
   - Assert that `--root` is under `tmp_path`. Type the 12 hex characters, then assert exit 0, the
     `purge … done` line, and the target gone.
   - NOTES say that the env strip is test-only, and that R328 is a stated limit, not proof of a human
     (README "Stated limits").
   - If this cannot be made deterministic within the 10 s deadline, leave it out and say why in NOTES. Do
     not mark it flaky or retry it.
10. **The binary TJ will use (RT-1409).** Once, by hand, in a tmp instance outside the repo, the builder
    runs `uv run --frozen --extra slack --extra github hakf purge source … --apply --plan-sha …` from the
    worktree through the req 6 harness (as a script). Fall back to `.venv-extras/bin/hakf` only after a
    `uv sync --frozen --extra slack --extra github` of that venv at that sha. The builder records the exact
    command and its output in proof (`proof/14-binary.md`). This is the command TJ's tag check (5) uses.
11. **README.** In the purge section, replace "No seat could drive a real TTY, so the confirmation has been
    tested only through a replaced confirmer." with a sentence saying the confirmation is tested on a real
    pseudo-terminal (D30-0001, fixed in this release). Keep TJ's manual `--apply` line, now on "a fresh
    `cp -a` scratch copy". Change nothing else in the README.
12. **NOTES.** Under a new "Slice 14" heading:
    - TJ's decision, quoted;
    - the root cause and the layout chosen (req 2), with why;
    - the exception map (req 4);
    - the old-code failing run (req 6);
    - whether req 9 was added;
    - the req 10 command;
    - that the merge forward is the lead's next step and out of scope.

## 3. Implementation Plan (Task List)

- [x] Task 1: req 8, the suite-wide guard, first, so no later step can hang. Then req 7's rewrite of the
  default-confirmer test.
- [x] Task 2: req 6 harness and cases (a)-(f); run (a) against `<base>`'s `purge.py` and record the failure.
- [x] Task 3: the fix (reqs 1-5); req 7's socketpair and masking tests; `test_purge.py` and
  `test_purge_tty.py` green.
- [x] Task 4: req 9 if it runs cleanly; req 10 by hand; req 11 README; req 12 NOTES.
- [x] Task 5: the slice command, then the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** change any `src/` file other than `src/hakf/store/purge.py`. In it, change only `tty_confirm`
  (a new private helper called only by `tty_confirm` is allowed) and add `import io` / `import errno`.
- **DO NOT** add a bypass, a flag, an env var or a stdin fallback for the confirmation. It is still read only
  from `/dev/tty`.
- **DO NOT** change the prompt, its order, the 12-character rule, `compare_digest`, `AGENT_ENV_VARS`, the
  watch-lock refusal or the stated limits.
- **DO NOT** let any test open the real `/dev/tty` of the process running pytest (req 8). **DO NOT** use
  `time.sleep`, `preexec_fn`, retries or a `flaky` marker.
- **DO NOT** read `tests/candidate_outputs/` or `spec/archive/`. **DO NOT** run a purge against any instance
  outside `tmp_path`, except req 10's own tmp instance.
- **DO NOT** edit any v0.3.1 or v0.3.2 file, or merge forward (the lead's step). **DO NOT** touch lore,
  CHANGELOG or the version.

## Proof contract

- [ ] Case (a) fails on `<base>`'s `purge.py` (output in proof) and passes after the fix.
- [ ] Cases (a)-(f) pass, with fd counts equal in (a)-(e). The module skips cleanly where there is no pty.
- [ ] Req 7's three tests pass, including the masking test. Req 8's guard and its pin pass. Every other test
  in `test_purge.py`, `test_purge_crash.py` and `test_cli.py` is unchanged and passing.
- [ ] Req 9 passes, or NOTES say why it was left out. `proof/14-binary.md` holds req 10's command and output.
- [ ] `git diff <base> --stat -- src/` lists only `src/hakf/store/purge.py`. Every new-side line of its `-U0`
  diff lies inside `tty_confirm` or a new private helper it calls (by `ast` line range at HEAD), or is
  `import io` / `import errno` in the import block.
- [ ] The oracle exits 0: offline suite, extras run, ruff check, ruff format check.

## Source material

- `missions/release-0.3.0/SPEC.md` §2.1, §5.0 R345, R346, R328, R303, D-302; `HAKF_Living_Master_Plan.md`
  Change Log 2026-11-27; the light red team (copy at
  `~/.hacf/metis-hakf-hacf/drafts/release-0.3.0/slice14/RedTeam_Report.md`)
- `src/hakf/store/purge.py` (`tty_confirm`, `apply`, `AGENT_ENV_VARS`, `_key`), `src/hakf/confirm.py`
  (`NotInteractive`), `src/hakf/cli.py` (`_purge_confirmer`, `_run`), `pyproject.toml` (`hakf = hakf.cli:app`)
- CPython `Lib/getpass.py` (`unix_getpass`), the pattern TJ named
- `tests/conftest.py`, `tests/unit/test_purge.py` (world helpers, the tests in req 7, the CLI apply test)

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 12 (the last audited slice; it owns the README purge section this slice edits).
