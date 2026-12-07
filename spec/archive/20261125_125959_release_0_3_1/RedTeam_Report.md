---
hacf_schema: 1
hacf_type: RedTeamReport
target: spec/active/Draft_PRD.md (HAKF v0.3.1 SuperPRD) + HAKF_Living_Master_Plan.md (v0.3.1 section, test/eval rules block, uncommitted)
author: spec-red-team@metis-hakf-hacf
row: qitem-20261125204047-a7788b82
base: 2178438 (feature/hakf-v0.3.1)
date: 2026-11-25
---

# Red Team Report: HAKF (Metis) v0.3.1

**What this is for:** the input to `/hyper-resolve` for v0.3.1. Each finding has an id, a severity, the
section it hits, the evidence and a concrete recommendation. The master-plan findings are in their own
group (MP-xx) at the end.

## How this was checked
- **Code:** I read `src/` and `tests/` directly with grep. The code graph is `stale_index`: it was built at
  8df6ad7, but HEAD is 2178438. So the blast radius comes from `hyper_ledger.py impact` plus git, as the
  skill says.
- **Validate:** `hakf validate` was run twice on scratch copies of `examples/reaction-screening`, not
  on the repo copy:
  - as checked in: `valid`, exit 0;
  - with `graph/` removed: `FAIL snapshot manifest hashes: ... graph/.compiled/revision.json is
    missing: the store is not initialised`, exit 1.
- **Timing:** the Tier A-fast files that already exist (`test_git_store`, `test_canon`,
  `test_context_packets`, `test_surface`, `test_triage`, `test_trust`, `test_stage_a`) took **5.12 s**
  wall for 220 passed (`UV_OFFLINE=1 uv run --frozen pytest -q -p no:cacheprovider …`, one run, this
  machine).
- **Papers:** I read the 10 CC BY PDFs plus the duplicate ACS Catal PDF with `pdftotext`, into the
  scratchpad only. I did not open the two CC BY-NC-ND PDFs or the CC BY preprint 15006440.
- **Lore:** `hyper_lore.py list` shows that every node is `PROPOSED`, `origin: agent`. That includes
  ADR-0002, 0003, 0004, 0008 and 0012, which the Draft cites. So no lore node binds under R23. The
  Draft's binding constraints come from TJ's decisions in the run record, and they are respected below.
- **Commands not run:** the full suite and the network.

## Count by severity
| Severity | Draft | Master plan | Total |
|---|---|---|---|
| Critical | 2 | 0 | 2 |
| High | 8 | 1 | 9 |
| Medium | 9 | 1 | 10 |
| Low | 6 | 4 | 10 |
| Info | 1 | 0 | 1 |

---

## Findings on the Draft PRD

### RT31-01 — CRITICAL — US-313, §5.1 instance layout, §6: `hakf validate` fails on an uninitialised instance, so US-313 cannot pass as written
- **Evidence:** the Draft says "validate initialises the store, so it must never run on the repo copy". It
  then requires the checked-in instance to have **no** `graph/.compiled` or `graph/.snapshots`, and the
  test on a copy to give exit 0 and `valid`. In fact:
  - `validate` initialises nothing. `_store()` only builds a `GitMarkdownStore` (`src/hakf/cli.py:107-110`,
    and `__init__` at `src/hakf/store/git_markdown.py:135-158` writes nothing).
  - `_verify_manifests` **fails** when the pointer is missing (`src/hakf/cli.py:286-290`).
  - I reproduced this; see "How this was checked".
- **The pattern it breaks:** `reaction-screening` tracks `graph/.compiled/revision.json`, `graph/.lock`
  and `graph/.snapshots/0/*` (`git ls-files examples`). That is the R21 rule: "`hakf init` output plus
  connectors and sources" (`tests/unit/test_example_instance.py:1`).
- **A second break:** `make_world` builds `GitMarkdownStore(root, clock)` with no init
  (`tests/integration/conftest.py:114-123`). So every Golden 8 test that starts from an uninitialised
  chem-cat copy fails at the first `current()`.
- **Recommendation:**
  - Ship `examples/chem-cat-opt-v1/graph/` at revision 0, exactly as `hakf init` writes it. This mirrors
    `reaction-screening` and R21.
  - Drop the "no `graph/.compiled`" assertion from US-313.
  - Replace it with: "validate on a copy prints `valid`, and the checked-in `graph/` holds only
    revision 0 (`git ls-files` shows no `.snapshots/1`)".
  - Correct the rationale in §6 and US-313. The real reason not to run verbs on the repo copy is that
    `bootstrap`, `ingest`, `compile` and `approve` write state. `validate` is read-only.

