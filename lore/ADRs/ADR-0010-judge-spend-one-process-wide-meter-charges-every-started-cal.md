**Decision (R202-R204, mission release-0.2.0):** judge spend is metered by one process-wide `BudgetMeter`. It charges every provider call that started, inside `DspyJudge`, before parsing:
- provider usage when present;
- otherwise a conservative ceiling (prompt bytes / 2 input tokens + max_tokens output tokens).

Refusals before any call, with no charge: unpriced model, unverified price without `HAKF_ACCEPT_UNVERIFIED_PRICES=1`, and cap reached. The cap (`HAKF_LIVE_MAX_USD`, default $5, TJ Q6 A) must be a finite float > 0.

**Why:** `JudgeError` carries no cost and is frozen (H6), and `EnsembleResult` sums only verdicts. A meter fed from verdicts would fail open on errored calls. Per-ensemble meters would multiply the cap.

**Reserved `JudgeError.detail` values** (`kind="other"`): `budget_exceeded`, `usage_unavailable`, `unpriced_model`, `unverified_price`.
