---
id: OPR.0.1.0.13
slice: 13-tool-surface-cli
mission: release-0.1.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Expose the seven tool functions with launch-bound scopes and a schema version, a hardened flag queue, an [mcp] stdio adapter, the hakf CLI with TTY-confirmed human verbs, and hakf bench packet."
depends_on: [OPR.0.1.0.10, OPR.0.1.0.11, OPR.0.1.0.12]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: audit_failed
node_id: hakf_surface
parent: null
hacf_touches: [src/hakf/mcp_server.py, src/hakf/mcp_stdio.py, src/hakf/cli.py, src/hakf/confirm.py, src/hakf/bench.py, src/hakf/queue/flags.py, pyproject.toml, tests/unit/test_surface.py, tests/unit/test_flags.py, tests/unit/test_cli.py, tests/unit/test_mcp_stdio.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, tests/unit], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Tool surface, flag queue, MCP stdio adapter, hakf CLI and bench

## Intent

Expose HAKF to agents and operators:
- the seven tool functions, with a `schema_version` and launch-bound scopes;
- a hardened append-only flag queue;
- a thin `[mcp]` stdio adapter;
- the `hakf` CLI, with TTY-confirmed human verbs and config validation;
- `hakf bench packet`, which writes the latency baseline.

Context the builder needs:
- **Authority:** mission `missions/release-0.1.0/SPEC.md`: §5.0 R5(e), R11, R12, R30, R36, RM
  (RT-M11); §5.4 "Flags" and "Packet"; US-005, US-006, US-007, US-019.
- **Tool functions are plain typed Python first (D-5).** The MCP binding only adapts them.
- **Ledger:** node `hakf_surface` (depends on `hakf_context_compiler`, `hakf_curator`,
  `hakf_bootstrap`, `hakf_store`). Register it with
  `python3 .agents/scripts/hyper_ledger.py ensure-node --from-spec missions/release-0.1.0/slices/13-tool-surface-cli/SPEC.md --dimension Module`.
- **Push:** never.

## 1. The Confidence Mandate

