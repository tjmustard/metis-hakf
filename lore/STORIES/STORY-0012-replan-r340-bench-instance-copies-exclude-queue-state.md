**Replan R340 (mission release-0.3.0, found by the OPR.0.3.0.5 builder; mission NOTES.md).**

**What was planned:** nothing explicit. The bench copied a whole instance root.

**What forced the replan:** `bench.py` copytrees the whole instance root, so a bench copy carried `queue/state/instance_hmac.key`. That breaks R338, which says the key is never copied.

**What changed:**
- Every instance copy excludes all of `queue/state/`, not only the key. A copy that kept quarantine rows without the key would trip `MissingInstanceKey`, and no copy needs connector state.
- One helper, `copy_instance`, in `bench.py`, used by every bench instance copy, with tests and a grep guard.
- Slice 10 carries the change. Slice 11's post-run check asserts that the run directory holds no `queue/state/` and no file with the key's bytes.
- Slice 05 was unchanged.

**Lesson:** a security rule written as a prose "never" needs a test that a copy path cannot violate it.
