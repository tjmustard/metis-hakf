---
acl_scopes:
- public
context_projection:
  canonical_terms:
  - ReactionGraph
  - transition-state ensemble
  data_sources:
  - access_skill: node:data:s3-reaction-query
    uri: s3://example-bucket/reaction-profiles/
  summary: Defines target scope, fidelity tiers and data storage paths.
decay_rate: medium
dimensions:
- context
- kinetic
id: node:chem:reaction-screening-sop
kinetic_projection:
  decision_authority: human_required_for_novel_scaffolds
  owner_role: Computational Chemistry Lead
  steps_ref: '#kinetic-projection'
  triggers:
  - new_target_scaffold_registered
node_family: sop
provenance:
- quote_snippet: All novel scaffolds require human review before the high-fidelity tier.
  section_path: Agenda > Screening Fidelity
  snippet_hash: sha256:0000000000000000000000000000000000000000000000000000000000000002
  source_hash: sha256:0000000000000000000000000000000000000000000000000000000000000001
  source_id: src:transcript:2026-11-10-example-sync
  source_type: transcript
  verified_at: '2026-11-24T17:00:00Z'
  verified_by: human:example
self_cross_relations:
- from_dimension: context
  relation: governs_execution
  to_dimension: kinetic
supersedes_dimension: null
supersedes_version: null
template_id: tpl:kinetic_sop:v1
tier: 1
title: Automated Reaction Screening Protocol
trust_state: HITL
updated_at: '2026-11-24T17:00:00Z'
valid_from: '2026-11-24T00:00:00Z'
valid_to: null
version: 1
---

## Context Projection {#context-projection}

Synthetic fixture text. Screening targets small organic scaffolds.

## Kinetic Projection {#kinetic-projection}

1. Register the scaffold.
2. A human reviews any novel scaffold before the high-fidelity tier.
