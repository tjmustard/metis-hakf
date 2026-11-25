---
acl_scopes:
- public
context_projection:
  canonical_terms: []
  data_sources: []
  summary: Applies when a cheap quantum-mechanical descriptor is proposed as a stand-in for a reference-level value in a screening workflow.
decay_rate: low
dimensions:
- context
- kinetic
id: node:chem:descriptor-reliability-sop
kinetic_projection:
  decision_authority: human_review_required_for_unreliable_descriptors
  owner_role: Computational Chemistry Lead
  steps_ref: '#kinetic-projection'
  triggers:
  - cheap_descriptor_proposed_for_screening
  - small_dataset_campaign_started
node_family: sop
provenance:
- quote_snippet: A descriptor whose agreement with the reference is below the Context threshold `descriptor_r_squared_floor` must not be used for screening until a chemist has reviewed it.
  section_path: Policy
  snippet_hash: sha256:83b298f4d28501f5dbbbd5eda1c718782d4b41cbf6f5726b77527a255d9eee2f
  source_hash: sha256:e2bded55dde5658bc9b4f5fbab109fad6cb39fbfdf45666c22656193e86d19e7
  source_id: local_fs:sources/policy/descriptor-reliability-policy.md
  source_type: doc
  verified_at: null
  verified_by: null
- quote_snippet: A cheap descriptor must not be used for screening until its agreement with the reference-level value has been checked.
  section_path: Policy
  snippet_hash: sha256:e5b11d739d418ae37c4952c70c0e42a8c107b65a4e69682e403d377890880916
  source_hash: sha256:e2bded55dde5658bc9b4f5fbab109fad6cb39fbfdf45666c22656193e86d19e7
  source_id: local_fs:sources/policy/descriptor-reliability-policy.md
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
title: Descriptor reliability gate
trust_state: HITL
updated_at: '2026-11-25T00:00:00Z'
valid_from: '2026-11-25T00:00:00Z'
valid_to: null
version: 1
---

## Context Projection {#context-projection}

A screening workflow is about to rely on cheap descriptors. The reliability line and the small-dataset hint named in the steps are Context thresholds held on the linked Context node.

## Kinetic Projection {#kinetic-projection}

- Check the descriptor's agreement with the reference-level value before using it.
- If the agreement is below the Context threshold `descriptor_r_squared_floor`, do not use the descriptor for screening until a chemist has reviewed it.
- If the dataset has fewer entries than the Context threshold `small_dataset_hint_entries`, choose the features by hand and record the reason.
