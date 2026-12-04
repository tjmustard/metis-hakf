---
slice: OPR.0.3.2.7
candidate_sha: 2b3c96762f480374f0f9cf3fd62d04d46b525bb0
artifact_type: guard
verdict: CLEAR
money_evidence: scope check PASS at HEAD; full suite 1771 passed 0 xfailed
  113.76s exit 0; cassette digests unchanged
---

# Guard: OPR.0.3.2.7 scope check (req 12, RT-0703) and builder runs

Builder's own evidence, not an audit verdict. HEAD 2b3c967, base 53a4294.

## Scope check output (at HEAD against base)

```
 src/hakf/cli.py          | 25 +++++++++++++++++++++++--
 src/hakf/curate/synth.py | 29 ++++++++++++++++++++++++++++-
 2 files changed, 51 insertions(+), 3 deletions(-)
src/hakf/curate/synth.py spans {'_kinetic': (294, 344)}
  hunk +316,28: inside _kinetic
  new top-level names: [] | new definitions at any depth: []
src/hakf/cli.py spans {'watch_slack': (604, 681), '_WatchStop': (620, 635)}
  hunk +619,18: inside watch_slack
  hunk +656,1: inside watch_slack
  hunk +670,4: inside watch_slack
  new top-level names: [] | new definitions at any depth: ['_WatchStop', 'is_set', 'wait']
diff of uv.lock examples/ tests/fixtures/ src/hakf/connectors/ and the cassette golden test: ''
SCOPE CHECK PASS
exit 0
```

## Check script

```python
"""Req 12 (RT-0703): every new-side src/ line of <base>..worktree lies in the allowed definitions."""
import ast, re, subprocess, sys
BASE = sys.argv[1]
ALLOWED = {"src/hakf/curate/synth.py": ["_kinetic"], "src/hakf/cli.py": ["watch_slack", "_WatchStop"]}
def git(*a): return subprocess.run(["git", *a], capture_output=True, text=True, check=True).stdout
ok = True
files = git("diff", "--name-only", BASE, "--", "src/").split()
print(git("diff", "--stat", BASE, "--", "src/"), end="")
ok &= sorted(files) == sorted(ALLOWED)
for path, names in ALLOWED.items():
    new = ast.parse(open(path).read()); old = ast.parse(git("show", f"{BASE}:{path}"))
    kinds = (ast.FunctionDef, ast.ClassDef)
    spans = {n.name: (n.lineno, n.end_lineno) for n in ast.walk(new) if isinstance(n, kinds) and n.name in names}
    print(path, "spans", spans)
    for m in re.finditer(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@", git("diff", "-U0", BASE, "--", path), re.M):
        start, count = int(m[1]), int(1 if m[2] is None else m[2])
        lines = range(start, start + count) if count else [start]
        inside = [k for k, (a, b) in spans.items() if all(a <= ln <= b for ln in lines)]
        ok &= bool(inside)
        print(f"  hunk +{start},{count}: {'inside ' + ','.join(inside) if inside else 'OUTSIDE'}")
    top = lambda t: {getattr(n, "name", None) or ast.dump(n)[:80] for n in t.body}
    added = {n.name for n in new.body if isinstance(n, kinds)} - {n.name for n in old.body if isinstance(n, kinds)}
    defs = lambda t: {n.name for n in ast.walk(t) if isinstance(n, kinds)}
    print("  new top-level names:", sorted(added), "| new definitions at any depth:", sorted(defs(new) - defs(old)))
    ok &= not added - {"_WatchStop"}
other = git("diff", "--name-only", BASE, "--", "uv.lock", "examples/", "tests/fixtures/", "src/hakf/connectors/", "tests/integration/test_cassette_golden_offline.py")
print("diff of uv.lock examples/ tests/fixtures/ src/hakf/connectors/ and the cassette golden test:", repr(other))
ok &= not other
print("SCOPE CHECK", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
```

## Builder runs (the committed tree, before the commit)

- `nice -n 10 env UV_OFFLINE=1 uv run --frozen pytest -q`: exit 0; 1771 passed, 59 skipped, 0 xfailed, 113.76 s.
- `uv run --frozen ruff check .` exit 0; `uv run --frozen ruff format --check .` exit 0.
- The slice's offline command: 264 passed, 1 skipped (no promoted cassettes).
- Extras (`.venv-extras`, `-m extras`): exit 0; 47 passed.
- New tests copied onto `53a4294` source (scratch clone): 21 failed, 192 passed.
