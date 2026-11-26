---
id: OPR.0.3.2.1
slice: 01-test-hygiene
mission: release-0.3.2
status: active
stage: wip
verified: "2026-11-26 against scaffold (hyper_scope slice create)"
created: "2026-11-26"
intent: "Root-cause and bound the test_surface SIGTERM flake, bound the scanner ReDoS test on CPU time instead of wall time, and stop test_context_packets pinning the operator-editable config/packet.yaml to PacketConfig(), changing test files only and keeping every assertion meaningful."
depends_on: []
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: hakf_surface
parent: null
hacf_touches: [tests/unit/test_surface.py, tests/unit/test_context_packets.py, tests/unit/test_scanner.py, missions/release-0.3.2/NOTES.md]
hacf_oracle: [[nice, "-n", "10", env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Test hygiene (SIGTERM flake, packet config pin)

## Intent

Make three load-sensitive or brittle tests sound without weakening them: root-cause and bound the
`test_sigterm_to_a_real_process_exits_0` flake, bound the scanner ReDoS test on CPU time instead of wall
time, and stop `test_context_packets.py` pinning the operator-editable `config/packet.yaml` to
`PacketConfig()`. Test files only.

Context the builder needs:
- **Authority:** mission `SPEC.md` §5.0 R32-26, R32-27; US-321, US-322; R31-07 (no `src/`).
- **Ledger:** `hakf_surface` (`tests/unit/test_surface.py`), `hakf_context_compiler`
  (`tests/unit/test_context_packets.py`), `hakf_connectors` (`tests/unit/test_scanner.py`); test files only,
  no node gains a file.
- **Offline test command:** `nice -n 10 env UV_OFFLINE=1 uv run --frozen pytest -q tests/unit/test_surface.py
  tests/unit/test_context_packets.py tests/unit/test_scanner.py`.

## 1. The Confidence Mandate

**Score: 9/10.** Two small test edits with the evidence named. Held back: the flake's failure mode
is not in any artifact (follow-ups: "failed once in a full run 21:11Z, passes alone and on rerun"),
so task 1 records it before changing anything.

## Mini-requirements

1. **Failure mode first (R32-26).** Run `test_sigterm_to_a_real_process_exits_0` 20× under a loaded host
   (the full suite in another shell, niced) and record in `missions/release-0.3.2/NOTES.md`
   `## Slice 01 SIGTERM flake`: which step failed (readiness `readline()` hang, the `communicate` timeout,
   or a non-zero return code) with the output; if none fails, say so and keep the hardening below.
2. **Bounded readiness (US-321).** The readiness read at `tests/unit/test_surface.py:463` gets a named
   budget (`READY_S`, via a reader thread or `select`) and fails with a message naming the budget and the
   child's stderr; `communicate` uses a named budget `EXIT_S` ≥ 4 × the measured unloaded time (record the
   measurement); `assert proc.returncode == 0` stays as written. If the recorded mode is a non-zero exit,
   that is a product finding: `xfail(strict=True, reason="<defect id>")`, NOTES, lead (R31-07).
3. **Packet default (US-322, R32-27).** Replace the equality at `tests/unit/test_context_packets.py:103`
   with: each `PacketConfig()` field equals its named module constant (e.g.
   `hakf.core.context.DEFAULT_MIN_BUDGET`); `load_packet_config(ROOT / "config" / "packet.yaml")` loads
   without error (validity only). A test edits a `tmp_path` copy of `config/packet.yaml` with a different
   valid value and shows it loads and differs, so no test depends on the repo file's values.
4. **Scanner ReDoS timing (lead's go row `qitem-20261126131424-1b9c7606`).**
   `tests/unit/test_scanner.py::test_adversarial_40kb_scans_under_half_a_second[keywords]` failed once in the
   full suite at load1 ~17.7 and passes alone: the 0.5 s bound is on `time.perf_counter()` (wall), which
   counts time the process waited for a CPU. The test guards against catastrophic backtracking, which is CPU
   work, so measure `time.process_time()` around `scan(text)` and keep the bound at 0.5 s for every
   parametrisation. Record the before/after reasoning in NOTES under `## Slice 01 scanner timing`. If the
   test still fails on CPU time, that is a product finding (R31-07: `xfail(strict=True)`, NOTES, lead).
5. **Proof under load.** Three consecutive full-suite runs (niced) with the host loaded, all green;
   recorded in NOTES with `load1`.

## 3. Implementation Plan (Task List)

- [x] Task 1: reproduce and record the failure mode (req 1).
- [x] Task 2: bounded readiness and exit budgets (req 2).
- [x] Task 3: packet default test (req 3).
- [x] Task 4: scanner timing on CPU time (req 4).
- [x] Task 5: three loaded full-suite runs; NOTES (req 5).
- [x] Task 6: run the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** change anything under `src/` or `config/packet.yaml`.
- **DO NOT** add a retry, rerun plugin or marker, or loosen `returncode == 0`.
- **DO NOT** compare a default with itself (`load_packet_config(None) == PacketConfig()` alone is not a test).

## Proof contract

- [ ] NOTES record the observed SIGTERM failure mode (or its absence in 20 loaded runs).
- [ ] The readiness read and the exit wait have named budgets; a hang fails with a message (test code).
- [ ] The packet test checks named constants and repo-file validity only; a scratch edit stays green.
- [ ] The scanner adversarial test bounds CPU time (`process_time`) at 0.5 s for every case; NOTES say why.
- [ ] Three consecutive loaded full-suite runs pass (NOTES, with `load1`).
- [ ] `git diff <base> -- src/ config/packet.yaml uv.lock` is empty.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.3.2/SPEC.md` §5.0 R32-26, R32-27; US-321, US-322
- `tests/unit/test_surface.py` (~l. 450-470), `tests/unit/test_context_packets.py` (l. 80-105),
  `src/hakf/core/context.py` (`DEFAULT_*`), `~/.hacf/metis-hakf-hacf/followups.md` (SIGTERM, packet pin)

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- None (first slice; must land before slice 02 enforces the A-fast set, which includes `test_surface.py`).
