---
acl_scopes:
- public
context_projection:
  canonical_terms:
  - soluble yield
  - product bin
  - gaseous product
  data_sources: []
  summary: A goal-aware Bayesian search over reaction time, hydrogen pressure and temperature seeks to raise the yield of soluble alkanes in five product bins, with experiments run in batches of two. In the third batch one run gave a soluble yield of only 20 %, the rest gaseous, and the authors stepped in to revise the algorithm and the design space.
  thresholds:
    experiments_per_batch: 2
    intervention_soluble_yield_percent: 20
    product_bin_count: 5
decay_rate: medium
dimensions:
- context
id: node:chem:bax-hydrogenolysis-evidence
kinetic_projection: null
node_family: evidence
provenance:
- quote_snippet: we obtained an unexpectedly low soluble yield of 20%, with the rest of the products being gaseous.
  section_path: Quoted
  snippet_hash: sha256:d24783b92dc319d279073320ffbdd12ae6058c1b292676b637994f17e5486087
  source_hash: sha256:680427a073fb95508699e0066009a8e821160bb62e0d03edfa0b413f27de1ab2
  source_id: local_fs:sources/papers/pennel-bax.md
  source_type: doc
  verified_at: null
  verified_by: null
self_cross_relations: []
supersedes_dimension: null
supersedes_version: null
template_id: tpl:domain_concept:v1
tier: 1
title: 'Goal-aware Bayesian search: a low-yield, gas-dominated run'
trust_state: HITL
updated_at: '2026-11-25T00:00:00Z'
valid_from: '2026-11-25T00:00:00Z'
valid_to: null
version: 1
---

## Context Projection {#context-projection}

The authors read the low-yield, gas-dominated run as a sign that the higher-temperature part of the search space would mostly give gas. Humans stepped in twice; over the 26 experiments reported, the soluble yield improved in four of the five bins.

The 20 % figure is one observed run, not a rule the authors state.
