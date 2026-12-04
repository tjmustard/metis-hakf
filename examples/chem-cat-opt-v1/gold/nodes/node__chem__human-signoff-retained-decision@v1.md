---
acl_scopes:
- public
context_projection:
  canonical_terms: []
  data_sources: []
  summary: Records the programme's choice to keep a person in the loop before a claim changes a shared protocol.
decay_rate: low
dimensions:
- context
- kinetic
id: node:chem:human-signoff-retained-decision
kinetic_projection:
  decision_authority: committee_decides_exceptions
  owner_role: Catalysis Standards Committee
  steps_ref: '#kinetic-projection'
  triggers:
  - mechanistic_claim_ready_for_protocol_update
node_family: constraint
provenance:
- quote_snippet: The group retains human sign-off for every mechanistic claim before the claim updates a shared protocol.
  section_path: Decision log
  snippet_hash: sha256:ff16afde591bf03fc8a8d497a1bb9cc04a494ecb14b4e1f29dfc800df26a2f1f
  source_hash: sha256:85c08b4a595daf3dd92817a9d56b3f8d32a50cd82f5991304f93ef0142e258d8
  source_id: local_fs:sources/policy/decision-log.md
  source_type: doc
  verified_at: null
  verified_by: null
self_cross_relations:
- from_dimension: context
  relation: governs_execution
  to_dimension: kinetic
supersedes_dimension: null
supersedes_version: null
template_id: tpl:decision_record:v1
tier: 1
title: 'Decision: human sign-off retained'
trust_state: HITL
updated_at: '2026-11-25T00:00:00Z'
valid_from: '2026-11-25T00:00:00Z'
valid_to: null
version: 1
---

## Context Projection {#context-projection}

Agents help to build mechanistic claims, and shared protocols are updated from them.

## Kinetic Projection {#kinetic-projection}

- Ask a person to sign off every mechanistic claim.
- Update a shared protocol only after the sign-off.