### RT31-02 — CRITICAL — US-311, §2.2 gold graph, §5.1: gold provenance cannot match connector `source_id`s, and a mismatch is skipped without warning
- **Evidence:**
  - `LocalFsConnector` sets `source_id=f"local_fs:{resolved}"`, where `resolved` is the **absolute**
    path (`src/hakf/connectors/local_fs.py:177`). An authored `gold/nodes/*.md` therefore cannot carry a
    `source_id` that matches the tmp copy the tests run in.
  - Writing the author's absolute path into a committed file would also put a home-directory path in
    git.
  - The provenance gate silently `continue`s when a `source_id` is not among the supplied sources
    (`src/hakf/gates/provenance.py:61-63`). Gold nodes with a mismatched id would pass the gate without
    their quote or hash ever being checked.
  - That undermines G5, which needs the judges to REJECT a "must" → "may" quote change, and anything
    that relies on the judges' `provenance_grounded` check.
- **Recommendation:**
  - Gold files carry a root-relative id, for example `local_fs:sources/papers/<slug>.md`.
  - `publish_gold(root)` rewrites each one to `local_fs:{(root/rel).resolve()}` before staging.
  - US-311 adds two tests:
    - (a) after publishing on the tmp copy, `gates.provenance.check` against the connector's own
      envelopes reports `ok` with **every** `source_id` found (assert none was skipped);
    - (b) no file under `gold/` contains an absolute path (`/home/`, `/Users/`, `/tmp/`).

