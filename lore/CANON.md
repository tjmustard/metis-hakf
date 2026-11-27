<!-- lore:ADR-0001 -->
TJ Q5 (answers row qitem-20261125062651-7897551fa5c439fd): "Own index + optional extra". hypernetx >=2.3.0 hard-requires GPL igraph (PyPI, 2026-11-25). Core uses HAKF's own dict-based IncidenceIndex over hypergraph.json; hakf[hnx] is opt-in, installed separately, never vendored or bundled, with a README GPL notice; the licence allowlist carries igraph as a named exception for [hnx] only. Mission R28, D-8.
<!-- /lore:ADR-0001 -->
<!-- lore:ADR-0002 -->
TJ Q6 A and Q7 A (row qitem-20261125062651-7897551fa5c439fd). licenses/allowlist.toml covers every uv.lock package and fails closed. MPL-2.0 (e.g. certifi) is allowed only as an unmodified, separately installed dependency, never vendored, copied or bundled. [triage] resolves torch from the PyTorch CPU index so no nvidia-* proprietary wheels are in the lock. Mission R20.
<!-- /lore:ADR-0002 -->
<!-- lore:ADR-0003 -->
TJ Q4 B (row qitem-20261125060700-dea7d8e2835f7167) and Q8 A (row qitem-20261125062651-7897551fa5c439fd). kinetic_sop required_dimensions [context, kinetic]; required fields add context_projection.summary and self_cross_relations; template id stays tpl:kinetic_sop:v1 with a RATIFICATION.json record. A code rule also requires a non-empty projection block and section per declared dimension. Mission R32, R33.
<!-- /lore:ADR-0003 -->
<!-- lore:ADR-0004 -->
RT-08, settled without a Tier 0 change (TJ: no objection). The logical id is stable; each version is graph/nodes/<slug>@v<N>.md with version, supersedes_version and supersedes_dimension; edges bind to logical ids resolved at as_of; supersedes edges are compiled only, scoped intra_<supersedes_dimension>; no supersession enum value. Mission R8, D-7.
<!-- /lore:ADR-0004 -->
<!-- lore:ADR-0005 -->
RT-13, settled without a Tier 0 change (TJ: no objection). trust_state stays a required node field, stamped when the version is staged and never rewritten; packets read live trust from the trust_ledger.json copied into each snapshot. Mission R13.
<!-- /lore:ADR-0005 -->
<!-- lore:ADR-0006 -->
RT-01 (Critical). queue/flags/resolutions.jsonl is append-only, written by approval (a bundle's resolves_flags) or a human flag dismiss. A flag counts against the templates of its node_refs; a gap flag with no node_refs blocks no template. HOTL means curator auto-promotion of an all-HOTL, unanimous CONFIDENT_ACCEPT, Canon-free, escalation-free bundle with an after-the-fact notification (RT-03). Mission R1, R3.
<!-- /lore:ADR-0006 -->
<!-- lore:ADR-0007 -->
RT-12. CanonGuard is a policy check plus detection, not a sandbox. agent:* actors and missing confirmers are refused for Canon writes, approve, ratify and flag dismiss, with no env or flag bypass; the CLI confirmer is an interactive TTY prompt. Snapshot manifests and the ETag carry the Canon sha256; validate and approve raise CanonDrift against the last ratification record. Cryptographic signing is v0.7.0. Mission R12, R34.
<!-- /lore:ADR-0007 -->
<!-- lore:ADR-0008 -->
RT-05. A node or edge is visible iff its acl_scopes intersect the effective scopes (public is visible to all); an edge needs every endpoint visible; filtering happens before ranking; a new node takes its most restrictive source's scopes; the MCP server binds scopes at launch and caller_scopes only narrow them. ACL is advisory until authenticated binding at v0.4.0. Mission R5.
<!-- /lore:ADR-0008 -->
<!-- lore:ADR-0009 -->
**Decision (R205, mission release-0.2.0):** the live golden rerun runs in shadow mode. The mock scorer and mock judges drive state through all 12 golden steps. At every Stage B and judge point, the live scorer and judges run on the same inputs and are recorded (`route_diff.json`, `verdicts.json`). Step 11 shadows NLI only.

**Why:** the plan's Done-when accepts "routes as the mocks do, or each divergence is triaged". That needs a complete divergence record. Live-drive stops at the first human gate a live verdict blocks (approve refuses anything but CONFIDENT_ACCEPT), which gives a partial diff.

**How:** `ShadowJudge` implements the existing `Judge` protocol, and the route diff uses two `StageBTriageEngine`s over one index. No protocol change (H6).

**Rejected:** live-drive with stop-and-record (partial record), and asserting route equality (a flaky test).
<!-- /lore:ADR-0009 -->
<!-- lore:ADR-0010 -->
**Decision (R202-R204, mission release-0.2.0):** judge spend is metered by one process-wide `BudgetMeter`. It charges every provider call that started, inside `DspyJudge`, before parsing:
- provider usage when present;
- otherwise a conservative ceiling (prompt bytes / 2 input tokens + max_tokens output tokens).

Refusals before any call, with no charge: unpriced model, unverified price without `HAKF_ACCEPT_UNVERIFIED_PRICES=1`, and cap reached. The cap (`HAKF_LIVE_MAX_USD`, default $5, TJ Q6 A) must be a finite float > 0.

**Why:** `JudgeError` carries no cost and is frozen (H6), and `EnsembleResult` sums only verdicts. A meter fed from verdicts would fail open on errored calls. Per-ensemble meters would multiply the cap.

**Reserved `JudgeError.detail` values** (`kind="other"`): `budget_exceeded`, `usage_unavailable`, `unpriced_model`, `unverified_price`.
<!-- /lore:ADR-0010 -->
<!-- lore:ADR-0011 -->
**Decision (R206/R207, mission release-0.2.0):** `hakf discard` is a human-only, append-only record (`queue/bundles/discarded.jsonl`), not a deletion.
- It refuses any bundle carrying R4 demotion events, including carried-forward bundles: a demotion can never be discarded.
- Discarding escalations needs a recorded reason.
- Carry-forward, discard and approve's discard re-check serialise on a curate-owned sidecar lock (`graph/.staging/.curate.lock`).
- Carried bundles are deduplicated by a sha256 `carry_key` of their events and escalations.

**Why:** the store's writer lock is private to `GitMarkdownStore` and not on the `HypergraphStore` ABC. Using it, or adding a discard method, would bind curate to one store or widen a frozen protocol (H6).
<!-- /lore:ADR-0011 -->
<!-- lore:ADR-0012 -->
**Decision (R214, mission release-0.2.0):** H6 ("the protocols frozen at v0.1.0 do not change") is enforced by `tests/unit/test_protocols_frozen.py`. It compares the signatures of `NLIScorer.score`, `Judge.evaluate`, `Embedder.embed`, the `NodeSynthesizer` methods and the `HypergraphStore` abstract methods, and the `JudgeError`/`JudgeVerdict` JSON schemas, against `tests/unit/protocols_v0.1.0.json`. That JSON was taken at the v0.1.0 tree (`6c63702`). Regenerating it is an H6 finding for the lead, never a routine update.

**Why:** a `git diff` over protocol files is never empty, because adapters share those files. "No signature changed" was a human judgement.
<!-- /lore:ADR-0012 -->
<!-- lore:ADR-0013 -->
**Decision (R213, mission release-0.2.0; within TJ v0.2.0 Q4 A):** the GPL/LGPL-family runtime libraries bundled in numpy/scipy wheels are recorded **per locked version**, as `bundled_runtime` notes on each allowlist entry. Each note names what that version's manylinux x86_64 wheel licence file names, from the accepted set {libgfortran (GPL-3.0-or-later WITH GCC-exception-3.1), libquadmath (LGPL-2.1-or-later)}. A version not inspectable offline is `bundled_runtime_pending = true` (TJ review, Q5 B). A licence test pins the table exactly.

**Why:** the "exactly libgfortran + libquadmath" premise is false for some locked versions. numpy 2.5.5's wheel names libgfortran only (verified from the uv archive cache at resolve).
<!-- /lore:ADR-0013 -->
<!-- lore:ADR-0014 -->
**Context.** v0.3.0 adds `hakf purge` (RT-M03). The red team showed a crashed purge could not resume (RT-301), that tmp+rename rewrites of append-only logs lose concurrent appends (RT-302), and that ADR-0006 calls flags and resolutions append-only.

**Decision.** Purge is journalled: under every lock, after the plan sha is verified, `queue/purge-pending/<purge_id>.json` (ids and hashes only) records the plan and per-step markers; a rerun with the same `--plan-sha` resumes from it; every writer refuses while a journal exists. One lock order covers every writer (curate lock, store lock, flags, resolutions, discarded flocks, state store). Appenders re-check inode identity after taking the flock. **Amends ADR-0006:** the logs stay append-only except for a human purge, which is journalled and recorded in `queue/purges.jsonl`.

**Consequences.** Crash-safe, auditable erasure; writers gain one journal check; ADR-0006 needs this amendment when TJ approves it.
<!-- /lore:ADR-0014 -->
<!-- lore:ADR-0015 -->
**Context.** ADR-0007 gates human verbs with an injected TTY confirmer. On an OpenRig rig every seat runs in a PTY, and `rig send` types into it (RT-328). Purge is the only irreversible verb.

**Decision.** `hakf purge --apply` refuses when `OPENRIG_SESSION_NAME`, `CLAUDECODE` or `CLAUDE_CODE_ENTRYPOINT` is set, reads its confirmation from `/dev/tty`, and the human types back the first 12 hex of the plan sha (not the content-derived target id, RT-305). The README and `--help` state that a TTY confirmer is not proof of a human. **Amends ADR-0007.**

**Consequences.** Defence in depth, not proof; approve and discard keep the plain confirmer.
<!-- /lore:ADR-0015 -->
<!-- lore:ADR-0016 -->
**Context.** Live connectors bring remote text that may hold credentials. The red team found leaks before Stage A (pydantic errors, library debug logs; RT-308), false negatives (RT-307) and a contradiction about hashes (RT-321).

**Decision.** A pure, bounded, versioned scanner runs in each connector's parse step and again in Stage A on text, section path, path, source id and meta, before anything is written. A hit quarantines the chunk by hash with a content-free flag; the match is never written, nor a hash of the match alone. A sha256 over a whole chunk or message (with its context) is allowed and documented as pseudonymous. Re-admission is a scanner-table change with a `scanner_version` bump; there is no allow verb.

**Consequences.** False positives are recoverable; `hakf scan-secrets` and purge handle false negatives.
<!-- /lore:ADR-0016 -->
<!-- lore:ADR-0017 -->
**Context.** `gidgethub.sansio.create_headers` takes a raw token, and slack-sdk needs the app token (RT-309).

**Decision.** `read_token(env_name)` returns a `Secret` whose repr is `***`. `HttpTransport.request` takes `auth: Secret | None`; only `UrllibTransport` unwraps it into `Authorization`, and refuses a caller-supplied `Authorization` header. `create_headers` is called without a token. The one other unwrap site is `SocketModeClient(app_token=…)`. HTTP library loggers are held at WARNING.

**Consequences.** Two audited unwrap sites; fixtures and errors never see a token.
<!-- /lore:ADR-0017 -->
<!-- lore:ADR-0018 -->
**Context.** v0.3.0's Draft bumped the version in its last slice, after the v0.2.0 release commit merged forward, which waits on TJ's live steps; the mission close would have waited on TJ (RT-311).

**Decision.** The version bump is not a build slice. The lead's release step before the tag (a scribe release commit after the merge-forward and the live steps) sets the version and runs `uv lock --offline` for the self-entry. Benchmarks stamp `baseline_for` from an explicit `--baseline-for` and record the measured `hakf_version`. `uv.lock` is never merged textually; it is regenerated offline.

**Consequences.** Mission close depends only on audited slices; the tag carries the TJ gates.
<!-- /lore:ADR-0018 -->
<!-- lore:ADR-0019 -->
**Context.** Socket Mode wants an ack within 3 s; a handler that resolves threads and commits through Stage A cannot promise that, and a polling backfill keyed on `latest_reply` misses non-last reply edits and deletes; a truncated read would raise false tombstones (RT-313, RT-314).

**Decision.** A pure handler maps each event to a content-free intent (ids only), which is inserted into a durable `slack_inbox` before the ack; a worker fetches the thread and commits through Stage A. Backfill tracks threads (`slack_threads`) and re-fetches replies for any thread active within the lag window. A deletion is inferred only from a complete, error-free read, or from `message_deleted`, and more than a capped number per run raises one `suspicious_mass_deletion` flag instead of tombstones.

**Consequences.** Nothing acked is lost; HOTL is not mass-blocked by a bad read.
<!-- /lore:ADR-0019 -->
<!-- lore:ADR-0020 -->
## Decision
Every checked-in example instance ships `graph/` at revision 0 exactly as `hakf init` writes it
(`.compiled/revision.json`, `.lock`, `.snapshots/0/*`), as `reaction-screening` does (R21).
`hakf validate` is read-only and fails on an uninitialised store, so tests run it on a copy and
expect `valid`. The verbs that write state (`bootstrap`, `ingest`, `compile`, `approve`, `curate`,
`publish_gold`) run only on `tmp_path` copies, never on a checked-in example.

## Why
The v0.3.1 Draft assumed `validate` initialises the store. It does not (`_verify_manifests` raises
when the pointer is missing), so an instance without revision 0 can never validate (RT31-01, MP-01).

## Source
Mission release-0.3.1 SPEC §5.0 R31-01; red team RT31-01 and MP-01.
<!-- /lore:ADR-0020 -->
<!-- lore:ADR-0021 -->
## Decision
Authored gold-graph files carry root-relative provenance source ids (`local_fs:<path under the
instance root>`). The loader (`evals/corpus.py::publish_gold`) rewrites each to the connector's form,
`local_fs:{(root/rel).resolve()}`, before staging. Tests assert that the provenance gate, run against
the connector's own envelopes, finds **every** source id (none skipped), and that no committed file
under `gold/` holds an absolute path.

## Why
`LocalFsConnector` builds absolute source ids, and the provenance gate silently skips an id it does not
know, so mismatched gold ids would pass unchecked and committed files would leak a home path (RT31-02).
The product's silent skip is not changed in v0.3.1 (no `src/` diff); it is a v0.7.0 hardening candidate.

## Source
Mission release-0.3.1 SPEC §5.0 R31-02; red team RT31-02.
<!-- /lore:ADR-0021 -->
<!-- lore:ADR-0022 -->
## Decision
The chemistry/governance split of an instance corpus is enforced at **node** level, not projection
level, because provenance belongs to the node:
1. A Context-only node cites only paper sources (or a synthetic restricted note); a node whose
   dimensions include `kinetic` cites only synthetic governance sources in all of its provenance.
2. Governance and restricted sources contain no DOI.
3. No digit in any Kinetic projection field (node-id and version tokens excepted).
4. No digit and no paper claim in a kinetic-bearing node's `context_projection.summary`.
The chemistry→governance link is carried only by authored `inter` edges, whose endpoint dimensions
must be in their nodes' dimensions (a gold-structure test; `validate_edge` is unchanged). Governance is
the instance's own synthetic policy and is never attributed to a paper. Restated facts use the
product's unit spellings (`kcal/mol`, `%`).

## Why
TJ TE Q3 puts chemistry in Context and governance in Kinetic, and TJ v0.1.0 Q4 B/Q8 A require a
`kinetic_sop` to carry a Context summary; a projection-level rule could not be tested and a unit-table
rule missed the papers' spellings (RT31-04, RT31-05, RT31-06, RT31-11, RT31-18).

## Source
Mission release-0.3.1 SPEC §5.0 R31-04, R31-05, R31-06, R31-11, R31-18.
<!-- /lore:ADR-0022 -->
<!-- lore:ADR-0023 -->
## Decision
In a test/eval point release (v0.3.1 onward unless a mission says otherwise), no build slice changes
`src/`. When a new end-to-end or corpus test fails and its root cause is not in the slice's own new
test code, the slice stops: the test is marked `xfail(strict=True)` with a defect id, the repro and
root-cause analysis go in the mission NOTES, and the row goes to the lead, who replans a separate fix
slice with its own red-team note and an audit of the touched ledger node. Audit fails any `src/` diff
the lead's replan does not name.

## Why
The release ships no product behaviour, and the likeliest failure is a mis-specified test or corpus; a
seat that both writes the test and fixes audited product code to pass it judges its own work (RT31-07).

## Source
Mission release-0.3.1 SPEC §5.0 R31-07; the lead's row qitem-20261125205029-22fd3caf ("an overnight seat
never edits audited src/ to make a new test pass").
<!-- /lore:ADR-0023 -->
<!-- lore:ADR-0024 -->
## Decision
A corpus paper's licence is verified at its DOI landing page by one pinned procedure, used only under a
TJ grant: `curl` of `https://doi.org/<doi>` with redirects (max 10, 30 s), a scratch cookie jar, a
generic User-Agent, at most 2 attempts at least 2 s apart, no robots.txt, PDF, supplement or dataset.
The licence comes only from article-level metadata or the article's licence block, its version from
the CC URL path; the landing page's title and first author must match the local PDF. Outcomes:
`verified`; `refused` (403/429, challenge page, loop, ambiguity; routed to TJ's hand check); `mismatch`
(drops the paper by a replan). Records say `pending TJ review` until TJ reviews them. A CC BY-NC-ND
denylist and a corpus allowlist, checked by a hermetic test with no PDF anywhere in git, guard what may
enter the repo.

## Why
TJ OQ-TE3 B grants reads of the 10 landing pages only; an unpinned match rule could give a false
`verified` from a footer or a false `mismatch` from a dataset badge, and three PDFs are Accepted
Manuscripts (RT31-09, RT31-10, RT31-15, RT31-23).

## Source
Mission release-0.3.1 SPEC §5.0 R31-09, R31-10, R31-15, R31-23; §5.7; TJ OQ-TE3 B
(qitem-20261125195609-c6adba7f9c277407).
<!-- /lore:ADR-0024 -->
<!-- lore:ADR-0025 -->
## Context
v0.3.2 adds judge record/replay cassettes (mission OPR.0.3.2). The Draft's tamper check recomputed the id from the stored inputs only, so an edited outcome replayed as truth (RT-3201); path normalisation covered only `local_fs:` ids (RT-3204); scanner false positives were deterministic, so "one re-record" never cleared them (RT-3203).

## Decision
- TJ's R2 promotion writes `tests/fixtures/cassettes/MANIFEST.json` with each file's sha256, the promoting run id, the record git sha and a golden-inputs digest; replay verifies every digest and counts a mismatch, missing or extra file as `invalid` (fail closed). Every load also requires file name == stored id == recomputed id and outcome judge/model == the wrapper's.
- After normalising, any write whose text holds the instance root, the repo path, the home dir, the temp dir, `/(home|Users)/<name>/` or `pytest-of-` is refused; the Tier A committed-cassette test applies the same check. Normalising is by name; refusal is broad.
- The offline golden record in slice 05 runs the exact pre-write secret scan on the exact bytes and asserts zero hits, so a false positive is found before any spend.
- Threat model: accidental edits and unreviewed commits, not a hostile writer (an HMAC key would have to live in the repo or every seat's env).

## Consequences
Outcome edits are caught; host paths cannot reach a commit; recording cannot be blocked by a scanner hit discovered only at TJ's spend. Key scope is DspyJudge-shaped judges; v0.3.4 must extend it before the seat judge records (R32-07).
<!-- /lore:ADR-0025 -->
<!-- lore:ADR-0026 -->
## Context
Two `MUT-*` labels in the Draft did not match what HAKF's code does (RT-3211, RT-3212). R31-07 forbids `src/` changes in the test/eval series, and a routing test that fails on a wrong label would stop a slice for a non-defect.

## Decision
Mutation labels are taken from the code path that actually decides the outcome, checked against the code before the slice is built:
- `MUT-CANON` has three sub-variants: an unregistered `node_family` is rejected by `TemplateRegistry.validate` (`rejected`); a `tier: 0` node goes to a human (`human_route`: with its template HOTL and a unanimous accept, its tier-1 control routes `hotl_auto` while it routes `human`, and the HOTL approve path raises `NeedsHuman("...touches the Canon (tier 0)")`); a `canon/` write without a confirmer raises `CanonViolation` (`rejected`). Routing a tier-0 node to a human is the designed behaviour, so no `src/` change and no TJ question.
- `MUT-TEMP` "higher" authority is a `decision_record` ratified in the test's instance copy (unratified ones downgrade to `doc`); "equal" is a `doc` under `sources/policy/`; the label is the route given `CONTRADICTION`, computed with `route_contradiction`'s own rule, and each case names its contradiction mechanism.
- `MUT-KIN`'s label is an operator rule (`label_source: operator-rule`), since nothing in the Canon rejects `autonomous`.

## Consequences
The routing tests fail only on real product defects, which still stop the slice under R31-07. The master plan's `MUT-CANON` bullet is corrected (MP-06).
<!-- /lore:ADR-0026 -->
<!-- lore:ADR-0027 -->
## Context
TJ's Q3 A: Tier A-fast <= 15 s and Tier A <= 120 s enforce, and a busy host gives 'unknown' with a distinct exit code, never a fail. The Draft used exit 1 for breach and 3 for unknown, both pytest codes (RT-3220), applied the load guard to every result with `nproc/4` in code, which would have marked v0.3.1's own quiet baseline unknown (RT-3221), and put `--enforce` in `evals/time_offline.py`, which a v0.3.1 test pins stdlib-only (R31-17), though enforcing must read `config/evals.yaml` through pydantic/PyYAML.

## Decision
- The enforcing command is a new `evals/time_gate.py` (`uv run python -m evals.time_gate`); `time_offline.py` stays stdlib-only and only measures.
- Precedence: any non-zero pytest exit wins (printed `pytest_exit=N`, timing not judged); else breach 10, unknown 11, pass 0; a bad threshold config 12.
- The load guard applies only to a breach: under the bound is a pass whatever the load; load1 is sampled at the start and end of each run and the worst used; the threshold is `offline.busy_load1_per_cpu: {max: 0.75, status: enforce}` in `config/evals.yaml`.
- Unknown never satisfies mission close or the tag; an enforce leaf that was not measured is unknown.

## Consequences
A broken suite cannot read as a busy host, a quiet-host breach always fails, and every number lives in config. Each audit of slices 03-06 runs the gate and records the delta (R32-24).
<!-- /lore:ADR-0027 -->
<!-- lore:ADR-0028 -->
## Context
ADR-0023 (CANON) binds test/eval point releases: no `src/` change, and a failing new test stops the slice for a lead replan. v0.3.2's own tests found two product defects:
- D32-0401: `synth.py` `_kinetic` overwrites a matched node's Kinetic Projection body with the Owner/Authority lines, losing the procedure steps and any superseding claim. Slice 04 recorded it as 2 strict xfails.
- D32-0402: the `watch_slack` signal handler calls `threading.Event.set`, which can block on a lock the same thread holds in `wait()`. Slice 01 found it.

## Decision
TJ granted a one-time, scoped exception (`qitem-20261126195134-c24c136be114e911`):
- D32-0401: "Scoped exception in v0.3.2 (Recommended)".
- D32-0402: "Yes, include it (Recommended)".
- "The exception covers only those two src/ changes. ADR-0023 stays CANON otherwise."

v0.3.2 slice 07 (OPR.0.3.2.7) changes only `src/hakf/curate/synth.py` `_kinetic` and the `src/hakf/cli.py` `watch_slack` stop object, through the full pipeline: light red team, resolve, execute, audit.

The D32-0402 fix is a small private `threading.Event` subclass, not TJ's literal one line. `slack.py` is outside the exception, and its poll loop reads only the stop object, so the flag can reach the loop only through that object.

## Consequences
- The v0.3.2 tag carries a two-file `src/` diff. Mission close checks for exactly those two files instead of an empty diff.
- ADR-0023 is not amended or superseded. A later test/eval release that finds a product defect still stops and asks TJ.
- The release notes quote the exception.
<!-- /lore:ADR-0028 -->
<!-- lore:STORY-0001 -->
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
<!-- /lore:STORY-0001 -->
<!-- lore:STORY-0002 -->
## Planned
Slice 07 (OPR.0.1.0.7, Stage B triage) routes a claim the NLI step judges neutral as a NOVEL_EXTENSION. Section 5.9 step 5 then needs that route to name the matched node, so the SOP's next version can be built.

## What forced the replan
The audit of slice 10 (OPR.0.1.0.10) found that Stage B never set `matched_ref` on NOVEL_EXTENSION. Every such claim therefore became a new node, and the extension of a matched SOP was unreachable. Slice 07 was already audited, so the fix could not go into it. Replan R41, commit ae93903.

The literal rule "take the top retrieved ref above `min_retrieval`" was rejected. Reciprocal-rank fusion plus the hashing embedder put nearly every node above 0.0, so that rule would turn every novel claim into an extension and break section 5.9 step 11, which creates new nodes.

## What changed
- New slice 16 (OPR.0.1.0.16, order 105, after slice 10 and before slice 11).
- A neutral NOVEL_EXTENSION takes `matched_ref` from the first retrieved candidate, in fusion order, that has a sentence aligned to the claim (token Jaccard of at least 0.3). The `section` comes from that sentence.
- If no candidate aligns, or retrieval is empty, `matched_ref` is `None` and the claim becomes a new node.
- Slice 15 now depends on slice 16.
<!-- /lore:STORY-0002 -->
<!-- lore:STORY-0003 -->
## Planned
Slice 13 (OPR.0.1.0.13, tool surface and CLI) serves the seven tools over MCP stdio, built with `from mcp.server.fastmcp import FastMCP`.

## What forced the replan
The locked `mcp` 2.3.0 has no `FastMCP`. The module `mcp.server.fastmcp` is a stub that raises "FastMCP was renamed to MCPServer". The audit of slice 13 (iteration 1) caught it. Replan R42, commit 21bd31e.

## What changed
- Slice 13 names `MCPServer` from `mcp.server.mcpserver`, with `MCPServer("hakf")`, `@server.tool()` and `run(transport="stdio")`, in its scope, mini-requirement 4, tasks 3 and 6, and the proof contract.
- No lock change and no `mcp<2` pin.
- The proof contract now requires `tests/unit/test_mcp_stdio.py` to pass with the `[mcp]` extra installed, not only to skip offline. The rebuild is commit 9406d5d.
- Lead decision (audit option A).
<!-- /lore:STORY-0003 -->
<!-- lore:STORY-0004 -->
## Planned
Slice 10 (OPR.0.1.0.10, curator) stages a new version of a logical id as an extension of its matched parent. Slice 15 (OPR.0.1.0.15, golden slice) was specified with a packet assertion over the versions served.

## What forced the replan
The audit of slice 15 (iteration 1) found two faults. An extension never retired its parent, so the rev-3 packet served SOP@v1 ("5 kcal/mol", `valid_to` null) beside SOP@v3 ("3 kcal/mol"). The curator also read `valid_to` from a later clock call than the new version's `valid_from`, so retired and new versions overlapped. Replan R43, commit 520b92f.

Option B, having the store or packet serve the highest version per id, was rejected. It hides the gap instead of recording the retirement in history.

## What changed
- Every staged node with a matched parent (extend or supersede) carries a `{ref: X@vN, valid_to}` patch. At most one version of a logical id is valid at any `as_of`.
- `valid_to` is the new version's `valid_from`, exactly. There is no second clock read and no clamp. A backwards clock escalates `validity_regression`.
- New slice 17 (OPR.0.1.0.17, node `hakf_curator`, order 145, after slice 14 and before slice 15), because slice 10 was already audited.
- Slice 15 depends on slice 17 and re-runs after it. Its requirement 3 scope is corrected to `intra_context`, and the "v1 still served" assertion is made on the whole packet. Its integration files are registered explicitly, with no glob and no `--allow-shared`.
- The golden-slice re-run is recorded at commits 130eb74 and a1b7bfb; slice 15 closed at d907aae.
<!-- /lore:STORY-0004 -->
<!-- lore:STORY-0005 -->
## Planned
Slice 17 (OPR.0.1.0.17) enforces R43's strict clock rule: a child's `valid_from` must not precede its matched parent's, and a backwards clock is never clamped.

## What forced the replan
The builder halted on four pre-existing tests in `tests/unit/test_curator.py`: `test_higher_authority_supersedes`, `test_resolved_flag_narrows_the_node_scopes`, `test_neutral_claim_extends_the_aligned_node_else_builds_a_new_one` and `test_stale_node_bearing_demotion_is_carried_forward_not_lost`. Their `seed()` published the parent with `valid_from` 2026-11-25, the `node_data` default, while the `world` fixture clock was 2026-06-01. Every child therefore preceded its parent. The old `max(now, matched.valid_from)` clamp had hidden this. Replan R44, commit 5e5123b.

## What changed
- Lead decision (builder option a). R43's strict rule stays, and no clamp is restored.
- `seed()` in `tests/unit/test_curator.py` now defaults `valid_from` to T0 (2026-01-01), unless the caller overrides it. This is a fixture correction, and no assertion was changed.
- `test_provenance.py` stays unedited, so its recorded touches are unchanged.
- Checked on a scratch worktree of 520b92f: 4 failed and 416 passed without the change, and 420 passed with 5 skipped with it.
<!-- /lore:STORY-0005 -->
<!-- lore:STORY-0006 -->
**Replan R228 (mission release-0.2.0, slice 03, audit iteration 1, row qitem-20261125143204-de9a1cd8).**

**What failed:** the slice contradicted itself. Discard refuses any bundle with R4 events (R206, RT-206). The EmptySeed recovery told the user to discard an empty seed. But bootstrap stages a node-free seed only when it has escalations, and it adds one R4 event per escalation. So every real empty seed could be neither approved nor discarded, and its demotions never applied. The first build's recovery test hid this by hand-editing bundle.json into a shape bootstrap never produces.

**Decision:**
- Remove EmptySeed. An empty seed is approved like any node-free bundle, so its demotions apply. On the Day-0 ledger they are history lines only.
- Bootstrap's AlreadySeeded now means "the snapshot holds a node", not "revision > 0". This also removes the lockout after a node-free human-edit promote at revision 0.
- Discard is unchanged: it never discards a demotion.

**Lesson:** a recovery path in a spec must be checked against the shapes the producer actually emits, and a test that fabricates its input proves nothing about that path.
<!-- /lore:STORY-0006 -->
<!-- lore:STORY-0007 -->
**Replan R229 (mission release-0.2.0, from the slice 05 audit, row qitem-20261125144910-60acf472, deviation 1).**

**The gap:** `hakf curate` built its Curator with no triage_config. This had been true since v0.1.0. Its Stage B ran on TriageConfig() defaults for temperature and every threshold, while `hakf triage` read config/triage.yaml. A calibrated T* applied by TJ would have reached triage but not curate. No slice owned the gap.

**Decision:** slice 08 (hakf_surface, already editing cli.py, before slice 09 and T5) adds one helper, `_triage_config(root)`, used by both commands. It is CLI wiring only; Curator and the engine are unchanged.

**Lesson:** when a config value gains a real consumer (here T*), check every construction site that should read it, not only the command the slice names.
<!-- /lore:STORY-0007 -->
<!-- lore:STORY-0008 -->
**Replan R230/R231 (mission release-0.2.0, from the slice 07 audit, row qitem-20261125145922-cffe8479).**

**F-A:** the shipped judge prices are 0.0 placeholders marked unverified. The T0 option "run T4 with HAKF_ACCEPT_UNVERIFIED_PRICES=1" would have made every charge $0, so the $5 cap (TJ Q6 A) could never trip: live spend with no cap. The code did exactly what the spec said; the spec was the gap.

**Decision (R230):** a non-positive price is no price. DspyJudge refuses it before spend whatever the override says, validate FAILs on it, and the live preflight checks it (slice 09). T0 now requires TJ to enter real prices; the override only waives a missing citation.

**F-B (R231):** the specs named the charge-row key `usd`; the code uses `cost_usd`. The specs are aligned to the code.

**Lesson:** a cap is only as good as the price it multiplies. Every override that relaxes a guard must be checked against the cap it feeds.
<!-- /lore:STORY-0008 -->
<!-- lore:STORY-0009 -->
**Replan R232 (mission release-0.2.0, slice 10; builder halt, row qitem-20261125153130-1f93c09c).**

**What was wrong:** the red team's RT-201 said the `[judge]` extra could not reach Anthropic, because `anthropic` and `litellm` are dspy extras that are absent from the lock. Resolve accepted that from package metadata alone, and TJ approved a lock-change slice on that basis. The builder read dspy 3.5.0's source and found otherwise: dspy vendors `lm15` and routes `anthropic/` natively. A scratch env built from the unchanged lock resolved `anthropic/` to AnthropicLM with neither SDK installed.

**Decision:**
- No lock change (the lead's ruling, keeping TJ's intent).
- The live preflight now proves the native route.
- The `[judge]` floor moves to the verified dspy 3.5.0 if that is a one-line lock change.

**Lesson:** dependency metadata says what is optional, not what is needed. Verify a "cannot reach X" claim against the code path before planning a lock change. The slice's own "confirm from source first" step caught it before any harm.
<!-- /lore:STORY-0009 -->
<!-- lore:STORY-0010 -->
**Replan R338 (mission release-0.3.0, from the OPR.0.3.0.2 audit; row qitem-20261125170753-38cbc562).**

**What was planned:** slice 02 stores `quarantined_chunks.source_id_sha256` and `section_path_sha256` as plain sha256, and derives the `secret_quarantined` flag id from `source_id_sha256`.

**What forced the replan:** when the source id or section path is itself the secret (for example a URL with credentials as a Slack or GitHub source id), a plain hash of it is a confirmation oracle. The audit reproduced this in all 21 source-id cases. The code followed the spec; the spec was wrong.

**What changed:**
- Every identity hash HAKF stores about quarantined or purged content is now `HMAC-SHA256(instance key, value)`, with a per-instance random 32-byte key at `queue/state/instance_hmac.key` (mode 0600, never logged, printed, copied or snapshotted).
- Applied uniformly, so a row never reveals which field held the secret.
- Fail closed: a missing key with any `purged_*` or `quarantined_chunks` row raises `MissingInstanceKey`.
- Migration: pre-live rows are dropped once and re-derived on the next ingest.
- Placed in slice 05 and slice 09. Slice 02 stayed audited and unchanged.
- Amendment (R338 a): the key file was not git-ignored, so `**/queue/state/` was added to `.gitignore` with a `git check-ignore` test.

**Lesson:** a hash of a low-entropy or secret-bearing field is an oracle. Key identity hashes of sensitive content from the start.
<!-- /lore:STORY-0010 -->
<!-- lore:STORY-0011 -->
**Replan R339 (mission release-0.3.0, from the OPR.0.3.0.3 audit; row qitem-20261125171547-9d59fc25).**

**What was planned:** the connector transport honours `Retry-After` with no cap (decision D-301).

**What forced the replan:** a hostile finite `Retry-After` (99999999 s, or an HTTP-date in year 9999) stalls the connector for years, up to four times per request. Separately, slice 06's Socket Mode `.reveal()` site conflicted with slice 03's single-unwrap test.

**What changed:**
- `MAX_RETRY_AFTER_S = 300`. A larger finite value raises `ConnectorError` (id and path only) at once, without sleeping. The cursor does not move, so the next run resumes.
- Zero, negative or past-date values sleep 0 s. Non-finite or unparseable values keep the exponential fallback.
- Slice 03 was recompiled in place (status `audit_failed` kept).
- Slice 06 must widen `test_only_the_urllib_transport_unwraps_a_secret` to exactly its one `SocketModeClient` reveal site.

**Lesson:** an externally supplied wait time is an input to bound, not a value to obey.
<!-- /lore:STORY-0011 -->
<!-- lore:STORY-0012 -->
**Replan R340 (mission release-0.3.0, found by the OPR.0.3.0.5 builder; mission NOTES.md).**

**What was planned:** nothing explicit. The bench copied a whole instance root.

**What forced the replan:** `bench.py` copytrees the whole instance root, so a bench copy carried `queue/state/instance_hmac.key`. That breaks R338, which says the key is never copied.

**What changed:**
- Every instance copy excludes all of `queue/state/`, not only the key. A copy that kept quarantine rows without the key would trip `MissingInstanceKey`, and no copy needs connector state.
- One helper, `copy_instance`, in `bench.py`, used by every bench instance copy, with tests and a grep guard.
- Slice 10 carries the change. Slice 11's post-run check asserts that the run directory holds no `queue/state/` and no file with the key's bytes.
- Slice 05 was unchanged.

**Lesson:** a security rule written as a prose "never" needs a test that a copy path cannot violate it.
<!-- /lore:STORY-0012 -->
<!-- lore:STORY-0013 -->
**Replan R341 (mission release-0.3.0, from the OPR.0.3.0.9 audit; row qitem-20261125190523-6ff1159f, deviation 5, probe P2).**

**What was planned:** a node purge removes "that node". The build deleted and denylisted every chunk of every source the node cites.

**What forced the replan:** the purge destroyed unrelated nodes' chunks and pending work items, wrote `purged_sources`, so unchanged unrelated content could never be re-ingested, and did not disclose any of it in the plan.

**What changed:**
- A node purge removes only the chunk rows the node was built from: the `work_items` whose payload `(source_id, section_path)` matches the node's provenance (narrowed by `quote_snippet`), and the `processed_chunks` joined to them by `chunk_hash`.
- A node purge writes no `purged_sources` row. A source purge is unchanged.
- The plan gains `chunk_unrelated`, which is 0 for a source purge.
- No schema change. Slice 09 was recompiled in place (`audit_failed` kept).

**Lesson:** "remove that node" must say which rows it touches. A destructive scope needs a disclosed count before it runs.
<!-- /lore:STORY-0013 -->
<!-- lore:STORY-0014 -->
**Replan R342-R344 (mission release-0.3.0, from the OPR.0.3.0.9 audit; row qitem-20261125193113-6ff84907, deviations 4 and 5).**

**What was planned:** purge scrubs a bundle's trust-ledger reason only when a retained snapshot proves the bundle held a target. `hakf compile` takes no lock.

**What forced the replan:**
- Once retention prunes the snapshot that proved a bundle held a target (the normal case), the scrub cannot find that bundle. Its `HistoryRow.reason`, which can quote content, survives in every retained `trust_ledger.json`, so US-314's intent fails.
- A compile racing purge step 1 can rewrite a pre-purge `graph/.compiled`.
- Separately, `purge.py` imports upward from the store layer, a layering back-edge the ledger refuses as a cycle (R344).

**What changed:**
- R342, option (a): during a purge, a `HistoryRow` whose `bundle_id` is removed or listed in no retained manifest gets `reason = purged:<purge_id>`. This over-scrubs old approval reasons, and it is disclosed as the plan count `ledger_rows_unattributable`. Rejected: a durable bundle-to-node index (new persistent state), and documentation only.
- R343: `hakf compile` takes the store lock and refuses with `PurgeInProgress` while a journal exists.
- Both went into a new slice 13 (`13-purge-ledger-scrub`, order 95), which slice 11 now depends on. Slice 09 stayed audited.
- R344: the layering clean-up is deferred to v0.4.0.

**Lesson:** a scrub that depends on state retention is allowed to drop must be designed so that dropping the state does not defeat it.
<!-- /lore:STORY-0014 -->
<!-- lore:STORY-0015 -->
**Replan R31-27..R31-33 (mission release-0.3.1, from the architect's amendment A1-A10; commit 88588f3, HACF-Replan-Of OPR.0.3.1.3).**

**What was planned:** the chem-cat-opt-v1 corpus slices 03-05 were to be authored from scratch, with the DOI-grant, the gold graph and the NLI pairs written by the build seat.

**What forced the replan:**
- TJ supplied an external seed corpus (Gemini's draft, ten seed nodes, three edges, ten NLI pairs) as the starting draft. The architect's review found defects in it: quotes that were not verbatim in the paper text, numbers that did not match their sources, a fabricated source hash, a restricted node tied to a named real company (Terray), and NLI labels that did not match the NLI schema.
- Its licence header (`CC-BY-4.0`) did not match the per-source licence, which for Gee is CC BY 3.0 Unported.

**What changed:**
- Slices 03, 04 and 05 were recompiled in place, before any of them started. Slices 01 and 02 were unchanged, and slice 03 remained the only holder of the DOI network grant.
- Quotes are located verbatim in the main text before use. Seed numbers are checked against a NOTES table. Two numeric claims were dropped as unsupported.
- Each seed node is split into a Context-only paper node and a policy-cited kinetic node. Every gold node is HITL.
- The restricted node is a synthetic example-org node with no DOI and no paper quote.
- The seed NLI labels were mapped onto the NLI schema (entailment, contradiction, neutral), and the pairs were re-grounded on Context nodes.
- No `src/` change (R31-07).

**Lesson:** an external draft is input, not specification. Where it conflicts with the slice SPEC, the SPEC wins, and its text is held to the same quote, licence and naming rules as authored text.
<!-- /lore:STORY-0015 -->
<!-- lore:STORY-0016 -->
**Replan of OPR.0.3.1.6, R31-34 (mission release-0.3.1, from the slice 07 audit finding and TJ's advisor row; commit 90c660f, HACF-Replan-Of OPR.0.3.1.6).**

**What was planned:** G6, the 32-reader snapshot-isolation test in the Golden 8 file, joined each reader thread with `join(timeout=30)` and used `Barrier(timeout=30)`, as US-317 specified.

**What forced the replan:**
- Those timeouts were a hidden wall-clock bound on a test that normally takes 40-56 s. Under CPU contention, reader-0 was still running at 39.13 s, so G6 failed with no defect present.
- The audit found the flake in slice 07's run, and it matched the slice 06 audit row.

**What changed:**
- A new test-only slice 08 (`g6-hang-detection`) replaces the bound. A thread counts as progressing only when it completes a stage (the pre-barrier read, passing the barrier, each post-promote read, or the promote returning). Reads inside the wait-for-promote loop do not count.
- The main thread polls and fails only when no stage has completed for `STALL_S = 120` s while threads are still alive. The failure message names each live thread and its last stage.
- The barrier has no timeout, a failing thread calls `barrier.abort()`, and threads are daemon threads, so a real deadlock fails the test and pytest still exits.
- US-317's assertions stand. Slice 06 is unchanged. No `src/` diff (R31-07). The run time is still never asserted.

**Lesson:** a timeout on a test is a bound on total time, and under load it measures the machine, not the code. Bound the absence of progress instead.
<!-- /lore:STORY-0016 -->
<!-- lore:STORY-0017 -->
**Replan 53a4294: slice 07 (OPR.0.3.2.7) for D32-0401 and D32-0402 (mission release-0.3.2, from the slice 04 audit and the slice 04 NOTES defect entry; `HACF-Replan-Of: OPR.0.3.2.4`).**

**What was planned:** `_kinetic` in `src/hakf/curate/synth.py` rewrote the Kinetic Projection section on each new version, and `watch_slack` in `src/hakf/cli.py` stopped on a signal through `Event.set`. ADR-0023 (which records R31-07) says test and eval releases never change `src/`, and a failing new test stops the slice for a lead replan.

**What forced the replan:**
- **D32-0401:** synthesis dropped the Kinetic Projection body when it wrote a new version, so two superseding claims were lost. The slice 04 audit recorded this as two strict xfails in the mutation routing tests.
- **D32-0402:** the `watch_slack` signal handler called `Event.set`, which can deadlock on the lock that `wait()` holds.
- Fixing either needed `src/`. TJ granted a one-time, scoped exception to ADR-0023 for exactly these two changes (advisor row `qitem-20261126195134-c24c136be114e911`), recorded as ADR-0028, PROPOSED.

**What changed:**
- A new slice 07 runs through the full light red team (nine findings, all accepted), resolve, execute and audit. The mission spec records the exception, quotes TJ, and scopes the mission-close `src/` check to the two files and the named definitions.
- `_kinetic` keeps a non-blank body and only updates, restores or appends the Owner and Authority lines. The two strict xfails are plain regression tests.
- `watch_slack` sets a plain flag on a `_WatchStop` nested in `watch_slack`, which the poll loop checks.
- No other slice changed `src/`, and `uv.lock` did not change. The cassette digests did not move.

**Lesson:** a rule against changing shipped code is only as good as its exceptions. Record each exception with the human's words, scope it to named definitions, and let the mission-close check enforce that scope.
<!-- /lore:STORY-0017 -->
