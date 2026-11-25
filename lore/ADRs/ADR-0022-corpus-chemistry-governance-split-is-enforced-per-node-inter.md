## Decision
The chemistry/governance split of an instance corpus is enforced at **node** level, not projection
level, because provenance belongs to the node:
1. A Context-only node cites only paper sources (or a synthetic restricted note); a node whose
   dimensions include `kinetic` cites only synthetic governance sources in all of its provenance.
2. Governance and restricted sources contain no DOI.
3. No digit in any Kinetic projection field (node-id and version tokens excepted).
4. No digit and no paper claim in a kinetic-bearing node's `context_projection.summary`.
The chemistry→governance link is carried only by authored `inter` edges, whose endpoint dimensions
must be in their nodes' dimensions (a gold-structure test; `validate_edge` is unchanged). Governance is
the instance's own synthetic policy and is never attributed to a paper. Restated facts use the
product's unit spellings (`kcal/mol`, `%`).

## Why
TJ TE Q3 puts chemistry in Context and governance in Kinetic, and TJ v0.1.0 Q4 B/Q8 A require a
`kinetic_sop` to carry a Context summary; a projection-level rule could not be tested and a unit-table
rule missed the papers' spellings (RT31-04, RT31-05, RT31-06, RT31-11, RT31-18).

## Source
Mission release-0.3.1 SPEC §5.0 R31-04, R31-05, R31-06, R31-11, R31-18.