### RT31-03 — HIGH — US-319, §5.5 G3: the G3b numbers are not in any corpus paper, and no paper reports ee
- **Evidence:**
  - "22.5 kcal/mol", "28.0 kcal/mol", "ee ≥ 90.0 %" and "ee ≥ 80.0 %" are Gemini's numbers.
  - Across the 10 paper texts:
    - `grep` finds **no** 22.5 or 28.0 kcal value;
    - **no** enantiomeric-excess value appears in any paper. "Enantioselectivity" appears only as a
      dataset name in ACS Catal.
    - Only ANIE, Chem Sci and Nat Commun mention kcal at all.
  - US-319 says the strings are routed "against corpus nodes". Putting them in a Context node would
    invent a chemistry fact and cite it to a paper. That breaks US-309 ("every number in a paper source
    is in the paper's text") and TE Q3.
- **Recommendation:** split G3b into two parts.
  - **(a) Corpus divergence.** Take a real kcal value from a gold node (for example the AIMNet2-NSE IRC
    MAD) and a real % value (for example the Pennel 20 % soluble yield). Mutate each, and assert
    `CONTRADICTION/numeric`.
  - **(b) Gemini literals.** Keep 22.5 → 28.0 kcal/mol, ee 90 → 80 % and 22.5 kcal/mol ≈ 94.14 kJ/mol as
    in-test claim/reference strings that belong to **no** node and cite no DOI.
  - State in the test docstring that (b) is synthetic.

### RT31-04 — HIGH — US-310, US-319, §5.5 rule "fix in scope": the papers' unit spellings are not parsed, which hides governance leaks and invites an overnight product change
- **Evidence:**
  - `_UNITS` knows `kcal/mol`, `kJ/mol`, `eV`, `hartree`, `%`, °C/K, mass and volume
    (`src/hakf/curate/quantities.py:7-23`).
  - The papers write `kcal mol−1`, with a U+2212 minus (ANIE l.390 and others). Å, bar, h, ppm and R² are
    not units at all.
  - Consequences:
    - (a) A Context node that restates "1.17 kcal mol−1" yields the bare number 1.17 with no dimension.
      `numeric_divergence` then ignores it, so G3b(a) fails, and §5.5 makes that failure "a finding
      whose fix is in scope". A seat would then add units to `quantities.py` at 3 a.m. That is a product
      behaviour change in a release whose intent says it "ships no new product behaviour".
    - (b) US-310's guard ("no quantity with a unit in any Kinetic projection") cannot see "R² below
      0.7", "34 bar" or "kcal mol−1". The chemistry/governance split is enforced only for the units the
      product happens to know.
- **Recommendation:**
  - (a) Restated facts in `sources/papers/` and in gold nodes use the product's unit spellings
    (`kcal/mol`, `kJ/mol`, `%`). A test asserts that every number followed by a unit-like token in a gold
    Context node parses with a dimension. Verbatim quotes keep the paper's spelling, so G3b never uses a
    quote as its reference sentence.
  - (b) Strengthen US-310: Kinetic projection fields (`owner_role`, `decision_authority`, `triggers`,
    `steps_ref`, and any extra key) contain **no digit**, except in version or node-id tokens. This
    simple rule needs no unit table.
  - (c) Any change to `quantities.py` is out of scope for v0.3.1; see RT31-07.

### RT31-05 — HIGH — US-310, §2.2, §6: provenance belongs to the node, not to a projection, so "the Kinetic projection's provenance" cannot be tested
- **Evidence:**
  - `Node.provenance` is a single list (`src/hakf/core/models.py:81`). `ContextProjection` and
    `KineticProjection` carry no provenance of their own.
  - `kinetic_sop` and `decision_record` **require** `context_projection.summary` and both dimensions
    (ADR-0003; `_data/canon/templates/kinetic_sop.yaml`, `decision_record.yaml`).
  - So a governance node has to say something in its Context projection. The Draft says neither what
    that is nor which source grounds it. It also says "DO NOT put governance fields in a Context
    projection", which a required Context summary of an SOP sits awkwardly with.
- **Recommendation:** define the split at node level.
  - **Context-only `domain_concept` nodes** cite only `sources/papers/*.md` and hold the chemistry facts.
  - **Every node whose `dimensions` include `kinetic`** (`kinetic_sop`, `decision_record`) cites only
    `sources/policy/*.md`, in **all** of its provenance. Its `context_projection.summary` names the
    situation the policy applies to, in words, with no number and no paper claim (see RT31-04b).
  - **The chemistry→governance link** is carried only by the `inter` edge.
  - US-310's test becomes four node-level checks:
    - the source directory of each node's provenance, by template;
    - no DOI in policy sources;
    - no digit in Kinetic fields;
    - no digit in the Context summary of a kinetic-bearing node.
  - This also keeps TJ v0.1.0 Q4 B and Q8 A (ADR-0003) intact.

### RT31-06 — HIGH — §5.5 G4: the supersession scenario breaks the chemistry/governance split and will not route as written
- **Evidence:**
  - (a) "A policy `decision_record` (4) contradicts a `doc` (2) node → supersede" means a synthetic
    policy source writes a new **Context** version of a paper-derived node. That puts non-paper text in
    a chemistry Context projection (TE Q3), and the new version cites a policy file (US-310).
  - (b) An unratified `decision_record` source is downgraded to `doc`
    (`src/hakf/connectors/local_fs.py:172-174`). The example's `ratifications.jsonl` holds only the canon
    init, so the policy file arrives with authority 2 and G4 routes to `ESCALATE_TO_HUMAN`, not to
    supersede.
  - (c) The equal-authority case needs a `transcript` source, but the §5.1 layout has no
    `sources/transcripts/` root.
- **Recommendation:**
  - Run G4 inside governance. An older policy `doc` (authority 2) SOP is contradicted by a newer policy
    `decision_record`, which the test ratifies through `World.ratify` (`human:test-steward` with the
    injected confirmer, as the golden slice does). The result supersedes on the **kinetic** dimension.
  - For the equal-authority case, add a synthetic `sources/transcripts/*.vtt` root (`transcript`, 2) that
    contradicts a policy `doc`.
  - A build seat never writes a ratification record into the checked-in `ratifications.jsonl`, because
    that is a human verb (ADR-0007).

### RT31-07 — HIGH — §3 slice 05, §5.5 rules, Risks: "the root-cause fix is in scope of slice 05" lets an overnight seat change audited store, surface or triage code
- **The issue:** the release's intent is "no new product behaviour". The modules named
  (`store/git_markdown.py` read path, `mcp_server.py` ACL, `quantities`) carry ADR-0008 and ADR-0014 and
  the R304 read retry. A Golden 8 test can also fail because **the test or the corpus is wrong**:
  RT31-03, RT31-04 and RT31-06 are three such cases. A seat fixing the product so a mis-specified test
  passes is the likeliest failure.
- **Recommendation:**
  - When a new Golden 8 test fails, slice 05 **stops that test**. It marks the test `xfail(strict=True)`
    with the defect id, writes the repro and root-cause analysis in NOTES, and hands the row to the lead.
  - The lead decides on a replan: a separate fix slice with its own red-team note and an audit of the
    touched ledger node.
  - Only one fix may stay inside slice 05: one confined to `tests/`. Any `src/` diff in slice 05 fails
    the audit unless the lead's replan names it.
  - This keeps "a failing test proves it" without letting the test author also be the judge of the fix.

### RT31-08 — HIGH — US-317, §5.1 concurrency design: G6 has two flaky assertions and a shared, non-thread-safe clock
- **Evidence:**
  - (a) "Both revisions observed at least once": the barrier releases readers and the promoter together.
    Nothing forces any reader to resolve the pointer before `os.replace`
    (`git_markdown.py:408-414`), so revision N may never be seen.
  - (b) `World.clock` is a `FixedClock` that advances 1 minute on every `now()`
    (`src/hakf/core/clock.py:40-44`), and `store.read` calls `now()` as `as_of` on every read
    (`git_markdown.py:248`). With 32 threads × hundreds of reads:
    - the clock jumps by days;
    - the unlocked `+=` loses updates;
    - the promote's `created_at` and `valid_from` depend on the interleaving.
    The test becomes non-deterministic in what each read is entitled to see.
  - (c) A "< 5 s" wall-clock assertion inside a unit test fails under load (CI, a laptop on battery, the
    full suite running in parallel later). It is also an enforced timing gate in a release that enforces
    none (TE Q4).
- **Recommendation:**
  - Each reader performs one read **before** the barrier and asserts revision N. The promoter waits on
    the barrier, then promotes.
  - Readers use a `Surface` with a separate zero-step `FixedClock`, or an explicit `as_of`.
  - Replace "< 5 s" with bounded work (a fixed read count after the promote) plus a generous timeout
    (`thread.join(timeout=30)` fails loudly). Record the elapsed time in the test output, not in an
    assertion.
  - Keep "20× locally before PASS", and also run it once with the CPU contended (for example with the
    full suite running in another shell).

### RT31-09 — HIGH — US-308, §5.7: the DOI grant's outcome rules do not say how a licence is matched, so it can produce a false `verified` or a false `mismatch`
- **Evidence:**
  - The ANIE PDF states only "Creative Commons Attribution License", with no version.
  - Publisher pages carry several CC mentions: site footers, related-article cards, and figure or
    dataset licences.
  - ACS and Wiley route `doi.org` through cookie-setting redirects and bot challenges. A plain
    `curl -sSL` with no cookie jar can loop to `--max-redirs` or land on a 200 OK challenge page.
  - "Version matches" has no defined source, so the risk runs both ways: `verified` from a footer link,
    or `mismatch` from a dataset's CC0 badge.
- **Recommendation:** pin the procedure in §5.7.
  - **Matching:** the licence comes from the article's licence metadata or its licence statement. In
    order:
    - `<meta name="dc.rights">` or `citation_license`;
    - JSON-LD `license`;
    - the `<a href>` inside the article's licence or permissions block.
    The **version comes from the CC URL path** (`/licenses/by/4.0`, `/by/3.0`). The matched string and
    its URL go into NOTES.
  - **Ambiguous evidence:** a page with no article-level match, or with conflicting CC URLs, is
    `refused` (TJ T2), never `verified`.
  - **Fetch limits:** a session cookie jar in the scratchpad, deleted afterwards, plus
    `--max-redirs 10` and `--max-time 30`.
  - **Attempts:** one "attempt" is a single `curl` run including its redirects.
  - **robots.txt** is **not** fetched. It is outside the grant, and TJ's grant is the authority for these
    10 human-directed reads. NOTES say so.
  - **Challenges:** a challenge page is detected by status plus known markers (`cf-chl`,
    "Just a moment") and is classed `refused`.
  - **Headers:** the User-Agent is generic, with no name, email or project.
  - **Failures:** if any step fails, the seat stops and records it. It does not retry beyond 2 attempts
    (the R201 A pattern).

### RT31-10 — HIGH — US-308, US-309, US-314, §5.6: three of the 10 PDFs are Accepted Manuscripts, and two of those name no DOI
- **Evidence:**
  - `d6dd00315j.pdf` (Pennel, published 10 Sep 2026), `d6dd00527f.pdf` (TL-ChemBO, 14 Sep 2026) and
    `winston.pdf` (Gee) are all RSC "Accepted Manuscript" PDFs.
  - The texts of Pennel and TL-ChemBO do not contain their own DOI. The file-to-DOI mapping for them is
    an assumption.
  - The landing page will show the **version of record**. Its wording, page numbers and section numbers
    may differ, so "verbatim" quotes and the page and section records in NOTES may not match what a
    reader finds at the DOI.
- **Recommendation:**
  - Slice 03a's verification also checks that the **title and first author** on the landing page match
    the local PDF. A mismatch is `mismatch`.
  - ATTRIBUTION.md and the frontmatter of each paper source record the version used, for example
    `version: "Accepted Manuscript, published online 2026-09-10"`.
  - Quotes from an Accepted Manuscript are attributed to it.
  - The audit's spot-check uses the same PDF.

### RT31-11 — MEDIUM — §5.1 gold graph sizing (coupling examples), §5.6: two of the three coupling examples misstate their papers
- **Evidence:**
  - **AIMNet2-NSE** *is* an MLIP for open-shell systems. Its stated coverage is 14 main-group elements,
    and it lists transition metals as future work (ANIE l.196, l.915-916). So "open-shell or charged
    species outside the MLIP's validated domain" contradicts the paper.
  - **Dalmau's "R² threshold of 0.7"** is the line for a meaningful xTB-vs-DFT **descriptor
    correlation** (ACS Catal l.144). It is not a screening model's R², so "descriptor-model R² < 0.70 →
    hold before using the model" misstates it.
  - Also, §5.6 says the AIMNet2-NSE "IRC MAD vs ωB97M-D3(BJ)" framing is unconfirmed. It is
    confirmed: ANIE l.384-390 gives the overall MAD across the IRC profiles of the test set against
    ωB97M-D3(BJ) single points as 1.17 kcal mol−1. Separately, the ANIE row of the §5.6 table is missing
    a cell separator.
- **Recommendation:**
  - Rewrite the AIMNet2 coupling as: "species containing elements outside AIMNet2-NSE's 14 trained
    elements (for example a transition metal)" → synthetic policy: escalate to DFT, HITL.
  - Rewrite the Dalmau coupling as: "a cheap-method descriptor whose correlation with DFT falls below
    R² 0.7" → synthetic policy: do not use that descriptor for screening until it is reviewed.
  - Fix the ANIE row.
  - Add to the slice's NOTES a one-line check per coupling: what the paper says versus what the policy
    says.

### RT31-12 — MEDIUM — US-314, §6: ATTRIBUTION does not yet meet every CC BY 4.0 and 3.0 term, and does not say these files are not MIT
- **Evidence:**
  - CC BY 4.0 §3(a)(1)(A) requires keeping **the copyright notice**, the licence notice, the disclaimer
    notice and a URI to the material, as well as indicating changes. US-314 lists the authors, title,
    venue, DOI, licence and "changes were made", but not the copyright notice. Examples: "© The
    Author(s) 2026" (Nat Commun); "© 2025 The Author(s). … published by Wiley-VCH GmbH" (ANIE).
  - CC BY 3.0 Unported §4(b) (Gee) requires the title, the URI and, for an adaptation, a credit that
    identifies the use. Note also the exact name: "3.0 Unported".
  - The repo is MIT (`LICENSE`). Without a statement, a reader may take the corpus files to be under
    MIT.
- **Recommendation:**
  - Each ATTRIBUTION entry adds:
    - the `copyright_notice`, verbatim from the PDF;
    - the licence name and URL as published (the 3.0 entry says "CC BY 3.0 Unported");
    - "no warranties are given; see the licence";
    - "adapted: facts restated, quotes verbatim".
  - The instance NOTICE and the `evals/fixtures/chem_cat_opt_v1/NOTICE` state that the third-party
    portions are under their CC BY licences, not the repo's MIT licence, and that no endorsement is
    implied.
  - The US-314 test checks that each field is present.

### RT31-13 — MEDIUM — US-309, §2.2 quote budget: the guard counts only `> ` blockquotes, so copying outside them goes unnoticed
- **Evidence:** the ≤ 40-word and ≤ 5-quote rule is counted only on `> ` blockquotes in
  `sources/papers/*.md`. Text copied verbatim into restated facts, node summaries, gold `sections` or the
  NLI premises is not counted. CC BY allows adaptation, so this is a fidelity and restraint risk, not a
  legal one. It still defeats TE Q3's "derived facts plus short quotes".
- **Recommendation:**
  - Add an **audit-time, local, uncommitted** overlap check. Using `pdftotext` on the 10 PDFs in the
    scratchpad, find the longest run of consecutive words shared between the paper and any committed
    corpus file (`sources/papers`, `gold/`, the jsonl), outside the blockquotes. Fail at ≥ 12 words.
  - Record the result in the slice NOTES. No paper text is committed, and the script is not committed
    either. It is a one-off audit command, like the grant.
  - Apply the quote budget to `quote_snippet`s in `gold/` too.

### RT31-14 — MEDIUM — US-315: contradiction and neutral hypotheses are false statements tied to a named DOI
- **The issue:** a row that pairs `source_doi: 10.1039/...` with a deliberately false hypothesis can be
  read later, without its context, as a claim the paper's authors made.
- **Recommendation:**
  - Add a field `hypothesis_origin: "synthetic"`, required on every row (or on all non-entailment rows).
  - State in the fixture NOTICE that hypotheses are written by the HAKF authors and are not claims of
    the cited authors.
  - The schema test asserts both.

### RT31-15 — MEDIUM — US-305, US-306, US-307, §5.4 DOI scan: the corpus guard is not hermetic and has false-positive and false-negative paths
- **Evidence and fixes:**
  - **(a) Not hermetic.** "Tracked or untracked" files under `examples/` include gitignored local state
    (`**/queue/state/`, `__pycache__`, a leftover `graph/.staging`). The test can fail on one machine and
    pass on another. **Fix:** scan `git ls-files -co --exclude-standard -- examples evals`.
  - **(b) Query strings in URLs.** Final landing URLs can carry them (for example ACS
    `?cookieSet=1`). The regex keeps `?…` in the DOI, which then fails the allowlist. **Fix:** cut at `?`
    and `#`, and URL-decode `%2F` before comparing.
  - **(c) Self-test forms.** The self-test names `/vN` and `_vN`. The actual NC-ND file is
    `chemrxiv-2025-kdg6n-v2` (hyphen), and old-style ChemRxiv uses `.v1`. Prefix matching catches both,
    but the self-test should prove it. **Fix:** add `-v2`, `.v1` and upper-case forms.
  - **(d) PDFs not yet added.** "No PDF" uses `git ls-files`, so an untracked PDF dropped into
    `examples/` is caught only once it is staged. **Fix:** also fail on any `*.pdf` on disk under
    `examples/` and `evals/`.
  - **(e) No `.git`.** If the test runs without a repository (for example from an sdist), it errors.
    **Fix:** skip with a stated reason instead.

### RT31-16 — MEDIUM — §5.1 Golden 8 harness: `make_world(example=…)` alone breaks on chem-cat, and chem-cat has no held-back sources
- **Evidence:**
  - `make_world(hold_back=True)` unlinks `LATER_SOURCES`, which are reaction-screening paths
    (`conftest.py:41-44`, `:117-119`). On chem-cat that raises `FileNotFoundError`.
  - `World.add_source` copies from the module constant `EXAMPLE` (`conftest.py:67-70`).
  - `SOP_ID` and `RESTRICTED` are reaction-screening ids.
  - G2 ("next `curate` with `resolves=`") and G4 need a source that arrives **after** the seed, but the
    Draft names none for chem-cat.
  - `tests/live/replay.py` and `test_live_replay.py` import this conftest. The ledger impact of
    `conftest.py` includes `hakf_live`.
- **Recommendation:**
  - `World` stores its `example`, and `add_source` copies from it.
  - `hold_back` takes the per-example tuple of later sources, with a default equal to today's
    `LATER_SOURCES`.
  - Chem-cat constants live in `test_e2e_golden_8.py`.
  - The Draft names chem-cat's later sources: one gap-closing paper-fact source for G2, the ratified
    decision record for G4, and the transcript for G4.
  - The audit runs `test_golden_slice.py` and `test_live_replay.py` unchanged and confirms both pass.

### RT31-17 — MEDIUM — US-320, §5.4 `evals/time_offline.py`, §2.2 OQ-TE4: the command as written fails under plain `python3`, the tier map leaves out a marker, and a single run is not a baseline
- **Evidence:**
  - (a) The system `python3` here has no pydantic (`ModuleNotFoundError: No module named 'pydantic'`).
    `python3 -m evals.time_offline` imports `evals/__init__.py`. If that imports `evals.schemas`
    (pydantic) or `hakf`, the documented command fails.
  - (b) `pyproject.toml` declares **three** markers: `live`, `live_offline` and `extras`. The tier map
    covers two of them.
  - (c) One serial run gives one sample, and it is taken on whatever load the machine has. The 60.01 s
    baseline includes `uv` startup.
- **Recommendation:**
  - Make `evals/__init__.py` empty and `time_offline.py` stdlib-only (subprocess plus time). Better
    still, document `uv run python -m evals.time_offline`. A test runs it under `sys.executable -I` with
    no third-party imports allowed.
  - The tier map states that `extras` belongs to none of the tiers: it is run separately in
    `.venv-extras` with `-m extras`.
  - `time_offline` runs **3** times and records the median and minimum, plus:
    - pytest's own `in N s` figure as well as the wall time;
    - the CPU model, `nproc`, the Python and `uv` versions, and the 1-minute load average at the start.
  - A test asserts that every Tier A-fast path exists.
  - For scale: the existing A-fast files took 5.12 s, so 15 s leaves room for the Golden 8 and the guard.

### RT31-18 — MEDIUM — US-312, §5.1: `inter` edge validation does not tie an endpoint's dimension to the node's own dimensions
- **Evidence:** `validate_edge` checks only that an `inter` edge has both a `context` and a `kinetic`
  endpoint (`src/hakf/core/templates.py:269-270`). It never checks that the endpoint's node has that
  dimension. A Context-only `domain_concept` could be authored as the `kinetic` end, and the compiler
  would accept it. That silently breaks the TE Q3 split and the ADR-0003 rule the coupling must keep.
- **Recommendation:** a gold-graph structure test, with no product change.
  - For each `inter` edge, every endpoint's `dimension` is in its node's `dimensions`.
  - The context end is a Context-only paper node.
  - The kinetic end is a `kinetic_sop` or `decision_record` built from policy sources.
  - At least one `kinetic_sop` has non-empty `self_cross_relations`.

### RT31-19 — MEDIUM — US-318 G8b: authored text could leak the restricted node, and the test does not look there
- **Evidence:** ADR-0008's "edges need all endpoints" already removes the `inter` edge for a `public`
  reader (`git_markdown.py:277-286`), so G8b is a regression test of existing behaviour. The live risk is
  **authoring**: the public SOP's own `triggers`, `sections`, `canonical_terms` or provenance could name
  the restricted node's id, its title or `sources/restricted/...`. The test checks only the restricted
  node's own fields in structured output.
- **Recommendation:**
  - Serialise each of the four responses to JSON and assert that none of the restricted strings appears
    anywhere in it: the id, title, summary, quote snippets, source path and edge id.
  - Add a gold-authoring test: no `public` node's file contains the restricted node id or the
    `sources/restricted/` path.

### RT31-20 — LOW — US-302, §5.4 `config/evals.yaml`: the transcription is not "every Gemini number"
- **Evidence:** Gemini's row reads "ACL & Canon Leakage Rate". The Draft has only `acl_leak_rate`, and it
  drops the stretch column without saying so. "No numeric literal outside the loader defaults" implies
  thresholds kept in code as defaults, which contradicts "never in code".
- **Recommendation:**
  - Add `canon_leak_rate: {max: 0.0}`.
  - State that the stretch targets are deliberately omitted, or add them under a `stretch` key.
  - The loader has **no** numeric defaults: a missing key is an error.

### RT31-21 — LOW — US-306: "exactly 10 entries" is hard-coded
- **The issue:** a `mismatch` drops a paper through a replan (§3, §5.7), which then also requires a test
  edit.
- **Recommendation:**
  - Assert that the allowlist equals the set of DOIs in ATTRIBUTION.md, and that the set of
    `sources/papers/*.md` DOIs equals both.
  - Keep a separate assertion that no entry is `mismatch` while it is in the corpus.

### RT31-22 — LOW — US-301: schema version and shape
- **The issue:** the schemas will be consumed by v0.3.2-v0.4.1, and `extra="forbid"` is set. Yet
  `EvalSample` has no `schema_version`, and US-315 puts NLI-only fields (`premise_node_id`,
  `hypothesis`, `label`) on the generic sample.
- **Recommendation:**
  - Add `schema_version: Literal[1]` to every model.
  - Make `NLIEvalSample` a subtype, or use a discriminated `kind`, so that v0.3.2's mutation samples and
    v0.3.4's judge samples do not widen one model.

### RT31-23 — LOW — US-308, §5.4: the licence records should follow the R201 A "pending TJ review" pattern
- **Recommendation:**
  - `checked_by` is `agent:build-execute (pending TJ review)`, as `licenses/allowlist.toml` does for
    package entries.
  - TJ's T1 changes it to `tj-reviewed`, and the tag gate checks for that.

### RT31-24 — LOW — US-320, §8: README and scanner constraints the new files must meet
- **Evidence:** two existing tests will catch the new content:
  - `tests/unit/test_readme.py::test_documented_cli_verbs_exist` fails if the "Test tiers" section
    names a `hakf` verb that does not exist (for example a future `hakf eval nli`);
  - `tests/unit/test_scanner.py:148` scans `examples/**/*`, so the new instance must be scanner-clean.
- **Recommendation:** name both tests in slices 03 and 06 as pass conditions.

### RT31-25 — LOW — §5.3 / §5.7 split of slice 03
- **The issue:** "the grant stays with 03a only" is good. But 03b's authoring depends on 03a's outcomes
  (a `mismatch` drops a paper).
- **Recommendation:** 03b cannot start until 03a's `corpus_sources.toml` has no `pending-source-check`
  entries. `refused` is allowed to proceed.

### RT31-26 — INFO — Lore binding (R23)
- **Note:** every lore node cited by `lore_refs` (ADR-0002/3/4/8/12) is `PROPOSED`, `origin: agent`.
  Under R23 none of them binds yet. Their force here comes from TJ's decisions in the run record
  (v0.1.0 Q4 B/Q8 A, Q5, etc.), and the Draft respects those.
- **Recommendation:** the resolve seat cites the TJ decision, not just the ADR, when it uses one as a
  constraint.

---

## Findings on the master plan (HAKF_Living_Master_Plan.md, uncommitted v0.3.1 edits)

### MP-01 — HIGH — "Done when": the validate rationale is false
- **Evidence:** the new text says validate runs on a tmp copy "(validate initialises the store, so it
  never runs on the checked-in copy)". It does not initialise the store, and it fails without one
  (RT31-01).
