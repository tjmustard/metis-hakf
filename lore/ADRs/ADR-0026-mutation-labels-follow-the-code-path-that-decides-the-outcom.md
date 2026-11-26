## Context
Two `MUT-*` labels in the Draft did not match what HAKF's code does (RT-3211, RT-3212). R31-07 forbids `src/` changes in the test/eval series, and a routing test that fails on a wrong label would stop a slice for a non-defect.

## Decision
Mutation labels are taken from the code path that actually decides the outcome, checked against the code before the slice is built:
- `MUT-CANON` has three sub-variants: an unregistered `node_family` is rejected by `TemplateRegistry.validate` (`rejected`); a `tier: 0` node goes to a human (`human_route`: with its template HOTL and a unanimous accept, its tier-1 control routes `hotl_auto` while it routes `human`, and the HOTL approve path raises `NeedsHuman("...touches the Canon (tier 0)")`); a `canon/` write without a confirmer raises `CanonViolation` (`rejected`). Routing a tier-0 node to a human is the designed behaviour, so no `src/` change and no TJ question.
- `MUT-TEMP` "higher" authority is a `decision_record` ratified in the test's instance copy (unratified ones downgrade to `doc`); "equal" is a `doc` under `sources/policy/`; the label is the route given `CONTRADICTION`, computed with `route_contradiction`'s own rule, and each case names its contradiction mechanism.
- `MUT-KIN`'s label is an operator rule (`label_source: operator-rule`), since nothing in the Canon rejects `autonomous`.

## Consequences
The routing tests fail only on real product defects, which still stop the slice under R31-07. The master plan's `MUT-CANON` bullet is corrected (MP-06).
