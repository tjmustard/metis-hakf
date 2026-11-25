<div align="center">
    <img src="./media/icons/web/icon-256.webp" alt="Metis logo" width="200" height="200"/>
    <h1>Metis</h1>
    <h3><em>HAKF, the Hypergraph Agentic Knowledge Framework: a knowledge factory whose claims are gated before agents act on them.</em></h3>
</div>

<p align=center><img src=./media/banner/banner-1024x573.webp alt='Metis banner' width=100%/></p>

<p align="center">
    <strong>Metis is a domain-agnostic knowledge factory, the sibling of the Hypergraph Agentic Coding Framework (HACF). It keeps what is true and what to do as one dual-projection hypergraph, in three tiers. Incoming material passes through deterministic dedup, hybrid retrieval with NLI triage, invariant-first judges and a human gate before it reaches the graph. Agents then read a single cited, token-budgeted context packet. The project is in planning: nothing is built yet, and there are no install instructions.</strong>
</p>

<p align="center">
    <img src="https://img.shields.io/badge/release-planning-lightgrey" alt="Release: planning"/>
    <a href="https://github.com/tjmustard/metis-hakf/stargazers"><img src="https://img.shields.io/github/stars/tjmustard/metis-hakf?style=social" alt="GitHub stars"/></a>
    <a href="https://github.com/tjmustard/metis-hakf/blob/main/LICENSE"><img src="https://img.shields.io/badge/licence-MIT-blue" alt="Licence: MIT"/></a>
</p>

---

## Table of Contents