- **Recommendation:**
  - The instance ships `hakf init` output, as R21 requires.
  - The done-when reads: "`hakf validate` on a copy of the instance prints `valid`".
  - Drop the parenthesis.

### MP-02 — MEDIUM — The plan and the Draft disagree on how the Golden 8 are built
- **Evidence:** the plan says that six of the eight "call the existing step helpers rather than copy
  them". The Draft runs all eight on `chem-cat-opt-v1` with their own setup, and leaves the golden slice
  untouched. Audit will not know which text binds.
- **Recommendation:** replace the plan's sentence with the Draft's decision and its reason: new
  coverage on a second instance, and the shadow replay stays byte-identical.

### MP-03 — LOW — The plan keeps a rule it has already corrected
- **Evidence:** "charge or Z > 36 → high-LOT escalation" is still listed as an example above its own
  correction.
- **Recommendation:**
  - Strike the example.
  - Replace it with the corrected couplings from RT31-11.

### MP-04 — LOW — The plan's tier mapping leaves out the `extras` marker
- **Evidence:** this is the same gap as RT31-17(b).
- **Recommendation:** add one line that places `extras` outside the three tiers.

### MP-05 — LOW — The plan gives Gemini's numeric-divergence numbers as requirements
- **Evidence:** "22.5 → 28.0 kcal/mol, and ee ≥ 90.0 % → 80.0 %" appear as requirements. Per RT31-03,
  neither is in the corpus.
