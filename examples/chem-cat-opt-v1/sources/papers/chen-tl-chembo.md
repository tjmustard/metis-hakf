---
doi: "10.1039/d6dd00527f"
citation: "Chen, G., Parihar, P., Fleck, M. and Stuyver, T., Robust Transfer Learning for Bayesian Optimization of Chemical Reactions, Digital Discovery 2026"
licence: "CC BY 4.0"
version: "Accepted Manuscript, published online 2026-09-14"
changes: "facts restated by the HAKF authors; quotes verbatim"
---

# Chen et al. (TL-ChemBO): transfer learning for reaction optimisation

## Facts, restated

- When a campaign moves to a new ligand or a new aryl halide, the earlier campaign's yields are
  only weakly related to the new ones: mean R-squared 0.18 for ligand transfer in the Shields
  dataset and 0.49 for aryl-halide transfer in the Buchwald-Hartwig dataset.
- The proposed strategy has two phases. Early on, historical data are reused directly ("naive
  transfer"). After P experiments on the new target, a task parameter that tells the model which
  campaign each point came from is switched on, to limit harm from mismatched history. The authors
  compare P values of 5, 10 and 15.
- Benchmarks run 30 experiments per campaign, one experiment per iteration, 50 Monte-Carlo
  repetitions per scenario, and a feature-decorrelation threshold of 0.7 (the BayBE default).

## Quoted

> After P target experiments have been completed, the TP is introduced, and BO continues using the intrinsic coregionalization model.
