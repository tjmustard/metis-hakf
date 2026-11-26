**Replan R232 (mission release-0.2.0, slice 10; builder halt, row qitem-20261125153130-1f93c09c).**

**What was wrong:** the red team's RT-201 said the `[judge]` extra could not reach Anthropic, because `anthropic` and `litellm` are dspy extras that are absent from the lock. Resolve accepted that from package metadata alone, and TJ approved a lock-change slice on that basis. The builder read dspy 3.5.0's source and found otherwise: dspy vendors `lm15` and routes `anthropic/` natively. A scratch env built from the unchanged lock resolved `anthropic/` to AnthropicLM with neither SDK installed.

**Decision:**
- No lock change (the lead's ruling, keeping TJ's intent).
- The live preflight now proves the native route.
- The `[judge]` floor moves to the verified dspy 3.5.0 if that is a one-line lock change.

**Lesson:** dependency metadata says what is optional, not what is needed. Verify a "cannot reach X" claim against the code path before planning a lock change. The slice's own "confirm from source first" step caught it before any harm.