- **Recommendation:** reword to "one kcal/mol and one % divergence taken from the corpus values, plus
  Gemini's literal pairs as synthetic strings".

### MP-06 — LOW — "This is a pre-build step" is ambiguous
- **Evidence:** the licence re-verification bullet calls itself a pre-build step, while the Draft makes
  it slice 03a's first task under the grant.
- **Recommendation:** align the wording: "the first task of the corpus slice, before any corpus file is
  written".

---

## Section analysis blocks (per the skill)

### §1 Introduction & Goals Analysis
* **Clarifying Questions:**
  - Does "ships no new product behaviour" still hold if slice 05 changes `src/` (RT31-07)?
  - Which of the three corpus PDFs that are Accepted Manuscripts is the "paper" being attributed
    (RT31-10)?
* **What-If Scenarios:**
  - A Golden 8 test fails at night because a corpus node says "kcal mol−1", and the seat edits
    `quantities.py` (RT31-04, RT31-07).
* **Points for Improvement:** make "no `src/` diff unless the lead replans" an explicit success
  criterion.

### §2 Confidence Mandate / Decisions Analysis
* **Clarifying Questions:**
  - Is 9/10 still right when US-313 cannot pass as written (RT31-01) and the gold provenance ids cannot
    be authored (RT31-02)?
