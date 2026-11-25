---
id: OPR.0.3.1.3
slice: 03-corpus-sources
mission: release-0.3.1
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Under TJ's one-time grant, verify the 10 licences at their DOI landing pages by the pinned procedure, then author the paper-fact sources (restated facts, short verbatim quotes, every number located) and an ATTRIBUTION.md and NOTICE that meet the CC BY terms."
depends_on: [OPR.0.3.1.2]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: hakf_golden_slice
parent: null
hacf_touches: [licenses/corpus_sources.toml, "examples/chem-cat-opt-v1/sources/papers/**", examples/chem-cat-opt-v1/ATTRIBUTION.md, examples/chem-cat-opt-v1/NOTICE, tests/unit/test_corpus_sources.py, missions/release-0.3.1/NOTES.md]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Corpus sources — licence check at the 10 DOI landing pages, paper-fact sources, ATTRIBUTION

## Intent

Under TJ's one-time grant, verify each of the 10 licences at its DOI landing page by the pinned
procedure, then author the paper-fact sources (derived facts plus short verbatim quotes, each number
located in the paper) and the `ATTRIBUTION.md`/`NOTICE` that meet the CC BY terms. **This is the only
slice of the mission with network access.**

Context the builder needs:
- **Authority:** TJ, OQ-TE3 B (row `qitem-20261125195609-c6adba7f9c277407`): "the v0.3.1 corpus slice
  gets a one-time network grant (R201 A rules) to read only the 10 DOI landing pages and record them in
  ATTRIBUTION.md; TJ reviews and checks by hand any page that refuses." TJ, TE Q3 (10 CC BY papers
  only; published ANIE for AIMNet2-NSE; derived facts plus short quotes; ATTRIBUTION/NOTICE; PDFs never
  committed). Mission `SPEC.md` §5.0 R31-04, R31-09, R31-10, R31-12, R31-13, R31-16, R31-21, R31-23,
  R31-24; §5.6 (what to derive, what is not in the papers); **§5.7 (the fetch procedure, binding)**;
  US-306, US-308, US-309, US-314.
- **Papers (local, outside the repo, never committed):**
  `~/Documents/Project-Planning/HAKF/Integration-E2E-Test-Papers/`. Read with `pdftotext` into the
  scratchpad. Never open `chemrxiv.15010937*`, `chemrxiv-2025-kdg6n*` or `chemrxiv.15006440*`.
- **Seed corpus (R31-27, replan):** TJ's starting draft `~/Documents/Project-Planning/HAKF/catalyst_optimization_clean_room_seed_corpus_chem_cat_opt_v1.md` (read-only, outside the repo, never
  committed). It is draft input, not spec; this SPEC wins on any conflict.
- **Ledger:** `hakf_golden_slice` (example instance content). No code outside tests.
- **Offline test command:** `UV_OFFLINE=1 uv run --frozen pytest -q tests/unit/test_corpus_guard.py
  tests/unit/test_corpus_sources.py tests/unit/test_scanner.py`.
- **Stop rule:** a `mismatch` stops that paper (nothing authored from it) and the slice reports it to
  the lead for a replan; the other papers continue. A failure of the fetch procedure itself (tooling,
  not a publisher refusal) stops the network task with no retry beyond 2 attempts.

## 1. The Confidence Mandate

**Score: 9/10.** The procedure is pinned (§5.7) and every outcome has a route; refusals go to TJ, not
to guesswork. Held back: how many publishers block automated reads (ACS and Wiley are likely
`refused`) and authoring fidelity, which the audit's same-PDF spot-check and overlap check (R31-13)
and TJ's T1 review cover.

## Mini-requirements

