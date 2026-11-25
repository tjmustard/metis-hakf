---
acl_scopes:
- public
context_projection:
  canonical_terms:
  - acceptance criteria
  - reaction-network search
  - basis-set superposition error
  data_sources: []
  summary: The authors set the mechanistic hypotheses and acceptance criteria; an AI coding agent proposed elementary steps, launched jobs, screened results and kept the provenance chain, without being able to relax the criteria. A small basis set shows a superposition error of 8.0 kcal/mol in some alcohol complexes, and a cycloreversion barrier scatters over 27.7 kcal/mol across thirteen functionals.
  thresholds:
    basis_set_superposition_error_kcal_mol: 8.0
    effective_barrier_window_kcal_mol:
    - 31.5
    - 34.0
    functional_scatter_kcal_mol: 27.7
    proton_source_removal_barrier_shift_kcal_mol: 15.5
    proton_source_removal_rate_orders_of_magnitude: 8.2
decay_rate: medium
dimensions:
- context
id: node:chem:agent-assisted-search-evidence
kinetic_projection: null
node_family: evidence
provenance:
- quote_snippet: triaging the returns evaluated against a set of predefined acceptance factors, and maintaining the provenance chain, all under human-defined criteria it cannot relax.
  section_path: Quoted
  snippet_hash: sha256:5efa9553126fa6257bb95d559e1e724eb477aea0834886b6da3918d85d3a568c
  source_hash: sha256:695c7ff7dc686e839ec1d49391c0e8d437d908089ea09cca62612dd193f55573
  source_id: local_fs:sources/papers/sims-agent-dodh.md
  source_type: doc
  verified_at: null
  verified_by: null
self_cross_relations: []
supersedes_dimension: null
supersedes_version: null
template_id: tpl:domain_concept:v1
tier: 1
title: 'Agent-assisted reaction-network search: human-defined acceptance criteria'
trust_state: HITL
updated_at: '2026-11-25T00:00:00Z'
valid_from: '2026-11-25T00:00:00Z'
valid_to: null
version: 1
---

## Context Projection {#context-projection}

The model's effective barrier falls in a window of 31.5 to 34.0 kcal/mol derived from reported turnover. Removing the proton source raises the effective barrier by 15.5 kcal/mol, about 8.2 orders of magnitude in rate at the operating temperature. The authors validated the transition states the agent located.
