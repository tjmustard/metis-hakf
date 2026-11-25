---
id: OPR.0.1.0.2
slice: 02-core-models
mission: release-0.1.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Define HAKF's Pydantic models, closed id grammar with an injective slug, versioned node-file naming, tier-confined path resolution and an injectable clock."
depends_on: [OPR.0.1.0.1]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: hakf_core_models
parent: null
hacf_touches: ["src/hakf/core/**", tests/unit/test_ids_paths.py, tests/unit/test_models.py, tests/unit/test_nodefile.py, "tests/fixtures/nodes/**", spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, tests/unit], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Core models, ids, path safety and clock

## Intent

Define HAKF's typed Pydantic models, the closed id grammar with an injective slug, versioned
node-file naming, tier-confined path resolution and an injectable clock. Every later slice builds on
them.

Context the builder needs:
- **Project:** HAKF (Metis) is a standalone MIT Python package (`src/hakf/`) that keeps knowledge as a
  dual-projection hypergraph.
- **Authority:** `missions/release-0.1.0/SPEC.md`. Read §5.0 (R8, R13, R16, R27) and §5.4
  (Contracts).
- **Seed (reference only):** `incoming/handoff-v0.1.3/HAKF_SPEC.md` §4.1-§4.2 (untracked; read it,
  never copy it in, never commit it).
- **Push:** never.
- **Ledger:** register node `hakf_core_models` (parent `null`) with
  `python3 .agents/scripts/hyper_ledger.py ensure-node --from-spec missions/release-0.1.0/slices/02-core-models/SPEC.md --dimension Module`.

## 1. The Confidence Mandate

**Score: 9/10.** The schemas come from seed §4.1-§4.2 plus the contracts resolve added in mission
§5.4, so nothing is left to invent. Canon-enum membership (`node_family`, `dimensions`, `decay_rate`,
`trust_state`, `projection_scope`, `source_type`) is **not** checked here: these fields are `str`,
and slice 03's `TemplateRegistry` validates them against the loaded constitution. Canon is the
authority, not code.

## Mini-requirements

1. US-016a (R16): `hakf.core.ids` validates ids before any path is built:
   - `NODE_ID_RE = ^node:[a-z0-9][a-z0-9-]*(:[a-z0-9][a-z0-9-]*)+$`;
   - `EDGE_ID_RE = ^edge:[a-z0-9][a-z0-9-]*(:[a-z0-9][a-z0-9-]*)*$`.

   `slug(id)` replaces `:` with `__`, and `unslug` inverts it. Round-trips are exact, and two
   distinct valid ids never share a slug. `domain_of(node_id)` returns the first segment after
   `node:`.
2. R8: `version_ref(id, n) -> "<id>@v<n>"` and `parse_version_ref`. `node_file_name(id, n) ->
   "<slug>@v<n>.md"`. `n` is an int ≥ 1; anything else raises `ValueError`.
3. R16: `hakf.core.paths.resolve_inside(base, *parts) -> Path` resolves symlinks and raises
   `PathEscape` when the result is not inside `base`. It covers `..`, absolute parts and a symlink
   pointing out.
4. Models in `hakf.core.models` (Pydantic v2, `model_config = ConfigDict(extra="forbid")` unless
   stated otherwise):
   - **`Provenance`:** `source_id`, `source_type`, `source_hash`, `section_path`, `quote_snippet`,
     `snippet_hash`, `verified_by` | None, `verified_at` | None.
   - **`SelfCrossRelation`:** `relation`, `from_dimension`, `to_dimension`.
   - **`ContextProjection`:** `summary`, `canonical_terms` = [], `data_sources` = []. Extra fields
     are allowed.
   - **`KineticProjection`:** `owner_role`, `decision_authority`, `triggers` = [], `steps_ref` |
     None. Extra fields are allowed.
   - **`Node`:**
     - the seed §4.1 frontmatter, plus `version` ≥ 1, `supersedes_version` (int | None, and
       < `version`), `supersedes_dimension` (str | None; set iff `supersedes_version` is set), `valid_to` | None (≥ `valid_from`), `updated_at`;
     - `sections: dict[str, str]`, the Markdown body by H2 title;
     - its id is validated against `NODE_ID_RE`.
   - **`Endpoint`:** `node_id`, `dimension`, `role`.
   - **`Hyperedge`:** `id`, `relation`, `projection_scope`, `acl_scopes`, `endpoints` (≥ 2, distinct
     `node_id`s), `judge_verdicts` = [], `provenance` = [].
   - **`SourceEnvelope`:** `source_id`, `source_type`, `acl_scopes`, `path`, `text`, `sha256`,
     `fetched_at`.
   - **`GapFlag`:** the §5.4 flag fields. Serialized as one JSON line, it must be ≤ 16384 bytes,
     else `ValueError`.
   - **`FlagResolution`**, as in R1.
   - **`JudgeInvariants`:** four bools.
   - **`JudgeVerdict`:** `judge_id`, `model`, `verdict` ∈ {CONFIDENT_ACCEPT, ESCALATE_TO_HUMAN,
     REJECT}, `invariants`, `input_tokens`, `output_tokens`, `cost_usd`, `latency_ms`.
   - **`JudgeError`:** `judge_id`, `model`, `kind` ∈ {timeout, parse_failure, refusal, other},
     `detail`.
   - **`Citation`**, **`PacketItem`**, **`ContextPacket`**, **`PacketError`** and
     **`BundleManifest`**, as in mission §5.4.
