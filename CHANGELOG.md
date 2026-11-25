# Changelog

All notable changes to this project are recorded here, following [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [Unreleased]

### Added
- **`hakf` package, v0.1.0 build**: the local, offline core engine of Metis (HAKF). It covers the core models and id grammar, Canon and templates, the hypergraph compiler, the git-markdown snapshot store, Stage A dedup and the local filesystem connector, Stage B triage, judges and gates, the trust gate, the curator, the day-0 bootstrap, cited context packets, the `hakf` CLI, and an MCP stdio adapter (`hakf serve`).
- **`rig/metis` seat specs**: the OpenRig rig, agent specs and seat contracts ship as package data under `src/hakf/_data/rig/metis/`.
- **Golden slice**: the synthetic reaction-screening example instance under `examples/reaction-screening/`, with end-to-end tests.
- **Licence guard**: `licenses/allowlist.toml` and an offline licence test that fails closed, with `scripts/licence_refresh.py` to propose new entries.

### Changed
- **Licence allowlist**: `MIT-0`, `CNRI-Python` and `BSL-1.0` are admitted as permissive licences, with allowlist entries pinned to exact locked versions.
- **Extensions retire their parent**: a new version that extends or supersedes a node sets `valid_to` on its parent, to the new version's `valid_from`. At most one version of a logical id is valid at any `as_of`.
- **Stage B `NOVEL_EXTENSION`**: a neutral route carries the aligned retrieved node as `matched_ref`, so the SOP's next version can be built.
- **MCP adapter**: built on `MCPServer` from the locked `mcp` 2.x, not the renamed `FastMCP`.