- [🤔 What is Metis?](#-what-is-metis)
- [🧱 Core architecture](#-core-architecture)
- [🧭 Status & Roadmap](#-status--roadmap)
- [🧪 Running the tests](#-running-the-tests)
- [📜 Licence & clean-room rules](#-licence--clean-room-rules)
- [🙏 Acknowledgements](#-acknowledgements)

## 🤔 What is Metis?

Fluent prose can carry a contradiction, a stale assumption or an unsourced claim, and an agent will
retrieve it and act on it. Knowledge has no compiler or unit test to catch that. HAKF (Metis) is
meant to be that check.

It stores knowledge in two projections of one hypergraph:

- the **Context Map**: what is true, since when, from where, and who may see it;
- the **Kinetic Map**: who decides, which steps run, and which template governs them.

Agents read both through a single call, `assemble_context_packet`. The packet is filtered by access
scopes, fits a token budget, cites every item, and flags any item that has not yet been human-approved.

Metis is standalone. It has no runtime dependency on OpenRig or HACF. OpenRig is one host it ships
seat specs for.

## 🧱 Core architecture

**Three tiers**

- **Tier 0, Canon:** human-ratified laws, closed enums and templates. Only a human can change it.
- **Tier 1, the curated graph:** written only through staging bundles, which are promoted atomically to
  an immutable snapshot (`graph_revision` N+1). Readers see only promoted snapshots.
- **Tier 2, append-only logs:** gap and patch flags, flag resolutions, notifications and connector
  cursors.

**Dual projections.** Every procedure (`kinetic_sop`) must carry both a Context Projection and a
Kinetic Projection. That was TJ's decision (Q4 B, with Q8 A).

**Verification gates.** Incoming material passes these gates in order:

1. **Stage A:** hash dedup per chunk.
2. **Stage B:** hybrid retrieval and NLI triage, with a bidirectional veto and a numeric-divergence
   check. Triage runs with a deterministic mock scorer by default.
3. **Synthesis:** a deterministic `NodeSynthesizer` turns the chunk into a node.
4. **Stage C, judges:** deterministic invariants first, then a pluggable judge ensemble. A judge cannot
   override `template_complete` or `provenance_grounded`. **Parent-vs-Candidate** fails a candidate
   whenever an invariant that holds on the parent no longer holds on the candidate.
5. **Supersession:** source authority decides. Precedence runs `canon` > `decision_record` > `github` >
   `transcript` = `doc` > `slack`. Supersession is non-destructive, and equal-authority conflicts go to
   a human.

**HITL → HOTL.** Each template earns unattended promotion on its own schedule. Promotion happens at
its `min_consecutive_passes` (15, 20 or 25) with no unresolved flags, and a human edit, a
contradiction, an ESCALATE or a REJECT demotes it again. A HITL bundle waits for a human `approve`.
A HOTL bundle is promoted by the curator and leaves a notification.

## 🧭 Status & Roadmap

**Current state: planning.** The v0.1.0 release is compiled as an undispatched mission,
[`missions/release-0.1.0/SPEC.md`](missions/release-0.1.0/SPEC.md) (OPR.0.1.0, 15 slices). Its slices
are specified but not built. The living plan is
[`HAKF_Living_Master_Plan.md`](HAKF_Living_Master_Plan.md).

| Release | Goal |
|---|---|
| **v0.1.0** | Local core engine and a golden vertical slice, offline. The slice is a synthetic reaction-screening fidelity escalation. Mocks throughout. |
| **v0.2.0** | Real NLI models and live judges, calibrated. The live run is run by TJ. |
| **v0.3.0** | Live engineering loop: GitHub and Slack connectors, data erasure (`hakf purge`) and a secret scanner. |
| **v0.4.0** | Documents and drives, an external instance root, and authenticated scopes. |
| **v0.5.0** | Domain proving ground, with a first recurring workflow run in HOTL. |
| **v0.6.0** | Embedded store: LadybugDB, with an SQLite fallback if LadybugDB is unhealthy. |
| **v0.7.0** | Hardening: security review, signed ratification records, network MCP. |
| **v0.8.0** | Release candidate: documentation and the API freeze. |
| **v1.0.0** | The stated, testable bar. It requires the offline suite and the golden slice to pass, a real HOTL workflow with zero rollback regressions, and the store contract suite to pass. |
| **v1.1.0+** | PostgreSQL with pgvector and multi-writer concurrency. Deliberately after v1.0.0. |

**Install instructions:** none yet. They arrive with the first buildable release.

## 🧪 Running the tests

The suite runs offline. A socket guard blocks every internet connection, so a test that needs the
network fails instead of hiding a dependency on it:

```bash
UV_OFFLINE=1 uv run --frozen pytest
```

Tests marked `live` skip unless `HAKF_LIVE=1`. `python3 scripts/licence_refresh.py` (network
allowed) proposes allowlist entries for locked packages that have none; it never writes the
allowlist.

## 📜 Licence & clean-room rules

- **MIT.** Copyright (c) 2026 Thomas J. L. Mustard Ph.D. See [`LICENSE`](LICENSE).
- **Permissive dependencies only.** Every package in the lock must have a reviewed licence entry, and
  the licence test fails closed.
- **MPL-2.0 is allowed only unmodified and separately installed,** never vendored, copied or bundled.
- **HyperNetX is an opt-in extra, `hakf[hnx]`,** and it is never bundled. Releases from 2.3.0 require
  the GPL `igraph` library, so install it separately.
  > **GPL notice.** `hakf[hnx]` installs HyperNetX, which requires `igraph` (GPL). It is never
  > bundled. Installing it is your choice and its licence applies to your environment. `igraph` is
  > the one named licence exception in `licenses/allowlist.toml`, and only for `[hnx]`.
- **Optional extras stay out of the core.** `[judge]` holds `dspy`. `[triage]` takes CPU-only `torch`,
  so no NVIDIA wheels are in the lock.
- **Never installed, referenced or copied:** `kuzu`, `neo4j`, `markitdown` / `markitdown-ocr`, the
  `apache/opendal` wheels, `guardrails-ai`, `Bespoke-MiniCheck-7B`, `HHEM-2.3`,
  `modelcontextprotocol/servers-archived`, and any `kortix-ai/CompanyOS` code.
- **Framework is not instance.** This repository ships the framework and synthetic examples only. A
  knowledge instance lives outside the repository, at `--root` or `HAKF_ROOT`. Confidential domain
  content never enters this repository.

## 🙏 Acknowledgements

- **[HACF](https://github.com/tjmustard/Hypergraph-Agentic-Coding-Framework)**, the Hypergraph Agentic
  Coding Framework, whose staged, fresh-context design Metis is a sibling of.
- **OpenRig**, the agent-team runtime that hosts Metis's seat specs in `rig/metis/` (planned for v0.1.0).

Copyright (c) 2026 Thomas J. L. Mustard Ph.D.
