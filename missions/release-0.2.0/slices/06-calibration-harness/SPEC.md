---
id: OPR.0.2.0.6
slice: 06-calibration-harness
mission: release-0.2.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Add hakf calibrate nli: a numpy-only temperature fit and ECE over the MNLI and SNLI dev files with a six-permutation label-order check, writing a report and a proposed config patch but never writing config."
depends_on: [OPR.0.2.0.5]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: compiled
node_id: hakf_triage
parent: null
hacf_touches: [src/hakf/calibrate.py, src/hakf/cli.py, tests/unit/test_calibrate.py, tests/unit/test_cli.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: `hakf calibrate nli`: a numpy temperature fit, ECE, a label-order check and a proposed patch

## Intent

Give TJ a calibration harness that fits one temperature T\* per NLI model on the public dev sets
(TJ, Q1 B: MNLI `dev_mismatched` plus SNLI `dev`). It reports reliability (ECE) pooled and per set,
catches a wrong `label_order`, and **proposes** a config patch without ever writing config. Every
test is offline, with synthetic logits.

Context the builder needs:
- **Authority:** mission `missions/release-0.2.0/SPEC.md` §5.0 R220, R223, R219; §5.1 D-202, D-203;
  §5.4 "Calibration report"; US-201, US-202, US-203, US-225 (report half).
- **Ledger:** node `hakf_triage`.
  - New: `src/hakf/calibrate.py`, `tests/unit/test_calibrate.py`.
  - Also edited: `src/hakf/cli.py` (`hakf_surface`), for the `calibrate` sub-app.
- **Inputs from slice 5:**
  - `load_nli_models(path)` (per-model `temperature`, `label_order`, `revision`);
  - the hardened `CrossEncoderNLIScorer` (`model_revision` attribute);
  - `pair_key` (`curate/nli.py`) for the split and dedupe hash.
- **Dev file format (NYU JSONL):** one object per line with `sentence1` (premise), `sentence2`
  (hypothesis) and `gold_label` ∈ {`entailment`, `neutral`, `contradiction`, `-`}. `-` rows are
  skipped. Other fields are ignored.

## 1. The Confidence Mandate

**Score: 9/10.** The algorithms are textbook and fully specified: golden-section search on log T,
NLL, 15-bin ECE, a 6-permutation accuracy check. They are numpy-only and tested on synthetic data
with a fixed seed. The point held back is statistical. "T\* within 0.1 of 2.0" depends on the
synthetic generator's spread. If n=5000, seed 0, logit std 3 does not hold the bound, raise n (not
the tolerance) and say so in the report.

## Mini-requirements

1. **Pure functions** in `src/hakf/calibrate.py`, all numpy-only (no scipy):
   - `nll(logits, labels, T)`;
   - `fit_temperature(logits, labels, lo=0.05, hi=20.0, tol=1e-4) -> float`: golden-section search
     over `log T`;
   - `ece(probs, labels, n_bins=15) -> tuple[float, list[dict]]`: equal-width bins on max
     probability, each bin `{lo, hi, count, conf, acc}`;
   - `split_half(premise, hypothesis) -> int`: `int(pair_key(p, h), 16) % 2`, where 0 = fit and
     1 = eval;
   - `read_dev(path) -> DevSet`: rows, `sha256` of the file bytes, and the skipped count.
2. **Dedupe across files** by `pair_key`: equal gold keeps the first occurrence; conflicting gold drops
   every copy and counts `n_conflicts`.
3. **`run_calibration(dev_paths, scorer, model_id, label_order, *, clock, model_revision=None) ->
   dict`.**
   - `scorer.score(pairs)` must return the model's **native** columns. The CLI builds the adapter
     with `label_order=LABELS` (the identity), so no reordering happens.
   - It evaluates accuracy for all 6 permutations mapping native columns to `LABELS`, and records
     `permutations: [{order, accuracy}]`.
   - **US-203:** `label_order_suspect` is true when the configured order's eval accuracy is below
     the best permutation's by ≥ 0.05. When suspect: `t_star_valid: false`, no `proposed_patch`, and
     the CLI exits 3.
   - It fits T\* on the pooled fit half under the configured order and reports on the eval half:
     pooled and `per_dev` (`{name, dev_sha256, n_eval, accuracy, ece_before, ece_after}`).
   - It returns the §5.4 record. `proposed_patch` is a YAML string for
     `nli.models.<id>.{temperature, calibrated: {dev_sha256s, ece, n, model_revision, fitted_at}}`,
     with `fitted_at` from the injected clock.
4. **CLI:** `hakf calibrate nli --dev <file> [--dev <file> …] --model <id> --out <dir> [--root .]`.
   - It reads `label_order` and `revision` from `<root>/config/triage.yaml` via `load_nli_models`.
     An unknown model gives exit 2.
   - It builds the scorer through one factory, `_calibration_scorer(model_id, cfg)`, so tests can
     monkeypatch it.
   - It writes `<out>/report.json` (sorted keys) and `<out>/report.md` (a summary table, a
     per-dev table, the reliability bins and the proposed patch in a fenced block).
   - Exit 2: missing or unreadable dev file, or zero usable rows.
5. **US-202:** a test hashes `config/triage.yaml` (and the instance's) before and after a CLI run
   and asserts they are identical. `calibrate.py` contains no file write outside `--out`.
6. **Offline tests** (`tests/unit/test_calibrate.py`), with synthetic native logits and n=5000,
   seed 0:
   - **US-201:** labels drawn from `softmax(z / 2.0)`: T\* within 0.1 of 2.0, and
     `ece_after < ece_before`.
   - A permuted-column fixture → suspect, exit 3, no patch.
   - A conflicting-gold duplicate → `n_conflicts == 1` and the copies dropped.
   - The `-` rows are skipped.
   - The split is deterministic: the same file gives the same halves.
   - Two dev files give a pooled record plus a `per_dev` entry per file.
   - The CLI runs end to end through a fake scorer factory.

## 3. Implementation Plan (Task List)

- [ ] Task 1: the pure functions and their tests (fit, ECE, split, read, dedupe).
- [ ] Task 2: `run_calibration` with the permutation check and the record builder.
- [ ] Task 3: the CLI sub-app `calibrate` with command `nli`, the scorer factory, and the report writers.
- [ ] Task 4: the CLI tests (exit codes 0, 2 and 3; config untouched).
- [ ] Task 5: the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** write `config/` or any file outside `--out`.
- **DO NOT** import scipy, sklearn, `datasets` or `pyarrow`. numpy only.
- **DO NOT** commit any dev-set text. Test data is generated in the test.
- **DO NOT** load real weights or touch the network in any test.
- **DO NOT** emit a `proposed_patch` when `label_order_suspect` is true.

## Proof contract

- [ ] T\* recovery within 0.1 on the seeded synthetic set (n recorded), with ECE dropping.
- [ ] The suspect path gives exit 3 and no patch. Bad input gives exit 2.
- [ ] The config files are byte-identical after a CLI run.
- [ ] Pooled and `per_dev` figures are present for two dev files, and `n_conflicts` is counted.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.2.0/SPEC.md` §5.0 R219, R220, R223; §5.1 D-202, D-203; §5.4
- `src/hakf/curate/nli.py` (`pair_key`, `LABELS`, adapter), `src/hakf/curate/triage.py`
  (`softmax`, `load_nli_models`)

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 5 (`load_nli_models`, the adapter's native-order mode and `model_revision`).
- Slice 9 depends on it (the live calibration test calls `run_calibration`).
