**Decision (R205, mission release-0.2.0):** the live golden rerun runs in shadow mode. The mock scorer and mock judges drive state through all 12 golden steps. At every Stage B and judge point, the live scorer and judges run on the same inputs and are recorded (`route_diff.json`, `verdicts.json`). Step 11 shadows NLI only.

**Why:** the plan's Done-when accepts "routes as the mocks do, or each divergence is triaged". That needs a complete divergence record. Live-drive stops at the first human gate a live verdict blocks (approve refuses anything but CONFIDENT_ACCEPT), which gives a partial diff.

**How:** `ShadowJudge` implements the existing `Judge` protocol, and the route diff uses two `StageBTriageEngine`s over one index. No protocol change (H6).

**Rejected:** live-drive with stop-and-record (partial record), and asserting route equality (a flaky test).