1. **US-308 verification (task 1, before any corpus file is written).** For each allowlisted DOI, run
   the §5.7 procedure exactly: `curl` of `https://doi.org/<doi>` with `-sSL --max-redirs 10 --max-time
   30`, a scratchpad cookie jar (deleted afterwards), a generic User-Agent; ≤ 2 attempts ≥ 2 s apart; no
   robots.txt, PDF, supplement, figure, dataset or other host. Classify by article-level metadata only
   (`dc.rights`/`citation_license` → JSON-LD `license` → licence-block `<a href>`), version from the CC
   URL path, title and first author checked against the local PDF (R31-10). Update each
   `licenses/corpus_sources.toml` entry: `final_url`, `http_status`, `matched_licence`, `title_match`,
   `first_author_match`, `version`, `checked_at` (UTC), `checked_by = "agent:build-execute (pending TJ
   review)"`, `status ∈ {verified, refused, mismatch}`. The fetch log (command shape, status, final URL,
   matched string and its URL, or the refusal marker) goes in `missions/release-0.3.1/NOTES.md` under
   `## Slice 03`, with the line "robots.txt not fetched: outside the grant". Responses stay in the
   scratchpad. **No entry is left `pending-source-check`.**
2. **US-309 paper sources.** For each non-`mismatch` DOI, ≥ 1
   `examples/chem-cat-opt-v1/sources/papers/<slug>.md` with frontmatter `doi`, `citation`, `licence`,
   `version` (e.g. `"Accepted Manuscript, published online 2026-09-10"` or `"Version of record"`),
   `changes: "facts restated by the HAKF authors; quotes verbatim"`. Body: restated facts in the HAKF
   authors' own words per mission §5.6 (none of the "not found" claims), plus `> ` blockquotes, each ≤ 40
   words, ≤ 5 per DOI across its files. Restated text uses `kcal/mol`, `kJ/mol`, `%`, never `mol−1` or
   `mol-1` (R31-04a). It must contain the two values slice 06's G3b(a) needs: the AIMNet2-NSE overall
   IRC-profile MAD (1.17 kcal/mol, vs ωB97M-D3(BJ) single points) and the Pennel 20 % soluble-yield run,
   each with its context. Each number is located in NOTES (file, page, section) for the auditor.
3. **The held-back gap-closing source (R31-16).** One extra paper-fact file for one allowlisted DOI
   (e.g. a descriptor fact from Dalmau et al.) that slice 06's G2 adds after the seed, named so slice 04
   can list it in `LATER_SOURCES`. Same rules as req 2.
4. **US-314 ATTRIBUTION and NOTICE.** `examples/chem-cat-opt-v1/ATTRIBUTION.md`, one section per
   allowlisted DOI: authors, title, venue/year, DOI and URI, version used, `copyright_notice` verbatim
   from the PDF, licence name and URL as published (Gee: "CC BY 3.0 Unported"), "No warranties are
   given; see the licence.", "Adapted: facts restated, quotes verbatim.", and the landing-page check
   record (final URL, status, matched licence, date, `checked_by`). `examples/chem-cat-opt-v1/NOTICE`
   points to ATTRIBUTION, states the third-party portions are under their CC BY licences and not the
   repository's MIT licence, and that no endorsement by the authors or publishers is implied.
5. **Tests** (`tests/unit/test_corpus_sources.py`): (a) the allowlist DOI set = ATTRIBUTION DOI set =
   `sources/papers/*.md` frontmatter DOI set (R31-21); (b) no entry `pending-source-check`; no
   `mismatch` DOI in the corpus; `status` and `checked_by` hold only allowed values; (c) each ATTRIBUTION section has every req 4 field; (d) quote
   budget: each `> ` quote ≤ 40 words, ≤ 5 per DOI; (e) frontmatter fields present; (f) no `mol−1` /
   `mol-1` outside blockquotes; (g) both NOTICE statements present. `tests/unit/test_corpus_guard.py`
   and `tests/unit/test_scanner.py` pass on the new files (R31-24).
6. **Seed quotes and numbers (R31-27, R31-28).** Every seed `quote_snippet` used is located verbatim in
   the paper's main-text pdftotext first; the four flagged quotes (Xu "followed by frequency
   analysis…", Sims & Harvey "triaging the returns…", Alegre-Requena "Using electronic and steric
   descriptors…", Monreal-Corona's two fragments) are replaced by exact text or one contiguous span;
   AIMNet2-NSE quotes cite the published ANIE only. Every seed number is checked in the main text and
   NOTES carry the table *seed field / paper location / found or not found*; not found or SI-only →
   dropped (UniTS-Gen's 0.75 clash factor and Gee's "> 125 Ha" are dropped already). Still to check:
   Xu 3.9 / 68.7 / 41.9 %, Sims & Harvey 8.0 and 8.2, Dalmau et al.'s 100-entry RFECV floor. Seed
   context summaries are restated in the HAKF authors' words (R31-13 applies); seed governance text
   (owners, gates, steps) is **not** put in paper sources (slice 04 turns it into policy).