**Score: 9/10.** Every tool signature, the scope binding, the flag line limits and the CLI verbs are
fixed. The `mcp` SDK adapter is written against `mcp` 2.x's `MCPServer` (`from mcp.server.mcpserver
import MCPServer`; locked `mcp` 2.3.0). In 2.x, `mcp.server.fastmcp` is a stub that raises
"FastMCP was renamed to MCPServer", so the adapter must not import `FastMCP` (replan R42). The core
suite never imports it. Its single test is `pytest.importorskip("mcp")`, and it only checks that the
seven tools are registered.

## Mini-requirements

1. **R5(e) / US-019, `hakf.mcp_server.Surface(root, bound_scopes, clock)`:**
   - `bound_scopes` comes from the CLI `--scopes` or `HAKF_SCOPES` (comma-separated). It is
     required, with no default.
   - Each tool computes `effective = bound_scopes ∩ set(caller_scopes)`. When `caller_scopes` is
     omitted, `effective = bound_scopes`.
   - An empty intersection returns an empty result. It never returns an error that leaks existence.
2. **Tools.** Each takes `caller_scopes`, returns a Pydantic model, and includes `schema_version: "0.1"`
   (RT-M11), `revision` and `etag`:
   - `session_manifest()`: Canon summary (constitution version, enums, invariants) + ETag.
   - `assemble_context_packet(intent, domain=None, token_budget=2048, as_of=None)`.
   - `browse_semantics(query, dimension=None, tag=None)`.
   - `resolve_semantics(node_ids)`.
   - `resolve_workflow(node_id_or_trigger)`: follows `inter`, `intra_kinetic`, `self_cross` and
     `supersedes` from a node, or from any node whose `kinetic_projection.triggers` contains the
     trigger. It returns the template, the steps, `decision_authority` and the trust state.
   - `flag_knowledge_gap(intent, node_refs=[], detail="")`.
   - `propose_patch(node_ref, detail)`: a flag of kind `patch`.

   Every read tool resolves the revision pointer once per call (US-006).
3. **R11, `hakf.queue.flags.append_flag(root, flag)` (hardened):**
   - The line is validated as `GapFlag`, with `effective_scopes` recorded.
   - Over 16384 bytes is refused.
   - It writes under `fcntl.flock(LOCK_EX)` with one `os.write` of the whole line.
   - A per-process token bucket comes from `config/flags.yaml` `rate_per_minute` (default 60). Over
     the limit raises `RateLimited`, and the tool returns `{accepted: false, reason: "rate_limited"}`.

   It replaces slice 06's minimal writer, with the same function name.
4. **`[mcp]` adapter (`hakf.mcp_stdio`):** `main()` builds an `MCPServer("hakf")` (imported lazily
   from `mcp.server.mcpserver`), registers the seven tools as thin wrappers with `@server.tool()`,
   and runs `server.run(transport="stdio")`. A lazy import raises `MissingExtra("mcp")`. It is exposed
   as `hakf serve --root R --scopes S`.
5. **CLI (`hakf.cli`, typer).** The commands:
   - `init <root>`;
   - `bootstrap [--cap]`;
   - `validate`: Canon schema, Canon drift, the `judges.yaml`, `connectors.yaml` and `store.yaml`
     configs, and the snapshot manifest hashes (R30);
   - `compile [--out]`: writes `graph/.compiled/hypergraph.json` from the current snapshot;
   - `flag`, `flag dismiss <flag_id>`;
   - `triage`;
   - `curate [--resolves FLAG_ID ...]`;
   - `judge <bundle>`;
   - `approve <bundle>`;
   - `status`: revision, ETag, per-template trust;
   - `serve`;
   - `bench packet`;
   - `ratify <path> --kind canon|source --reason`.

   Every command takes `--root` / `HAKF_ROOT`. Human verbs (`approve`, `ratify`, `flag dismiss`,
   `init`'s ratification) use `TTYConfirmer`: it refuses when `sys.stdin.isatty()` is false, prompts
   `Type "yes" to confirm`, and the actor is `human:<getpass.getuser()>`. There is no flag or env
   variable that bypasses it.
6. **R36, `hakf bench packet [--iterations 200]`:** over the current instance, it times
   `assemble_context_packet` (p50, p95) and Stage A per chunk over the configured sources, using
   `time.perf_counter` through the clock module. It writes `benchmarks/baseline-v0.1.0.json`:
   `{hakf_version, python, platform, iterations, packet_ms:{p50,p95}, stage_a_chunk_ms:{p50,p95}, revision}`.

## 3. Implementation Plan (Task List)

- [x] Task 1: harden `queue/flags.py` (flock, size, validation, token bucket).
- [x] Task 2: `mcp_server.py`: `Surface` and the seven tools.
- [ ] Task 3: `mcp_stdio.py`: the adapter, built on `MCPServer` from `mcp.server.mcpserver`, not
  `FastMCP` (replan R42).
- [x] Task 4: `cli.py`, the `TTYConfirmer` in `hakf/confirm.py`, and `[project.scripts] hakf = "hakf.cli:app"`.
- [x] Task 5: `bench.py`, plus `bench packet`.
- [x] Task 6: tests:
  - `tests/unit/test_surface.py`:
    - scope intersection: bound `{public}` + caller `{public, restricted:x}` → a restricted node
      absent;
    - an empty intersection returns empty;
    - every tool carries `schema_version`;
    - revision N during staging, N+1 after;
    - the ETag changes once;
    - `resolve_workflow` by trigger.
  - `tests/unit/test_flags.py`:
    - 2 processes × 500 appends → 1000 intact lines;
    - 16385 bytes refused;
    - rate limit.
  - `tests/unit/test_cli.py` (typer `CliRunner`):
    - `approve` without a TTY exits non-zero with "requires an interactive terminal";
    - `validate` catches a bad `judges.yaml`;
    - `status` output;
    - `bench packet` writes the file with the keys.
  - `tests/unit/test_mcp_stdio.py`: `importorskip`; the seven tools are registered on the
    `MCPServer` (via `list_tools()`).
- [x] Task 7: the oracle, then `ensure-node`.

## 4. The Negative Space (Constraints)

- **DO NOT** let `caller_scopes` widen the bound scopes, or default the bound scopes.
- **DO NOT** add a non-interactive bypass (flag, env var) to human verbs.
- **DO NOT** serve over a network (HTTP/SSE is v0.7.0).
- **DO NOT** import `mcp` in any module the core suite imports.

## Proof contract

- [ ] Bound `{public}` + caller `{public, restricted:leadership}` → the restricted node is absent
  from all 4 read tools (US-019).
- [ ] Every tool response has `schema_version == "0.1"`.
- [ ] During staging, reads return N. After approval they return N+1, and the ETag changed exactly
  once.
- [ ] 1000 concurrent appends → 1000 valid lines. 16385 bytes → refused. Rate limit 5/min → the
  6th call is `rate_limited`.
- [ ] `hakf approve` with no TTY → non-zero exit, nothing promoted.
- [ ] `hakf validate` fails on a duplicate judge id and on Canon drift.
- [ ] `hakf bench packet` writes `benchmarks/baseline-v0.1.0.json` with p50/p95 keys.
- [ ] `tests/unit/test_mcp_stdio.py` passes, not skips, when run **with** the `[mcp]` extra
  installed, for example `UV_PROJECT_ENVIRONMENT=<scratch venv> uv run --frozen --extra mcp pytest
  tests/unit/test_mcp_stdio.py`; the offline oracle alone (where it skips) does not prove it. It
  shows the seven tools registered on an `MCPServer` (R42).
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.1.0/SPEC.md`: §5.0 R5, R11, R12, R30, R36, RM; §5.4; US-005-007, US-019.
- Seed `HAKF_SPEC.md` §5.5 and `rig/metis/seats/worker.yaml` (reference only).

## Intent visual

N/A: a non-visual slice.

## Status

- compiled

## Dependencies

- Slices 10 (curator/approve), 11 (bootstrap), 12 (packets).
