---
acl_scopes:
- public
context_projection:
  canonical_terms: []
  data_sources: []
  summary: Applies when a model proposes a transition state and a search loop wants to add the converged structure to the shared reaction network.
decay_rate: medium
dimensions:
- context
- kinetic
id: node:chem:transition-state-signoff-sop
kinetic_projection:
  decision_authority: human_signoff_required_before_network_entry
  owner_role: Mechanistic Modeling Lead
  steps_ref: '#kinetic-projection'
  triggers:
  - model_proposed_transition_state_converged
node_family: sop
provenance:
- quote_snippet: A converged transition state must not enter the reaction network until a person has signed it off.
  section_path: Policy
  snippet_hash: sha256:b25f73ce6d9d776ce370ff14eb902dd88d7ae5f329d66fc9065af38d0d6c311d
  source_hash: sha256:4f8917fdfffec7923947c85e01245074a09d9225d46320071fdd39397ddc11f0
  source_id: local_fs:sources/policy/transition-state-signoff-policy.md
  source_type: doc
  verified_at: null
  verified_by: null
- quote_snippet: The agent must not relax an acceptance criterion that a person has defined; only a person may change one.
  section_path: Policy
  snippet_hash: sha256:4ebc432c6f37f85577c1f246c9dc8b53c185e5f04d3fe1b44a9f0e5d81e93887
  source_hash: sha256:4f8917fdfffec7923947c85e01245074a09d9225d46320071fdd39397ddc11f0
  source_id: local_fs:sources/policy/transition-state-signoff-policy.md
  source_type: doc
  verified_at: null
  verified_by: null
self_cross_relations:
- from_dimension: context
  relation: governs_execution
  to_dimension: kinetic
supersedes_dimension: null
supersedes_version: null
template_id: tpl:kinetic_sop:v1
tier: 1
title: Transition-state sign-off
trust_state: HITL
updated_at: '2026-11-25T00:00:00Z'
valid_from: '2026-11-25T00:00:00Z'
valid_to: null
version: 1
---

## Context Projection {#context-projection}

A model-proposed structure has converged and a search loop is about to rely on it. People set the acceptance criteria; the loop only applies them.

## Kinetic Projection {#kinetic-projection}

- Run the frequency check and the reaction-path check on the proposed structure.
- Do not add the structure to the reaction network until a person has signed it off.
- Never let the agent relax an acceptance criterion that a person has defined.
