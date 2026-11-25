"""Stage B retrieval: BM25, hashing embedder, RRF."""

import json
import math
import subprocess
import sys
from datetime import datetime, timezone

import numpy as np

from hakf.core.models import Node
from hakf.curate.retrieval import BM25, DenseIndex, HashingEmbedder, HybridNodeIndex, tokenize

T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)


def make_node(slug, title, summary, sections=None, version=1):
    return Node(
        id=f"node:test:{slug}",
        title=title,
        tier=2,
        node_family="sop",
        dimensions=["context"],
        template_id="domain_concept",
        acl_scopes=["public"],
        decay_rate="medium",
        trust_state="CANON",
        valid_from=T0,
        version=version,
        updated_at=T0,
        context_projection={"summary": summary},
        sections=sections or {},
    )


def test_tokenize():
    assert tokenize("Add 5 mg; Step-3!") == ["add", "5", "mg", "step", "3"]


def test_bm25_hand_check():
    docs = [["a", "b"], ["a", "c", "c"], ["d"]]
    idf = math.log(1 + (3 - 2 + 0.5) / (2 + 0.5))
    s = BM25(docs).scores(["a"])
    assert s[0] == np.float64(idf * 2.5 / 2.5) or math.isclose(s[0], idf)
    assert math.isclose(s[1], idf * 2.5 / (1 + 1.5 * (0.25 + 0.75 * 1.5)))
    assert s[2] == 0.0


def test_rrf_exact_when_both_lists_agree():
    a = make_node("alpha", "Alpha", "quantum zebra protocol")
    b = make_node("beta", "Beta", "unrelated gardening notes")
    idx = HybridNodeIndex([b, a])
    out = idx.search("quantum zebra protocol", 5)
    assert out[0][0] == "node:test:alpha@v1"
    assert math.isclose(out[0][1], 2 / 61)


def test_rrf_tie_break_by_ref_and_empty():
    a = make_node("a", "Same", "identical words here")
    b = make_node("b", "Same", "identical words here")
    idx = HybridNodeIndex([b, a])
    assert [r for r, _ in idx.search("identical words", 5)] == ["node:test:a@v1", "node:test:b@v1"]
    assert idx.search("zzzz", 5) == []


def test_dense_index_is_a_vector_index():
    d = DenseIndex(HashingEmbedder())
    d.add("x", "red apple pie")
    d.add("y", "blue ocean wave")
    assert d.search("red apple", 1)[0][0] == "x"
    assert len(d.embed(["a b"])[0]) == 256


def test_hashing_embedder_unit_norm():
    v = HashingEmbedder().embed(["hello world", ""])
    assert math.isclose(float(np.linalg.norm(v[0])), 1.0)
    assert not v[1].any()


def test_hashing_embedder_identical_across_processes():
    code = (
        "import json;from hakf.curate.retrieval import HashingEmbedder;"
        "print(json.dumps(HashingEmbedder().embed(['add 5 mg of catalyst'])[0].tolist()))"
    )
    other = json.loads(subprocess.check_output([sys.executable, "-c", code], text=True))
    here = HashingEmbedder().embed(["add 5 mg of catalyst"])[0].tolist()
    assert other == here
