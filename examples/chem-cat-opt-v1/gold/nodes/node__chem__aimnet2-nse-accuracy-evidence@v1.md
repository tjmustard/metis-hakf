---
acl_scopes:
- public
context_projection:
  canonical_terms:
  - neural network potential
  - mean absolute deviation
  - open-shell
  data_sources: []
  summary: AIMNet2-NSE is a neural network potential for open-shell chemistry that covers 14 main-group elements. Across the reaction-path profiles of a radical test set its overall mean absolute deviation is 1.17 kcal/mol against single-point reference energies, and 1.83 kcal/mol on activation barriers.
  thresholds:
    barrier_mad_kcal_mol: 1.83
    composite_dft_barrier_mad_kcal_mol: 6.59
    industrial_benchmark_mad_kcal_mol: 2.34
    irc_profile_mad_kcal_mol: 1.17
    low_cost_semiempirical_benchmark_mad_kcal_mol: 10.17
    supported_elements:
    - H
    - B
    - C
    - N
    - O
    - F
    - Si
    - P
    - S
    - Cl
    - As
    - Se
    - Br
    - I
    trained_element_count: 14
decay_rate: medium
dimensions:
- context
id: node:chem:aimnet2-nse-accuracy-evidence
kinetic_projection: null
node_family: evidence
provenance:
- quote_snippet: overall mean absolute deviation (MAD) of AIMNet2-NSE is 1.17 kcal/mol, measured against
  section_path: Facts, restated
  snippet_hash: sha256:7029c3310e2b48d9c053caa7ced91860c33fe3cfe4d930a307b7e74dc7c92d3b
  source_hash: sha256:d1f843d9de5612f30c41bdc727a14685bb4d782c5828c3019c7fc0fc162a962d
  source_id: local_fs:sources/papers/kalita-aimnet2-nse.md
  source_type: doc
  verified_at: null
  verified_by: null
self_cross_relations: []
supersedes_dimension: null
supersedes_version: null
template_id: tpl:domain_concept:v1
tier: 1
title: 'Open-shell neural network potential: accuracy and element coverage'
trust_state: HITL
updated_at: '2026-11-25T00:00:00Z'
valid_from: '2026-11-25T00:00:00Z'
valid_to: null
version: 1
---

## Context Projection {#context-projection}

The potential handles arbitrary charge and spin multiplicity for the elements it was trained on. Over the reaction-path profiles of the radical test set the overall mean absolute deviation is 1.17 kcal/mol; for activation barriers it is 1.83 kcal/mol, while a cheaper composite method deviates by 6.59 kcal/mol.

On a benchmark of industrially relevant barriers the deviation is 2.34 kcal/mol, against 10.17 kcal/mol for a common low-cost semi-empirical method. Transition metals are listed by the authors as future work and are not covered.
