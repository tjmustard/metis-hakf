---
doi: "10.1039/d5dd00220f"
citation: "Gee, W., Doyle, A., Vargas, S. and Alexandrova, A. N., Multi-level QTAIM-Enriched Graph Neural Networks for Resolving Properties of Transition Metal Complexes, Digital Discovery 2025"
licence: "CC BY 3.0 Unported"
version: "Accepted Manuscript, published online 2025-10-15"
changes: "facts restated by the HAKF authors; quotes verbatim"
---

# Gee et al. (tmQM+): QTAIM descriptors for transition-metal complexes

## Facts, restated

- The authors add quantum-theory-of-atoms-in-molecules (QTAIM) descriptors, computed at several
  levels of theory, for about 60 thousand transition-metal complexes, and feed them to graph neural
  networks.
- For predicting orbital energies on in-domain data, the HOMO-LUMO gap error (MAE) is 7.2 mHa with
  the lower-level QTAIM descriptors and 6.8 mHa with the higher-level ones, against more than
  10 mHa for the best model without QTAIM descriptors.
- When the test set holds elements beyond Kr that were absent from training, the models with QTAIM
  descriptors extrapolate to those elements noticeably better than models without them.
  The training set was restricted to first-row transition-metal complexes for that test.

## Quoted

> On the other hand, high-level QTAIM/geometries show a massive performance gap between QTAIM and non-QTAIM models.
