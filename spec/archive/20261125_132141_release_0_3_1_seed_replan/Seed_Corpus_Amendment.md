# Seed corpus amendment: mission release-0.3.1, slices 03, 04 and 05

**What this is for:** the input to a `/hyper-resolve` replan of the unstarted slices OPR.0.3.1.3 (corpus-sources),
OPR.0.3.1.4 (corpus-gold) and OPR.0.3.1.5 (nli-calibration-pairs). Written by spec-architect on 2026-11-25 from
row `qitem-20261125211714-c6f1d87fa7b7040f` (advisor-lead@kernel, relaying TJ).

**TJ's input:** `~/Documents/Project-Planning/HAKF/catalyst_optimization_clean_room_seed_corpus_chem_cat_opt_v1.md`.
This is Gemini's seed corpus, supplied by TJ. It is read-only and lives outside the repo, so it is never committed. It holds
10 seed nodes, 3 seed edges and 10 NLI seed pairs.

**TJ's decision (relayed):** treat it as the **starting draft** for the corpus slices rather than authoring them
from scratch. TE Q1-Q4 and OQ-TE1-3 still apply. Nothing else in the plan changes.

## What does not change

The seed is **draft input, not spec**. Wherever it conflicts with the compiled slice SPECs, the SPECs win. The
SPECs already enforce most of the advisor's six fixes:

| Advisor fix | Already covered by |
|---|---|
| 1. Terray content | 02 corpus-guard: the "terray" test, case-insensitive. 04 req 2: the restricted source is synthetic. |
| 2. Fabricated `source_hash` | 04 req 3: `source_hash` is the sha256 of the source file. The provenance check runs with zero skipped sources. |
| 3. Inexact quotes | 03 req 2 and 04 req 3: quotes are verbatim and ≤ 40 words. `gates.provenance.check` must return `ok`. |
| 6. Licence per source | 03 req 4: ATTRIBUTION gives each source its own licence (Gee is "CC BY 3.0 Unported"), and the US-308 fetch re-verifies it. |

## What the replan adds

### To slice 03 (corpus-sources)
- **A1. The seed is a named input.** Each seed `quote_snippet` must be located verbatim in the paper's pdftotext and
  then copied into that paper's `sources/papers/<slug>.md` as a `> ` quote. Only quotes that pass are kept. The
  advisor found 4 that need fixing:
  - Xu, "followed by frequency analysis…": tail differs;
  - Sims & Harvey, "triaging the returns…": tail differs;
  - Alegre-Requena, "Using electronic and steric descriptors…": tail differs;
  - Monreal-Corona, "This approach often leads to a misinterpretation… synergistic interactions…": two separate
    fragments, not one string.

  Replace each with the exact source text, or with a single contiguous span. For AIMNet2-NSE, cite the published ANIE
  version only.
- **A2. Every seed number is checked against the main text of its paper.** The check table goes in NOTES with
  three columns: seed field, paper location, and found / not found. A number that is not found is dropped. A
  number found only in the SI is out of the corpus as well, because the SI is not one of the 10 sources. The
  architect's spot-check on pdftotext of the local PDFs:
  - **Found:**
    - ANIE: 1.17, 1.83, 2.34, 6.59, 7.91 and 10.17 kcal/mol, and the 5600-reaction test set;
    - Gee: 7.2 and 6.8 mHa;
    - Sims & Harvey: 27.7 kcal/mol and the 31.5-34.0 kcal/mol window;
    - Chen et al.: R² 0.18 and 0.49;
    - Dalmau et al.: the R² threshold of 0.7;
    - Pennel et al.: the 20 % soluble yield.
  - **Not found in the main text:**
    - UniTS-Gen's clash factor "0.75 × (r_cov,i + r_cov,j)". The paper points to its SI for the clash method, so
      this factor is dropped. Seed pair nli-003 is rewritten on a number that is in the paper.
    - Gee's "> 125 Ha LUMO MAE". Drop it.
  - **Still to check:** the remaining seed thresholds, which are Xu's 3.9 / 68.7 / 41.9 %, Sims & Harvey's 8.0 and 8.2,
    and Dalmau et al.'s 100-entry RFECV floor.

### To slice 04 (corpus-gold)
- **A3. Split each seed node into a Context node and a Kinetic node.** Each of the 9 public seed nodes is a
  `kinetic_sop` that cites a paper. Under 04 req 5 (US-310), kinetic-bearing nodes cite only policy, decision or
  transcript sources. Each seed node therefore becomes:
  - **a Context-only `domain_concept`** holding the seed's `context_projection` (summary, thresholds, methods,
    exclusions), with paper provenance; and
  - **a `kinetic_sop`** holding the seed's owner, authority, triggers and steps, with provenance from a
    `sources/policy/*.md` file. That file restates the rule as the instance's own policy and never as "the paper
    requires".

  An `inter` edge joins the two. The seed's 9 nodes give up to 9 such couplings. Keep the three couplings in mission
  §5.1 and add the others where they help. Up to 9 Context nodes plus 4-6 SOPs plus 1-2 decision records plus 1
  restricted node stays inside 04's 18-30 node range, so trim or merge SOPs to fit. Two seed SOPs need particular
  care:
  - `qtaim-tm-ood-generalization` (Gee): the paper's fact is the QTAIM performance gap. The "Z > 36 / charged →
    High-LOT" rule is **policy**, as mission §2.2 already says.
  - `agentic-ts-cycle-governance` (Sims & Harvey): the paper itself reports human-defined gates the agent cannot
    relax. That is a Context fact. The instance's sign-off gate is still policy.
