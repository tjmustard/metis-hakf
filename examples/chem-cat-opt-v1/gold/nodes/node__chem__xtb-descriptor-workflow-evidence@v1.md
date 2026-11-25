---
acl_scopes:
- public
context_projection:
  canonical_terms:
  - descriptor
  - R-squared
  - frontier-orbital gap
  data_sources: []
  summary: A workflow built on a semi-empirical geometry optimisation, steric descriptors from MORFEUS and electronic descriptors from two semi-empirical methods yields 39 descriptors, 21 molecular and 18 atomic, per system. The authors treat an R-squared of 0.7 against the density-functional value as the line for a meaningful correlation; for the frontier-orbital gap of square-planar palladium complexes the older semi-empirical method reaches only 0.06.
  thresholds:
    descriptor_count: 39
    descriptor_r_squared_floor: 0.7
    palladium_gap_semiempirical_r_squared: 0.06
    small_dataset_hint_entries: 100
decay_rate: low
dimensions:
- context
id: node:chem:xtb-descriptor-workflow-evidence
kinetic_projection: null
node_family: evidence
provenance:
- quote_snippet: a reasonable R2 threshold of 0.7 (gray line) was adopted to identify meaningful correlations
  section_path: Quoted
  snippet_hash: sha256:685b84bfbff30b05fd5349f066f78d93aa4ff94450cc66f85188caf0f9022e54
  source_hash: sha256:179f44301c45f3a4961e62c53d6536d71e1588a6c6e100d0434863a0778d10e3
  source_id: local_fs:sources/papers/dalmau-descriptors.md
  source_type: doc
  verified_at: null
  verified_by: null
self_cross_relations: []
supersedes_dimension: null
supersedes_version: null
template_id: tpl:domain_concept:v1
tier: 1
title: 'Cheap quantum-mechanical descriptors: agreement with DFT'
trust_state: HITL
updated_at: '2026-11-25T00:00:00Z'
valid_from: '2026-11-25T00:00:00Z'
valid_to: null
version: 1
---

## Context Projection {#context-projection}

Steric descriptors computed on geometry agree closely with density-functional values, while some electronic descriptors do not. For the frontier-orbital gap of square-planar palladium complexes the older semi-empirical method correlates very poorly (R-squared 0.06), which is why the newer method is the stronger choice for electronic descriptors.

With small datasets the authors remark, from experience and not as a measured cut-off, that fewer than 100 entries often call for choosing features by hand.
