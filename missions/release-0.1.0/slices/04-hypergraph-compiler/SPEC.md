---
id: OPR.0.1.0.4
slice: 04-hypergraph-compiler
mission: release-0.1.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Compile node versions and authored edges into a byte-identical hypergraph.json with compiled self_cross and supersedes edges, HAKF's own incidence index and an opt-in [hnx] adapter."
depends_on: [OPR.0.1.0.2, OPR.0.1.0.3]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: hakf_compiler
parent: null
hacf_touches: [src/hakf/core/compiler.py, src/hakf/store/__init__.py, src/hakf/store/incidence.py, src/hakf/store/hnx.py, tests/unit/test_compiler.py, tests/unit/test_hnx.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, tests/unit], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: HypergraphCompiler, own incidence index and the optional [hnx] adapter

## Intent

Implement `HypergraphCompiler`. It compiles node versions (inline `self_cross_relations` and
`supersedes_version`) and authored multi-node edge files into one deterministic, byte-identical
`hypergraph.json`. HAKF's own dict-based `IncidenceIndex` answers the queries. An optional
`hakf[hnx]` adapter converts the compiled graph into a HyperNetX object, and the core never needs it.

Context the builder needs:
- **Authority:** mission `missions/release-0.1.0/SPEC.md`:
  - §2 Q5 (TJ: "Own index + optional extra");
  - §5.0 R8, R16, R27, R28;
  - D-7 and D-8;
  - US-004.
- **Ledger:** node `hakf_compiler` (depends on `hakf_core_models`, `hakf_canon`). Register it with
  `python3 .agents/scripts/hyper_ledger.py ensure-node --from-spec missions/release-0.1.0/slices/04-hypergraph-compiler/SPEC.md --dimension Module`.
- **Push:** never.

## 1. The Confidence Mandate

**Score: 9/10.** The output schema, the compiled-edge ids and the serialisation are fixed below.
HyperNetX is opt-in, and its single test uses `pytest.importorskip("hypernetx")`, so the core suite
never installs GPL `igraph` (TJ Q5).

## Mini-requirements

1. **`HypergraphCompiler(registry).compile(versions: list[Node], edges: list[Hyperedge]) -> dict`:**
   - `edges` are authored: each passes `registry.validate_edge(authored=True)`. Every endpoint
     `node_id` must exist as a logical id among the versions, else `DanglingEndpoint`.
   - **self_cross:** for each version `X@vN` and each `self_cross_relations` entry, emit
     `{id: "compiled:self_cross:<X>@v<N>:<relation>", relation, projection_scope: "self_cross", acl_scopes: <node's>, endpoints: [{node_ref: "X@vN", dimension: from_dimension, role: "from"}, {node_ref: "X@vN", dimension: to_dimension, role: "to"}]}`.
   - **supersedes (R8):** for each version with `supersedes_version = M`, emit
     `{id: "compiled:supersedes:<X>@v<N>", relation: "supersedes", projection_scope: "intra_<supersedes_dimension>", acl_scopes: <the newer version's>, endpoints: [{node_ref: "X@vM", dimension: d, role: "superseded"}, {node_ref: "X@vN", dimension: d, role: "superseding"}]}`.
     `X@vM` must exist, else `DanglingVersion`.
2. **Output:**
   `{schema: "hakf.hypergraph/v1", nodes: {"X@vN": {id, version, template_id, dimensions, acl_scopes, valid_from, valid_to}}, edges: [ ... sorted by id ], incidence: {logical_id: [edge ids sorted]}}`.
   Authored edges keep their own fields, with endpoints referring to logical ids.
3. **R27, serialisation:** `dumps_compiled(obj) = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"`.
   There are no timestamps other than node fields, and no set iteration without sorting. Two
   compiles of the same input are byte-identical, even with the input lists shuffled.
4. **D-8, `IncidenceIndex.from_compiled(obj)`:**
   - `edges_of(logical_id, scopes=None)` and `nodes_of(edge_id)`;
   - `neighbors(logical_id, scopes, relations=None, scopes_filter=None)`, where `scopes_filter`
     limits the `projection_scope`s;
   - when `scopes` is given, an edge is returned only if its `acl_scopes` intersect the scopes, or
     it is `public` (endpoint visibility is enforced by the store in slice 05).
5. **TJ Q5, `hakf.store.hnx.to_hypernetx(obj)`:** imports `hypernetx` lazily, else raises
   `MissingExtra("hnx")`. It builds `hypernetx.Hypergraph({edge_id: [endpoint refs]})`. Its module
   docstring carries the GPL notice. No core module imports it.

## 3. Implementation Plan (Task List)

- [ ] Task 1: `core/compiler.py`: `HypergraphCompiler`, `dumps_compiled`, errors.
- [ ] Task 2: `store/incidence.py`: `IncidenceIndex`.
- [ ] Task 3: `store/hnx.py`.
- [ ] Task 4: `tests/unit/test_compiler.py`:
  - byte-identity over 2 compiles, and over shuffled inputs;
  - one self_cross edge per relation;
  - one supersedes edge with scope `intra_kinetic` for a fixture `supersedes_dimension: kinetic`;
  - an authored `self_cross` scope / `supersedes` relation refused;
  - a dangling endpoint or version raises;
  - incidence queries with and without scopes.

  `tests/unit/test_hnx.py` uses `importorskip`. Plus a subprocess test: `import hakf.core.compiler,
  hakf.store.incidence` leaves `hypernetx` and `igraph` absent from `sys.modules`.
- [ ] Task 5: the oracle, then `ensure-node`.

## 4. The Negative Space (Constraints)

- **DO NOT** add `hypernetx` or `igraph` to core dependencies, or import them outside
  `store/hnx.py`.
- **DO NOT** serialise HyperNetX or pandas objects as the source of truth. `hypergraph.json` is it.
- **DO NOT** accept `self_cross` or `supersedes` from authored edge YAML.

## Proof contract

- [ ] Two compiles (and a shuffled-input compile) → identical sha256.
- [ ] A node with one `governs_execution` relation → exactly one `compiled:self_cross:…` edge.
- [ ] `X@v2` with `supersedes_version: 1` and `supersedes_dimension: kinetic` → one
  `compiled:supersedes:X@v2` edge, scope `intra_kinetic`, roles superseded and superseding.
- [ ] Authored `self_cross` or `supersedes` → refused. A dangling endpoint or version → raises.
- [ ] Importing the core leaves `hypernetx` and `igraph` unloaded (subprocess test).
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.1.0/SPEC.md`: §2 Q5, §5.0 R8, R16, R27, R28, D-7, D-8; US-004.
- Seed `HAKF_SPEC.md` §1.1, §4.2 (reference only).

## Intent visual

N/A: a non-visual slice.

## Status

- compiled

## Dependencies

- Slice 02 (models), slice 03 (`TemplateRegistry.validate_edge`).
