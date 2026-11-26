---
mission: OPR.0.3.1
name: release-0.3.1
created: "2026-11-25"
---

# Notes - release-0.3.1

Context and observations that help the mission but do not change its `SPEC.md` contract or its
`PROGRESS.md` acceptance checklist belong here. `hyper_lore.py note --mission <dir>` appends them.

## Notes

- 2026-11-25 - mission scaffolded.
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.1.1) pytest imports top-level evals with no pythonpath setting (tests/__init__.py puts the repo root on sys.path), so pyproject.toml is unchanged; hakf_evals ensure-node skipped pyproject.toml (owned by hakf_scaffold), which the updater also marked dirty. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.1.1) Leaf-name sets (evals.thresholds.LEAVES) are names, not numbers, so the no-numeric-default test still holds; bool is an int in Python, so bounds and schema need explicit type checks, not pydantic lax coercion. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.1.2) Corpus guard decodes %2F before the DOI regex (so an encoded prefix slash still matches) and runs the denylist bare-id check on the raw line; self-test strings are built from licenses/doi_denylist.toml at runtime so tests/ holds no denylisted id. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.1.3) Nine of ten publisher landing pages (Wiley, ACS, RSC) answer doi.org with a 403 Cloudflare challenge ("Just a moment") on both attempts; only Nature serves article metadata, and its licence is in JSON-LD because dc.rights holds just "2026 The Author(s)". Plan for TJ hand checks (T2) on the other nine. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.1.3) pdftotext drops ligature letters (fi, ft, ff) and joins line-end hyphens, so a verbatim quote must be matched with those ignored and committed with the printed word; the Gee, Pennel and Chen Accepted Manuscripts print no copyright line. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.1.4) A gold quote must sit on ONE line of its source (restated bullets wrap at about 100 columns) and be at most 40 words, so policy sentences are written one per line and short enough to quote whole; the provenance gate silently passes an unknown source id, so the tests compare the id sets instead of trusting ok. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.1.5) Seed pair nli-005 premise lacks the 5,600-reaction count; the gold Context sentence only says "radical test set", so the count is dropped from the hypothesis. anchors: none
- 2026-11-25 [field-note] (agent:hyper-execute, slice OPR.0.3.1.6) A Surface read is about 45 ms of GIL-bound YAML parsing, so 32 readers x 22 reads make the G6 test about 52 s; readers wait on the promote Event with a short timeout instead of spinning, which changes nothing in elapsed time. anchors: none
- 2026-11-26 [field-note] (agent:hyper-execute, slice OPR.0.3.1.7) CHECKPOINT (usage limit) Start/base efb6eaf, uncommitted. Done: tasks 1-3 (evals/time_offline.py, README Test tiers + pyproject comments, tests/unit/test_tier_map.py; slice tests 27 passed exit 0, ruff check+format exit 0); progress=executing; SPEC boxes not yet ticked. Next: task 4 measure (golden_8 still in TIER_A_FAST_PATHS and README: lead requires its removal; remove with recorded reason, after or before measuring), NOTES section '## Slice 07 timing baseline', task 5 oracle, ensure-node, updater --from-diff efb6eaf, progress executed, commit, handoff. At 16:27 an eta-rxncat xtb job was running (~7-9 of 20 cores): host not quiet, check before timing. anchors: none
- 2026-11-26 [field-note] (agent:hyper-execute, slice OPR.0.3.1.7) The usage-limit CHECKPOINT note above is superseded: slice 07 was finished in the same session. anchors: none
- 2026-11-26 [field-note] (agent:hyper-execute, slice OPR.0.3.1.7) ensure-node --from-spec put evals/time_offline.py and tests/unit/test_tier_map.py on hakf_scaffold; moved both to hakf_evals (the mission names it). missions/release-0.3.1/NOTES.md is already owned by hakf_golden_slice, so the updater flags that node dirty. anchors: none
- 2026-11-26 [field-note] (agent:hyper-execute, slice OPR.0.3.1.8) CHECKPOINT (usage limit) Start/base 90c660f, uncommitted. Done: task 1 (G6 rewritten; ruff check+format exit 0), slice command 8 passed exit 0, G6 10/10 quiet and 10/10 contended pass, 0 busy processes left; progress=executing; no SPEC boxes ticked yet. Logs+harness: ~/.hacf/metis-hakf-hacf/data/g6-slice08/. Quiet batch had other-job load (load1 4-15; runs 3,7 slow). Next: deadlock proof a,b (deadlock.sh needs a fresh scratch copy at ./copy beside it; blocks reader-7 in case b), PROOF, NOTES '## Slice 08 G6 hang detection', oracle, ensure-node, updater --from-diff 90c660f, progress executed, commit, handoff. anchors: none
- 2026-11-26 [field-note] (agent:hyper-execute, slice OPR.0.3.1.8) The usage-limit CHECKPOINT note above is superseded: slice 08 was built; see PROOF. anchors: none
- 2026-11-26 [field-note] (agent:hyper-execute, slice OPR.0.3.1.8) A stalled G6 with 32 daemon readers still polling slows pytest's failure report by ~25 s; a stall check must release its pollers before raising. anchors: none

