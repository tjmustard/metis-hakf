---
acl_scopes:
- public
context_projection:
  canonical_terms:
  - extrapolation
  - held-out validation
  - rival mechanisms
  data_sources: []
  summary: A kinetic model should be judged on predictions outside the data it was fitted on, with the strictness of the test matched to the claim. A random split across all measurements tests little, because neighbouring points are correlated; holding out a block of conditions, or withholding intermediates and side products, tests more.
decay_rate: low
dimensions:
- context
id: node:chem:kinetic-model-validation-evidence
kinetic_projection: null
node_family: evidence
provenance:
- quote_snippet: A random split across all measurements may not be an adequate test, because neighboring points are too correlated.
  section_path: Quoted
  snippet_hash: sha256:7908b63aab1a355e74014f86558a43fddba3cd2582e98e74ea4d081b86e51d97
  source_hash: sha256:718bd612e3add5c545a531ee5724788bbe2b2e0ce53463b2c6fab778f876f8c8
  source_id: local_fs:sources/papers/dahl-kinetic-validation.md
  source_type: doc
  verified_at: null
  verified_by: null
self_cross_relations: []
supersedes_dimension: null
supersedes_version: null
template_id: tpl:domain_concept:v1
tier: 1
title: 'Kinetic models: testing beyond the fitted data'
trust_state: HITL
updated_at: '2026-11-25T00:00:00Z'
valid_from: '2026-11-25T00:00:00Z'
valid_to: null
version: 1
---

## Context Projection {#context-projection}

The perspective suggests fitting one block of conditions and predicting another, withholding species that carry mechanistic information, and comparing several plausible mechanisms of similar parameter count, reporting extrapolation separately from interpolation.

Models flexible enough to fit all data can still fail to extrapolate.