5. Node file IO in `hakf.core.nodefile`:
   - `load_node(path) -> Node` parses `---` YAML frontmatter with `yaml.safe_load` and H2 sections
     (`## Title {#anchor}` → key `Title`).
   - `dump_node(node) -> str` is deterministic: keys sorted, a fixed section order (template order
     first, then alphabetical), `\n` line endings, and a trailing newline.
   - `load_node(dump_node(n)) == n` for every fixture node.
6. R27: `hakf.core.clock` has a `Clock` protocol (`now() -> datetime`, tz-aware UTC), `SystemClock`
   and `FixedClock(dt, step=timedelta(0))`. No module calls `datetime.now()` directly: grep
   `src/hakf` for `datetime.now(`, `datetime.utcnow(` and `time.time(`, and only `clock.py` may
   match.

## 3. Implementation Plan (Task List)

- [x] Task 1: `src/hakf/core/__init__.py`, `ids.py` (regexes, `slug`, `unslug`, `domain_of`,
  `version_ref`, `parse_version_ref`, `node_file_name`), plus tests in
  `tests/unit/test_ids_paths.py`. The tests cover `..`, `/`, `__`, uppercase, an empty segment, a
  trailing `:`, a 1-segment `node:x` (refused: no domain), and 1000 random valid ids for
  injectivity, seeded.
- [x] Task 2: `paths.py` (`resolve_inside`, `PathEscape`), with tests for `..`, an absolute path and
  a symlink escape (`tmp_path`).
- [x] Task 3: `clock.py`.
- [x] Task 4: `models.py`, every model from Mini-requirement 4, with field validators for the
  ordering rules (`supersedes_version < version`, `valid_to ≥ valid_from`, distinct endpoints, the
  16 KiB flag line).
- [x] Task 5: `nodefile.py`, plus a fixture node written from seed §4.1 as **synthetic text you
  write**: domain `chem`, public scope, with both projections. Test the round-trip and the
  deterministic dump (two dumps are byte-equal).
- [x] Task 6: `tests/unit/test_models.py`. Write one failing-validation test per rule in Mini-
  requirement 4.
- [x] Task 7: run the oracle, then `ensure-node`.

## 4. The Negative Space (Constraints)

- **DO NOT** hard-code Canon enum values (node families, dimensions, scopes, decay rates, trust
  states, source types) in models. Canon owns them (slice 03).
- **DO NOT** use `yaml.load`, `yaml.full_load` or `pickle`.
- **DO NOT** build a filesystem path from an id without passing the regex check and
  `resolve_inside`.
- **DO NOT** read the wall clock outside `clock.py`.

## Proof contract

- [x] `NODE_ID_RE` accepts `node:chem:reaction-screening-sop`. It refuses `node:x`,
  `node:../../canon`, `node:a/b`, `node:A:b`, `node:a__b:c` and `node:a::b`. `slug` and `unslug`
  round-trip, and 1000 seeded random ids give no slug collision.
- [x] `resolve_inside` raises `PathEscape` for `..`, for an absolute part, and for a symlink that
  leaves the base.
- [x] `node_file_name("node:chem:sop", 2) == "node__chem__sop@v2.md"`. Version 0 and `"1"` raise.
- [x] Each model's validation rule has a failing test. A 16385-byte flag line raises.
- [x] `load_node(dump_node(n)) == n`, and two dumps are byte-identical.
- [x] A grep test finds no wall-clock call outside `clock.py`.
- [x] The oracle exits 0.

## Source material

- `missions/release-0.1.0/SPEC.md`: §5.0 (R1, R8, R13, R16, R27) and §5.4.
- `incoming/handoff-v0.1.3/HAKF_SPEC.md` §4.1-§4.2 (reference only).

## Intent visual

N/A: a non-visual slice.

## Status

- compiled

## Dependencies

- Slice 01 (scaffold: package, gates, conftest socket guard).