## Slice 03

Slice OPR.0.3.1.3 (corpus-sources), executed by agent:build-execute. Start 1c8dd99. Local PDFs are read from
the folder named in the slice SPEC and converted with `pdftotext` into the scratchpad; "p" below is the
PDF page index (1-based) of that file. Nothing from a PDF or a fetched page is committed.

### Fetch log (US-308, mission §5.7)

- Command shape, one per attempt: `curl -sSL --max-redirs 10 --max-time 30 -A "<generic browser UA>" -b jar -c jar https://doi.org/<doi>`.
  Scratchpad cookie jar, deleted afterwards (it was removed after the last attempt). Attempts were at least 3 s apart.
  Responses stayed in the scratchpad. Only the 10 `https://doi.org/<doi>` URLs were requested; the redirects went to the
  publisher landing pages only. No other host, PDF, supplement or API.
- robots.txt not fetched: outside the grant.
- Run on 2026-11-25 at about 21:28-21:30 UTC.

| DOI | attempts | final URL | HTTP | outcome | matched string / marker |
|---|---|---|---|---|---|
| 10.1038/s41467-026-77230-8 | 1 | https://www.nature.com/articles/s41467-026-77230-8 | 200 | verified | `dc.rights` was only "2026 The Author(s)" (no licence), so the next source applied: JSON-LD `license` = `http://creativecommons.org/licenses/by/4.0/`; the only CC URL on the page is `/by/4.0` (3 occurrences); title `dc.title` and first author `dc.creator` "Xu, Li-Cheng" match the local PDF |
| 10.1002/anie.202516763 | 2 | https://onlinelibrary.wiley.com/doi/10.1002/anie.202516763 | 403 | refused | challenge page, marker "Just a moment" |
| 10.1021/acscatal.6c02583 | 2 | https://pubs.acs.org/doi/10.1021/acscatal.6c02583 | 403 | refused | "Just a moment" |
| 10.1039/d5dd00543d | 2 | https://pubs.rsc.org/dd/article/5/4/1447-1459/1230041 | 403 | refused | "Just a moment" |
| 10.1039/d6dd00315j | 2 | https://pubs.rsc.org/DD/article-lookup/doi/10.1039/D6DD00315J | 403 | refused | "Just a moment" |
| 10.1039/d6dd00426a | 2 | https://pubs.rsc.org/DD/article-lookup/doi/10.1039/D6DD00426A | 403 | refused | "Just a moment" |
| 10.1039/d6dd00527f | 2 | https://pubs.rsc.org/DD/article-lookup/doi/10.1039/D6DD00527F | 403 | refused | "Just a moment" |
| 10.1039/d6sc06865k | 2 | https://pubs.rsc.org/SC/article-lookup/doi/10.1039/D6SC06865K | 403 | refused | "Just a moment" |
| 10.1021/jacs.5c17786 | 2 | https://pubs.acs.org/jacsat/article/148/9/9143/5085633/Boosting-Computational-Catalysis-and-Chemical | 403 | refused | "Just a moment" |
| 10.1039/d5dd00220f | 2 | https://pubs.rsc.org/dd/article/4/11/3378-3388/889101 | 403 | refused | "Just a moment" |

Result: 1 verified, 9 refused, 0 mismatch. The nine refusals are Cloudflare challenges from Wiley, ACS and RSC on both
attempts. TJ checks those nine by hand (T2). For a refused entry the TOML fields `title_match`, `first_author_match` and
`version` read "not-checked (refused)". The licence each local PDF states is in ATTRIBUTION as the printed licence line or
copyright notice. The network task ended here; nothing was fetched afterwards.

### Local PDF identity (R31-10, the title and first author the landing pages are checked against)

| DOI | local PDF | first author | version in the PDF |
|---|---|---|---|
| 10.1038/s41467-026-77230-8 | 41467_2026_Article_77230.pdf | Li-Cheng Xu | published article |
| 10.1002/anie.202516763 | ANIE-65-e16763.pdf | Bhupalee Kalita | published version (ANIE) |
| 10.1021/acscatal.6c02583 | cs-2026-02583q.pdf | David Dalmau | published version; the TU Delft repository copy was not used |
| 10.1039/d5dd00543d | d5dd00543d.pdf | Roger Monreal-Corona | published, 19 March 2026 |
| 10.1039/d6dd00315j | d6dd00315j.pdf | Makenna L. Pennel | Accepted Manuscript, 10 September 2026 |
| 10.1039/d6dd00426a | d6dd00426a.pdf | Jakob C. Dahl | published, 15 October 2026 |
| 10.1039/d6dd00527f | d6dd00527f.pdf | Guanming Chen | Accepted Manuscript, 14 September 2026 |
| 10.1039/d6sc06865k | d6sc06865k.pdf | Joshua M. Sims | published, 27 October 2026 |
| 10.1021/jacs.5c17786 | ja5c17786.pdf | Konstantinos D. Vogiatzis | published version |
| 10.1039/d5dd00220f | winston.pdf | Winston Gee | Accepted Manuscript, published 15 October 2025 |

