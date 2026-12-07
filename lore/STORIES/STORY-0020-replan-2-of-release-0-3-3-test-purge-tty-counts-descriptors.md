**Replan 2 of release-0.3.3 (R33-25; new test-only slice 04 `purge-tty-dev-fd`, OPR.0.3.3.4; lead row `qitem-20261204225005-e813ebba`; advisor row `qitem-20261204221234-219ebbb912ebd56a`).**

**What was planned:** the v0.3.2 suite, with the `test_purge_tty` fd-leak check reading `/proc/self/fd` inside its child script.

**What forced the replan:** TJ's Mac Mini runner trial of the v0.3.2 suite had six failures in `tests/unit/test_purge_tty.py`. The child script listed `/proc/self/fd`, and macOS has no `/proc`. The six were the five `test_the_confirmation_on_a_real_terminal` cases and `test_without_a_controlling_terminal_it_is_not_interactive`.

**What changed:**
- The child counts its descriptors through `/dev/fd`, which Linux and macOS both have. It falls back to `/proc/self/fd` only when `/dev/fd` is missing.
- The child also runs a liveness probe: it opens one descriptor, the count must rise by exactly 1, and it must fall back. A static `/dev/fd` (0 to 2 only, as on FreeBSD without `fdescfs`) therefore fails the test instead of passing it vacuously.
- The tests are not marked Linux-only. On Linux, `/dev/fd` is a symlink to `/proc/self/fd`, so the two listings agree.
- Test-only: no `src/`, `config/` or `uv.lock` change. The R33-24 own-commit check is unchanged. Tier A cost is about 0 s.

**Lesson:** a test that reads an OS-specific path fails on the other OS. Prefer the path both platforms have, and make the test prove it is live rather than trust an empty listing.
