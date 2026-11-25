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


## Lore capture

- replans: <filled by the lead at mission close>
- stories: <STORY ids proposed by the scribe, or none>
