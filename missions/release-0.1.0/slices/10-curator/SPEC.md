---
id: OPR.0.1.0.10
slice: 10-curator
mission: release-0.1.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Implement the curator: deterministic node synthesis, source-authority routing, versioned supersession, scope derivation, flag-resolving staging bundles, the human approve path and HOTL auto-promotion."
depends_on: [OPR.0.1.0.5, OPR.0.1.0.6, OPR.0.1.0.7, OPR.0.1.0.8, OPR.0.1.0.9]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: hakf_curator
parent: null
hacf_touches: [src/hakf/curate/synth.py, src/hakf/curate/curator.py, src/hakf/curate/diff_builder.py, src/hakf/curate/approve.py, tests/unit/test_curator.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, tests/unit], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Curator: synthesis, authority routing, supersession, bundles, approval and HOTL

## Intent

Implement the curator. It does the following:
- turns Stage B routes into candidate node versions with a deterministic `NodeSynthesizer`;
- applies source-authority routing (higher → supersede, equal → escalate, lower → reject and flag);
- derives scopes;
- stages bundles that resolve flags;
- promotes them through the human approve path, or the HOTL auto path.

It wires triage, judges, trust and the store into one loop.

Context the builder needs:
- **Authority:** mission `missions/release-0.1.0/SPEC.md`: §5.0 R1, R2, R3, R5(d), R8, R12, R13, R14,
  D-4; §5.4 "Bundle" and the "TemplateFillSynthesizer field map"; US-010, US-013, US-014.
- **Ledger:** node `hakf_curator` (depends on `hakf_store`, `hakf_triage`, `hakf_gates_judge`,
  `hakf_gates_trust`, `hakf_connectors`, `hakf_canon`). Register it with
  `python3 .agents/scripts/hyper_ledger.py ensure-node --from-spec missions/release-0.1.0/slices/10-curator/SPEC.md --dimension Module`.
- **Push:** never.

## 1. The Confidence Mandate

**Score: 9/10.** Every routing rule, the field map, the bundle shape and the approval policy are
fixed in mission §5.0 and §5.4. Two consequences are worth knowing before you start:
- **The synthesizer is deliberately template-fill.** It never paraphrases. Fields it cannot fill
  from labelled source lines or the matched node raise `SynthesisIncomplete`, which routes
  `ESCALATE_TO_HUMAN` (R2).
- **The human confirmer is injected.** The CLI confirmer (TTY prompt) is slice 13's. Tests pass a
  callable.

## Mini-requirements

1. **R2, the `NodeSynthesizer` protocol** (`hakf.curate.synth`):
   `synthesize(claims, matched: Node | None, template, source: SourceEnvelope, chunk_meta, clock) -> Node`.
   `TemplateFillSynthesizer` implements mission §5.4's field map exactly:
   - an update of `matched` X@vN → `version = N+1`, `id = X`, and `supersedes_version = N` and
     `supersedes_dimension` = `context` or `kinetic` (whichever projection section of X@vN holds the
     contradicted sentence) when the route is CONTRADICTION;
   - a NOVEL_EXTENSION on a matched node → N+1 with no `supersedes_version`, with the claim
     appended to the relevant section and a provenance entry added;
   - no match → a new id `node:<domain>:<slug(title)>` (domain from connector config `domain`,
     default `general`), version 1.

   The output must pass `TemplateRegistry.validate`, else it raises `SynthesisIncomplete`.
2. **R14 / D-4, authority routing (`hakf.curate.curator.route_contradiction`).**
   The new authority is that of the incoming `source_type`. The prior authority is that of the
   provenance entry of the matched version that grounds the contradicted claim (its `quote_snippet`
   has the highest token overlap with the claim; ties go to the first). Then:
   - new > prior → supersede: a new version plus a `{ref: X@vN, valid_to: now}` patch;
   - new == prior → `ESCALATE_TO_HUMAN`, with no node written, and a pending escalation recorded
     in the bundle report;
   - new < prior → SKIP, with no write, and a `contradiction_rejected` flag carrying `node_refs=[X]`.
3. **R5(d), scopes.** A new version's `acl_scopes` = the scopes of its most restrictive source:
   - non-public beats `public`;
   - when the sources (matched node + incoming) carry *different* non-public scope sets, the route
     escalates;
   - the result is never wider than the triggering flag's `effective_scopes` when the bundle
     resolves a flag (it is narrowed to the intersection; if that is empty → escalate).
4. **R13:** `trust_state` is set from the trust ledger's current state for the node's template at
   staging time.
