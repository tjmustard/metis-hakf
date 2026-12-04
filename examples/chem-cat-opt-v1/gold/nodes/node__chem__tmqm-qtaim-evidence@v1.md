---
acl_scopes:
- public
context_projection:
  canonical_terms:
  - QTAIM
  - transition-metal complex
  - out-of-domain
  data_sources: []
  summary: Descriptors from the quantum theory of atoms in molecules, computed at several levels of theory for about 60 thousand transition-metal complexes, lower the in-domain HOMO-LUMO gap error to 7.2 mHa (lower level) and 6.8 mHa (higher level), against more than 10 mHa for the best model without them.
  thresholds:
    best_model_without_qtaim_gap_mae_above_mha: 10
    gap_mae_higher_level_with_qtaim_mha: 6.8
    gap_mae_lower_level_with_qtaim_mha: 7.2
    out_of_domain_boundary_element: Kr
decay_rate: low
dimensions:
- context
id: node:chem:tmqm-qtaim-evidence
kinetic_projection: null
node_family: evidence
provenance:
- quote_snippet: On the other hand, high-level QTAIM/geometries show a massive performance gap between QTAIM and non-QTAIM models.
  section_path: Quoted
  snippet_hash: sha256:616ed50e51537fa9d6e49e826d4bbad56940ffd8158f15bab8cd012c35d26d3c
  source_hash: sha256:afcce03771602d14fc96fac9f02414905c7786bc8e28a5935e25e286e9dfee1c
  source_id: local_fs:sources/papers/gee-qtaim-tmqm.md
  source_type: doc
  verified_at: null
  verified_by: null
self_cross_relations: []
supersedes_dimension: null
supersedes_version: null
template_id: tpl:domain_concept:v1
tier: 1
title: Multi-level QTAIM descriptors for transition-metal complexes
trust_state: HITL
updated_at: '2026-11-25T00:00:00Z'
valid_from: '2026-11-25T00:00:00Z'
valid_to: null
version: 1
---

## Context Projection {#context-projection}

When the test set holds elements beyond Kr that were absent from training, the models with these descriptors extrapolate noticeably better than models without them. The training set was restricted to first-row transition-metal complexes for that test.