* **What-If Scenarios:**
  - The "settled" OQ-TE4 command (`python3 -m evals.time_offline`) fails on TJ's machine because the
    system Python has no pydantic (RT31-17).
* **Points for Improvement:**
  - Restate the validate rationale (RT31-01).
  - State the node-level provenance rule (RT31-05).

### §3 Scope Analysis
* **Clarifying Questions:**
  - Can 03b start while some DOIs are `refused`? I recommend yes; it cannot start while any is
    `pending` (RT31-25).
* **What-If Scenarios:**
  - TJ's T2 finds a `mismatch` after the build, and the hard-coded "exactly 10" breaks (RT31-21).
* **Points for Improvement:**
  - Give slice 05 a stop-and-replan rule (RT31-07).
  - Name the chem-cat later sources (RT31-16).

### §4 User Stories Analysis
* **Clarifying Questions:**
  - US-310: which projection does a node-level provenance entry belong to (RT31-05)?
  - US-319: which corpus node holds 22.5 kcal/mol (RT31-03)?
  - US-315: how are false hypotheses kept from reading as author claims (RT31-14)?
* **What-If Scenarios:**
  - US-311's gold nodes all pass the provenance gate because every `source_id` is unknown and skipped
    (RT31-02).
  - US-305's guard fails on TJ's machine because of a stray file under `queue/state/` (RT31-15).
