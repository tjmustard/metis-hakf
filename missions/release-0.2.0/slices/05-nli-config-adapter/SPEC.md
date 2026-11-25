---
id: OPR.0.2.0.5
slice: 05-nli-config-adapter
mission: release-0.2.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Move NLI temperature, label order and revision into a per-model config with defined legacy and merge rules, harden the cross-encoder adapter (token=False, local_files_only, no remote code), and make mock the CLI default scorer."
depends_on: [OPR.0.2.0.1]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: hakf_triage
parent: null
hacf_touches: [src/hakf/curate/nli.py, src/hakf/curate/triage.py, src/hakf/defaults.py, config/triage.yaml, src/hakf/cli.py, tests/unit/test_triage.py, tests/unit/test_nli_adapter.py, tests/unit/test_cli.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Per-model NLI configuration and a hardened, never-downloading cross-encoder adapter

## Intent

Make the NLI model a configured, per-model choice: temperature, label order, revision and
calibration record per model id. Harden `CrossEncoderNLIScorer` so it never reads the HF token,
never downloads and never runs remote code. Make `mock` the CLI default scorer (TJ, Q3 A).

Context the builder needs:
- **Authority:** mission `missions/release-0.2.0/SPEC.md` §5.0 R218, R219, R222, R225; §5.4
  `config/triage.yaml`; US-204, US-205, US-225 (config half). TJ Q2 A, Q3 A.
- **Ledger:** node `hakf_triage` (`curate/nli.py`, `curate/triage.py`, `defaults.py`,
  `config/triage.yaml`, `tests/unit/test_triage.py`). It also edits `src/hakf/cli.py`
  (`hakf_surface`).
- **Code facts (read at resolve):**
  - `load_triage_config` deep-copies `TRIAGE_DEFAULTS` and shallow-merges each top-level dict
    (`triage.py:58-78`).
  - `TriageConfig` has flat `temperature` and `label_order`.
  - `CrossEncoderNLIScorer(model_id, label_order)` calls `CrossEncoder(model_id or NLI_MODEL)` with
    no kwargs (`nli.py:84-104`).
  - The CLI `ScorerOpt` default is `"cross-encoder"` (`cli.py:310, 345`).
  - `hakf validate` loads `config/triage.yaml` when present (`cli.py:192`).

## 1. The Confidence Mandate

**Score: 9/10.** The config shape and merge rules are fully specified (R218). Every edit point was
read, and the adapter test uses a `sys.modules` stub. The point held back (R208) is that whether
sentence-transformers' `CrossEncoder.__init__` accepts all six kwargs is unverified offline. This
slice pins what HAKF *passes*, and the slice 9 preflight verifies it on TJ's machine. State that in
the report.

## Mini-requirements

1. **Defaults:** `TRIAGE_DEFAULTS` and `config/triage.yaml` take the §5.4 shape. The existing
   equality test (defaults == file) holds. `NLI_MODEL` stays the single model-id literal for the
   default selection. The `-large` id is added beside it in `defaults.py` as `NLI_MODEL_LARGE`.
2. **Merge rules (R218), applied to the *file's* parsed content before the merge:**
   - The file has `nli.models` → it **replaces** the default `models` mapping (no per-model merge).
   - The file has top-level `nli.temperature` and/or `nli.label_order` and no `nli.models` → they
     become the selected model's entry fields (the v0.1.0 shape still loads).
   - The file has both → raise `TriageConfigError` (a new `HakfError` subclass), naming the conflict.
   - `nli.model` names no entry in the resulting `models` → `TriageConfigError`.
   - Each rule has its own test.
3. **`TriageConfig`** keeps its flat `temperature` and `label_order` fields, resolved from the
   selected entry, so `StageBTriageEngine` is unchanged. It gains `model`, `device`,
   `local_files_only`, `batch_size`, `max_length` and `revision`. `load_triage_config` returns the
   resolved config. A second function `load_nli_models(path) -> dict` gives the full per-model
   mapping to the calibration slice.
4. **US-205, the adapter:**
   - The constructor is `CrossEncoderNLIScorer(model_id=None, label_order=None, *, config:
     TriageConfig | None = None)`. With `config` present, every value comes from it.
   - It calls `CrossEncoder(model_id, device=…, local_files_only=…, token=False,
     trust_remote_code=False, revision=…, max_length=…)`.
   - `score()` calls `predict(pairs, apply_softmax=False, batch_size=…)`.
   - It exposes `model_revision` = `getattr(getattr(self.model, "config", None) or
     getattr(getattr(self.model, "model", None), "config", None), "_commit_hash", None)`. That is
     an attribute read only, never a filesystem path.
   - A stub `sentence_transformers` module in `sys.modules` records the kwargs. The test asserts
     all six, the `predict` kwargs, and `model_revision` from a stub config.
   - `score()`'s signature is unchanged (H6).
5. **No-token / no-download grep test:** no `huggingface/token`, `HF_TOKEN`, `.cache/huggingface`,
   `hf_hub_download`, `snapshot_download` or `load_dataset` appears in `src/`.
6. **Stale comments:** the "unverified" `label_order` comments in `config/triage.yaml` and
   `defaults.py` are replaced with "native column order; the live calibration checks it (US-203)".
7. **CLI (TJ, Q3 A):** `--scorer` defaults to `mock` for `hakf triage` and `hakf curate`. The help
   text says `cross-encoder` is opt-in and needs `[triage]` and local weights. With
   `cross-encoder`, the CLI builds the adapter from `load_triage_config(root/config/triage.yaml)`.
8. **`hakf validate`:**
   - `TriageConfigError` → FAIL;
   - `calibrated.model_revision` set, differing from a set `revision` → WARN line, still valid
     (US-225).

## 3. Implementation Plan (Task List)

- [x] Task 1: the failing tests: the four merge rules, the adapter kwargs stub, the grep test, the
  CLI default, the validate FAIL and WARN.
- [x] Task 2: `defaults.py` and `config/triage.yaml` in the new shape (one commit, equality test
  green).
- [x] Task 3: `curate/triage.py`: `TriageConfigError`, merge rules, resolved `TriageConfig`,
  `load_nli_models`.
- [x] Task 4: `curate/nli.py`: the adapter.
- [x] Task 5: `cli.py`: the scorer default and wiring, and the validate checks.
- [x] Task 6: the oracle. Confirm that `tests/unit/test_protocols_frozen.py` passes.

## 4. The Negative Space (Constraints)

- **DO NOT** change `NLIScorer.score`, `StageBTriageEngine`'s routing or any threshold value.
- **DO NOT** import `sentence_transformers` at module import time. Keep the lazy import and
  `MissingExtra("triage")`.
- **DO NOT** pass `token=True`/a string, or `trust_remote_code=True`, or read any HF cache path.
- **DO NOT** install the `[triage]` extra for tests. Stubs only.
- **DO NOT** hard-code a model id outside `defaults.py` and `config/`.

## Proof contract

- [ ] The merge-rule tests (4 cases) pass, and a v0.1.0-shape file loads to the same
  `TriageConfig` as before.
- [ ] The stub test shows the six constructor kwargs, `apply_softmax=False` and `batch_size`.
- [ ] The grep test passes.
- [ ] `hakf triage --help` shows default `mock`.
- [ ] `hakf validate` fails on a both-shapes file and warns on a revision mismatch.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.2.0/SPEC.md` §5.0 R218, R219, R225; §5.4
- `src/hakf/curate/triage.py:44-78`, `src/hakf/curate/nli.py:84-104`, `src/hakf/defaults.py`,
  `config/triage.yaml`, `src/hakf/cli.py:52, 84-91, 162-196, 310, 345`

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 1.
- Slices 6, 8 and 9 depend on it (the per-model config and the adapter).
