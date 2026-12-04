---
acl_scopes:
- public
context_projection:
  canonical_terms:
  - transfer learning
  - task parameter
  - naive transfer
  data_sources: []
  summary: 'When a campaign moves to a new ligand or aryl halide, the earlier campaign''s yields correlate weakly with the new ones: a mean R-squared of 0.18 for ligand transfer and 0.49 for aryl-halide transfer. The authors reuse historical data directly at first and switch on a task parameter after a chosen number of target experiments, comparing 5, 10 and 15.'
  thresholds:
    aryl_halide_transfer_mean_r_squared: 0.49
    campaign_experiment_budget: 30
    feature_decorrelation_threshold: 0.7
    ligand_transfer_mean_r_squared: 0.18
    studied_switch_experiment_counts:
    - 5
    - 10
    - 15
decay_rate: medium
dimensions:
- context
id: node:chem:tl-chembo-transfer-evidence
kinetic_projection: null
node_family: evidence
provenance:
- quote_snippet: After P target experiments have been completed, the TP is introduced, and BO continues using the intrinsic coregionalization model.
  section_path: Quoted
  snippet_hash: sha256:dc46639404b3cdd18f96176d1d716852cc0dd8feb2152425455071b102e446ab
  source_hash: sha256:9956a2f351631f2535566bb842102a8a4590f4c0f7786848471162434910bc9c
  source_id: local_fs:sources/papers/chen-tl-chembo.md
  source_type: doc
  verified_at: null
  verified_by: null
self_cross_relations: []
supersedes_dimension: null
supersedes_version: null
template_id: tpl:domain_concept:v1
tier: 1
title: 'Transfer learning for reaction optimisation: weak transfer between campaigns'
trust_state: HITL
updated_at: '2026-11-25T00:00:00Z'
valid_from: '2026-11-25T00:00:00Z'
valid_to: null
version: 1
---

## Context Projection {#context-projection}

The two-phase strategy reuses historical data directly (naive transfer) and, after a set number of experiments on the new target, switches on a task parameter that tells the model which campaign each point came from, to limit harm from mismatched history.

Benchmarks run 30 experiments per campaign with a feature-decorrelation threshold of 0.7.
