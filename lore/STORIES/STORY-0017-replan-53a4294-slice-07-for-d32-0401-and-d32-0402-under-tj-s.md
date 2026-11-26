**Replan 53a4294: slice 07 (OPR.0.3.2.7) for D32-0401 and D32-0402 (mission release-0.3.2, from the slice 04 audit and the slice 04 NOTES defect entry; `HACF-Replan-Of: OPR.0.3.2.4`).**

**What was planned:** `_kinetic` in `src/hakf/curate/synth.py` rewrote the Kinetic Projection section on each new version, and `watch_slack` in `src/hakf/cli.py` stopped on a signal through `Event.set`. ADR-0023 (which records R31-07) says test and eval releases never change `src/`, and a failing new test stops the slice for a lead replan.

**What forced the replan:**
- **D32-0401:** synthesis dropped the Kinetic Projection body when it wrote a new version, so two superseding claims were lost. The slice 04 audit recorded this as two strict xfails in the mutation routing tests.
- **D32-0402:** the `watch_slack` signal handler called `Event.set`, which can deadlock on the lock that `wait()` holds.
- Fixing either needed `src/`. TJ granted a one-time, scoped exception to ADR-0023 for exactly these two changes (advisor row `qitem-20261126195134-c24c136be114e911`), recorded as ADR-0028, PROPOSED.

**What changed:**
- A new slice 07 runs through the full light red team (nine findings, all accepted), resolve, execute and audit. The mission spec records the exception, quotes TJ, and scopes the mission-close `src/` check to the two files and the named definitions.
- `_kinetic` keeps a non-blank body and only updates, restores or appends the Owner and Authority lines. The two strict xfails are plain regression tests.
- `watch_slack` sets a plain flag on a `_WatchStop` nested in `watch_slack`, which the poll loop checks.
- No other slice changed `src/`, and `uv.lock` did not change. The cassette digests did not move.

**Lesson:** a rule against changing shipped code is only as good as its exceptions. Record each exception with the human's words, scope it to named definitions, and let the mission-close check enforce that scope.
