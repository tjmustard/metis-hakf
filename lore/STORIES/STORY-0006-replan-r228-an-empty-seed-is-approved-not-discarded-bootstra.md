**Replan R228 (mission release-0.2.0, slice 03, audit iteration 1, row qitem-20261125143204-de9a1cd8).**

**What failed:** the slice contradicted itself. Discard refuses any bundle with R4 events (R206, RT-206). The EmptySeed recovery told the user to discard an empty seed. But bootstrap stages a node-free seed only when it has escalations, and it adds one R4 event per escalation. So every real empty seed could be neither approved nor discarded, and its demotions never applied. The first build's recovery test hid this by hand-editing bundle.json into a shape bootstrap never produces.

**Decision:**
- Remove EmptySeed. An empty seed is approved like any node-free bundle, so its demotions apply. On the Day-0 ledger they are history lines only.
- Bootstrap's AlreadySeeded now means "the snapshot holds a node", not "revision > 0". This also removes the lockout after a node-free human-edit promote at revision 0.
- Discard is unchanged: it never discards a demotion.

**Lesson:** a recovery path in a spec must be checked against the shapes the producer actually emits, and a test that fabricates its input proves nothing about that path.
