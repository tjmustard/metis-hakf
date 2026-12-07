# HAKF (Hypergraph Agentic Knowledge Framework) — Codename: Metis

Autonomous build handoff package for **HAKF (Metis)**, a domain-agnostic **Knowledge Factory** framework built on **OpenRig** as the sibling architecture to **HACF (Hypergraph Agentic Coding Framework)**.

## Package Contents
- `HAKF_SPEC.md`: Complete v0.1.3 technical specification (dual-projection hypergraph, three-tier separation, CQRS snapshot isolation, ACL scopes, 3-stage NLI + multi-judge verification, HITL/HOTL trust state machine, stateless MCP surface, and clean-room permissive dependency rules).
- `BUILD_PROMPT.md`: Atomic, test-gated autonomous execution prompt for the HACF + OpenRig building rig (`Step 1` through `Step 6`).
- `HAKF_Living_Master_Plan.md`: Complete project record, hypotheses, staged roadmap, known constraints, and Graveyard of discarded designs/dependencies.
- `canon/constitution.yaml`: Starter Tier 0 Constitution & closed flat schema enums.
- `canon/templates/domain_concept.yaml`: Starter Tier 0 Context-dimension template.
- `canon/templates/kinetic_sop.yaml`: Starter Tier 0 Kinetic-dimension skill/SOP template.
- `canon/templates/decision_record.yaml`: Starter Tier 0 Cross-dimensional decision record template.
- `rig/metis/rig.yaml` & `rig/metis/seats/*.yaml`: Starter OpenRig seat definitions (`worker`, `judge_panel`, `curator`).

## Quick Start for HACF Build Rig
1. Extract this archive into the target workspace.
2. Feed `HAKF_SPEC.md` and `BUILD_PROMPT.md` to your HACF OpenRig building rig.
3. Run `pytest` at each step gate until `Step 6` passes end-to-end.
