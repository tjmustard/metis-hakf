---
id: OPR.0.1.0.5
slice: 05-snapshot-store
mission: release-0.1.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Implement GitMarkdownStore with staging bundles, immutable snapshots behind an atomic pointer swap under a single-writer lock, base-revision checks, ACL and as_of filtered reads, and a reusable store contract suite."
depends_on: [OPR.0.1.0.2, OPR.0.1.0.3, OPR.0.1.0.4]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: hakf_store
parent: null
hacf_touches: ["src/hakf/store/**", src/hakf/instance.py, "tests/contract/**", tests/unit/test_git_store.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, tests/unit, tests/contract], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: GitMarkdownStore: staging, immutable snapshots, ACL and the store contract suite

## Intent

Implement `GitMarkdownStore`, the v0.1.0 `HypergraphStore`:
- curator staging bundles;
- immutable revision snapshots published by an atomic pointer swap under a single-writer lock;
- the `base_revision` check, fsync durability, retention and the revision+Canon ETag;
- ACL-filtered, `as_of`-valid reads;
- a store contract suite that later stores must pass.

Context the builder needs:
- **Authority:** mission `missions/release-0.1.0/SPEC.md`: §5.0 R5, R8, R9, R12, R13, RM (RT-M04);
  §5.4 "Snapshot", "Bundle".
- **Readers:** a reader **never** reads anything but the snapshot named by
  `graph/.compiled/revision.json`. There is no mutable working tree of nodes.
- **Ledger:** node `hakf_store` (parent `null`, depends on `hakf_core_models`, `hakf_canon` and
  `hakf_compiler`). Register it with
  `python3 .agents/scripts/hyper_ledger.py ensure-node --from-spec missions/release-0.1.0/slices/05-snapshot-store/SPEC.md --dimension Module`.
- **Push:** never.

## 1. The Confidence Mandate

**Score: 9/10.** The RT-09 contract is fully specified (mission §5.4). The one platform caveat is
that `fcntl.flock` and directory fsync are POSIX-only. v0.1.0 targets Linux and macOS: on Windows
the store raises `UnsupportedPlatform` at construction, and that is documented. Policy (who may
approve; HOTL) is **not** here. It lives in slice 10, which calls `promote` after its checks.

## Mini-requirements

1. **ABCs in `hakf.store.base`:**
   - `HypergraphStore`, with these methods:
     - `current() -> SnapshotRef(revision, etag, path)`;
     - `read(effective_scopes, as_of=None) -> SnapshotView`;
     - `stage_bundle(manifest, nodes, edges, patches) -> bundle_id`;
     - `promote(bundle_id, *, ledger_update: Callable[[dict], dict] | None, fault: Callable[[str], None] | None = None) -> int`;
     - `list_bundles()`.
   - `VectorIndex(Embedder)`: an interface only. Slice 07 implements it.
2. **Snapshot layout, exactly as mission §5.4.** Revision 0 is created by `GitMarkdownStore.init(root)`.
   It is an empty snapshot with a `revision.json` that names it.
3. **`promote`** runs these steps in order, all under `flock(LOCK_EX)` on `graph/.lock`:
   1. Check `manifest.base_revision == current.revision`, else raise `RevisionConflict`.
   2. Copy the current snapshot into `graph/.snapshots/.tmp-<rev>/` and overlay the bundle's
      new version files.
   3. Apply the bundle's `patches`. Each must be exactly `{ref: "<id>@v<N>", valid_to: <ts>}`, and
      any other key raises `IllegalPatch`.
   4. Compile `hypergraph.json` with slice 04's `HypergraphCompiler`.
   5. Copy and apply `ledger_update(trust_ledger)`.
   6. Write `manifest.json` (with the Canon sha256 from slice 03).
   7. fsync every file, the tmp dir and `.snapshots/`.
   8. Rename the tmp dir to `<rev>`.
   9. Write `revision.json.tmp`, fsync it, `os.replace` it to `revision.json`, and fsync
      `.compiled/`.
   10. Apply retention.

   `fault(point)` is called at each named point (`after_copy`, `after_compile`, `before_rename`,
   `before_swap`, `after_swap`) for crash-injection tests.
4. **Immutability:** a version file in a new snapshot is byte-identical to its previous copy, unless
   a patch set `valid_to`. Then exactly one frontmatter field differs. A new version whose file
   name already exists raises `VersionExists`.
