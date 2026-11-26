**Replan R31-27..R31-33 (mission release-0.3.1, from the architect's amendment A1-A10; commit 88588f3, HACF-Replan-Of OPR.0.3.1.3).**

**What was planned:** the chem-cat-opt-v1 corpus slices 03-05 were to be authored from scratch, with the DOI-grant, the gold graph and the NLI pairs written by the build seat.

**What forced the replan:**
- TJ supplied an external seed corpus (Gemini's draft, ten seed nodes, three edges, ten NLI pairs) as the starting draft. The architect's review found defects in it: quotes that were not verbatim in the paper text, numbers that did not match their sources, a fabricated source hash, a restricted node tied to a named real company (Terray), and NLI labels that did not match the NLI schema.
- Its licence header (`CC-BY-4.0`) did not match the per-source licence, which for Gee is CC BY 3.0 Unported.

**What changed:**
- Slices 03, 04 and 05 were recompiled in place, before any of them started. Slices 01 and 02 were unchanged, and slice 03 remained the only holder of the DOI network grant.
- Quotes are located verbatim in the main text before use. Seed numbers are checked against a NOTES table. Two numeric claims were dropped as unsupported.
- Each seed node is split into a Context-only paper node and a policy-cited kinetic node. Every gold node is HITL.
- The restricted node is a synthetic example-org node with no DOI and no paper quote.
- The seed NLI labels were mapped onto the NLI schema (entailment, contradiction, neutral), and the pairs were re-grounded on Context nodes.
- No `src/` change (R31-07).

**Lesson:** an external draft is input, not specification. Where it conflicts with the slice SPEC, the SPEC wins, and its text is held to the same quote, licence and naming rules as authored text.
