# PROOF - OPR.0.3.2.7 Keep the Kinetic Projection body on a new version; stop the watcher by a flag

> A slice is not done until this file maps every `## Proof contract` item of its SPEC.md to
> evidence under `proof/`. Add each C1 artifact with `hyper_spec.py proof`, which writes the
> artifact's header and lists it under "Artifacts"; never place evidence by hand.

## What this proves

Builder's mapping; the audit judges it. Tests are at 2b3c967.

| Proof contract item | Evidence |
|---|---|
| Former xfails pass; 0 xfailed; every supersede case asserts its claim | `test_mutation_routing.py`; `proof/07-guard.md` (full suite 0 xfailed) |
| Req 3, seven nodes | `test_mut_temp_new_version_keeps_the_kinetic_projection_body`; NOTES "Slice 07" table |
| Req 4 (a)-(f), 5, 9(a); existing tests unchanged | `test_curator.py` (`test_kinetic_*`), `test_surface.py`; `proof/07-guard.md` |
| Cassette digests unchanged | `proof/07-guard.md` (empty diff of the test file, suite passes) |
| Req 12 scope; empty diff of uv.lock, examples, fixtures, connectors | `proof/07-guard.md` |
| Oracle exits 0 | `proof/07-guard.md` |

## Artifacts

- proof/07-guard.md - guard CLEAR: scope check PASS at HEAD; full suite 1771 passed 0 xfailed 113.76s exit 0; cassette digests unchanged
- proof/07-qa.md - qa PASS: oracle exit 0 (1771 passed), 21 new tests red on pre-slice src, src/ scope check pass, cassette digests unmoved

## Residue / caveats

No test exercises the real signal-during-`wait` race (req 9: neither test depends on it). `_WatchStop`
is nested in `watch_slack` (NOTES "Slice 07").
