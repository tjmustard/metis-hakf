---
id: OPR.0.3.0.1
slice: 01-domain-key
mission: release-0.3.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Add an optional, validated domain to every connector source and carry it into the work-item meta only when set, so domain: chem yields node:chem ids while existing ids, chunk hashes and baselines stay byte-identical."
depends_on: []
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: hakf_connectors
parent: null
hacf_touches: [src/hakf/connectors/config.py, src/hakf/connectors/local_fs.py, src/hakf/curate/stage_a.py, src/hakf/core/models.py, tests/unit/test_connectors.py, tests/unit/test_stage_a.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Connector domain key

## Intent

Put an optional `domain` on every connector source and carry it into the work-item meta, so a
`local_fs` root with `domain: chem` yields `node:chem:…` ids while every existing instance keeps
`node:general:…` and every committed hash and baseline stays byte-identical.

Context the builder needs:
- **Authority:** mission `missions/release-0.3.0/SPEC.md` §5.1 D-308, D-309; US-301.
- **Ledger:** `hakf_connectors` (`src/hakf/connectors/config.py`, `src/hakf/curate/stage_a.py`) and
  `hakf_core_models` (`src/hakf/core/models.py`, `SourceEnvelope`).
- **Code facts** (at `22c3b71`): `RootConfig` (`connectors/config.py:12-25`, `extra="forbid"`) has no
  `domain`; Stage A builds the meta at `stage_a.py:46-51`; `synth.py:263` already reads
  `meta.get("domain") or DEFAULT_DOMAIN`. `SourceEnvelope` (`core/models.py:184`) is `_Strict`.
- The Slack and GitHub config entries get their `domain` in slices 5 and 6; this slice provides the
  validator they reuse.

## 1. The Confidence Mandate

**Score: 9/10.** A small, fully local change on read code paths. Held back: whether any golden or
baseline fixture serialises the work-item meta byte-for-byte (the builder checks; the rule is that no
committed hash or baseline changes, and a `domain: null` key must not appear in the meta when unset).

## Mini-requirements

1. `hakf.connectors.config.DOMAIN_RE = ^[a-z0-9][a-z0-9-]*$` and one reusable validator
   `validate_domain(value) -> str | None`. `RootConfig.domain: str | None = None`; a value that fails
   the regex fails config load naming the field (not the value's neighbours).
2. `SourceEnvelope` gains `domain: str | None = None`. `LocalFsConnector` sets it from its root.
3. Stage A adds `"domain": env.domain` to the meta **only when it is set**, so an unset domain leaves
   the meta, the payload bytes and every chunk hash exactly as at `22c3b71`.
4. Tests: `domain: chem` → a synthesised node id `node:chem:…`; no domain → `node:general:…`; an
   invalid domain (`Chem`, `-x`, `a b`, `a:b`) fails load; the golden slice and
   `benchmarks/baseline-v0.1.0.json`/`baseline-v0.2.0.json` are unchanged (`git diff --exit-code`).

## 3. Implementation Plan (Task List)

- [x] Task 1: failing tests for requirements 1-4 in `tests/unit/test_connectors.py` and
  `tests/unit/test_stage_a.py`.
- [x] Task 2: `DOMAIN_RE`, `validate_domain`, `RootConfig.domain`.
- [x] Task 3: `SourceEnvelope.domain`; `LocalFsConnector` sets it.
- [x] Task 4: Stage A meta (only when set). Run the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** change `DEFAULT_DOMAIN` or `synth.py`'s id grammar.
- **DO NOT** add a `domain` key to the meta when it is unset.
- **DO NOT** touch any frozen protocol (H6) or `tests/unit/protocols_v0.1.0.json`.
- **DO NOT** edit `benchmarks/**` or `config/triage.yaml`.

## Proof contract

- [ ] `domain: chem` yields `node:chem:…`; no domain yields `node:general:…` (tests).
- [ ] An invalid domain fails config load (test).
- [ ] `git diff --exit-code 22c3b71 -- benchmarks/ examples/` is clean, and the golden slice passes.
- [ ] The oracle (plain run, ruff) exits 0 with ≥ 616 passed.

## Source material

- `missions/release-0.3.0/SPEC.md` §5.1 D-308, D-309, US-301
- `src/hakf/connectors/config.py:12-25`, `src/hakf/curate/stage_a.py:39-64`,
  `src/hakf/curate/synth.py:263-266`, `src/hakf/core/models.py:184-193`

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- None. Slice 2 depends on it (both edit the Stage A meta); slices 5 and 6 reuse `validate_domain`.
