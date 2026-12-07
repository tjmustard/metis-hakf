**Replan 1 of release-0.3.3 (R33-23 and R33-24; slice 02 `nli-eval-calibration-latency-mutations`, OPR.0.3.3.2; lead row `qitem-20261204205153-cd18e9b9`).**

**What was planned:** `prescore` in the Tier B NLI eval routes each item in rounds until nothing misses, and it allowed three rounds (`max_rounds=3`). The R33-03 rule called a third-round miss `driver_not_converged`. The release-gate paths were `src/ config/ uv.lock`, checked over the whole branch diff.

**What forced the replan:**
- **R33-23:** `_route_node` in `src/hakf/curate/triage.py` asks each veto-band reverse pair in its own `score` call, one candidate at a time. With retrieval (k = 5) an item with two or more candidates in the veto band still missed in round 3, so a correct run raised `driver_not_converged`. The engine can need up to `1 + c` scorer calls per item.
- **R33-24:** the v0.3.2 release arrives on this branch by merge (`ca94762` brings `src/hakf/__init__.py` and `uv.lock`). A plain `git diff 322acce -- src/ uv.lock` is therefore non-empty although no v0.3.3 slice wrote either file.

**What changed:**
- The round bound is `max_rounds = 2 + c_max`, with `c_max = cfg.k` when any item retrieves. Slice 02 owns the change, and its Tier A test pins the bound. Slice 01 code is unchanged, and ADR-0030 decision 2 is amended to match (PROPOSED, not approved).
- The `src/ config/ uv.lock` gates count only this mission's own commits. The own-commit check takes the merge list `1b53e59` and `ca94762`, and any later merge must be appended to it.
- ADR-0023 is unchanged.

**Lesson:** a round bound is a fact about the caller, not a constant. Derive it from how many calls one item can make, and let a test pin the derivation. Also, a release gate on a branch that receives released versions by merge must check only the mission's own commits.