The two CC BY-NC-ND PDFs and the chemrxiv preprints were not opened.

### Seed quote check (R31-28 A1)

Method: `pdftotext` (reading order), then whitespace, hyphenation and ligature letters ignored when matching. The quoted
text in the sources is the paper's own wording; where `pdftotext` dropped a ligature (fi, ft) or joined a line-end
hyphen, the committed quote has the printed word.

| seed quote (paper) | result |
|---|---|
| Xu "followed by frequency analysis ... transition state" | found p2, one contiguous span; the seed text is a prefix of the paper's sentence, which goes on "(i.e., a first-order saddle point ...". Kept as the 19-word span up to "reactive transition state". Hyphen note: `pdftotext` joins a line-end hyphen ("graphmatching"); the compound is written "graph-matching" |
| Dalmau "Using electronic and steric descriptors ..." | the seed tail differs; replaced by the contiguous span "Using electronic and steric descriptors generated with the xTB and MORFEUS programs" (p2, then a citation number follows) |
| Dalmau "a reasonable R2 threshold of 0.7 ..." | found p2; "R2" is the PDF text for R-squared |
| ANIE "Both reactions 13 and 14 ..." | found p7, published ANIE |
| Chen "After P target experiments ..." | found p7 |
| Pennel "we obtained an unexpectedly low soluble yield of 20% ..." | found p6 |
| Dahl "A random split across all measurements ..." | found p8 |
| Sims "triaging the returns ..." | found p2; the sentence is the contiguous span to "it cannot relax." ("predefined", "human-defined" are the printed words) |
| Gee "On the other hand, high-level QTAIM/geometries ..." | found p15; the seed's "Digital Discovery" section label is not used |
| Monreal "This approach often leads to a misinterpretation ..." | found p2 as ONE contiguous sentence (a citation number follows "involved."); the advisor's "two fragments" concern does not arise in the PDF text |
| Vogiatzis "Another known limitation ..." | not a seed quote (the seed's JACS node was the restricted one); located p6 and used |

### Seed number check (R31-28 A2) and where each used number is located

Table: seed field / paper location / found or not found. "Used" means it is restated in a paper source.

| seed field | paper location | result |
|---|---|---|
| Dalmau 39 descriptors, 21 molecular + 18 atomic | p2, "Results and Discussion" | found, used |
| Dalmau R-squared 0.70 line for xTB-DFT agreement | p2 | found, used |
| Dalmau PTB over GFN2-xTB, Pd HOMO-LUMO gap R-squared 0.06 | p3 | found, used |
| Dalmau 100-entry RFECV floor | p7: "datasets with fewer than 100 data points often benefit from a manual feature selection step" | found as an experience remark, not a rule; restated as such |
| Dalmau excluded states "R-squared 0.05-0.37" | the values 0.05 and 0.37 are not in the main text | not found, dropped; the qualitative caution (excited states, multireference, ionic/polar, some metal complexes) is p3, used |
| Dalmau AQME 2.0.0, GFN2-xTB 6.7.1, MORFEUS 0.8.0 version numbers | not checked | not used |
| Xu clash ratio 3.9 % | p5 (HiEGNN 3.9 % vs EGNN 66.4 %; RMSD 1.07 vs 1.34 Å) | found, used |
| Xu 68.7 % saddle-point convergence, 41.9 % IRC-verified (Formula-OOS) | p7 | found, used |
| Xu clash factor 0.75 x (r_cov,i + r_cov,j) | not in the main text (the paper points to its SI) | not found, dropped |
| Xu reference level B3LYP-D3(BJ)/Def2SVP, 10 samples | not checked in the main text | not used |
| Xu UniTS-Lib 4,391 structures, 42 elements | p1 | found, used |
| ANIE IRC-profile MAD 1.17 kcal/mol (vs omega-B97M-D3(BJ) single points) | p4 | found, used |
| ANIE barrier MAD 1.83 kcal/mol, R-squared 0.988; B97-3c 6.59 kcal/mol | p4 | found, used |
| ANIE BASChem19 MAD 2.34 kcal/mol; GFN2-xTB 10.17 kcal/mol | p6 Table 1 (MAD row) and p7 text | found, used |
| ANIE peroxide error 7.91 kcal/mol | p6 Table 1 holds the bare value in an unlabelled run of numbers; the text names no figure | not attributable, dropped; the qualitative peroxide finding is p7, used |
| ANIE 14 elements | p2 | found, used |
| ANIE 5600-reaction test set | p4 | found, used |
| ANIE transition metals as future work | p11 | found, used |
| Chen R-squared 0.18 and 0.49 | p8 | found, used |
| Chen "P = 5" | p7: P of 5, 10 and 15 are all studied | found as one of three, restated as 5, 10, 15 |
| Chen 30 experiments per campaign, decorrelation threshold 0.7 | p9, the BO configuration table | found, used |
| Chen "iterations 1..5", hyperprior shape | not stated that way | not used |
| Pennel 20 % soluble yield | p6: one run (34 bar, 7 h, 225 deg C), rest gaseous | found, used as a single run, not a threshold |
| Pennel batch of two, five C9-C18 bins | p6 and p5 | found, used |
| Pennel temperature range | p4: 200-250 deg C | found, used; the seed's "225-250" regime is an inference, not used |
| Dahl "identifiability" tests | not in the paper | not found, not used |
| Sims 8.0 kcal/mol BSSE (def2-SVP, isopropanol) | p3 | found, used |
| Sims 27.7 kcal/mol cycloreversion scatter over 13 functionals | p3 | found, used |
| Sims 31.5-34.0 kcal/mol window | p1, p6, p7 | found, used |
| Sims 8.2 | p5: "8.2 orders of magnitude" is the rate gap when the proton source is removed (15.5 kcal/mol barrier gap); the abstract says "eight orders" | found, used with that context |
| Gee 7.2 and 6.8 mHa | p13 Table 3 (gap MAE with QTAIM, lower and higher level); text "sub-8" and "sub-7 mHa" | found, used; the models without QTAIM are above 10 mHa |
| Gee 60k complexes | p2 | found, used |
| Gee elements beyond Kr | p15 (training restricted to first-row transition metals) | found, used |
| Gee "> 125 Ha" LUMO MAE | not in the paper | dropped (already at resolve) |
| Gee "Z > 36 -> high level" rule | not in the paper | policy, slice 04; not used here |

The two values slice 06's G3b(a) needs are in `kalita-aimnet2-nse.md` (1.17 kcal/mol, vs omega-B97M-D3(BJ) single points,
overall over the IRC profiles of the reactions in the test set) and `pennel-bax.md` (one run with soluble yield of only
20 %, rest gaseous). `test_required_reference_values_present` parses both with `extract_quantities`.

