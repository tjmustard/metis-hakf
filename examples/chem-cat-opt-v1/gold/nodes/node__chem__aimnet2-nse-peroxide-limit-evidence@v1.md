---
acl_scopes:
- public
context_projection:
  canonical_terms:
  - peroxide
  - transition state
  data_sources: []
  summary: The authors find that the potential underestimates the energy badly for a peroxy radical adding to acrylic acid, where a peroxide bridge breaks in the transition state, and conclude that peroxide compounds need more sampling and training data.
decay_rate: medium
dimensions:
- context
id: node:chem:aimnet2-nse-peroxide-limit-evidence
kinetic_projection: null
node_family: evidence
provenance:
- quote_snippet: Both reactions 13 and 14 suggest that we may require additional sampling and training for peroxide compounds.
  section_path: Quoted
  snippet_hash: sha256:c2eb0671da86e2d266e8f927147daa4ea3c1d4368d54634b14cf3bfff722c7af
  source_hash: sha256:d1f843d9de5612f30c41bdc727a14685bb4d782c5828c3019c7fc0fc162a962d
  source_id: local_fs:sources/papers/kalita-aimnet2-nse.md
  source_type: doc
  verified_at: null
  verified_by: null
self_cross_relations: []
supersedes_dimension: null
supersedes_version: null
template_id: tpl:domain_concept:v1
tier: 1
title: 'Open-shell neural network potential: the peroxide weak case'
trust_state: HITL
updated_at: '2026-11-25T00:00:00Z'
valid_from: '2026-11-25T00:00:00Z'
valid_to: null
version: 1
---

## Context Projection {#context-projection}

The weakest case in the benchmark is a reaction in which a peroxy radical adds to acrylic acid and one of two peroxide bridges is broken in the transition state. The model underestimates the energy of that structure; the authors attribute this to too little sampling and training data for peroxide compounds.
