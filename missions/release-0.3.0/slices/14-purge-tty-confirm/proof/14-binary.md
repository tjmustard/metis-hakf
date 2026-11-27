---
slice: OPR.0.3.0.14
candidate_sha: 29a9af7797d0261b1ba4ebc82b3bced89099925b
artifact_type: guard
verdict: CLEAR
money_evidence: "uv run hakf purge --apply on a real pty: typed 12 hex, exit 0,
  done revision 3 -> 4"
---

# Binary: TJ's purge command on a real pseudo-terminal (req 10, RT-1409)

Run once at 29a9af7797d0261b1ba4ebc82b3bced89099925b, in a throwaway instance outside the repository, through the req 6 pty harness.
The worktree command worked, so the `.venv-extras/bin/hakf` fallback was not used or tested.
`uv run` first installed the 7 extra packages into the worktree's `.venv` (offline, from the cache);
afterwards `uv sync --frozen --offline` restored it.

```
command: uv run --frozen --extra slack --extra github hakf purge source src:doc:purge-me --root /tmp/claude-1000/-home-tjmustard-PROJECTS-hakf/90af4fb5-1bfe-4613-b02c-3e9de99f7078/scratchpad/s14/binary/inst --apply --plan-sha 5647b4aedd74ccab2bb364d7656aab323706f405d39718d3aa60c95e31c42fdc
cwd: /home/tjmustard/PROJECTS/hakf-v0.3.0-live | env: harness, HAKF_*, *KEY*/*TOKEN*/*SECRET* removed in the child; UV_OFFLINE=1
typed: 5647b4aedd74
exit: 0 | files naming the target left: 0
--- the pty showed ---
[uv installed 7 packages]
purge (source): 6 node files, 1 staged bundles, 3 snapshots
Type the first 12 characters of the plan sha to apply it: 5647b4aedd74
purge 5647b4aedd74ccab done: revision 3 -> 4; chunk_unrelated=0, discard_lines=1, edge_files=3, flag_lines=1, ledger_history_rows=5, ledger_rows_unattributable=0, manifests=3, node_files=6, processed_chunks=2, resolution_lines=1, snapshots=3, staged_bundles=1, work_items=2, work_items_unrelated=0
limit: A TTY confirmation is not proof that a human typed it; only the absence of an agent harness in the environment is checked.
limit: The hashes in the plan, journal, tombstone and denylist are pseudonymous keyed hashes: they hide the target from anyone without the instance key, not from the key's holder.
limit: A purge also scrubs the reason text of old trust-ledger approvals it cannot attribute to a retained revision (their bundle was pruned); counters and HITL/HOTL state are unchanged.
limit: HAKF cannot reach copies outside the instance root: backups, clones, exports, git history and anything an agent already read are not changed.
```

## Script

```python
"""Req 10 (RT-1409): TJ's command on a real pty, against a throwaway instance outside the repo."""
import shlex, sys
from pathlib import Path
import tests.unit.test_purge_tty as t
from tests.unit.test_purge import CANARY, SRC, build_world

base, repo = Path(sys.argv[1]).resolve(), Path.cwd()
assert not base.is_relative_to(repo)
world = build_world(base)
sha = world.store.plan("source", SRC).sha256
cmd = ["uv", "run", "--frozen", "--extra", "slack", "--extra", "github", "hakf", "purge", "source",
       SRC, "--root", str(world.root), "--apply", "--plan-sha", sha]
t.DEADLINE_S = 120
argv = [sys.executable, "-c", t.CLAIM_TTY + "import os, sys; os.execvp(sys.argv[1], sys.argv[1:])", *cmd]
env = {**t._child_env(), "UV_OFFLINE": "1"}
env.pop("VIRTUAL_ENV", None)
with t.on_pty(argv, env=env, cwd=repo) as pty:
    pty.answer(sha[:12].encode() + b"\n")
    code = pty.finish()
left = [p for p in world.root.rglob(f"*{CANARY}*")]
print("command:", shlex.join(cmd))
print("cwd:", repo, "| env: harness, HAKF_*, *KEY*/*TOKEN*/*SECRET* removed in the child; UV_OFFLINE=1")
print("typed:", sha[:12])
print("exit:", code, "| files naming the target left:", len(left))
print("--- the pty showed ---")
print(pty.output.decode().replace("\r\n", "\n"), end="")
sys.exit(0 if code == 0 and not left and b"done: revision 3 -> 4" in pty.output else 1)
```