### Spot-check aid for audit (R31-13), same local PDF

- Xu (p5): HiEGNN clash ratio 3.9 % against 66.4 % for the baseline EGNN.
- Kalita (p4): overall MAD in energies across the IRC profiles, 1.17 kcal/mol.
- Dalmau (p2): "39 descriptors ... 21 molecular and 18 atomic".
- Monreal-Corona (p6): energetic span is the energy difference between the TOF-determining transition state and intermediate.
- Pennel (p6): third batch, 34 bar, 7 h, 225 deg C, soluble yield 20 %, human intervention.
- Dahl (p8): guideline (1) hold out a block of conditions; random splits may not test enough.
- Chen (p8): mean R-squared 0.18 (Shields, ligand) and 0.49 (Buchwald-Hartwig, aryl halide).
- Sims (p3): def2-SVP basis-set superposition error 8.0 kcal/mol; cycloreversion barrier scatter 27.7 kcal/mol.
- Vogiatzis (p6): negative reaction outcomes are rarely published; encouraging chemists to publish them.
- Gee (p13 Table 3): gap MAE 10.5 / 7.2 (lower level without / with QTAIM) and 10.4 / 6.8 (higher level).
- The held-back second file (`dalmau-descriptor-limits.md`) restates Dalmau p3: excited states, multireference and some
  metal complexes are cases for caution with xTB descriptors.

The R31-13 overlap check (12 consecutive words outside quotes) is the auditor's; I did not run a script over the corpus
and kept the restated text in my own wording.

### Couplings (mission §5.1): paper says / policy will say (policy text is slice 04's)

1. Elements. Paper (Kalita p2, p11): the potential covers 14 listed elements and names transition metals as future work.
   Policy will say: a species with an element outside that set goes to DFT, HITL.
2. Yield. Paper (Pennel p6): one run with 20 % soluble yield, rest gaseous, led the authors to redesign the search; no
   threshold is stated. Policy will say: soluble yield at or below the Context threshold triggers a human redesign.
3. Descriptors. Paper (Dalmau p2): R-squared 0.7 is the line the authors used for a meaningful cheap-vs-DFT correlation.
   Policy will say: a descriptor below that line is not used for screening until reviewed.

### Deviations for the auditor to rule on

1. Nine of ten landing pages are `refused` (403 Cloudflare challenge on both attempts). The SPEC treats `refused` as a
   first-class outcome, so the slice authored sources for all 10 DOIs (none is `mismatch`). TJ's T2 hand check is what moves
   those nine to `tj-verified`; the tag waits on it.
