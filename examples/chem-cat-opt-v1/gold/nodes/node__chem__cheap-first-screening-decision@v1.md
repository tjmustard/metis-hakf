---
acl_scopes:
- public
context_projection:
  canonical_terms: []
  data_sources: []
  summary: Records the programme's choice of screening order for candidate species.
decay_rate: low
dimensions:
- context
- kinetic
id: node:chem:cheap-first-screening-decision
kinetic_projection:
  decision_authority: chemistry_lead_decides_exceptions
  owner_role: Computational Chemistry Lead
  steps_ref: '#kinetic-projection'
  triggers:
  - screening_campaign_planned
node_family: constraint
provenance:
- quote_snippet: 'The group adopts cheap-first screening: every candidate gets a cheap descriptor screen, and only candidates that pass the reliability check go to a reference-level calculation.'
  section_path: Decision log
  snippet_hash: sha256:c13b4e2f8a571cf654b94ec0bc04962d264ba42719a44165dccf11db6b167358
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
title: 'Decision: cheap-first screening'
trust_state: HITL
updated_at: '2026-11-25T00:00:00Z'
valid_from: '2026-11-25T00:00:00Z'
valid_to: null
version: 1
---

## Context Projection {#context-projection}

The programme screens many candidates and must choose the order of methods.

## Kinetic Projection {#kinetic-projection}

- Give every candidate a cheap descriptor screen first.
- Send a candidate to a reference-level calculation only when it passes the reliability check.
