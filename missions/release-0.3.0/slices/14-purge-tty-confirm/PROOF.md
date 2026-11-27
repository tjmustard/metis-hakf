# PROOF - OPR.0.3.0.14 Make the purge confirmation work on a real terminal (D30-0001)

> A slice is not done until this file maps every `## Proof contract` item of its SPEC.md to
> evidence under `proof/`. Add each C1 artifact with `hyper_spec.py proof`, which writes the
> artifact's header and lists it under "Artifacts"; never place evidence by hand.

## What this proves

Builder's mapping; the audit judges it. Code is at 29a9af7.

| Proof contract item | Evidence |
|---|---|
| Case (a) fails on the base `purge.py`, passes after | `proof/14-guard.md` |
| Cases (a)-(f), equal fd counts in (a)-(e), clean skip | `tests/unit/test_purge_tty.py`; `proof/14-guard.md` |
| Req 7's three tests, req 8's guard and pin; other tests unchanged | `tests/unit/test_purge.py`, `tests/conftest.py`; `proof/14-guard.md` |
| Req 9 and req 10 | `test_the_cli_applies_a_purge_confirmed_on_a_real_terminal`; `proof/14-binary.md` |
| `src/` scope | `proof/14-guard.md` |
| Oracle exits 0 | `proof/14-guard.md` |

## Artifacts

- proof/14-guard.md - guard CLEAR: right-answer pty case: NotInteractive on old code, passes after; scope PASS; suite 1271 passed exit 0
- proof/14-binary.md - guard CLEAR: uv run hakf purge --apply on a real pty: typed 12 hex, exit 0, done revision 3 -> 4
- proof/14-qa.md - qa PASS: old purge.py fails case (a) with NotInteractive; fixed passes on a real pty; TJ command exit 0 on a pty; suite exit 0

## Residue / caveats

No test forces `io.FileIO` or `io.TextIOWrapper` construction to fail, or hangs the pty up mid-read.
The `.venv-extras/bin/hakf` fallback was not tested. TJ's manual re-run is mission tag condition 5.
