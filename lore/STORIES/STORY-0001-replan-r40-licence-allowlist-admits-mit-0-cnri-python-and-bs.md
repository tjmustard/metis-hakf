## Planned
Slice 01 (OPR.0.1.0.1, scaffold and licence) gates every locked package against the licence allowlist, which accepted the permissive set in requirement R20.

## What forced the replan
The first real `uv lock` returned three permissive licences outside that set: `MIT-0` (cffi), `CNRI-Python` (regex) and `BSL-1.0` (torch). The allowlist also had no way to evidence torch's `+cpu` builds, and no fixed rule for mapping classifiers to licences. Replan R40, commit 3a01b59.

## What changed
- `MIT-0`, `CNRI-Python` and `BSL-1.0` were added to `[policy].allowed`. All three are permissive and OSI-approved, so this widens the permissive list and is not a new exception. `igraph` remains the only named exception.
- Allowlist entries are pinned to one exact locked name and version, with no specifiers.
- `+cpu` wheels are evidenced from the wheel's `METADATA` file.
- A classifier maps to an SPDX id only through a fixed table of unambiguous classifiers. An ambiguous classifier needs the LICENSE file.
- Lead decision after the first real lock; TJ was informed and may overrule.
