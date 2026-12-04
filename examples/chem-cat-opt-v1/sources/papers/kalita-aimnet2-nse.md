---
doi: "10.1002/anie.202516763"
citation: "Kalita, B. et al., AIMNet2-NSE: A Transferable Reactive Neural Network Potential for Open-Shell Chemistry, Angew. Chem. Int. Ed. 2026, 65, e16763 (published version)"
licence: "CC BY 4.0"
version: "Version of record"
changes: "facts restated by the HAKF authors; quotes verbatim"
---

# Kalita et al. (AIMNet2-NSE): a neural network potential for radicals

## Facts, restated

- AIMNet2-NSE extends an earlier neural network potential so that it handles arbitrary charge and
  spin multiplicity. The base model covers 14 chemical elements (H, B, C, N, O, F, Si, P, S, Cl,
  As, Se, Br, I); the authors list transition metals as a future extension, which is not done here.
- Across the intrinsic-reaction-coordinate profiles of the reactions in the radical test set, the
  overall mean absolute deviation (MAD) of AIMNet2-NSE is 1.17 kcal/mol, measured against
  ωB97M-D3(BJ) single-point energies.
- On activation barriers of that test set of 5600 elementary radical reactions, the MAD is
  1.83 kcal/mol (R-squared 0.988). The cheaper composite method B97-3c deviates by 6.59 kcal/mol.
- On the BASChem19 benchmark (19 industrially relevant barriers, reference ωB97M-D3(BJ)/def2-TZVPP),
  the MAD is 2.34 kcal/mol, better than the DFT and semi-empirical alternatives the authors tried.
  GFN2-xTB, a common low-cost screening method, has a MAD of 10.17 kcal/mol there.
- The weakest case is a reaction in which a peroxy radical adds to acrylic acid; one of the two
  peroxide bridges is broken in the transition state and the model underestimates its energy
  badly. The authors conclude that peroxide compounds need more sampling and training data.

## Quoted

> Both reactions 13 and 14 suggest that we may require additional sampling and training for peroxide compounds.
