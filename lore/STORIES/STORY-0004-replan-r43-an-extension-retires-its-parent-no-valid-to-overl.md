## Planned
Slice 10 (OPR.0.1.0.10, curator) stages a new version of a logical id as an extension of its matched parent. Slice 15 (OPR.0.1.0.15, golden slice) was specified with a packet assertion over the versions served.

## What forced the replan
The audit of slice 15 (iteration 1) found two faults. An extension never retired its parent, so the rev-3 packet served SOP@v1 ("5 kcal/mol", `valid_to` null) beside SOP@v3 ("3 kcal/mol"). The curator also read `valid_to` from a later clock call than the new version's `valid_from`, so retired and new versions overlapped. Replan R43, commit 520b92f.

Option B, having the store or packet serve the highest version per id, was rejected. It hides the gap instead of recording the retirement in history.

## What changed
- Every staged node with a matched parent (extend or supersede) carries a `{ref: X@vN, valid_to}` patch. At most one version of a logical id is valid at any `as_of`.
- `valid_to` is the new version's `valid_from`, exactly. There is no second clock read and no clamp. A backwards clock escalates `validity_regression`.
- New slice 17 (OPR.0.1.0.17, node `hakf_curator`, order 145, after slice 14 and before slice 15), because slice 10 was already audited.
- Slice 15 depends on slice 17 and re-runs after it. Its requirement 3 scope is corrected to `intra_context`, and the "v1 still served" assertion is made on the whole packet. Its integration files are registered explicitly, with no glob and no `--allow-shared`.
- The golden-slice re-run is recorded at commits 130eb74 and a1b7bfb; slice 15 closed at d907aae.
