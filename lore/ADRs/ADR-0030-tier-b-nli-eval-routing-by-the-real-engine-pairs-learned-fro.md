## Context

v0.3.3 (mission OPR.0.3.3) is the first measurement of what Stage B decides on the real local NLI weights.
`StageBTriageEngine.route` scores one claim at a time, and decides some pairs only after a second, reverse
call (the veto band). Scoring about 19.6 k dev pairs that way on CPU is too slow, and a hand-written copy of
the band rule could drift from the engine. Production scores a claim against the whole node text, while the
chemistry pairs carry a one-sentence premise. Red team H1 and M1 raised both points.

## Decision

The Tier B eval (`evals/nli_eval.py`) scores Stage B like this:
1. **Routing is the engine's.** Every pair is routed by the real `StageBTriageEngine` with the per-model
   config built from `config/triage.yaml` (model, temperature, label order and revision swapped together),
   retrieval held fixed with `candidates=[(ref, 1.0)]`, except the mutation cases, which use retrieval.
2. **Pairs are learned from the engine, not re-derived.** A pre-scoring driver routes every item with a
   recording scorer, batch-scores the pairs the engine asked for, and repeats (forward, then reverse) until a round
   misses nothing. The bound follows what the engine can ask for: one `route` makes at most `1 + c` scorer
   calls (one forward batch, then one reverse call per veto-band candidate, `c` ≤ `k` candidates), so the
   driver runs at most `2 + c_max` rounds (3 for one fixed candidate, `2 + k` with retrieval); a miss in
   that last round is a defect (amended by R33-23). Final routing uses a strict cache that raises on a miss.
3. **The cache is in memory, one per model per process,** keyed by the exact texts (not `pair_key`), never
   persisted.
4. **Both premise forms are measured:** the one-sentence premise and the whole gold node by
   `premise_node_id`, for contradiction recall and SKIP yield. Which form gates from v0.3.4 is TJ's choice.
5. **One model per process and per report**; the run fails if a second model would load.

## Consequences

- The eval cannot silently disagree with the engine about which pairs need a reverse score.
- The gated rates state what they measure (decision rule, retrieval held fixed) and the node-form numbers
  show the gap to production's premise length.
- A run costs roughly one batched forward pass plus the veto-band reverse pass per model.
- Future Tier B evals (v0.3.4 on) reuse the driver rather than adding another scoring path.

## Alternatives rejected

- Routing through the plain scorer one pair at a time: hours longer on CPU.
- A hand-written veto-band predicate: drifts from `_route_node` and fails only after the forward pass.
- A persisted logits cache: stale logits could route silently across models or revisions.