- **A4. Kinetic text names the Context threshold instead of repeating the number.** For example: "if soluble yield
  is at or below the Context threshold `soluble_yield_floor_percent`". The seed's step text ("≤ 20%", "Z > 36",
  "< 100 entries") breaks 04's no-digit rule for kinetic-bearing summaries and fields. Naming the threshold also
  keeps each number in one place, which is what v0.3.2's MUT-NUM mutates.
- **A5. Schema mapping:**
  - Seed `markdown_body` maps to node-file sections, with "Context Projection" and "Kinetic Projection" required on
    `kinetic_sop`. The `{#…}` anchors and `steps_ref: "#kinetic-projection"` follow the existing node-file
    convention.
  - Every provenance entry gets `snippet_hash` = `"sha256:" + sha256(quote_snippet)`. The seed has none, and the gate
    checks it.
  - `source_id` takes the form `local_fs:<root-relative path>` (04 req 3). The seed's `src:paper:*` ids map to it.
  - `node_family` may stay `sop`, `constraint` or `evidence`, since all three are in the closed enum.
  - `tier: 1`.
  - `decay_rate: "immutable"` (seed node `energetic-span-doe-policy`) becomes **`low`**. `immutable` is the Canon's
    decay, and no Tier 1 node has it today.
- **A6. Trust state:** every gold node is `HITL`, including seed node `energetic-span-doe-policy`, which the seed
  marks `HOTL`. Under ADR-0005 a node's `trust_state` is only a stamp at staging time; live trust comes from the
  template ledger. Template promotion needs 20 consecutive unanimous passes, and only `auto_promote` against a HOTL
  ledger entry may bypass a human. A HOTL seed would claim trust that nothing earned, and G7 needs the template to
  start HITL.
- **A7. Restricted node and edge `edge:chem:003`:**
  - The node is renamed `node:chem:restricted-negative-results-ledger`, titled "Restricted negative-results ledger
    (synthetic)".
  - Its organisation is `example-org`, and its URI is `s3://example-restricted/campaigns/negative-results-ledger-v1/`.
  - Its source is a synthetic `sources/restricted/*.md` file with no DOI and no paper quote (04 req 2).
  - The JACS negative-results fact becomes its own **public** Context node citing Vogiatzis/Reiher. The restricted
    node does not cite the paper.
  - `edge:chem:003` keeps its shape (`inter`, ACL `restricted:comp-chem-leads`, restricted Context → public BO
    SOP), so it stays the G8b and MUT-ACL case. The edge's provenance is the synthetic restricted source.
- **A8. Seed edges 001 and 002:**
  - `edge:chem:001` is `intra_kinetic` between two SOPs, so its provenance moves to a policy source.
  - `edge:chem:002` is `inter`, from Context descriptors to the BO SOP. It may keep paper provenance, as long as
    the quote is fixed (the Alegre-Requena tail, A1).

### To slice 05 (nli-calibration-pairs)
- **A9. Label mapping.** `NLIEvalSample.label` is the 3-way NLI label
  (`evals/schemas.py`: `entailment | neutral | contradiction`). The seed uses Stage B routes. The mapping is
  recorded in the fixture's NOTICE or README and in NOTES:
  - `SKIP` → `entailment`;
  - `CONTRADICTION` → `contradiction`;
  - `NOVEL_EXTENSION` → `neutral`.

  Stage B routes are not pure NLI: the numeric check and the veto can turn an entailment into a CONTRADICTION. So
  v0.3.3 measures route-level metrics (MUT-NUM recall, SKIP precision) separately, and those come from the v0.3.2
  mutations. NLIEvalSample is v0.3.1 schema and stays unchanged. Its `mutation` field already marks numeric rows.
- **A10. Re-grounding the 10 seed pairs.** Each seed pair counts toward the ≥ 90 rows only after it passes 05 req 2:
  the premise is an exact sentence of a Context-only paper node, and the `source_doi` is the DOI that node cites.
  - Pairs whose seed premise is now a Kinetic SOP (nli-007, nli-009, and nli-010's policy claim) are re-premised
    on the matching Context node, or dropped.
  - nli-010's hypothesis ("High-LOT required for Z > 36") is instance policy, not a paper claim, so its label is
    `neutral`.
  - nli-003 is rewritten (A2).
  - nli-005's "5,600-reaction radical test set" is in ANIE, so the pair is kept if its premise sentence holds it.

## For TJ
Nothing is open. A3 and A4 follow from TE Q3 (chemistry in Context, governance in Kinetic) and from mission §2.2,
which TJ has not overridden. A6 follows from ADR-0005. If TJ wants the seed's single nodes that carry both
dimensions kept as they are, that would reverse US-310, and the request should come through advisor-lead.
