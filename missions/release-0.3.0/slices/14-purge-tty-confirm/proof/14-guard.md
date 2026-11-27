---
slice: OPR.0.3.0.14
candidate_sha: 29a9af7797d0261b1ba4ebc82b3bced89099925b
artifact_type: guard
verdict: CLEAR
money_evidence: "right-answer pty case: NotInteractive on old code, passes
  after; scope PASS; suite 1271 passed exit 0"
---

# Guard: OPR.0.3.0.14 builder runs

Builder's own evidence, not an audit verdict. Code commit 29a9af7797d0261b1ba4ebc82b3bced89099925b, base e847776.

## Case (a) on the base purge.py (scratch clone at e847776 with the new tests; exit 1)

```
F                                                                        [100%]
=================================== FAILURES ===================================
_______________ test_the_confirmation_on_a_real_terminal[right] ________________

typed = b'abcdef012345\n', expected = {'ok': True}

    @pytest.mark.parametrize(
        ("typed", "expected"),
        [
            (b"abcdef012345\n", {"ok": True}),
            (b"ABCDEF012345\n", {"ok": True}),
            (b"nope\n", {"ok": False}),
            (b"\x04", {"ok": False}),
            (b"\xff\n", {"exc": "UnicodeDecodeError"}),
        ],
        ids=["right", "right-upper-case", "wrong", "eof", "not-utf8"],
    )
    def test_the_confirmation_on_a_real_terminal(typed, expected):
        result = confirm_on_pty(typed)
        before, after = result.pop("fds")
>       assert result == expected
E       AssertionError: assert {'exc': 'NotInteractive'} == {'ok': True}
E         
E         Left contains 1 more item:
E         {'exc': 'NotInteractive'}
E         Right contains 1 more item:
E         {'ok': True}
E         Use -v to get more diff

tests/unit/test_purge_tty.py:158: AssertionError
=========================== short test summary info ============================
FAILED tests/unit/test_purge_tty.py::test_the_confirmation_on_a_real_terminal[right]
1 failed in 0.26s
```

## Scope check at HEAD against e847776

```
 src/hakf/store/purge.py | 37 +++++++++++++++++++++++++++++++------
 1 file changed, 31 insertions(+), 6 deletions(-)
tty_confirm lines 181 .. 220
  hunk +22,1
  hunk +186,2
  hunk +190,1
  hunk +193,27
new top-level definitions: []
SCOPE CHECK PASS
exit 0
```

```python
"""Proof contract: every new-side line of src/ since <base> is in tty_confirm or an allowed import."""
import ast, re, subprocess, sys
BASE, P = sys.argv[1], "src/hakf/store/purge.py"
git = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True, check=True).stdout
print(git("diff", BASE, "--stat", "--", "src/"), end="")
ok = git("diff", "--name-only", BASE, "--", "src/").split() == [P]
text = open(P).read(); tree = ast.parse(text); lines = text.split("\n")
fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "tty_confirm")
print("tty_confirm lines", fn.lineno, "..", fn.end_lineno)
for m in re.finditer(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@", git("diff", "-U0", BASE, "--", P), re.M):
    start, n = int(m[1]), int(1 if m[2] is None else m[2])
    for ln in range(start, start + n) if n else [start]:
        inside = fn.lineno <= ln <= fn.end_lineno
        imp = lines[ln - 1] in ("import io", "import errno")
        if not (inside or imp):
            ok = False; print("  OUTSIDE line", ln, repr(lines[ln - 1]))
    print(f"  hunk +{start},{n}")
names = lambda t: {x.name for x in t.body if isinstance(x, (ast.FunctionDef, ast.ClassDef))}
print("new top-level definitions:", sorted(names(tree) - names(ast.parse(git("show", f"{BASE}:{P}")))))
print("SCOPE CHECK", "PASS" if ok else "FAIL"); sys.exit(0 if ok else 1)
```

## Oracle on the committed tree (run before the commit; every pytest run under `setsid -w`)

- `UV_OFFLINE=1 nice -n 10 uv run --frozen pytest -q`: exit 0; 1271 passed, 59 skipped, 35.59 s.
- Extras (`.venv-extras`, `-m extras`): exit 0; 47 passed.
- `ruff check .` exit 0; `ruff format --check .` exit 0.
- Slice command: exit 0; 194 passed, 1 skipped. `test_purge_tty.py` alone, 5 times: 7 passed each (about 1 s).
- Skip path: with `os.openpty` raising `OSError`, importing the module skips at module level.
