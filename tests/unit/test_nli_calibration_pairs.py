"""NLI calibration pairs grounded in the gold graph (US-315, R31-14, R31-33).

Offline: reads the jsonl, the gold node files, the allowlist and the fixture NOTICE.
"""

import json
import re
from collections import Counter
from pathlib import Path

import pytest

from evals.schemas import NLIEvalSample

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10 floor
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "evals" / "fixtures" / "chem_cat_opt_v1"
INSTANCE = ROOT / "examples" / "chem-cat-opt-v1"
PAIRS = FIXTURE / "nli_calibration_pairs.jsonl"
DOIS = {
    s["doi"]
    for s in tomllib.loads((ROOT / "licenses" / "corpus_sources.toml").read_text("utf-8"))["source"]
}
MOL_MINUS_ONE = re.compile(r"mol[−–-]1")


def _split(text):
    fm, body = text.split("---", 2)[1:]
    return fm, body


def _gold_nodes():
    """id -> (Context-only?, Context Projection text, cited DOIs)."""
    nodes = {}
    for path in sorted((INSTANCE / "gold" / "nodes").glob("*.md")):
        fm, body = _split(path.read_text(encoding="utf-8"))
        node_id = re.search(r"^id: (\S+)", fm, re.M).group(1)
        context_only = bool(re.search(r"^dimensions:\n- context\n(?!- )", fm, re.M))
        match = re.search(
            r"## Context Projection \{#context-projection\}\n(.*?)(?=\n## |\Z)", body, re.S
        )
        sources = re.findall(r"source_id: local_fs:(\S+)", fm)
        dois = set()
        for rel in sources:
            src = (INSTANCE / rel).read_text(encoding="utf-8")
            found = re.search(r'^doi: "(.+)"', src, re.M)
            if found:
                dois.add(found.group(1))
        nodes[node_id] = (context_only, match.group(1) if match else "", dois)
    return nodes


@pytest.fixture(scope="module")
def rows():
    lines = PAIRS.read_text(encoding="utf-8").splitlines()
    assert all(lines), "no blank lines"
    return [NLIEvalSample.model_validate(json.loads(line)) for line in lines]


@pytest.fixture(scope="module")
def gold():
    return _gold_nodes()


def test_counts(rows):
    labels = Counter(r.label for r in rows)
    assert len(rows) >= 90
    assert all(labels[x] >= 30 for x in ("entailment", "neutral", "contradiction")), labels
    numeric = [r for r in rows if r.label == "contradiction" and r.mutation == "numeric"]
    assert len(numeric) >= 15


def test_every_row_is_synthetic_and_unique(rows):
    assert all(r.hypothesis_origin == "synthetic" for r in rows)
    assert all(
        json.loads(x)["hypothesis_origin"] == "synthetic"
        for x in PAIRS.read_text("utf-8").splitlines()
    )
    keys = [(r.premise_text, r.hypothesis) for r in rows]
    assert len(keys) == len(set(keys))


def test_premises_are_sentences_of_context_only_gold_nodes(rows, gold):
    for r in rows:
        assert r.premise_node_id in gold, r.premise_node_id
        context_only, text, _ = gold[r.premise_node_id]
        assert context_only, f"{r.premise_node_id} is not a Context-only node"
        assert r.premise_text in text, r.premise_text
        # a whole sentence: starts a paragraph or follows a full stop, ends at a full stop
        start = text.index(r.premise_text)
        assert start == 0 or text[start - 1] in " \n"
        assert r.premise_text.endswith(".")
        assert not text[:start].strip() or text[:start].rstrip().endswith(".")
        end = start + len(r.premise_text)
        assert end == len(text) or text[end] in " \n"


def test_dois_are_allowlisted_and_cited_by_the_premise_node(rows, gold):
    for r in rows:
        assert r.source_doi in DOIS, r.source_doi
        assert r.source_doi in gold[r.premise_node_id][2], (r.premise_node_id, r.source_doi)


def test_hypothesis_shape(rows):
    for r in rows:
        assert 1 <= len(r.hypothesis.split()) <= 40, r.hypothesis
        assert not MOL_MINUS_ONE.search(r.hypothesis + r.premise_text)


def test_numeric_contradictions_change_a_number(rows):
    num = re.compile(r"\d[\d,.]*")
    for r in rows:
        if r.mutation == "numeric":
            assert r.label == "contradiction"
            assert set(num.findall(r.hypothesis)) != set(num.findall(r.premise_text)), r.hypothesis


def test_notice_statements():
    text = " ".join((FIXTURE / "NOTICE").read_text(encoding="utf-8").split())
    assert "examples/chem-cat-opt-v1/ATTRIBUTION.md" in text
    assert "Creative Commons Attribution (CC BY)" in text and "not under the MIT licence" in text
    assert "No endorsement" in text
    assert "hypotheses are written by the hakf authors" in text.lower()
    assert "not claims of the cited authors" in text
    for mapping in (
        "SKIP -> entailment",
        "CONTRADICTION -> contradiction",
        "NOVEL_EXTENSION -> neutral",
    ):
        assert mapping in text, mapping


def test_fixture_dir_holds_only_known_files():
    assert {p.name for p in FIXTURE.iterdir()} >= {"NOTICE", "nli_calibration_pairs.jsonl"}