2. Quote spelling: matching ignored ligature letters and line-end hyphens (see the quote table). If the auditor reads the
   PDF text with `pdftotext` the words differ only by those artefacts.
3. Pennel, Chen and Gee are Accepted Manuscripts that print no copyright line, so ATTRIBUTION states that and gives the
   licence line printed on the PDF instead of a made-up notice.
4. `licenses/corpus_sources.toml`: besides the check fields, I changed the header comment line "until then every entry is
   pending-source-check" to say the outcomes are recorded. No field outside the check fields changed.
5. Network was used only for the 10 DOI landing pages and their redirects; no PDF, no robots.txt, no other host.


## Slice 04

Slice OPR.0.3.1.4 (corpus-gold), executed by agent:build-execute. Start bd9ff12. No network, no `src/`, no `uv.lock`,
no change under `examples/reaction-screening/`. Gate R31-25: `licenses/corpus_sources.toml` held 1 `verified`, 9 `refused`
and no `pending-source-check`, so the slice ran.

### Counts

- Gold graph: 20 nodes, 16 edges. Nodes: 12 public Context-only `domain_concept` (every one of the 10 allowlisted DOIs has at
  least one; Kalita-AIMNet2-NSE and Monreal-Corona have two each), 5 `kinetic_sop`, 2 `decision_record`, 1 restricted Context
  node (`node:chem:restricted-negative-results-ledger`). Edges: 14 `inter` (3 corrected couplings + 11 joins), 1
  `intra_kinetic` (`edge:chem:001`), 1 `intra_context` (`edge:chem:014`). Every node is `HITL`, `tier: 1`, none `immutable`.
- Sources written by this slice: 6 `sources/policy/*.md`, 1 `sources/restricted/*.md`, and the 2 held-back governance files
  (`sources/decisions/relax-descriptor-review.md`, `sources/transcripts/2026-11-20-screening-sync.vtt`). The third held-back
  path, `sources/papers/dalmau-descriptor-limits.md`, is slice 03's gap-closing file. `evals.corpus.LATER_SOURCES` lists all
  three; no gold node or edge cites any of them.
- A bootstrap smoke on a scratch copy (cap 8, later sources removed) staged 8 nodes from 58 passages, so the Golden 8 start
  has sources it can use. This ran in the scratchpad only.
- No node was rejected by the packaged templates: every one of the 20 validates, and `provenance.check` is `ok` for all.

### The three corrected couplings, paper says / policy says (R31-11)

1. Element coverage (`edge:chem:004`): the paper says AIMNet2-NSE covers 14 main-group elements and lists transition metals as
   future work / the instance policy says a species with an element outside the Context list `supported_elements` is escalated to
   a reference-level calculation and a person approves the escalation.
2. Low soluble yield (`edge:chem:005`): the paper says one run gave a soluble yield of only 20 %, the rest gaseous, and the
   authors stepped in to revise the design space / the instance policy says a run at or below the Context threshold
   `intervention_soluble_yield_percent` with gaseous product pauses automated queries until a person has redesigned the space.
3. Descriptor agreement (`edge:chem:006`): the paper says it treats R-squared 0.7 against DFT as the line for a meaningful
   correlation / the instance policy says a descriptor below the Context threshold `descriptor_r_squared_floor` is not used for
   screening until a chemist has reviewed it.

Each coupling edge cites the policy source only, never "the paper requires".

### Deviations and judgement calls for the auditor

1. **`hakf init`.** There is no TTY on this seat, so the scratch instance was made by `init_instance(root, "human:test-steward",
   <confirm yes>, FixedClock(2026-11-01))` plus `GitMarkdownStore.init`, the call the CLI makes and the one the tests use. The
   output is byte-identical to `examples/reaction-screening` (`diff -r` of `canon/`, `rig/`, `graph/`, `ratifications.jsonl`
   all empty), so the init record in `ratifications.jsonl` is the same actor and timestamp as that example's. No seat wrote a
   new ratification.
2. **Config.** `config/` is init's output (it equals `reaction-screening`'s `bootstrap`, `flags`, `judges`, `packet`, `store`
   files); only `connectors.yaml` is new, with the five roots of mission 5.1. Mock judges, no prices file.
3. **`edge:chem:002`** keeps paper provenance but with Dalmau's own blockquote ("a reasonable R2 threshold of 0.7 ...") from
   `dalmau-descriptors.md`, not the "Using electronic and steric descriptors" quote: that quote sits only in the held-back
   `dalmau-descriptor-limits.md`, and a gold file that cites a held-back source cannot publish at the Golden 8 seed.
