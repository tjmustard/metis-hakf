---
acl_scopes:
- public
context_projection:
  canonical_terms:
  - negative results
  - positive reaction bias
  data_sources: []
  summary: Published literature under-reports negative reaction outcomes, which biases machine-learned models toward positive predictions; deliberately generated negative data can help models separate reactive from unreactive substrates.
decay_rate: medium
dimensions:
- context
id: node:chem:negative-results-gap-evidence
kinetic_projection: null
node_family: evidence
provenance:
- quote_snippet: Another known limitation is the lack of negative reaction outcomes that are not published by chemists, even though they are highly valuable to train machine learning models to avoid a positive reaction bias.
  section_path: Quoted
  snippet_hash: sha256:d8e38c7c13a3ef4659599886ff163916fb31789f89ef1133a4231600856b32b3
  source_hash: sha256:58b6e8073c7fec49ecc81e47bd92a4f961b0d2ba03b982be5e5617d7e10c84ee
  source_id: local_fs:sources/papers/vogiatzis-ai-catalysis.md
  source_type: doc
  verified_at: null
  verified_by: null
self_cross_relations: []
supersedes_dimension: null
supersedes_version: null
template_id: tpl:domain_concept:v1
tier: 1
title: Published literature under-reports negative reaction outcomes
trust_state: HITL
updated_at: '2026-11-25T00:00:00Z'
valid_from: '2026-11-25T00:00:00Z'
valid_to: null
version: 1
---

## Context Projection {#context-projection}

The authors encourage chemists to publish negative outcomes, helped by electronic lab notebooks, and expect data from automated platforms to hold a larger share of failed reactions.
