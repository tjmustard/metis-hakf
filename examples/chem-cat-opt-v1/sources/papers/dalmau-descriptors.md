---
doi: "10.1021/acscatal.6c02583"
citation: "Dalmau, D. et al., Cost-Effective Quantum-Mechanical Workflows for Molecular Machine Learning, ACS Catal. 2026, 16, 12565-12574"
licence: "CC BY 4.0"
version: "Version of record"
changes: "facts restated by the HAKF authors; quotes verbatim"
---

# Dalmau et al.: cheap quantum-mechanical descriptors for machine learning

## Facts, restated

- The workflow geometry-optimises molecules with GFN2-xTB, then computes steric descriptors with
  MORFEUS and electronic descriptors with GFN2-xTB and PTB, yielding 39 descriptors (21 molecular
  and 18 atomic) per system.
- To decide whether a cheap descriptor is worth using, the authors compare it with the same
  quantity from DFT and treat an R-squared of 0.7 as the line for a meaningful agreement. Geometry
  based steric descriptors agree closely with DFT; some electronic ones do not.
- For the frontier-orbital gap of square-planar palladium complexes, GFN2-xTB agrees with DFT very
  poorly (R-squared 0.06), which is why PTB is the stronger choice for electronic descriptors.
- With small datasets, the authors say that fewer than 100 data points often call for choosing
  features by hand before model training instead of relying on automated feature elimination
  (an experience-based remark, not a measured cut-off).

## Quoted

> a reasonable R2 threshold of 0.7 (gray line) was adopted to identify meaningful correlations
