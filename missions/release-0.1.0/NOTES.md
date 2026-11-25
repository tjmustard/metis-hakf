---
mission: OPR.0.1.0
name: release-0.1.0
created: "2026-11-25"
---

# Notes - release-0.1.0

Context and observations that help the mission but do not change its `SPEC.md` contract or its
`PROGRESS.md` acceptance checklist belong here. `hyper_lore.py note --mission <dir>` appends them.

## Notes

- 2026-11-25 - mission scaffolded.
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.1.0.1) uv export has no --no-extras flag; extras are excluded by default, so test_footprint runs uv export --frozen --no-dev --no-hashes (spec text differs). anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.1.0.1) numpy 2.2.6 and scipy wheels bundle libgfortran (GPL-3.0 with GCC exception) and libquadmath (LGPL-2.1+) per their dist-info LICENSE; allowlist records the package's own BSD-3-Clause. TJ may want a policy view on bundled runtime libs in Linux wheels. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.1.0.1) PyPI legacy license values BSD and PSF are not SPDX ids; the refresher trusts the license field only when every operand is a known policy id, otherwise needs-file. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.1.0.2) ensure-node --from-spec skips glob touches and architecture.yml (owned by hakf_scaffold); the globs were set with --files, and the updater then marked hakf_scaffold dirty too. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.1.0.3) init_instance and ratify_source also require a human actor + confirmer and verify_drift (a record must not bless a drifted Canon); missing template_id is reported as a missing field. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.1.0.4) ensure-node skipped file ownership of hakf_compiler: hakf_scaffold's glob already owns src/hakf/**; the updater therefore flags hakf_scaffold dirty too. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.1.0.5) Crash-test subprocess runners must assert empty stderr: a runner that dies on a bad argument also exits 1 and makes every os._exit crash test pass vacuously. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.1.0.6) local_fs denies by path component at any depth (.git/.cache dirs pruned during os.walk) and opens a file only after deny, include and root-confinement checks pass; unratified decision_record downgrades to doc via connector.unratified, flagged once per sha256 by Stage A (flag_id derived from the sha). anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.1.0.7) numeric_divergence matches each claim quantity against same-dimension peers in the aligned sentence (diverges only if none is within tol); the literal any-pair rule false-positives on identical multi-quantity sentences. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.1.0.7) CrossEncoderNLIScorer default nli.label_order (contradiction, entailment, neutral) is the sentence-transformers NLI convention, unverified offline for ModernCE-base-nli; confirm when the triage extra is exercised. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.1.0.8) ensemble forces REJECT when a judge-reported true is flipped by the deterministic AND (template_complete/provenance_grounded); other judge-reported invariants are left as the judge said, so Parent-vs-Candidate regression on no_contradiction escalates. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.1.0.9) Template ids are tpl:<name>:v1, not bare names; trust ledger keys and unresolved_flags template match use the full id. record_bundle/demote take templates= (and unresolved=) keyword args beyond the spec signature because thresholds must come from loaded templates. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.1.0.10) Stage B never sets matched_ref on NOVEL_EXTENSION (triage.py neutral branch), so a novel claim always becomes a new node; the extension-of-a-matched-node path in TemplateFillSynthesizer is reachable only with a Route that carries matched_ref. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.1.0.10) Connectors put no domain in the work-item payload, so the synthesizer reads chunk_meta domain and defaults to general; Stage A chunks are one paragraph, so Owner: and Decision authority: lines must share a chunk with the claim. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.1.0.10) quantities.py units need the degree sign (80 °C); a bare 80 C is not a quantity, so numeric contradiction never fires on it. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.1.0.10) A node-free bundle's demotions are snapshot-independent, so approve re-bases it; node-bearing stale bundles still conflict and are re-curated. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.1.0.16) MockNLIScorer entails lexically by default; tests of neutral routes need an all-neutral scorer (as test_curator.Neutral does). anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.1.0.11) Bootstrap fixtures: Stage A chunks on blank lines, so Owner:/Decision authority:/numbered steps must be one paragraph or the passage is not kinetic_sop. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.1.0.12) Constitution holds only global_invariants (no per-template rules), so the token-overlap Canon branch has nothing to match; Canon version is a string, so citations use its major as the integer version. ContextPacket has no content_notice field and models.py is outside touches, so CompiledPacket subclasses it in core/context.py. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.1.0.13) Flag rate limiting applies only to the agent-facing kinds (gap, patch); Stage A's ratification_missing and the curator's contradiction_rejected are never limited, so a bulk ingest cannot be refused by the tool limiter. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.1.0.13) mcp 2.3.0 is in uv.lock but not installed offline, so the FastMCP wrapper in mcp_stdio.py was never executed here; only the lazy-import failure path ran. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.1.0.14) Spec asks for no claude- literal under _data/rig but rig.yaml requires runtime: claude-code (validated shape); test forbids model ids (claude-<model>, sonnet/opus/haiku/fable) instead. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.1.0.15) Golden slice: supersedes edge scope is intra_context (synth files the energy-window step under Context Projection), and an extension (step 5) does not retire SOP@v1, so a v3 packet also serves v1 with 5 kcal/mol. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.1.0.17) R44 fixture fix: seed() in test_curator.py defaults valid_from to T0 so parents precede the fixture clock; the strict no-clamp rule (req 3) then holds with no assertion weakened. anchors: none

## History rewrite (TJ, qitem-20261125135037-09c6b85a67f0f860)

TJ chose option B on qitem-20261125084729-85671b15f09f47a7: reword fadaab6 to drop a Co-Authored-By trailer (message only; every tree is byte-identical). Old tip f82eb52 is kept locally at refs/backup/pre-trailer-rewrite (never pushed), so audit records citing old shas stay resolvable. Map old -> new:

fadaab6 -> 1405ca2, 9f84c8d -> dc00858, 0d8b45f -> 99f8d88, 122d008 -> 29a05a8, e1e4691 -> 2e2c25f, 520b92f -> c36f46d, 5e5123b -> 40fc58e, f4c4911 -> c78c978, 9fb22da -> f459284, 2841952 -> ff13f8d, a1b7bfb -> fa50c4b, 130eb74 -> f4dc7ef, d907aae -> d43584e, e77b3a9 -> 6b5c6a3, f82eb52 -> 0b6e6c9

## Lore capture

- replans: 5
- stories: STORY-0001, STORY-0002, STORY-0003, STORY-0004, STORY-0005
