# rig/metis

An OpenRig RigSpec (`rig.yaml`) and three AgentSpecs (`agents/*/agent.yaml`) for the Metis
factory, plus HAKF-owned seat contracts in `seats/*.hakf.yaml` (permissions, CLI entrypoint,
tools, snapshot isolation). Judge models are not set here; they come from `config/judges.yaml`.

Validate (read-only): `rig spec validate rig.yaml` and `rig agent validate agents/<seat>/agent.yaml`.
