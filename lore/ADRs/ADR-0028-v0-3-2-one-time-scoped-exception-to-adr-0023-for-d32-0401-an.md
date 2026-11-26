## Context
ADR-0023 (CANON) binds test/eval point releases: no `src/` change, and a failing new test stops the slice for a lead replan. v0.3.2's own tests found two product defects:
- D32-0401: `synth.py` `_kinetic` overwrites a matched node's Kinetic Projection body with the Owner/Authority lines, losing the procedure steps and any superseding claim. Slice 04 recorded it as 2 strict xfails.
- D32-0402: the `watch_slack` signal handler calls `threading.Event.set`, which can block on a lock the same thread holds in `wait()`. Slice 01 found it.

## Decision
TJ granted a one-time, scoped exception (`qitem-20261126195134-c24c136be114e911`):
- D32-0401: "Scoped exception in v0.3.2 (Recommended)".
- D32-0402: "Yes, include it (Recommended)".
- "The exception covers only those two src/ changes. ADR-0023 stays CANON otherwise."

v0.3.2 slice 07 (OPR.0.3.2.7) changes only `src/hakf/curate/synth.py` `_kinetic` and the `src/hakf/cli.py` `watch_slack` stop object, through the full pipeline: light red team, resolve, execute, audit.

The D32-0402 fix is a small private `threading.Event` subclass, not TJ's literal one line. `slack.py` is outside the exception, and its poll loop reads only the stop object, so the flag can reach the loop only through that object.

## Consequences
- The v0.3.2 tag carries a two-file `src/` diff. Mission close checks for exactly those two files instead of an empty diff.
- ADR-0023 is not amended or superseded. A later test/eval release that finds a product defect still stops and asks TJ.
- The release notes quote the exception.
