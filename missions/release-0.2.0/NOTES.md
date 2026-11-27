---
mission: OPR.0.2.0
name: release-0.2.0
created: "2026-11-25"
---

# Notes - release-0.2.0

Context and observations that help the mission but do not change its `SPEC.md` contract or its
`PROGRESS.md` acceptance checklist belong here. `hyper_lore.py note --mission <dir>` appends them.

## Notes

- 2026-11-25 - mission scaffolded.
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.2.0.1) ensure-node skipped spec/compiled/architecture.yml (owned by hakf_scaffold), so the updater marked hakf_scaffold dirty too; the updater also marked lore ADR-0009..0013 stale. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.2.0.2) BLOCKING_KINDS removed; resolutions.blocks() is the single kind-free predicate shared by unresolved_flags and approve._attributed_resolving. min_provenance_refs validator is mode=before and strict (bool/str/float rejected); load now names the template file in CanonLoadError. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.2.0.3) BundleManifest is extra=forbid, so carry_key rides in the carried bundle manifest verdicts dict, not as a top-level field. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.2.0.3) FINDING: bootstrap pairs every escalation with an R4 event and discard refuses events, so a real empty seed (all passages rejected) cannot be discarded; the EmptySeed message advice fails. Recovery test strips events by hand. Needs a lead/resolve decision. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.2.0.4) scipy 1.15.3/1.17.1 were not in the uv archive cache but their wheels sat in an earlier session scratchpad (dl/); read locally with zipfile, no network. numpy 2.5.5 LICENSE names libgfortran only; no libquadmath. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.2.0.3) R228: test_a_seeded_graph_refuses_bootstrap relied on a node-free revision-1 promote; rewritten to seed a real node, since a node-free revision above 0 must no longer lock bootstrap out. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.2.0.5) `hakf curate` builds Curator without triage_config, so the cross-encoder scorer there gets the config but the engine keeps default temperature/label_order; only `hakf triage` passes load_triage_config. Not in slice 05 scope. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.2.0.7) Charge happens right after predict returns (before parsing); a missing usage charges ceil(bytes/2) in and max_tokens out and returns usage_unavailable, so no started call is ever free. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.2.0.6) CalibrationError subclasses HakfError, so _run would exit 1; calibrate_nli raises _fail(...,2) inside go() before _run sees it. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.2.0.6) calibrate nli: the scorer's loaded commit (model_revision) is recorded, not the configured pin; each model loads at its own nli.models.<id>.revision. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.2.0.8) bench: --out may be absolute (Path join), so the v0.2.0 baseline is measured against examples/reaction-screening yet lands in the repo-root benchmarks/; the example dir stays untouched. run_triage_bench takes an extra scorer_name kwarg for the record's scorer field. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.2.0.9) Golden shadow replay calls the test_step_* functions unchanged: it patches g.bootstrap (inject the shadow panel) and g.make_world (steps 11-12 scorer-only shadow); World gained an optional ensemble field. One golden run makes 30 shadow judge calls (12 bootstrap, 6 each at steps 5, 7, 8): the T4 call estimate for the runbook. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.2.0.9) Running tests/live whole under HAKF_LIVE=1 also runs test_licence_refresh.py, which GETs pypi.org; target the three harness files by path when checking the no-input failure. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.2.0.10) dspy 3.5.0 LM("anthropic/x") construction reads no key and imports neither litellm nor anthropic; uv lock --offline rewrites only the [judge] specifier line. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.2.0.11) README claimed the CLI scorer default was cross-encoder; code default is mock since slice 05 (Q3 A). Runbook dollar spend is not stated: slice 09 records 30 shadow judge calls but no per-call prompt size. anchors: none
- 2026-11-26 [field-note] (agent:hyper-execute, slice OPR.0.2.0.12) Tests outside slice 12 still read repo-root operator files: test_context_packets.py:103 pins config/packet.yaml to PacketConfig(), and test_cli.py _calibration_instance copies config/triage.yaml; an operator edit there can break the suite. anchors: none
- 2026-11-25 [errata] (agent:hyper-resolve, slice OPR.0.2.0.11) SPEC.md §3 T3 runs tests/live/ whole under HAKF_LIVE=1, which also runs test_licence_refresh.py and reaches pypi.org (slice 09 field note). The README runbook is right: target the live files by path. The audited spec text is left unchanged; this note is the correction (resolve, release-0.3.0). anchors: missions/release-0.2.0/SPEC.md

## Lore capture

- replans: 4
- stories: STORY-0006, STORY-0007, STORY-0008, STORY-0009
