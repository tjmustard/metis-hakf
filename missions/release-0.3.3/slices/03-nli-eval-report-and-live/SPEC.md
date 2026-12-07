---
id: OPR.0.3.3.3
slice: 03-nli-eval-report-and-live
mission: release-0.3.3
status: done
stage: wip
verified: "2026-12-04 against scaffold (hyper_scope slice create)"
created: "2026-12-04"
intent: "Assemble one measure-mode NLIEvalReport per run with every nli leaf, n, misses, interval and would_pass under the null rules, write it and its Markdown inside the candidate-output guard with a second secret scan, and give TJ a live_offline test with explicit model ids, one model per process and a fail-before-load preflight, plus a README runbook he can run unedited."
depends_on: [OPR.0.3.3.2]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: audited
node_id: hakf_evals
parent: null
hacf_touches: [evals/nli_eval.py, tests/unit/test_nli_eval_report.py, tests/live/test_nli_eval_live.py, tests/live/conftest.py, tests/unit/test_readme.py, README.md, missions/release-0.3.3/NOTES.md]
hacf_oracle: [[nice, "-n", "10", env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: The report, the live test and the R1 runbook

## Intent

Assemble one measure-mode `NLIEvalReport` per run with every `nli` leaf, its bound, n, misses, interval and
`would_pass` under the null rules, write it and its Markdown view inside the candidate-output guard with a
second secret scan, and give TJ a `live_offline` test with explicit model ids, one model per process and a
fail-before-load preflight, plus a README runbook he can run unedited.

Context the builder needs:
- **Authority:** mission §5.0 R33-01, R33-02, R33-06, R33-07, R33-09, R33-10, R33-11, R33-13, R33-15,
  R33-18, R33-21; §3 R1 (the runbook text); §5.1 "Order inside one live run"; US-3301, US-3304 (report part),
  US-3306 (leaf), US-3307..US-3311, US-3313..US-3319.
- **Ledger:** `hakf_evals` (edits `evals/nli_eval.py`, adds `tests/unit/test_nli_eval_report.py`);
  `hakf_scaffold` (adds `tests/live/test_nli_eval_live.py`, edits `tests/live/conftest.py` and `README.md`;
  R33-21).
- **Tier A budget:** ≤ 0.3 s for `tests/unit/test_nli_eval_report.py` plus the live module's collection
  (R33-12); the live test is collected and skipped.
- **Test command:** `nice -n 10 env UV_OFFLINE=1 uv run --frozen pytest -q tests/unit/test_nli_eval_report.py
  tests/live/test_nli_eval_live.py tests/unit/test_readme.py`.

## 1. The Confidence Mandate

**Score: 9/10.** `write_report`, `scan_for_secrets`, `write_json`, `inside_repo`, the live fixtures and the
`live_offline` skip rule are read (`evals/reports.py`, `src/hakf/live/outputs.py`, `tests/live/conftest.py`,
`tests/conftest.py`); the host-queue flags come from `hacf-host.py job run --help`. Held back one point: the
README runbook's large-model `--ram-mb` is an estimate until R1 records a peak (stated in the README).

## Mini-requirements

1. **Leaves (R33-09).** `leaf_status(value, leaf)` → `would_pass`: bound null → `None`; value null with a
   bound → `False`; else the comparison (`min`: value ≥ min; `max`: value ≤ max). `gate_status(leaves)`:
   `measure` when every leaf is `measure`; otherwise `fail` if any `enforce` leaf's `would_pass` is not `True`,
   else `pass`. Tier A pins every combination (value null/non-null × bound null/non-null × measure/enforce).
   Leaves are read with `evals.thresholds.load_thresholds(config/evals.yaml).nli`.
2. **Leaf values (D-7, R33-01, R33-08).** `contradiction_recall`, `contradiction_precision`, `skip_precision`,
   `skip_yield` from chemistry sentence form; `mut_num_recall` from slice 02; `ece` the gated dev eval-half
   value; `cpu_p95_ms_batch16` the `node16` p95. Each leaf carries `value, bound, status, would_pass, n,
   misses, ci95` (null n/misses/ci95 for `ece` and latency).
3. **`build_report` (D-9, R33-11, R33-18).** One model per report: `metrics` as mission §5.3, with `model`,
   `gating` (`model == nli.model`), `premise_form` (sentence vs node for recall and yield, with deltas),
   `per_dataset`, `calibration`, `mutations`, `latency`, `per_call_check` and `run` (`run_id`, git sha,
   configured `revision`, `model_revision` as loaded, dev names, sha256s and row counts, `n_conflicts`,
   `excluded_multi_claim`, `peak_rss_mib_process`, `uv_offline` = `os.environ.get("UV_OFFLINE") == "1"`,
   the stated limits). `thresholds` holds the `nli` leaves as read. No schema change.
4. **Markdown (R33-11).** `report_markdown(report)`: a header that states what the numbers measure (mission §1
   "What the numbers are and are not") and that at these n each gate is a miss-count gate; then, in this fixed
   order, the leaf table, the premise-form table with "Which form gates in v0.3.4 is TJ's choice at R2", the
   per-dataset tables, calibration, mutations with the US-3316 statement, latency (both shapes), the per-call
   check and the run facts. `write_nli_report(report, run_id)` calls `write_report(report, "v0.3.3", run_id)`,
   writes `nli_report.md` into the returned file's directory, then runs `scan_for_secrets(run_dir,
   os.environ)` again; a hit deletes both files and raises `ValueError` naming only the file names.
5. **No dev text (US-3309, R33-10).** A Tier A test builds a report from a fixture dev set of unique marker
   strings (through the real `run_nli_eval` path with a table scorer), writes it with `base=tmp_path`, and
   finds no marker in any file under the run directory.
6. **Preflight (D-11, R33-13, US-3319).** `preflight(dev_paths, models, chem_pairs, gold_nodes)` before any
   load: the set of supplied dev sha256s equals `set(calibrated.dev_sha256s)` for every configured model (each
   difference named by file name and short sha); every `premise_node_id` resolves; then
   `check_cross_encoder() == []`.
7. **The live test.** `tests/live/test_nli_eval_live.py`, `pytestmark = pytest.mark.live_offline`;
   `MODEL_IDS = {"base": "dleemiller/ModernCE-base-nli", "large": "dleemiller/ModernCE-large-nli"}`;
   `@pytest.mark.parametrize("short", list(MODEL_IDS))` on `test_nli_eval`. Body, in the mission §5.1 order:
   preflight; a module-level `_LOADED` guard that fails `one_model_per_process` if a model was already loaded;
   `CrossEncoderNLIScorer(config=model_config(id, path))` (imported inside); `assert scorer.model_id == id`
   via `pytest.fail` on mismatch; then `run_nli_eval`, `build_report`, `write_nli_report`. Every named failure
   is `pytest.fail("<reason>", pytrace=False)`; the test prints only aggregates and the report path. It uses a
   new `run_dir_v033` fixture (`tests/live/conftest.py`: a `CANDIDATES_V033` constant and a session fixture that
   writes `run.json` with the git sha at session end and scans it, like `run_dir`); `run_dir` and `CANDIDATES`
   stay as they are. A Tier A test (in `test_nli_eval_report.py`) asserts `set(MODEL_IDS.values()) ==
   set(load_nli_models(config/triage.yaml))` and that the live module imports no `torch`,
   `sentence_transformers` or `resource` at top level.
8. **README runbook (R33-02).** A new subsection after T4, "R1 (v0.3.3): the Tier B NLI eval", holding the
   mission §3 R1 block **character for character**, then: what exit 75 means (not run; run the line again);
   that `--ram-mb` is an admission figure, not a cap, that admission is `max(6144, ram_mb + 2048)` MB, that the
   base figure gives exactly the floor and the large figure is an estimate until the first run's
   `peak_rss_mib_process`; that `&&` enqueues the large job only after base exits 0; that no one raises
   `HACF_HEAVY_WAIT_S`; that R1 does not overlap a slice audit's `time_gate`; where the reports land. A test in
   `tests/unit/test_readme.py` pins `UV_OFFLINE=1`, `--frozen`, `--extra triage`, the `HAKF_NLI_DEV` guard line, both node ids, `--ram-mb
   4096`, `--ram-mb 8192`, `--wait-s 7200` and the `&&`.
9. **Out of reach of this slice:** running the live test (TJ, R1).

## 3. Implementation Plan (Task List)

- [x] Task 1: record `time_offline` before; `leaf_status`, `gate_status` and the combination tests (req 1).
- [x] Task 2: `build_report` and leaf values (reqs 2-3).
- [x] Task 3: Markdown, `write_nli_report`, the re-scan with a planted env secret in `tmp_path` (req 4).
- [x] Task 4: the US-3309 marker test (req 5); preflight with a subset, a superset and an unknown node (req 6).
- [x] Task 5: `run_dir_v033`, the live test, the `MODEL_IDS` and import tests (req 7).
- [x] Task 6: the README section and its pins (req 8).
- [x] Task 7: three runs of the test command, median against ≤ 0.3 s in NOTES; `time_offline` after; the oracle;
      `uv run --frozen pytest -q tests/live/test_nli_eval_live.py` shows 2 skipped without `HAKF_LIVE`.

## 4. The Negative Space (Constraints)

- **DO NOT** change `evals/schemas.py`, `evals/reports.py`, `evals/thresholds.py`, `config/`, `src/` or the
  existing `run_dir`/`CANDIDATES` fixtures.
- **DO NOT** write under `tests/candidate_outputs/` from Tier A (use `base=tmp_path`); **DO NOT** run the
  live test or promote anything.
- **DO NOT** assert on structures that hold dev text in the live test; **DO NOT** print dev text.
- **DO NOT** let one process load two models.
- **DO NOT** put `HACF_HEAVY_WAIT_S` in the README or any script.
- **DO NOT** add a pytest marker.

## Proof contract

- [ ] Every leaf/status combination gives the R33-09 result.
- [ ] A Tier A report holds all seven `nli` leaves with value, bound, status, `would_pass`, n, misses and ci95,
      plus the premise-form table, and `gate_status: measure`.
- [ ] The Markdown is in the same run directory and a planted secret removes both files.
- [ ] No marker string appears in any file of the run directory.
- [ ] The preflight names a dev-sha subset and an unknown node before any load.
- [ ] The live module collects; both cases skip without `HAKF_LIVE`; `MODEL_IDS` equals the configured models.
- [ ] The README R1 block equals mission §3 R1 and its pins pass.
- [ ] NOTES: median ≤ 0.3 s; `time_offline` before and after; the oracle exits 0;
      the R33-24 own-commit check holds with `P` = `src/ config/ evals/schemas.py evals/reports.py
      evals/thresholds.py uv.lock` (a plain `git diff <base>` also shows what forward merges brought).

## Source material

- `missions/release-0.3.3/SPEC.md` §1, §3 R1, §5.0, §5.1, §5.3
- `evals/reports.py`, `evals/schemas.py` (`NLIEvalReport`, `GateStatus`), `evals/thresholds.py`,
  `src/hakf/live/outputs.py`, `src/hakf/live/preflight.py`, `tests/live/conftest.py`, `tests/conftest.py`,
  `tests/live/test_calibration_live.py` (pattern), `README.md` T3/T4, `tests/unit/test_readme.py`,
  `~/.openrig/specs/metis-hakf-hacf/bin/hacf-host.py job run --help`

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 02 (`OPR.0.3.3.2`), and through it slice 01.
