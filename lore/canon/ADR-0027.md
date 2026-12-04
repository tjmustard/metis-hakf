## Context
TJ's Q3 A: Tier A-fast <= 15 s and Tier A <= 120 s enforce, and a busy host gives 'unknown' with a distinct exit code, never a fail. The Draft used exit 1 for breach and 3 for unknown, both pytest codes (RT-3220), applied the load guard to every result with `nproc/4` in code, which would have marked v0.3.1's own quiet baseline unknown (RT-3221), and put `--enforce` in `evals/time_offline.py`, which a v0.3.1 test pins stdlib-only (R31-17), though enforcing must read `config/evals.yaml` through pydantic/PyYAML.

## Decision
- The enforcing command is a new `evals/time_gate.py` (`uv run python -m evals.time_gate`); `time_offline.py` stays stdlib-only and only measures.
- Precedence: any non-zero pytest exit wins (printed `pytest_exit=N`, timing not judged); else breach 10, unknown 11, pass 0; a bad threshold config 12.
- The load guard applies only to a breach: under the bound is a pass whatever the load; load1 is sampled at the start and end of each run and the worst used; the threshold is `offline.busy_load1_per_cpu: {max: 0.75, status: enforce}` in `config/evals.yaml`.
- Unknown never satisfies mission close or the tag; an enforce leaf that was not measured is unknown.

## Consequences
A broken suite cannot read as a busy host, a quiet-host breach always fails, and every number lives in config. Each audit of slices 03-06 runs the gate and records the delta (R32-24).