4. **Threshold key names.** The SPEC's example `soluble_yield_floor_percent` became `intervention_soluble_yield_percent`: the paper
   reports one observed run, not a floor (slice 03's note), so the Context key says so. `supported_elements` (a list) and
   `out_of_domain_boundary_element` (`"Kr"`) live in the same `thresholds` mapping so one test covers every named key. The Gee
   rule "Z > 36" is policy and carries no number; the Context node says "beyond Kr" as the paper does.
5. **Seed fit.** The seed's 9 public SOP nodes became 12 Context-only nodes plus 5 `kinetic_sop` (the seed's 9 SOPs merged:
   TS generation + agentic cycle governance into the transition-state sign-off SOP; AIMNet2-NSE + QTAIM into the
   level-of-theory escalation SOP; Chen + Pennel into the campaign review SOP; Dahl + Monreal OFAT into the validation SOP; the
   Dalmau SOP kept). Dropped as the SPEC says: the clash factor 0.75, the `> 125 Ha` LUMO MAE, the Dalmau `R-squared 0.05-0.37`,
   the AQME/xTB/MORFEUS versions, the peroxide `7.91 kcal/mol`. The seed's `energetic-span-doe-policy` HOTL is `HITL` here and
   `decay_rate: immutable` is `low`. The seed's `markdown_body` was not copied; sections are my own wording of slice 03's facts.
6. **Source types in provenance.** Every provenance entry says `source_type: doc`: policy and papers are `doc` roots, and the
   decision records cite the policy `decision-log.md` (the held-back `sources/decisions/` record is not a gold source).
7. **`GoldSourceError`.** `publish_gold` raises it (a `ValueError`) for a non-`local_fs:` id, an absolute or drive-lettered path,
   a `..` path, or a path that is not a file under the root. It also leaves the revision at 0 in that case (tested).
8. **Held-back G4 text.** The decision record and the transcript are worded so the mock NLI's lexical rule (shared content words,
   one side negated) can contradict `descriptor-reliability-policy.md` (decision record, authority 4 over 2) and
   `transition-state-signoff-policy.md` (transcript, equal authority 2). Slice 06 owns running them; I did not run G4.
9. **Ledger.** See the handoff for `ensure-node` and the updater output.


## Slice 05

`evals/fixtures/chem_cat_opt_v1/nli_calibration_pairs.jsonl`: 116 rows, 38 entailment, 30 neutral, 48 contradiction, 18 of them
numeric (`mutation: "numeric"`). Every row is `hypothesis_origin: "synthetic"`. Premises are whole sentences of the Context
Projection section of 12 Context-only paper nodes; `source_doi` is the DOI of the paper that node cites. The rows were written by
a one-off script kept outside the repo; the jsonl is the artefact.

### Label mapping (R31-33)

`SKIP` -> `entailment`, `CONTRADICTION` -> `contradiction`, `NOVEL_EXTENSION` -> `neutral`. Also in the fixture NOTICE.
`mutation` values used: `paraphrase` (entailment), `unsupported-extension` (neutral), and for contradictions `numeric`,
`negation`, `antonym`, `scope`, `entity-swap`. These are free text in the schema; slice 01 pins none of them.

### Seed pairs: fate of each

