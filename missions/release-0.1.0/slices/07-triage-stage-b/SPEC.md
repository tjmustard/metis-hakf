---
id: OPR.0.1.0.7
slice: 07-triage-stage-b
mission: release-0.1.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Implement Stage B triage: BM25 plus hashing-embedder RRF retrieval, claim decomposition, the NLI logits protocol with a seeded mock, temperature, reverse veto and numeric divergence routing, and a [triage] cross-encoder adapter."
depends_on: [OPR.0.1.0.2, OPR.0.1.0.5, OPR.0.1.0.6]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: hakf_triage
parent: null
hacf_touches: [src/hakf/curate/retrieval.py, src/hakf/curate/claims.py, src/hakf/curate/quantities.py, src/hakf/curate/nli.py, src/hakf/curate/triage.py, src/hakf/defaults.py, tests/unit/test_triage.py, tests/unit/test_retrieval.py, spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, tests/unit], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Stage B triage: hybrid retrieval, NLI logits protocol, veto and numeric divergence

## Intent

Implement Stage B:
- in-house BM25, a batched `Embedder` protocol with a deterministic hashing embedder, RRF fusion
  (`HybridNodeIndex`);
- deterministic atomic-claim decomposition;
- the `NLIScorer` raw-logits protocol with a seeded `MockNLIScorer`;
- temperature scaling, thresholds, the reverse-direction veto and the numeric-divergence check,
  which route every claim to SKIP, NOVEL_EXTENSION or CONTRADICTION;
- a `CrossEncoderNLIScorer` adapter behind `[triage]`.

Context the builder needs:
- **Authority:** mission `missions/release-0.1.0/SPEC.md`: §5.0 R6, R7, R18; D-2, D-3; US-009; §5.5
  (`[triage]` with CPU-only torch, TJ Q6 A).
- **Ledger:** node `hakf_triage` (depends on `hakf_core_models`, `hakf_connectors`). Register it with
  `python3 .agents/scripts/hyper_ledger.py ensure-node --from-spec missions/release-0.1.0/slices/07-triage-stage-b/SPEC.md --dimension Module`.
- **Push:** never.

## 1. The Confidence Mandate

**Score: 9/10.** Every algorithm and threshold is fixed below, with the defaults living in
`config/triage.yaml`. The mock is deliberately *rule-driven on the decomposed pair*, so temperature,
softmax, thresholds and the veto all run in real code (R6). Its known limit (lexical, not semantic)
is accepted risk R-1. The hashing embedder makes the dense side lexical too, which is a stated
limit (R7).

## Mini-requirements

1. **Retrieval (`hakf.curate.retrieval`):**
   - `BM25(k1=1.5, b=0.75)` over tokenised documents (lowercase `[a-z0-9]+`).
   - The `Embedder` protocol: `embed(texts: list[str]) -> np.ndarray[n, d]`. `HashingEmbedder(d=256, seed=0)`
     uses a signed feature-hashing of unigrams and bigrams over a stable hash (`hashlib.blake2b`,
     **not** `hash()`), then L2-normalises.
   - `DenseIndex(embedder)` scores by cosine.
   - `HybridNodeIndex(nodes)` with `search(query, k) -> [(version_ref, score)]` uses RRF
     `Σ 1/(60 + rank)` over BM25 and dense, and breaks ties by `version_ref`.
   - The indexed text = title + `context_projection.summary` + all sections.
2. **Decomposition (`decompose(text) -> list[Claim(text, section_path)]`):**
   - split on sentence ends `(?<=[.!?])\s+`, on `;`, and on Markdown list items;
   - strip and drop claims under 3 tokens;
   - the result is deterministic and order-preserving.
3. **NLI protocol (`hakf.curate.nli`):**
   - `NLIScorer.score(pairs: Sequence[tuple[str, str]]) -> np.ndarray[n, 3]` returns **raw logits**
     in label order `(entailment, neutral, contradiction)`. Adapters map their native order through
     config `nli.label_order`.
   - **`MockNLIScorer(seed=0, table=None)`, per (premise, hypothesis):**
     - `cov` = |hyp tokens ∩ premise tokens| / |hyp tokens| (stopwords removed);
     - `neg` = exactly one of premise/hyp contains a negation (`not`, `no`, `never`, `without`).

     The base logits are:
     - `neg and cov ≥ 0.5` → `(0, 0, 4)`;
     - `cov ≥ 0.8` → `(4, 0, 0)`;
     - otherwise `(0, 3, 0)`.

     Seeded noise `N(0, 0.01)` is added, from `np.random.default_rng(seed + stable_hash(pair))`.
     `table` maps `sha256(premise_norm + "\x00" + hyp_norm)` to explicit logits, for named
     fixtures.
