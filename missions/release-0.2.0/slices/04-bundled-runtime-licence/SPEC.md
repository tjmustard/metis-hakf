---
id: OPR.0.2.0.4
slice: 04-bundled-runtime-licence
mission: release-0.2.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Record the GPL/LGPL-family runtime libraries each locked numpy/scipy wheel declares as bundled_runtime notes on its allowlist entry (or pending when not inspectable offline), pinned exactly by a licence test."
depends_on: [OPR.0.2.0.1]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: hakf_scaffold
parent: null
hacf_touches: [licenses/allowlist.toml, tests/unit/test_licences.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Bundled-runtime licence notes on numpy/scipy, pinned per locked version (TJ, Q4 A)

## Intent

Record TJ's Q4 A acceptance ("accept libgfortran/libquadmath as named bundled-runtime notes, pinned
by a test") truthfully, per locked wheel version. The test pins the set, so a new bundled
GPL/LGPL-family runtime fails closed.

Context the builder needs:
- **Authority:** mission `missions/release-0.2.0/SPEC.md` §5.0 R213, US-220. TJ Q4 A (binding).
- **Ledger:** node `hakf_scaffold` (`licenses/**`, `tests/unit/test_licences.py`).
- **Locked versions:** numpy `2.2.6`, `2.4.6`, `2.5.5`; scipy `1.15.3`, `1.17.1`, `1.18.1`.
- **Facts verified at resolve,** by grepping the wheel `*.dist-info` licence files in the uv archive
  cache (`~/.cache/uv/archive-v0/*/numpy-*.dist-info`, `…/scipy-*.dist-info`):
  - numpy 2.2.6 and 2.4.6 name both libgfortran (GCC Runtime Library Exception) and libquadmath
    (LGPL);
  - numpy 2.5.5 names libgfortran only;
  - scipy 1.18.1 names both;
  - scipy 1.15.3 and 1.17.1 are **not** in that cache.
- **The installed numpy 2.5.5** ships only `libscipy_openblas64_*.so`, statically carrying the
  runtime. So the pin is the wheel's *declared notices*, not a `.so` listing (RT-213).

## 1. The Confidence Mandate

**Score: 9/10.** The data for four of the six versions was verified at resolve, and the allowlist
format is a plain TOML array per `[[package]]`. The point held back is scipy 1.15.3/1.17.1. Their
allowlist evidence says `file:<wheel>/…LICENSE.txt`, so some cache held them at v0.1.0. The builder
searches offline (`find ~/.cache/uv -path '*scipy-1.1[57]*' -name 'LICENSE*'`). If they are absent,
they are marked pending, as R213 says. Never download them.

## Mini-requirements

1. **The accepted set**, a constant in `tests/unit/test_licences.py`:
   `ACCEPTED_BUNDLED_RUNTIME = {"libgfortran (GPL-3.0-or-later WITH GCC-exception-3.1)",
   "libquadmath (LGPL-2.1-or-later)"}`.
2. Each numpy and scipy `[[package]]` entry in `licenses/allowlist.toml` gets exactly one of:
   - `bundled_runtime = [...]` (a sorted subset of the accepted set, as declared by that version's
     manylinux x86_64 wheel licence file) plus `bundled_runtime_evidence = "file:<path in the
     wheel's dist-info>"`;
   - `bundled_runtime_pending = true` plus a comment saying the wheel was not inspectable offline
     (TJ review, Q5 B).
3. **The pinned table** (the test's `EXPECTED_BUNDLED_RUNTIME`, keyed by `(name, version)`), filled
   from what the builder verifies. The resolve-verified values are:
   - numpy 2.2.6 and 2.4.6 → both libraries;
   - numpy 2.5.5 → libgfortran only;
   - scipy 1.18.1 → both libraries;
   - scipy 1.15.3 and 1.17.1 → as found, else `pending`.
4. **US-220:** `test_bundled_runtime_notes_are_pinned` asserts:
   - (a) every locked numpy/scipy version has exactly one of the two fields;
   - (b) every `bundled_runtime` value is in the accepted set;
   - (c) the entries equal the pinned table exactly;
   - (d) no package other than numpy/scipy carries either field.
5. The existing licence tests still pass, with 0 forbidden or unknown. The `spdx` fields are
   unchanged, because the bundled notes do not alter the packages' own licences.

## 3. Implementation Plan (Task List)

- [x] Task 1: verify each locked version's licence file offline. Record the path and the matched
  lines (`grep -n -iE 'libgfortran|libquadmath'`) in the slice report.
- [x] Task 2: edit the six allowlist entries.
- [x] Task 3: add the constants and the test. Run it against a deliberately wrong copy of the table
  (in memory) to show that it fails.
- [x] Task 4: the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** download any wheel or use the network. Offline cache inspection only.
- **DO NOT** change `uv.lock`, `[policy]`, any `spdx` value or any `reviewed_by`.
- **DO NOT** record a library the wheel's licence file does not name. In particular, do not write
  libquadmath on numpy 2.5.5.
- **DO NOT** pin macOS wheel contents (libgcc_s). That is a recorded limit (R213).

## Proof contract

- [ ] All six entries carry exactly one field, and the report shows each version's evidence lines.
- [ ] `test_bundled_runtime_notes_are_pinned` passes, and fails against a perturbed table.
- [ ] The licence suite reports 0 forbidden or unknown.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.2.0/SPEC.md` §5.0 R213
- `licenses/allowlist.toml` (numpy and scipy entries), `tests/unit/test_licences.py`
- RedTeam RT-213: `~/.hacf/metis-hakf-hacf/drafts/release-0.2.0/RedTeam_Report.md`

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 1. It is otherwise independent (licence data only).