5. **Reads (R5, R8):**
   - A node version is served iff `valid_from <= as_of < (valid_to or ∞)` (default `as_of` =
     `clock.now()`) **and** `set(acl_scopes) & effective_scopes` is non-empty, or `"public"` is in
     `acl_scopes`.
   - An edge is served iff the edge is visible and every endpoint resolves to a visible, valid node
     version.
   - Filtering happens **before** anything is returned. `SnapshotView` exposes only filtered
     collections.
6. **ETag:** `sha256(f"{revision}:{canon_sha256}").hexdigest()[:16]`.
7. **Retention:** keep the newest `retain_snapshots` (from `config/store.yaml`, default 3, a value
   below 2 is refused). Never delete the current or the previous snapshot. Leftover `.tmp-*` dirs
   are removed on the next `promote`.
8. **RT-M04, contract suite:** `tests/contract/store_contract.py` defines a parametrised pytest
   suite over a `store_factory` fixture. It covers staging invisibility, revision bump, ETag change,
   ACL (nodes and edges), `as_of`, supersession patch immutability, crash safety at each fault
   point, `RevisionConflict` on a stale base, and two concurrent `promote` processes where exactly
   one wins. `tests/unit/test_git_store.py` runs it for `GitMarkdownStore`.

## 3. Implementation Plan (Task List)

- [ ] Task 1: `src/hakf/store/__init__.py`, `base.py` (ABCs, `SnapshotRef`, `SnapshotView`, errors).
- [ ] Task 2: `git_markdown.py`: `init`, `current`, `read` (load the snapshot nodes with
  `nodefile.load_node`, filter by scope and `as_of`, filter edges by visibility).
- [ ] Task 3: `stage_bundle` writes `graph/.staging/<bundle_id>/` (`bundle_id` = `b-<ts>-<6 hex>`
  from the injected clock and a seeded/uuid4 suffix) using `resolve_inside`.
- [ ] Task 4: `promote` with the steps in Mini-requirement 3, including the `fault` hook and the
  `fsync` helpers (`os.fsync` on files; `os.open(dir, O_RDONLY)` + fsync for dirs).
- [ ] Task 5: retention and `config/store.yaml` loading.
- [ ] Task 6: the contract suite. Crash tests run `promote` in a subprocess whose `fault` calls
  `os._exit(1)` at the named point, then assert that the old revision is fully readable. The
  concurrency test uses 2 `multiprocessing` processes promoting bundles staged on the same base,
  and asserts one `RevisionConflict`.
- [ ] Task 7: the oracle, then `ensure-node`.

## 4. The Negative Space (Constraints)

- **DO NOT** let any read path touch `graph/.staging/` or a `.tmp-*` dir.
- **DO NOT** rewrite a version file except through a `valid_to` patch in the new snapshot. Never
  edit an existing snapshot dir.
- **DO NOT** decide here who may promote. Accept a `promote` call, and leave the actor policy to
  slice 10.
- **DO NOT** import OpenRig or HACF, or shell out to `git` (Git commits are the operator's choice).

## Proof contract

- [ ] While a bundle is staged, `read()` returns revision N content. After `promote` it returns
  N+1, and the ETag changed exactly once.
- [ ] Crash at each of the 5 fault points → revision N is still fully readable and the next
  `promote` succeeds.
- [ ] Two concurrent promotes on the same base → one succeeds and one raises `RevisionConflict`.
  A stale-base bundle raises `RevisionConflict`.
- [ ] A `valid_to` patch changes exactly one field of `X@v1` in the new snapshot. The old snapshot's
  file is byte-identical. Any other patch key raises `IllegalPatch`.
- [ ] A `restricted:leadership` node, and an edge touching it, are absent for scopes `{"public"}`
  and present for `{"restricted:leadership"}`. An `as_of` before `valid_from` hides the node.
- [ ] Retention keeps 3 snapshots and refuses `retain_snapshots: 1`.
- [ ] `tests/contract/store_contract.py` exists and runs parametrised over a factory.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.1.0/SPEC.md`: §5.0 R5, R8, R9, R12, RM; §5.4.
- Red-team report RT-09 and RT-M04: `~/.hacf/metis-hakf-hacf/drafts/release-0.1.0/RedTeam_Report.md` (a copy; the original is archived and off-limits).
- Seed `HAKF_SPEC.md` §2 (CQRS), §6 (reference only).

## Intent visual

N/A: a non-visual slice.

## Status

- compiled

## Dependencies

- Slice 02 (models, ids, paths, clock), slice 03 (Canon hash), slice 04 (`HypergraphCompiler`).
