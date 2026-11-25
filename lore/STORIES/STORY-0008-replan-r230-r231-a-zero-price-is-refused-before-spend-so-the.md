**Replan R230/R231 (mission release-0.2.0, from the slice 07 audit, row qitem-20261125145922-cffe8479).**

**F-A:** the shipped judge prices are 0.0 placeholders marked unverified. The T0 option "run T4 with HAKF_ACCEPT_UNVERIFIED_PRICES=1" would have made every charge $0, so the $5 cap (TJ Q6 A) could never trip: live spend with no cap. The code did exactly what the spec said; the spec was the gap.

**Decision (R230):** a non-positive price is no price. DspyJudge refuses it before spend whatever the override says, validate FAILs on it, and the live preflight checks it (slice 09). T0 now requires TJ to enter real prices; the override only waives a missing citation.

**F-B (R231):** the specs named the charge-row key `usd`; the code uses `cost_usd`. The specs are aligned to the code.

**Lesson:** a cap is only as good as the price it multiplies. Every override that relaxes a guard must be checked against the cap it feeds.
