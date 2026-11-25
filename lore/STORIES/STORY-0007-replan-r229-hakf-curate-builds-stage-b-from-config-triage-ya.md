**Replan R229 (mission release-0.2.0, from the slice 05 audit, row qitem-20261125144910-60acf472, deviation 1).**

**The gap:** `hakf curate` built its Curator with no triage_config. This had been true since v0.1.0. Its Stage B ran on TriageConfig() defaults for temperature and every threshold, while `hakf triage` read config/triage.yaml. A calibrated T* applied by TJ would have reached triage but not curate. No slice owned the gap.

**Decision:** slice 08 (hakf_surface, already editing cli.py, before slice 09 and T5) adds one helper, `_triage_config(root)`, used by both commands. It is CLI wiring only; Curator and the engine are unchanged.

**Lesson:** when a config value gains a real consumer (here T*), check every construction site that should read it, not only the command the slice names.