* **Points for Improvement:** RT31-01 to RT31-06 and RT31-13 to RT31-22.

### §5 Technical Specifications Analysis
* **Clarifying Questions:**
  - §5.7: what counts as "the licence statement found", and how is the version read (RT31-09)?
  - §5.1: what does a `kinetic_sop`'s Context summary say (RT31-05)?
* **What-If Scenarios:**
  - doi.org → ACS → cookie-redirect loop → `curl` error, recorded as `refused`. That is fine only if
    the procedure says so.
  - A Wiley challenge page returns 200 with a footer CC link and gives a false `verified` (RT31-09).
  - G6 passes 19 times and fails the 20th because no reader saw revision N (RT31-08).
  - An `inter` edge with a Context-only node as its kinetic end compiles (RT31-18).
* **Points for Improvement:**
  - Pin the fetch procedure (RT31-09).
  - Pin the G6 design (RT31-08).
  - Add the gold structure tests (RT31-18, RT31-19).
  - Correct the couplings (RT31-11).

### §6 Negative Constraints Analysis
* **Clarifying Questions:**
  - "DO NOT put governance fields in a Context projection": does a required SOP summary count
    (RT31-05)?
* **What-If Scenarios:**
  - A seat runs `hakf validate` on the repo copy, believing it initialises the store. It is harmless,
    but the stated reason is wrong. The real hazard is `bootstrap`/`ingest`/`approve` on the repo copy
    (RT31-01).
