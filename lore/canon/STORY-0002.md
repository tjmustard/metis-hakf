## Planned
Slice 07 (OPR.0.1.0.7, Stage B triage) routes a claim the NLI step judges neutral as a NOVEL_EXTENSION. Section 5.9 step 5 then needs that route to name the matched node, so the SOP's next version can be built.

## What forced the replan
The audit of slice 10 (OPR.0.1.0.10) found that Stage B never set `matched_ref` on NOVEL_EXTENSION. Every such claim therefore became a new node, and the extension of a matched SOP was unreachable. Slice 07 was already audited, so the fix could not go into it. Replan R41, commit ae93903.

The literal rule "take the top retrieved ref above `min_retrieval`" was rejected. Reciprocal-rank fusion plus the hashing embedder put nearly every node above 0.0, so that rule would turn every novel claim into an extension and break section 5.9 step 11, which creates new nodes.

## What changed
- New slice 16 (OPR.0.1.0.16, order 105, after slice 10 and before slice 11).
- A neutral NOVEL_EXTENSION takes `matched_ref` from the first retrieved candidate, in fusion order, that has a sentence aligned to the claim (token Jaccard of at least 0.3). The `section` comes from that sentence.
- If no candidate aligns, or retrieval is empty, `matched_ref` is `None` and the claim becomes a new node.
- Slice 15 now depends on slice 16.
