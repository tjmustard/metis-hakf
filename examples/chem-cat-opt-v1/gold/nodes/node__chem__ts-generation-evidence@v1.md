---
acl_scopes:
- public
context_projection:
  canonical_terms:
  - clash ratio
  - saddle point
  - intrinsic reaction coordinate
  data_sources: []
  summary: A diffusion model proposes three-dimensional transition-state guesses from a two-dimensional reactant graph and the indices of the reacting atoms. The higher-degree equivariant model has a clash ratio of 3.9 %, against 66.4 % for a baseline; on unseen molecular formulas 68.7 % of guesses reach a saddle point and 41.9 % are confirmed as the intended transition state by a reaction-path calculation.
  thresholds:
    baseline_model_clash_ratio_percent: 66.4
    higher_degree_model_clash_ratio_percent: 3.9
    unseen_formula_reaction_path_confirmed_rate_percent: 41.9
    unseen_formula_saddle_point_rate_percent: 68.7
decay_rate: low
dimensions:
- context
id: node:chem:ts-generation-evidence
kinetic_projection: null
node_family: evidence
provenance:
- quote_snippet: followed by frequency analysis combined with graph-matching verification to validate the saddle point identity as a reactive transition state
  section_path: Quoted
  snippet_hash: sha256:9415c311cd7ae631dbccbc3ec13e5678a816d00ec4a5ec5778ca8482675787be
  source_hash: sha256:4473628be25870f2737fbedff5d74e1413dbb33bb86db2ef79987741ab59d135
  source_id: local_fs:sources/papers/xu-units-gen.md
  source_type: doc
  verified_at: null
  verified_by: null
self_cross_relations: []
supersedes_dimension: null
supersedes_version: null
template_id: tpl:domain_concept:v1
tier: 1
title: 'Learned transition-state generation: quality metrics'
trust_state: HITL
updated_at: '2026-11-25T00:00:00Z'
valid_from: '2026-11-25T00:00:00Z'
valid_to: null
version: 1
---

## Context Projection {#context-projection}

The authors compare a higher-degree equivariant network with a baseline network. Coordinate error differs only moderately, but the share of generated structures with implausible atom overlaps (the clash ratio) is far lower for the higher-degree model.

A converged saddle point is not taken as the intended transition state on convergence alone: the authors add a frequency analysis and a graph comparison, and discard saddle points that only reflect a group rotation.
