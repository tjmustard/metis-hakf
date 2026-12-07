---
id: OPR.0.3.3.4
slice: 04-purge-tty-dev-fd
mission: release-0.3.3
status: done
stage: wip
verified: "2026-12-04 against scaffold (hyper_scope slice create)"
created: "2026-12-04"
intent: "Make tests/unit/test_purge_tty.py count the child's open descriptors through /dev/fd, falling back to /proc/self/fd only when /dev/fd is missing, with a liveness probe so the fd-leak check stays as strict on macOS as on Linux, test-only and never Linux-only."
depends_on: [OPR.0.3.3.3]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: audited
node_id: hakf_store
parent: null
hacf_touches: [tests/unit/test_purge_tty.py, missions/release-0.3.3/NOTES.md]
hacf_oracle: [[nice, "-n", "10", env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q", "-p", "no:cacheprovider", tests/unit/test_purge_tty.py], [python3, "-c", "import sys; t=open('tests/unit/test_purge_tty.py').read(); p=[l for l in t.splitlines() if '/proc' in l]; ok=len(p)==1 and '/dev/fd' in p[0] and 'isdir' in p[0] and t.count('listdir(\"/proc')==0; sys.exit(0 if ok else 1)"], [nice, "-n", "10", env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: test_purge_tty lists descriptors through /dev/fd (the Mac runner)

## Intent

Make `tests/unit/test_purge_tty.py` count the child's open descriptors through `/dev/fd`, which Linux and
macOS both have, falling back to `/proc/self/fd` only when `/dev/fd` is missing, so the six tests that fail
on TJ's Mac Mini runner (macOS has no `/proc`) pass there without becoming Linux-only and without weakening
the fd-leak check.

Context the builder needs:
- **Authority:** mission §5.0 R33-25 (the lead's ruling on advisor row
  `qitem-20261204221234-219ebbb912ebd56a`); R33-24 (own-commit check).
- **Ledger:** `hakf_store` owns `tests/unit/test_purge_tty.py` (`spec/compiled/architecture.yml`). The slice
  edits that one test file and `missions/release-0.3.3/NOTES.md`; it changes no module's behaviour.
- **Where `/proc` is used:** the `_CONFIRM` child script, `tests/unit/test_purge_tty.py:45` (`before`) and
  `:50` (`after`). `_CONFIRM` runs in the five `test_the_confirmation_on_a_real_terminal` cases and in
  `test_without_a_controlling_terminal_it_is_not_interactive`: the six Mac failures.
  `test_the_cli_applies_a_purge_confirmed_on_a_real_terminal` does not list descriptors.
- **Linux equivalence, checked by resolve on this host (2026-12-04):** `/dev/fd` is a symlink to
  `/proc/self/fd`; `os.listdir` of both in one Python process gave the same list (`0 1 2 3`), and opening one
  more descriptor raised the `/dev/fd` count by exactly 1. So on Linux the counts are the same descriptors and
  no compensation is needed. On macOS `/dev/fd` is the `fdesc` file system, which lists the calling process's
  open descriptors. A platform whose `/dev/fd` lists only 0-2 (FreeBSD without `fdescfs`) would make the
  comparison vacuous; requirement 2 makes that a failure instead of a silent pass.
- **Tier A budget:** about 0 s. No test is added; the module ran 7 passed in 0.98 s before the change and a
  prototype of this change ran 7 passed in 1.02 s.
- **Test command:** `nice -n 10 env UV_OFFLINE=1 uv run --frozen pytest -q -p no:cacheprovider
  tests/unit/test_purge_tty.py`.

## 1. The Confidence Mandate

**Score: 9/10.** The test file, the ledger node and both `/proc` uses are read; the Linux equivalence was
measured; a throwaway prototype of requirements 1-2 passed the module (7 passed) and the static oracle
(rc 0, rc 1 on the current tree), and was removed. Held back one point: no seat can run macOS here, so the Mac
result is TJ's next runner trial; if `/dev/fd` on his Mac fails the liveness probe, that is a finding for the
lead, not a reason to skip.

## Mini-requirements

1. **One descriptor directory.** In `_CONFIRM`, after the `tty_confirm` import, one line chooses the
   directory, written exactly so: `FD_DIR = "/dev/fd" if os.path.isdir("/dev/fd") else "/proc/self/fd"`.
   A helper `fds()` returns `len(os.listdir(FD_DIR))`. `before` and the second `result["fds"]` entry both
   call `fds()`. That line is the only line of the file that contains `/proc`, and the file has no
   `listdir("/proc`.
2. **The listing must be live (strictness).** Before `before` is taken, the child probes the listing once:
   `probe = fds()`, open `os.devnull` read-only, require `fds() - probe == 1`, close it, require
   `fds() == probe`. Otherwise it ends with `SystemExit("fd_listing_not_live: <FD_DIR>")`, a non-zero exit,
   so `confirm_on_pty` fails with "the child reported no result" and the no-terminal test fails its
   `returncode == 0` assertion. It never skips.
3. **The check itself is unchanged.** `assert after == before` stays as written in
   `test_the_confirmation_on_a_real_terminal`, with the same parametrisation and ids, and both counts are taken
   at the same points around `tty_confirm` as now. No `skipif`, `xfail`, platform marker or
   `sys.platform` branch is added. The module-level `fcntl`/`termios`/`openpty` skips stay as they are.
4. **Mutant (Tier A, by hand, not committed):** with `FD_DIR` forced to a directory whose listing does not
   change (for example a `tmp_path` directory), the six `_CONFIRM` tests fail; restored, all seven pass.
   Record the two results in NOTES.
5. **Out of reach of this slice:** running on macOS (TJ's runner); any other Mac failure the runner reports
   goes to the lead.

## 3. Implementation Plan (Task List)

- [x] Task 1: the `FD_DIR` line, `fds()` and both counts through it (req 1).
- [x] Task 2: the liveness probe (req 2).
- [x] Task 3: the mutant run and the restored run (req 4); the test command, ruff check and format.
- [x] Task 4: the oracle; the R33-24 own-commit check; a NOTES field note with the results.

## 4. The Negative Space (Constraints)

- **DO NOT** change any file under `src/`, `config/` or `uv.lock`, or any test file other than
  `tests/unit/test_purge_tty.py`.
- **DO NOT** mark any test Linux-only or add a `skipif`, `xfail` or pytest marker.
- **DO NOT** loosen `assert after == before` or move the counts away from `tty_confirm`.
- **DO NOT** keep `/proc/self/fd` as the first choice; it is only the fallback when `/dev/fd` is missing.
- **DO NOT** commit the mutant.

## Proof contract

- [ ] `tests/unit/test_purge_tty.py` passes on Linux: 7 passed (test command, exit 0).
- [ ] The static oracle exits 0: exactly one line names `/proc`, it is the `FD_DIR` line with `/dev/fd` and
      `isdir`, and no `listdir("/proc` remains.
- [ ] The mutant makes the six `_CONFIRM` tests fail; restored, 7 pass (NOTES).
- [ ] The full suite, `ruff check .` and `ruff format --check .` exit 0.
- [ ] The R33-24 own-commit check holds with `P` = `src/ config/ uv.lock`: the merge list is exactly
      `1b53e59` and `ca94762`, each merge's `git show --cc` is empty, and own non-merge commits touch none of `P`.
- [ ] The slice's own commit changes only `tests/unit/test_purge_tty.py`, `missions/release-0.3.3/NOTES.md`
      and its slice files.

## Source material

- `missions/release-0.3.3/SPEC.md` §5.0 R33-24, R33-25
- `tests/unit/test_purge_tty.py` (`_CONFIRM`, `confirm_on_pty`, the two `_CONFIRM` tests)
- `spec/compiled/architecture.yml` node `hakf_store`

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 03 (`OPR.0.3.3.3`, audited), for order only; nothing it built is used.
