---
acl_scopes:
- public
context_projection:
  canonical_terms: []
  data_sources: []
  summary: Applies while an automated optimisation campaign is running or being launched on a new ligand or substrate.
decay_rate: medium
dimensions:
- context
- kinetic
id: node:chem:campaign-review-sop
kinetic_projection:
  decision_authority: human_required_for_design_space_redesign
  owner_role: Experimental Catalysis Lead
  steps_ref: '#kinetic-projection'
  triggers:
  - low_soluble_yield_with_gaseous_product
  - new_ligand_or_substrate_campaign_launched
  - target_bin_stagnates
node_family: sop
provenance:
- quote_snippet: A run whose soluble yield is at or below the Context threshold `intervention_soluble_yield_percent` while the rest of the product is gaseous must pause automated queries until a person has redesigned the search space.
  section_path: Policy
  snippet_hash: sha256:f81b9f0b5adc8a22cc6f586839dcbbdc9bcd8d4ee9b1bcda55fc3ac17ab6609f
  source_hash: sha256:ab4f40a3b08b1103ba0091f3ff4d0aaebc1176bd2ece32a68d057663f4d000f5
  source_id: local_fs:sources/policy/campaign-review-policy.md
  source_type: doc
  verified_at: null
  verified_by: null
- quote_snippet: A campaign that reuses an earlier campaign's data on a new ligand or substrate must record, before its first experiment, how many target experiments run before the task parameter is switched on.
  section_path: Policy
  snippet_hash: sha256:5d74b6c4465e9c2195fc26fe91da81966caa9574e84d000ca72040d3b5bb0d38
  source_hash: sha256:ab4f40a3b08b1103ba0091f3ff4d0aaebc1176bd2ece32a68d057663f4d000f5
  source_id: local_fs:sources/policy/campaign-review-policy.md
  source_type: doc
  verified_at: null
  verified_by: null
- quote_snippet: A person must authorise any restriction of a product bin or any refinement of the grid after a bin stagnates.
  section_path: Policy
  snippet_hash: sha256:a10dba902ba08278377369806616393a5d60c2ec7b2230ba3ea68eb73118247f
  source_hash: sha256:ab4f40a3b08b1103ba0091f3ff4d0aaebc1176bd2ece32a68d057663f4d000f5
  source_id: local_fs:sources/policy/campaign-review-policy.md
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
title: Optimisation campaign review
trust_state: HITL
updated_at: '2026-11-25T00:00:00Z'
valid_from: '2026-11-25T00:00:00Z'
valid_to: null
version: 1
---

## Context Projection {#context-projection}

An optimisation campaign proposes experiments automatically. The yield reference and the switch counts named in the steps are Context thresholds held on the linked Context nodes.

## Kinetic Projection {#kinetic-projection}

- If a run's soluble yield is at or below the Context threshold `intervention_soluble_yield_percent` and the rest is gaseous, pause automated queries until a person has redesigned the search space.
- Before the first experiment on a new ligand or substrate, record how many target experiments run before the task parameter is switched on; the count must be one of the Context counts `studied_switch_experiment_counts`.
- Let a person authorise any restriction of a product bin or refinement of the grid after a bin stagnates.
