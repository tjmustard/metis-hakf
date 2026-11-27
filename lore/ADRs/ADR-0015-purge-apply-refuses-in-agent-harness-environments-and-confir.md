**Context.** ADR-0007 gates human verbs with an injected TTY confirmer. On an OpenRig rig every seat runs in a PTY, and `rig send` types into it (RT-328). Purge is the only irreversible verb.

**Decision.** `hakf purge --apply` refuses when `OPENRIG_SESSION_NAME`, `CLAUDECODE` or `CLAUDE_CODE_ENTRYPOINT` is set, reads its confirmation from `/dev/tty`, and the human types back the first 12 hex of the plan sha (not the content-derived target id, RT-305). The README and `--help` state that a TTY confirmer is not proof of a human. **Amends ADR-0007.**

**Consequences.** Defence in depth, not proof; approve and discard keep the plain confirmer.
