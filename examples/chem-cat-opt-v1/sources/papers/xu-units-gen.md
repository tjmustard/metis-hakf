---
doi: "10.1038/s41467-026-77230-8"
citation: "Xu, L.-C. et al., Automated transition state generation for mechanistic exploration in organic synthesis, Nat. Commun. 2026, 17"
licence: "CC BY 4.0"
version: "Version of record, published online 2026-08-27"
changes: "facts restated by the HAKF authors; quotes verbatim"
---

# Xu et al. (UniTS-Gen): learned 3D transition-state generation

## Facts, restated

- The authors build UniTS-Lib, a library of 4,391 transition-state structures covering 42 elements,
  and train a diffusion model (UniTS-Gen) that proposes a 3D transition-state geometry from a 2D
  reactant graph plus the indices of the reacting atoms.
- Geometric distance error alone understates the gap between model variants. The higher-degree
  equivariant network and a baseline equivariant network differ only moderately in coordinate error
  (1.07 Å against 1.34 Å), yet a "clash ratio" metric, the share of generated structures with
  physically implausible atom overlaps, is 3.9 % for the higher-degree model and 66.4 % for the baseline.
- On the hardest held-out set (unseen molecular formulas), quantum-chemical optimisation of the
  generated guesses reached a first-order saddle point in 68.7 % of cases. 41.9 % of all cases were
  then confirmed by an intrinsic reaction coordinate calculation as the intended reactive transition
  state.
- A converged saddle point is not accepted on convergence alone: it is checked by frequency analysis
  and a graph comparison, and saddle points that only reflect a group rotation are filtered out.

## Quoted

> followed by frequency analysis combined with graph-matching verification to validate the saddle point identity as a reactive transition state
