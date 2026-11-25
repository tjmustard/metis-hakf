"""The provenance gate."""

import hashlib
from pathlib import Path

import pytest

from hakf.core import canon as cg
from hakf.core.models import Node
from hakf.core.templates import TemplateRegistry
from hakf.gates import provenance

SOURCE = "Intro. The reactor runs at 80 C under nitrogen. Outro."
SNIPPET = "The reactor runs at 80 C"


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def node_data(**over) -> dict:
    data = {
        "id": "node:chem:reactor",
        "title": "Reactor",
        "tier": 1,
        "node_family": "term",
        "dimensions": ["context"],
        "template_id": "tpl:domain_concept:v1",
        "acl_scopes": ["team"],
        "decay_rate": "low",
        "trust_state": "HITL",
        "valid_from": "2026-11-25T00:00:00+00:00",
        "context_projection": {"summary": "The reactor runs at 80 C."},
        "provenance": [
            {
                "source_id": "src:1",
                "source_type": "doc",
                "source_hash": sha(SOURCE),
                "section_path": "a",
                "quote_snippet": SNIPPET,
                "snippet_hash": "sha256:" + sha(SNIPPET),
            }
        ],
        "version": 1,
        "updated_at": "2026-11-25T00:00:00+00:00",
        "sections": {"Context Projection": "The reactor runs at 80 C."},
    }
    data.update(over)
    return data


@pytest.fixture(scope="module")
def reg():
    return TemplateRegistry.load(Path(cg.PACKAGED_CANON))


def prov_with(**over) -> dict:
    return {**node_data()["provenance"][0], **over}


def test_good_node_passes_with_and_without_sources(reg):
    node = Node.model_validate(node_data())
    assert provenance.check(node, {"src:1": SOURCE}, reg).ok
    assert provenance.check(node, {}, reg).ok


def test_bad_snippet_hash(reg):
    node = Node.model_validate(node_data(provenance=[prov_with(snippet_hash="sha256:00")]))
    res = provenance.check(node, {}, reg)
    assert not res.ok and "snippet_hash" in res.problems[0]


def test_empty_snippet(reg):
    node = Node.model_validate(node_data(provenance=[prov_with(quote_snippet=" ")]))
    assert not provenance.check(node, {}, reg).ok


def test_snippet_absent_from_source(reg):
    node = Node.model_validate(node_data())
    res = provenance.check(node, {"src:1": "something else entirely"}, reg)
    assert not res.ok
    assert any("not in the source" in p for p in res.problems)
    assert any("source_hash" in p for p in res.problems)


def test_source_hash_mismatch_only(reg):
    node = Node.model_validate(node_data(provenance=[prov_with(source_hash="sha256:" + "0" * 64)]))
    res = provenance.check(node, {"src:1": SOURCE}, reg)
    assert [p for p in res.problems if "source_hash" in p]
    assert not [p for p in res.problems if "not in the source" in p]


def test_valid_to_before_valid_from(reg):
    # The Node model already refuses this, so the gate is exercised on a constructed copy.
    node = Node.model_validate(node_data()).model_copy(
        update={"valid_to": Node.model_validate(node_data()).valid_from.replace(year=2020)}
    )
    res = provenance.check(node, {}, reg)
    assert not res.ok and any("valid_from" in p for p in res.problems)


def test_too_few_refs_and_unregistered_template(reg):
    assert not provenance.check(Node.model_validate(node_data(provenance=[])), {}, reg).ok
    res = provenance.check(Node.model_validate(node_data(template_id="tpl:nope:v1")), {}, reg)
    assert not res.ok and "not registered" in res.problems[0]