* **Points for Improvement:**
  - Add "no `src/` diff in slice 05 without a lead replan".
  - Add "no absolute path in `gold/`" (RT31-02).
  - Add "no digit in Kinetic fields" (RT31-04).

### §7 Risks Analysis
* **Clarifying Questions:**
  - Does "the audit seat spot-checks ≥ 1 fact per paper against the PDF" use the same Accepted
    Manuscript version (RT31-10)?
* **What-If Scenarios:**
  - Text copied verbatim outside the blockquotes passes every committed test (RT31-13).
* **Points for Improvement:**
  - Add the risks of RT31-02, RT31-04 and RT31-07.
  - Add the local n-gram audit (RT31-13).

### §8 Success Metrics Analysis
* **Clarifying Questions:**
  - "G6 completes < 5 s": is this a test assertion or a recorded metric (RT31-08)?
* **What-If Scenarios:**
  - The suite is green, but the corpus attributes a synthetic hypothesis to a DOI (RT31-14).
* **Points for Improvement:**
  - Add: `test_golden_slice.py` and `test_live_replay.py` pass unchanged (RT31-16).
  - Add: `git diff 2178438 -- src/` is empty unless the lead replans (RT31-07).
  - Add: the timing records hold the median of 3 runs with the machine facts (RT31-17).

---

**Next step:** run `/hyper-resolve` to triage these findings into the v0.3.1 mission and its slices.