| Seed | Fate | Now |
|---|---|---|
| nli-001 (xTB descriptors for Pd gap, CONTRADICTION) | re-premised | `xtb-descriptor-workflow-evidence`, 2nd sentence; reworded to "older/newer method" as the node says, no method names |
| nli-002 (PTB default at R^2 >= 0.70, SKIP) | rewritten | same node and sentence; "newer method is the better choice for electronic descriptors" (the 0.70 default is not in the node body) |
| nli-003 (clash threshold 0.75 to 0.50, CONTRADICTION) | rewritten | `ts-generation-evidence`; the 0.75 is dropped, now contradicts the clash-ratio comparison |
| nli-004 (AIMNet2-NSE without DFT check, peroxy/acrylic acid) | re-premised | `aimnet2-nse-peroxide-limit-evidence`; contradiction rewritten as "model overestimates" (the SOP node is not a Context node) |
| nli-005 (1.17 kcal/mol on 5,600 reactions, SKIP) | rewritten | the premise sentence does not hold "5,600", so that count is dropped; entailment of the 1.17 kcal/mol average on the radical test set |
| nli-006 (task parameter at P=5, SKIP) | re-premised, rewritten | `tl-chembo-transfer-evidence`; "switched on only after some experiments" is entailment; "exactly five" is neutral |
| nli-007 (activate at iteration 0, CONTRADICTION) | re-premised | same node; the "strictly positive correlation" half is dropped, the node does not say it |
| nli-008 (20 % random hold-out proves a mechanism, CONTRADICTION) | re-premised | `kinetic-model-validation-evidence` (the seed's SOP node is not a Context node) |
| nli-009 (agent relaxes the imaginary-frequency requirement, CONTRADICTION) | dropped | a Kinetic governance claim; no Context sentence states it |
| nli-010 (High-LOT for Z > 36, NOVEL_EXTENSION) | re-premised | `tmqm-qtaim-evidence`, first sentence; `neutral` (instance policy, not the paper) |

### Deviations and judgement calls for the auditor

1. **"Sentence of that node's Context text."** I read this as the Context Projection section of the node body (not the
   frontmatter `context_projection.summary`, which is separately worded). The test pins whole-sentence boundaries in that
   section. Say if the audit means the summary.
2. **Premise reuse.** The 12 Context-only paper nodes hold 28 sentences; 116 rows reuse them (up to 8 hypotheses on one sentence).
   Row count is held up by hypotheses, not premises. Counts per label are above the floor (neutral exactly 30).
3. **`refused` DOIs.** Nine of the ten allowlisted DOIs have `status = "refused"` (slice 03: landing pages answered 403). The SPEC
   forbids pairs only for `mismatch`; I used all nine plus the verified Xu DOI. TJ's review of the allowlist is separate.
4. **Overlap (R31-13).** Hypotheses are fresh wording, but a few are close restatements of the premise sentence (all
   entailments). The audit's >= 12-word check against the PDFs is the control; I have not run it (no PDFs read by this seat).
5. **No `src/`, `uv.lock`, `examples/` change.** Ledger: see the handoff.

## Lore capture

- replans: <filled by the lead at mission close>
- stories: <STORY ids proposed by the scribe, or none>

## Slice 06

Slice OPR.0.3.1.6 (golden-8), executed by agent:build-execute. Start b5a8715. No product defect found: all eight
scenarios pass, none xfail or skip, `src/`, `uv.lock`, `test_golden_slice.py` and `tests/live/replay.py` unchanged.

### G6 runs (US-317, R31-08)

- 20 consecutive runs of `test_e2e_06_snapshot_isolation_under_32_readers`, each its own pytest process: 20 of 20 passed;
  elapsed 51.4 s to 56.1 s (printed, not asserted).
- One run while the rest of the full suite ran in another shell (1426 passed, 57 skipped, exit 0): passed, 52.4 s.
- Cost: each read pair (assemble_context_packet + resolve_workflow) is about 45 ms of GIL-bound YAML parsing in
  `load_node`; 32 readers x 22 reads is roughly 32 s of serial CPU. This single test is about 52 s, so slice 07's 15 s
  Tier A-fast median cannot hold with this file included; slice 07 should measure and decide (never drop a test from the suite).
- Fragility to rule on: `join(timeout=30)` is per thread as the SPEC says, while the whole test runs about 52 s; it passed
  21 of 21 because readers finish staggered. A much slower host could fail it as a false hang.
- Readers wait on the promote Event with `wait(timeout=0.002)` between reads (an event wait, woken at once by `set`),
  not a sleep; a bare spin left the promoter starved of the GIL for no change in elapsed time.

### Deviations for the auditor

1. G1 "self_cross compiled": `bootstrap` over chem-cat-opt-v1 seeds only `domain_concept` nodes, which declare no self_cross
   relations. G1 asserts the compiled edge set equals the set the nodes declare (empty). The real compiled
   `governs_execution` edge is asserted in G2 on the published gold SOP.
2. G7 reuses `one_bundle` and `add_generated_root` from `test_golden_slice.py` (imported, file unchanged).
3. G3 (b) builds an in-memory synthetic node by copying a gold node with provenance removed; it is never published and
   carries no DOI.
4. ensure-node: `tests/integration/test_e2e_golden_8.py` was added to `hakf_golden_slice`; no path was skipped.

## Slice 07 timing baseline

**Baseline (run 2): `uv run python -m evals.time_offline`, 3 runs per tier, 2026-11-26 00:49:01Z to 00:53:44Z, in the quiet
window the lead arranged (eta's heavy runs and the v0.2.0 T3 job held). Exit 0. Nothing is enforced (TE Q4).**

| Tier | median wall s | min wall s | pytest s (median) | passed | skipped |
|---|---|---|---|---|---|
| Tier A (full) | 91.26 | 89.96 | 91.06 | 1435 | 57 |
| Tier A-fast | 3.31 | 3.28 | 3.16 | 266 | 0 |

Full output:

```text
cpu='Intel(R) Core(TM) Ultra 7 265' nproc=20 python=3.12.16 uv=0.13.8 load1=10.77 mem_available_gib=11.7
# tier_a_full_s run 1/3: wall=92.17 exit=0 {'passed': 1435, 'skipped': 57, 'pytest_s': 91.96}
# tier_a_full_s run 2/3: wall=91.26 exit=0 {'passed': 1435, 'skipped': 57, 'pytest_s': 91.06}
# tier_a_full_s run 3/3: wall=89.96 exit=0 {'passed': 1435, 'skipped': 57, 'pytest_s': 89.76}
tier_a_full_s_median=91.26 min=89.96 pytest_s=91.06 passed=1435 skipped=57
# tier_a_fast_s run 1/3: wall=3.32 exit=0 {'passed': 266, 'pytest_s': 3.16}
# tier_a_fast_s run 2/3: wall=3.31 exit=0 {'passed': 266, 'pytest_s': 3.16}
# tier_a_fast_s run 3/3: wall=3.28 exit=0 {'passed': 266, 'pytest_s': 3.13}
tier_a_fast_s_median=3.31 min=3.28 pytest_s=3.16 passed=266 skipped=0
cpu='Intel(R) Core(TM) Ultra 7 265' nproc=20 python=3.12.16 uv=0.13.8 load1=2.54 mem_available_gib=11.9
```

Load and concurrent jobs for run 2:

- Start: load1 10.77 (load5 15.31), MemAvailable 11.7 GiB: **residual load average from the run before the window**; no
  other heavy process was in the top of `ps` at 00:49:01Z. End: load1 2.54, MemAvailable 11.9 GiB (20 cores).
- A 10 s sampler (processes over 150 % CPU, not matching this repo's own command lines) logged one line, at 00:50:11Z
  during full run 1: `1013 [python]`. Its command line was not visible, so its owner is unknown.
- The lead reports eta's scribe ran one small unit-test file (94 tests, a few seconds) at about 00:48Z, before this run
  started; eta was otherwise held until 01:00Z.

**Run 1 (CONTAMINATED, kept for the record).** Same command, 00:41:32Z to 00:46:34Z, exit 0: Tier A median 90.70 s
(min 89.29); Tier A-fast median 4.26 s (min 3.99). An `eta-rxncat` pytest run (about 17 of 20 cores; start read as about
00:42Z from its elapsed time) overlapped it; load1 went from 0.29 to 24.31, MemAvailable 12.7 to 12.2 GiB. T3 was held.

```text
cpu='Intel(R) Core(TM) Ultra 7 265' nproc=20 python=3.12.16 uv=0.13.8 load1=0.29 mem_available_gib=12.7
# tier_a_full_s run 1/3: wall=109.49 exit=0 {'passed': 1435, 'skipped': 57, 'pytest_s': 109.29}
# tier_a_full_s run 2/3: wall=89.29 exit=0 {'passed': 1435, 'skipped': 57, 'pytest_s': 89.07}
# tier_a_full_s run 3/3: wall=90.70 exit=0 {'passed': 1435, 'skipped': 57, 'pytest_s': 90.4}
tier_a_full_s_median=90.70 min=89.29 pytest_s=90.40 passed=1435 skipped=57
# tier_a_fast_s run 1/3: wall=3.99 exit=0 {'passed': 266, 'pytest_s': 3.8}
# tier_a_fast_s run 2/3: wall=4.90 exit=0 {'passed': 266, 'pytest_s': 4.63}
# tier_a_fast_s run 3/3: wall=4.26 exit=0 {'passed': 266, 'pytest_s': 4.08}
tier_a_fast_s_median=4.26 min=3.99 pytest_s=4.08 passed=266 skipped=0
cpu='Intel(R) Core(TM) Ultra 7 265' nproc=20 python=3.12.16 uv=0.13.8 load1=24.31 mem_available_gib=12.2
```

**Golden 8 left out of Tier A-fast.** `tests/integration/test_e2e_golden_8.py` was removed from the mission 5.4 path list
before measuring (lead's dispatch for this slice), so the first measurement is of the eight remaining files; the list
with Golden 8 was not timed. Evidence for the cost: slice 06 measured G6 alone at 51.4 s to 56.1 s, and the whole file
took 41.67 s in the run below, both far above the 15 s target. No test was removed from the suite.

**G6 failure under load (not xfailed, no change made).** Right after run 1 (00:46:34Z to 00:47:16Z, same
eta load), `UV_OFFLINE=1 uv run --frozen pytest -q -p no:cacheprovider tests/integration/test_e2e_golden_8.py` exited 1:
`test_e2e_06_snapshot_isolation_under_32_readers` failed with `AssertionError: threads did not finish within 30 s:
['reader-0']` (G6 elapsed 39.13 s); the other 7 passed. This is the per-thread `join(timeout=30)` fragility slice 06
noted. The same test passed in all six full-suite timing runs above. For the lead and auditor to rule on.

The `test_sigterm_to_a_real_process_exits_0` flake did not occur in these runs.

## Slice 08 G6 hang detection

G6 (R31-34, stall window 120 s): final code 10/10 quiet (elapsed 52.4-76.7 s, max_gap_s 7.3-13.1) and deadlock injection a/b fail naming the thread (121.3 s / 120.7 s from stall start to exit); 10/10 under the all-core niced loop (elapsed 38.2-83.6 s, max_gap_s 1.8-9.7) on the pre-fix code only. Detail and caveats: slice 08 PROOF.