4. **Routing (`StageBTriageEngine.route(claim, candidates) -> Route`):**
   - **Per claim:** take the top `k` (default 5) retrieved versions. When none score above
     `min_retrieval` (default 0.0 RRF), the route is NOVEL_EXTENSION.
   - **Forward:** premise = node text, hypothesis = claim.
   - **Temperature:** `probs = softmax(logits / T)`, with `T` from config `nli.temperature`
     (default 1.0).
   - **Per node,** in order:
     1. **Numeric divergence (R18):** align the claim with the node sentence of highest token
        Jaccard (≥ 0.3). Extract quantities (`number` + optional unit). Normalise them with the
        built-in table:
        - mass: mg/g/kg;
        - volume: µL/uL/mL/L;
        - energy: kcal/mol, kJ/mol, eV, hartree;
        - temperature: °C/K;
        - percent.

        Ignore ordinals (`Step 3`, `#3`, `3rd`), bare 4-digit years 1900-2100, and versions
        (`v1.2`, `1.2.3`). If any same-dimension pair differs by more than `numeric_rel_tol`
        (default 0.01) → CONTRADICTION, `reason: numeric`.
     2. **Contradiction:** `p_contra ≥ contra_threshold` (0.5) → CONTRADICTION, `reason: nli`.
     3. **Entailment:** `p_entail ≥ entail_threshold` (0.6). Then run the **reverse veto**
        whenever `p_entail < veto_band_hi` (0.9): score (claim, node text). If reverse
        `p_contra ≥ veto_threshold` (0.5) → CONTRADICTION, `reason: veto`; else SKIP.
   - **Precedence across nodes:** CONTRADICTION beats SKIP beats NOVEL_EXTENSION. The route keeps
     `matched_ref`, `reason`, `probs` and the aligned sentence's section ("Context Projection" or
     "Kinetic Projection").
5. **`CrossEncoderNLIScorer(model_id=None)`:**
   - It lazily imports `sentence_transformers.CrossEncoder`, else raises `MissingExtra("triage")`.
   - `model_id` defaults to `hakf.defaults.NLI_MODEL` (`dleemiller/ModernCE-base-nli`).
   - `score` returns `model.predict(pairs, apply_softmax=False)` as logits.
   - It never runs in required tests.

## 3. Implementation Plan (Task List)

- [x] Task 1: `curate/retrieval.py` (BM25, `HashingEmbedder`, `DenseIndex`, `HybridNodeIndex`).
  `VectorIndex` from slice 05's ABC is implemented by `DenseIndex`.
- [x] Task 2: `curate/claims.py` (`decompose`), and `curate/quantities.py` (extraction, unit table,
  ignore rules).
- [x] Task 3: `curate/nli.py` (protocol, mock, adapter), and add `NLI_MODEL` to `hakf/defaults.py`
  (create it if slice 08 has not).
- [x] Task 4: `curate/triage.py` (`StageBTriageEngine`, `Route`, config `config/triage.yaml`
  loading).
- [x] Task 5: tests:
  - `tests/unit/test_triage.py`:
    - a named fixture for each of the 3 routes;
    - "5 mg" vs "50 mg" → CONTRADICTION (numeric) even with table logits saying entail;
    - "Step 3" vs "Step 4" and "2025" vs "2026" → not CONTRADICTION;
    - "5 kcal/mol" vs "20.92 kJ/mol" → not divergent (equal after normalisation);
    - a forward entail flipped by the reverse veto (table logits);
    - the temperature changes probabilities but not logits;
    - determinism.
  - `tests/unit/test_retrieval.py`: BM25 hand-check on 3 docs, the RRF order, and hashing-embedder
    determinism across processes (subprocess).
  - Without the extra, `CrossEncoderNLIScorer()` → `MissingExtra("triage")`.
- [x] Task 6: the oracle, then `ensure-node`.

## 4. The Negative Space (Constraints)

- **DO NOT** return route labels from the scorer. The protocol returns logits only.
- **DO NOT** use Python's `hash()` (it is salted per process) or any non-seeded randomness.
- **DO NOT** import `torch`, `transformers` or `sentence_transformers` outside the adapter
  constructor, or download a model.
- **DO NOT** add `rank-bm25` or any new core dependency.

## Proof contract

- [ ] The three named fixtures route SKIP, NOVEL_EXTENSION and CONTRADICTION.
- [ ] "5 mg" vs "50 mg" → CONTRADICTION (numeric) despite entail logits. The Step, year and version
  negatives do not contradict. Unit-normalised equal energies do not diverge.
- [ ] The reverse veto flips one forward entailment to CONTRADICTION (`reason: veto`).
- [ ] Hashing embeddings are identical across two processes. RRF order matches the hand
  computation.
- [ ] `CrossEncoderNLIScorer()` without the extra → `MissingExtra("triage")`.
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.1.0/SPEC.md`: §5.0 R6, R7, R18; D-2, D-3; US-009.
- Seed `HAKF_SPEC.md` §1.5, §5.1 (reference only).

## Intent visual

N/A: a non-visual slice.

## Status

- compiled

## Dependencies

- Slice 02 (models), slice 05 (`VectorIndex` ABC), slice 06 (chunks/work items).
