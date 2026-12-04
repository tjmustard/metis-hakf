---
doi: "10.1021/acscatal.6c02583"
citation: "Dalmau, D. et al., Cost-Effective Quantum-Mechanical Workflows for Molecular Machine Learning, ACS Catal. 2026, 16, 12565-12574"
licence: "CC BY 4.0"
version: "Version of record"
changes: "facts restated by the HAKF authors; quotes verbatim"
---

# Dalmau et al.: where cheap descriptors should be treated with caution

## Facts, restated

- The authors flag classes of systems for which semi-empirical xTB descriptors are least
  trustworthy: excited states, multireference systems, strongly ionic or polar molecules, and some
  transition-metal complexes, where the cheap methods can over-stabilise strained motifs or give
  distorted structures.
- For electronic descriptors, the choice of method matters per element family: the palladium
  frontier-orbital-gap correlation with DFT is an R-squared of 0.06 with GFN2-xTB.
- A descriptor whose agreement with DFT stays below the R-squared line of 0.7 is, in the authors'
  framing, not a meaningful stand-in for the DFT value.

## Quoted

> Using electronic and steric descriptors generated with the xTB and MORFEUS programs
