---
acl_scopes:
- public
context_projection:
  canonical_terms: []
  data_sources: []
  summary: Applies when a species is submitted for screening with a cheap model or a descriptor set and might lie outside what that model covers.
decay_rate: medium
dimensions:
- context
- kinetic
id: node:chem:level-of-theory-escalation-sop
kinetic_projection:
  decision_authority: human_approval_required_for_escalation
  owner_role: Computational Chemistry Lead
  steps_ref: '#kinetic-projection'
  triggers:
  - species_outside_trained_coverage
  - charged_or_heavy_metal_complex_submitted
node_family: sop
provenance:
- quote_snippet: A species that contains an element outside the Context list `supported_elements` must be escalated to a reference-level calculation, and a person must approve the escalation.
  section_path: Policy
  snippet_hash: sha256:a8fe79381c7df97e869834feafabe81d0188aabf2b532eb4c64f47d0db07ec24
  source_hash: sha256:7ddc3975f7780988e4ae01dea21c9ec676312d7c215c26ca66483d408434f67b
  source_id: local_fs:sources/policy/level-of-theory-escalation-policy.md
  source_type: doc
  verified_at: null
  verified_by: null
- quote_snippet: A species that contains a peroxide group must bypass the machine-learned potential and go straight to a reference-level calculation.
  section_path: Policy
  snippet_hash: sha256:ce1396c0ebed1c5796354e1d79e9c8990427a131d5950fd134b07899c2947c2d
  source_hash: sha256:7ddc3975f7780988e4ae01dea21c9ec676312d7c215c26ca66483d408434f67b
  source_id: local_fs:sources/policy/level-of-theory-escalation-policy.md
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
title: Level-of-theory escalation
trust_state: HITL
updated_at: '2026-11-25T00:00:00Z'
valid_from: '2026-11-25T00:00:00Z'
valid_to: null
version: 1
---

## Context Projection {#context-projection}

A cheap model or descriptor set is about to be applied to a species. The coverage list and the boundary element named in the steps are Context thresholds held on the linked Context nodes.

## Kinetic Projection {#kinetic-projection}

- If the species contains an element outside the Context list `supported_elements`, escalate it to a reference-level calculation and ask a person to approve the escalation.
- If the species contains a peroxide group, bypass the machine-learned potential and go straight to a reference-level calculation.
- For a transition-metal complex that carries a charge, or that contains an element beyond the Context boundary `out_of_domain_boundary_element`, use the higher-level descriptor set.
