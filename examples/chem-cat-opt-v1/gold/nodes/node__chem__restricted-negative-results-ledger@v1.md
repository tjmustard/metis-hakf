---
acl_scopes:
- restricted:comp-chem-leads
context_projection:
  canonical_terms:
  - negative-results ledger
  data_sources:
  - access_skill: node:data:restricted-ledger-query
    organisation: example-org
    uri: s3://example-restricted/campaigns/negative-results-ledger-v1/
  organisation: example-org
  summary: A synthetic ledger of failed and low-yielding ligand screens, kept so that campaign planning is not biased toward published successes.
decay_rate: medium
dimensions:
- context
id: node:chem:restricted-negative-results-ledger
kinetic_projection: null
node_family: evidence
provenance:
- quote_snippet: keeps a ledger of failed and low-yielding ligand screens
  section_path: Restricted note
  snippet_hash: sha256:9e809eaf83a2df294b6677618b6f351be7aeb278d6fc09c938415fe9a687bf69
  source_hash: sha256:50ea87e68f8da1c17d8e182bde69963301f926d6daba48a7635f768917367b30
  source_id: local_fs:sources/restricted/negative-results-note.md
  source_type: doc
  verified_at: null
  verified_by: null
self_cross_relations: []
supersedes_dimension: null
supersedes_version: null
template_id: tpl:domain_concept:v1
tier: 1
title: Restricted negative-results ledger (synthetic)
trust_state: HITL
updated_at: '2026-11-25T00:00:00Z'
valid_from: '2026-11-25T00:00:00Z'
valid_to: null
version: 1
---

## Context Projection {#context-projection}

The ledger is synthetic and holds no real data. Access is limited to the comp-chem-leads scope.
