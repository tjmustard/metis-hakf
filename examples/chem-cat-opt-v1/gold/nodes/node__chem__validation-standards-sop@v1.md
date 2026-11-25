---
acl_scopes:
- public
context_projection:
  canonical_terms: []
  data_sources: []
  summary: Applies when a mechanistic claim or an experimental plan is submitted for acceptance.
decay_rate: low
dimensions:
- context
- kinetic
id: node:chem:validation-standards-sop
kinetic_projection:
  decision_authority: reject_claims_without_out_of_envelope_validation
  owner_role: Catalysis Standards Committee
  steps_ref: '#kinetic-projection'
  triggers:
  - mechanism_claim_submitted
  - experimental_plan_submitted
node_family: sop
provenance:
- quote_snippet: A mechanistic claim must not be accepted when its only validation is a random split across all measurements.
  section_path: Policy
  snippet_hash: sha256:efc0b94847096526c734b4984708f10ce0f10d6f7343fdb2bfaa4a76e1dd1d80
  source_hash: sha256:fe7177f4fb91b1bafe6d30c3e69abaf3fd2d5821c0e8705ce4685a9b90a2a290
  source_id: local_fs:sources/policy/validation-standards-policy.md
  source_type: doc
  verified_at: null
  verified_by: null
- quote_snippet: An optimisation plan that changes one factor at a time must be rejected when the factors interact.
  section_path: Policy
  snippet_hash: sha256:553a158c87eb5eaead5b91e53a9c796514e595610816b1afcdc5baa94ce930e8
  source_hash: sha256:fe7177f4fb91b1bafe6d30c3e69abaf3fd2d5821c0e8705ce4685a9b90a2a290
  source_id: local_fs:sources/policy/validation-standards-policy.md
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
title: Mechanism and experiment validation
trust_state: HITL
updated_at: '2026-11-25T00:00:00Z'
valid_from: '2026-11-25T00:00:00Z'
valid_to: null
version: 1
---

## Context Projection {#context-projection}

A claim or a plan is waiting for acceptance. The standard asks what evidence supports it and whether the factors in the plan interact.

## Kinetic Projection {#kinetic-projection}

- Reject a mechanistic claim whose only validation is a random split across all measurements.
- Compare the candidate mechanism with rival mechanisms of similar parameter count before accepting the claim.
- Reject an optimisation plan that changes one factor at a time when the factors interact.
