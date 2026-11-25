## Decision
In a test/eval point release (v0.3.1 onward unless a mission says otherwise), no build slice changes
`src/`. When a new end-to-end or corpus test fails and its root cause is not in the slice's own new
test code, the slice stops: the test is marked `xfail(strict=True)` with a defect id, the repro and
root-cause analysis go in the mission NOTES, and the row goes to the lead, who replans a separate fix
slice with its own red-team note and an audit of the touched ledger node. Audit fails any `src/` diff
the lead's replan does not name.

## Why
The release ships no product behaviour, and the likeliest failure is a mis-specified test or corpus; a
seat that both writes the test and fixes audited product code to pass it judges its own work (RT31-07).

## Source
Mission release-0.3.1 SPEC §5.0 R31-07; the lead's row qitem-20261125205029-22fd3caf ("an overnight seat
never edits audited src/ to make a new test pass").