5. **The `Curator.run(work_items, resolves_flags=[]) -> BundleReport` loop:**
   1. Stage B routes each claim (slice 07).
   2. Synthesize.
   3. Run the judge ensemble with parent = the matched version.
   4. Stage one bundle, with `base_revision` = current and `resolves_flags` = the flag ids the
      caller passes (the CLI and golden slice pass the gap-flag ids the material answers).

   The report lists the routes, verdicts, escalations and the bundle id.
6. **R3 / R12, approval (`hakf.curate.approve`):**
   - `approve(root, bundle_id, actor, confirmer)` refuses `agent:*` actors and a missing confirmer,
     and checks Canon drift (`CanonGuard.verify_drift`, `CanonDrift`).
   - It requires that no node is escalated or REJECTed.
   - It then calls `store.promote(..., ledger_update=...)`. The ledger update records the bundle
     through `TrustGate.record_bundle` (approved=True), applies the R4 demotions for the bundle's
     ESCALATE/REJECT/contradiction routes, and appends resolutions for `resolves_flags`.
   - `auto_promote(root, bundle_id, clock)` (curator actor) succeeds only if every node's template
     is HOTL, the ensemble is unanimous `CONFIDENT_ACCEPT`, the bundle touches no Canon, and it has
     no escalation. It then promotes and appends `{kind: "hotl_promoted"}` to
     `queue/notifications.jsonl`. Otherwise it raises `NeedsHuman`.
7. **Human edit:** `record_human_edit(root, template_id, distance, actor, confirmer)` demotes through
   `TrustGate` (R4) and records `human_edit_distance`. The golden slice uses it for step 12.

## 3. Implementation Plan (Task List)

- [x] Task 1: `curate/synth.py`: protocol, `TemplateFillSynthesizer`, `SynthesisIncomplete`.
- [x] Task 2: `curate/curator.py`: `route_contradiction`, scope derivation, `Curator.run`,
  `BundleReport`.
- [x] Task 3: `curate/diff_builder.py`: builds the bundle manifest plus a human-readable
  `bundle.diff.md` (unified diff of each version vs its parent) in the staging dir.
- [x] Task 4: `curate/approve.py`: `approve`, `auto_promote`, `record_human_edit`, `NeedsHuman`.
- [x] Task 5: `tests/unit/test_curator.py`, covering:
  - the 3 authority routes;
  - the escalation on differing non-public scopes;
  - narrowing to the flag scopes;
  - `SynthesisIncomplete` → escalate;
  - `approve` refusing `agent:x`, refusing without a confirmer, and refusing on `CanonDrift`;
  - HITL bundle → `auto_promote` raises `NeedsHuman`; all-HOTL unanimous bundle → promoted with
    one notification line;
  - an approved bundle writes the resolutions for its `resolves_flags`.
- [x] Task 6: the oracle, then `ensure-node`.

## 4. The Negative Space (Constraints)

- **DO NOT** auto-merge equal-authority contradictions.
- **DO NOT** write anything for a lower-authority contradiction.
- **DO NOT** let `auto_promote` run for a bundle with any HITL template, an escalation or a Canon
  touch.
- **DO NOT** accept an `agent:*` actor, or an absent confirmer, on approve or human edit.
- **DO NOT** invent content in synthesis. Only use the claim text, labelled source lines and matched
  node fields.
- **DO NOT** build the SkillAdam SOP loop or any DSPy optimiser (v1.x).

## Proof contract

- [ ] Authority 4 vs prior 2 → new version N+1 with `supersedes_version = N`, plus a `valid_to`
  patch on X@vN. 2 vs 2 → `ESCALATE_TO_HUMAN`, nothing staged for X. 1 vs 2 → SKIP with one
  `contradiction_rejected` flag.
- [ ] Differing non-public source scopes → escalate. A resolved flag's scopes narrow the node's.
- [ ] A missing `owner_role` with no matched node → `SynthesisIncomplete` → escalate.
- [ ] `approve` refuses `agent:curator` and refuses without a confirmer. Canon drift →
  `CanonDrift`.
- [ ] HITL bundle → `auto_promote` raises `NeedsHuman`. An all-HOTL unanimous bundle promotes and
  writes one notification.
- [ ] An approved bundle appends one resolution per `resolves_flags` id.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.1.0/SPEC.md`: §5.0 R1-R5, R8, R12-R14, D-4; §5.4; US-010, US-013, US-014.
- Seed `HAKF_SPEC.md` §5.2 (note D-4 deviates from it), §5.4 (reference only).

## Intent visual

N/A: a non-visual slice.

## Status

- compiled

## Dependencies

- Slices 05 (store), 06 (connectors/Stage A), 07 (Stage B), 08 (judges), 09 (trust).
