---
doi: "10.1039/d6sc06865k"
citation: "Sims, J. M. and Harvey, J. N., Acid-assisted water loss in perrhenate-catalysed deoxydehydration: an agent-assisted reaction-network search with microkinetic modelling, Chem. Sci. 2026"
licence: "CC BY 4.0"
version: "Version of record, published online 2026-10-27"
changes: "facts restated by the HAKF authors; quotes verbatim"
---

# Sims and Harvey: an AI agent inside a human-defined search

## Facts, restated

- The authors set the mechanistic hypotheses; an AI coding agent then ran the loop of proposing
  elementary steps, launching electronic-structure jobs, screening results and keeping the record of
  where each result came from, under acceptance criteria set by the humans that the agent could not
  relax. The authors validated the transition states it located.
- Small basis sets can mislead: with def2-SVP the counterpoise correction shows a basis-set
  superposition error of 8.0 kcal/mol in some alcohol complexes, much reduced with def2-TZVP.
- A cycloreversion barrier scatters over 27.7 kcal/mol across the thirteen density functionals
  tested, from +1.2 to +28.9 kcal/mol; the authors' coupled-cluster benchmark value of +17.2 kcal/mol sits near the middle of that range.
- The model's effective barrier falls in a 31.5-34.0 kcal/mol window derived from reported
  turnover. Removing the proton source raises the effective barrier by 15.5 kcal/mol, about
  8.2 orders of magnitude in rate at the operating temperature.

## Quoted

> triaging the returns evaluated against a set of predefined acceptance factors, and maintaining the provenance chain, all under human-defined criteria it cannot relax.