7. **Spot-check aid for audit (R31-13):** NOTES list, per paper, one fact with page/section the
   auditor can check against the **same** local PDF, and one line per §5.1 coupling: "paper says / policy
   will say" (the policy text itself is slice 04's).

## 3. Implementation Plan (Task List)

- [x] Task 1: `pdftotext` the 10 PDFs into the scratchpad; note title and first author per PDF.
- [x] Task 2: run the §5.7 fetch for the 10 DOIs; classify; write the TOML fields and the NOTES log;
  delete the cookie jar; network ends here (req 1).
- [x] Task 3: if any `mismatch`: record it, skip that paper, tell the lead in the hand-back.
- [x] Task 4: check the seed's quotes and numbers against the main text; write the NOTES table (req 6).
- [x] Task 5: author the paper sources (starting from the seed's Context content) and the held-back gap
  source, locating each number (req 2, 3).
- [x] Task 6: write ATTRIBUTION.md and NOTICE (req 4).
- [x] Task 7: `tests/unit/test_corpus_sources.py` (req 5); run the slice command and the oracle.
- [x] Task 8: NOTES spot-check list and coupling lines (req 7); delete scratch paper text.

## 4. The Negative Space (Constraints)

- **DO NOT** request anything but the 10 `https://doi.org/<doi>` URLs and their redirects; no
  robots.txt, PDF, supplement, figure, dataset, Zenodo/figshare, API or `uv`/`pip` network; no network
  after task 2.
- **DO NOT** commit any fetched HTML, any PDF, or any code that makes a request.
- **DO NOT** classify `verified` from a footer, a related-article card, a figure/dataset badge or a
  challenge page; ambiguity is `refused`.
- **DO NOT** write `tj-reviewed` or `tj-verified`; those are TJ's (T1, T2).
- **DO NOT** use Gemini's summaries or numbers; not "0.75 × Σr_cov", not "identifiability", not
  "Z > 36 → escalate".
- **DO NOT** put any governance, owner, gate or policy text in a paper source, or attribute one to a
  paper.
- **DO NOT** change anything under `src/` or `uv.lock`; no Terray content; no absolute paths.

## Proof contract

- [ ] Every `corpus_sources.toml` entry is `verified`, `refused` or `mismatch` with all check fields
  filled; NOTES hold the fetch log and the robots.txt line.
- [ ] One or more paper sources per non-mismatch DOI, plus the held-back gap source; quotes within
  budget; restated units in product spelling (tests).
- [ ] ATTRIBUTION.md and NOTICE carry every CC BY field and statement (tests).
- [ ] DOI sets agree across allowlist, ATTRIBUTION and sources (test); the corpus guard and scanner
  tests pass.
- [ ] NOTES give per-paper locations for every number, the seed quote/number check table, and a
  spot-check fact per paper.
- [ ] `git diff 2178438 -- src uv.lock` is empty; no `*.pdf` or HTML is tracked.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.3.1/SPEC.md` §5.0, §5.6, §5.7; US-306, US-308, US-309, US-314
- `licenses/corpus_sources.toml` (slice 02), `~/.hacf/plans/hakf-test-eval/BRIEF.md`
- The seed corpus `~/Documents/Project-Planning/HAKF/catalyst_optimization_clean_room_seed_corpus_chem_cat_opt_v1.md` and the amendment copy `~/.hacf/metis-hakf-hacf/drafts/release-0.3.1/Seed_Corpus_Amendment.md` (A1, A2); mission §5.0 R31-27, R31-28
- CC BY 4.0 §3(a)(1)(A); CC BY 3.0 Unported §4(b) (terms summarised in R31-12)

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 02 (the guard and the allowlist file). Slice 04 cannot start until no entry is
  `pending-source-check` (R31-25).
