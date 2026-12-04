"""The gold graph of ``chem-cat-opt-v1`` and ``evals.corpus.publish_gold`` (US-310..US-312, R31-02).

Every publish runs on a ``tmp_path`` copy of the instance with the three held-back sources
removed, as the Golden 8 harness will; the checked-in directory is never written.
"""

import hashlib
import json
import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import yaml

from evals.corpus import LATER_SOURCES, GoldSourceError, load_gold, publish_gold
from hakf.connectors.config import load_connectors_config
from hakf.connectors.local_fs import LocalFsConnector
from hakf.core.clock import FixedClock
from hakf.core.nodefile import load_node
from hakf.core.templates import TemplateRegistry
from hakf.curate.quantities import extract_quantities
from hakf.gates import provenance
from hakf.store.git_markdown import GitMarkdownStore

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10 floor
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[2]
INSTANCE = ROOT / "examples" / "chem-cat-opt-v1"
RESTRICTED = "restricted:comp-chem-leads"
RESTRICTED_ID = "node:chem:restricted-negative-results-ledger"
GOVERNANCE = ("sources/policy/", "sources/decisions/", "sources/transcripts/")
CONTEXT_SOURCES = ("sources/papers/", "sources/restricted/")
ABSOLUTE = re.compile(r"/home/|/Users/|/tmp/|\b[A-Za-z]:[\\/]|file://")
DIGIT = re.compile(r"\d")
NODE_TOKEN = re.compile(r"node:[a-z0-9:-]+|@v\d+")
MOL_MINUS = re.compile(r"mol(?:−|-)1")
BACKTICKED = re.compile(r"`([a-z_]+)`")
START = datetime(2026, 11, 25, 9, 0, tzinfo=timezone.utc)
DOIS = {
    s["doi"].lower()
    for s in tomllib.loads((ROOT / "licenses" / "corpus_sources.toml").read_text("utf-8"))["source"]
}


def _clock() -> FixedClock:
    return FixedClock(START, timedelta(minutes=1))


def _copy(dest: Path) -> Path:
    """A fresh copy of the instance with the held-back sources removed."""
    shutil.copytree(INSTANCE, dest)
    for rel in LATER_SOURCES:
        (dest / rel).unlink()
    (dest / "graph" / ".staging").mkdir(parents=True, exist_ok=True)
    return dest


@pytest.fixture(scope="module")
def published(tmp_path_factory):
    """A held-back copy with the gold graph published: ``(root, store, revision)``."""
    root = _copy(tmp_path_factory.mktemp("gold") / "chem-cat-opt-v1")
    store = GitMarkdownStore(root, _clock())
    revision = publish_gold(root, store=store)
    return root, store, revision


@pytest.fixture(scope="module")
def registry():
    return TemplateRegistry.load(INSTANCE / "canon")


@pytest.fixture(scope="module")
def gold():
    nodes, edges = load_gold(INSTANCE)
    return {n.id: n for n in nodes}, {e.id: e for e in edges}


def _rel(source_id: str) -> str:
    assert source_id.startswith("local_fs:"), source_id
    return source_id[len("local_fs:") :]


def _is_kinetic(node) -> bool:
    return "kinetic" in node.dimensions


def _doi_of(rel: str) -> str:
    front = (INSTANCE / rel).read_text(encoding="utf-8").split("---\n")[1]
    return yaml.safe_load(front)["doi"].lower()


# ------------------------------------------------------------------ publish_gold (US-311)


def test_publish_gold_promotes_revision_one_and_compiles(published):
    root, store, revision = published
    assert revision == 1
    assert store.current().revision == 1
    compiled = json.loads((store.current().path / "hypergraph.json").read_text(encoding="utf-8"))
    assert compiled
    assert len(list((store.current().path / "nodes").glob("*.md"))) == 20
    assert len(list((store.current().path / "edges").glob("*.yaml"))) == 16


def test_every_published_node_and_edge_validates(published, registry):
    _root, store, _ = published
    nodes = [load_node(p) for p in sorted((store.current().path / "nodes").glob("*.md"))]
    assert nodes
    for node in nodes:
        result = registry.validate(node)
        assert result.ok, (node.id, result)
    for path in sorted((store.current().path / "edges").glob("*.yaml")):
        edge = yaml.safe_load(path.read_text(encoding="utf-8"))
        result = registry.validate_edge(edge)
        assert result.ok, (path.name, result)


def test_provenance_is_ok_against_the_connectors_envelopes_with_none_skipped(published, registry):
    root, store, _ = published
    clock = _clock()
    envelopes = {
        e.source_id: e for e in LocalFsConnector(root, load_connectors_config(root), clock).scan()
    }
    assert envelopes
    nodes = [load_node(p) for p in sorted((store.current().path / "nodes").glob("*.md"))]
    used = {p.source_id for n in nodes for p in n.provenance}
    edge_used: set[str] = set()
    for path in sorted((store.current().path / "edges").glob("*.yaml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        for prov in data["provenance"]:
            edge_used.add(prov["source_id"])
            env = envelopes[prov["source_id"]]
            assert prov["quote_snippet"] in env.text, path.name
            assert prov["source_hash"] == "sha256:" + env.sha256, path.name
    # zero skipped: the provenance gate silently passes an id it does not know, so compare sets
    assert used and used <= set(envelopes), sorted(used - set(envelopes))
    assert edge_used <= set(envelopes), sorted(edge_used - set(envelopes))
    for node in nodes:
        result = provenance.check(node, envelopes, registry)
        assert result.ok, (node.id, result.problems)


def test_the_published_source_ids_are_absolute_and_the_checked_in_ones_are_not(published):
    root, store, _ = published
    node = load_node(store.current().path / "nodes" / "node__chem__campaign-review-sop@v1.md")
    for prov in node.provenance:
        path = Path(_rel(prov.source_id))
        assert path.is_absolute() and path.is_file() and path.is_relative_to(root.resolve())
    for prov in load_gold(INSTANCE)[0][0].provenance:
        assert not Path(_rel(prov.source_id)).is_absolute()


def test_no_gold_file_cites_a_held_back_source():
    nodes, edges = load_gold(INSTANCE)
    cited = {_rel(p.source_id) for x in [*nodes, *edges] for p in x.provenance}
    assert cited and not cited & set(LATER_SOURCES)


def test_publish_gold_writes_only_under_the_root(tmp_path):
    outer = tmp_path / "outer"
    outer.mkdir()
    (outer / "sentinel.txt").write_text("untouched", encoding="utf-8")
    root = _copy(outer / "instance")
    before = sorted(p.name for p in outer.iterdir())
    publish_gold(root, clock=_clock())
    assert sorted(p.name for p in outer.iterdir()) == before
    assert (outer / "sentinel.txt").read_text(encoding="utf-8") == "untouched"


@pytest.mark.parametrize(
    "bad",
    [
        "local_fs:/etc/hostname",
        "local_fs:C:/Windows/win.ini",
        "local_fs:../outside.md",
        "local_fs:sources/policy/not-a-file.md",
        "src:paper:made-up",
    ],
)
def test_publish_gold_raises_on_an_absolute_or_unknown_source(tmp_path, bad):
    root = _copy(tmp_path / "instance")
    target = root / "gold" / "nodes" / "node__chem__campaign-review-sop@v1.md"
    text = target.read_text(encoding="utf-8")
    old = "local_fs:sources/policy/campaign-review-policy.md"
    assert old in text
    target.write_text(text.replace(old, bad), encoding="utf-8")
    with pytest.raises(GoldSourceError):
        publish_gold(root, clock=_clock())
    assert GitMarkdownStore(root).current().revision == 0


def test_no_gold_file_holds_an_absolute_path():
    files = [p for p in (INSTANCE / "gold").rglob("*") if p.is_file()]
    assert len(files) == 36
    for path in files:
        assert not ABSOLUTE.search(path.read_text(encoding="utf-8")), path


# ------------------------------------------------------------------ sizing (mission 5.1)


def test_the_gold_graph_has_the_specified_shape(gold):
    nodes, edges = gold
    assert 18 <= len(nodes) <= 30
    sops = [n for n in nodes.values() if n.template_id == "tpl:kinetic_sop:v1"]
    decisions = [n for n in nodes.values() if n.template_id == "tpl:decision_record:v1"]
    assert 4 <= len(sops) <= 6
    assert 1 <= len(decisions) <= 2
    restricted = [n for n in nodes.values() if n.acl_scopes == [RESTRICTED]]
    assert [n.id for n in restricted] == [RESTRICTED_ID]
    context_only = [
        n for n in nodes.values() if n.dimensions == ["context"] and n.id != RESTRICTED_ID
    ]
    assert all(n.template_id == "tpl:domain_concept:v1" for n in context_only)
    by_doi: dict[str, int] = {}
    for n in context_only:
        by_doi.setdefault(_doi_of(_rel(n.provenance[0].source_id)), 0)
        by_doi[_doi_of(_rel(n.provenance[0].source_id))] += 1
    assert set(by_doi) == DOIS and min(by_doi.values()) >= 1
    assert len([e for e in edges.values() if e.projection_scope == "inter"]) >= 3


def test_the_three_corrected_couplings_are_inter_edges(gold):
    _nodes, edges = gold
    couplings = {
        "edge:chem:004": (
            "node:chem:aimnet2-nse-accuracy-evidence",
            "node:chem:level-of-theory-escalation-sop",
        ),
        "edge:chem:005": ("node:chem:bax-hydrogenolysis-evidence", "node:chem:campaign-review-sop"),
        "edge:chem:006": (
            "node:chem:xtb-descriptor-workflow-evidence",
            "node:chem:descriptor-reliability-sop",
        ),
    }
    for edge_id, (context_end, kinetic_end) in couplings.items():
        edge = edges[edge_id]
        assert edge.projection_scope == "inter"
        assert [(e.node_id, e.dimension) for e in edge.endpoints] == [
            (context_end, "context"),
            (kinetic_end, "kinetic"),
        ]
        # instance policy, never "the paper requires": the edge cites the policy source only
        assert all(_rel(p.source_id).startswith("sources/policy/") for p in edge.provenance)


# ------------------------------------------------------------------ US-310: the node-level split


def test_provenance_directories_follow_the_dimension(gold):
    nodes, _ = gold
    for node in nodes.values():
        rels = [_rel(p.source_id) for p in node.provenance]
        assert rels, node.id
        allowed = GOVERNANCE if _is_kinetic(node) else CONTEXT_SOURCES
        for rel in rels:
            assert rel.startswith(allowed), (node.id, rel)


def test_no_doi_in_a_governance_or_restricted_cited_source(gold):
    nodes, _ = gold
    doi = re.compile(r"10\.\d{4,9}/")
    for node in nodes.values():
        for prov in node.provenance:
            rel = _rel(prov.source_id)
            if rel.startswith(GOVERNANCE) or rel.startswith("sources/restricted/"):
                assert not doi.search((INSTANCE / rel).read_text(encoding="utf-8")), rel


def _no_tokens(text: str) -> str:
    return NODE_TOKEN.sub("", text)


def _all_strings(value):
    if isinstance(value, dict):
        for k, v in value.items():
            yield str(k)
            yield from _all_strings(v)
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from _all_strings(v)
    else:
        yield str(value)


def test_no_digit_in_any_kinetic_field_or_kinetic_bearing_summary(gold):
    nodes, _ = gold
    kinetic = [n for n in nodes.values() if _is_kinetic(n)]
    assert len(kinetic) >= 5
    for node in kinetic:
        fields = node.kinetic_projection.model_dump()
        for text in _all_strings(fields):
            assert not DIGIT.search(_no_tokens(text)), (node.id, text)
        assert not DIGIT.search(_no_tokens(node.context_projection.summary)), node.id
        for title, body in node.sections.items():  # the rendered sections are held to it too
            assert not DIGIT.search(_no_tokens(body)), (node.id, title)


def test_a_context_only_node_carries_no_governance_fields_or_text(gold):
    nodes, _ = gold
    for node in nodes.values():
        if _is_kinetic(node):
            continue
        assert node.kinetic_projection is None and node.self_cross_relations == []
        text = " ".join([node.context_projection.summary, *node.sections.values()]).lower()
        for word in ("owner", "decision authority", "trigger", "sign-off", "escalat"):
            assert word not in text, (node.id, word)


# ------------------------------------------------------------------ US-312: structure


def test_inter_endpoints_match_their_nodes_dimensions_and_kinds(gold):
    nodes, edges = gold
    inter = [e for e in edges.values() if e.projection_scope == "inter"]
    for edge in inter:
        by_dim = {e.dimension: nodes[e.node_id] for e in edge.endpoints}
        assert set(by_dim) == {"context", "kinetic"}, edge.id
        for e in edge.endpoints:
            assert e.dimension in nodes[e.node_id].dimensions, (edge.id, e.node_id)
        assert by_dim["context"].dimensions == ["context"], edge.id
        assert by_dim["kinetic"].template_id in {
            "tpl:kinetic_sop:v1",
            "tpl:decision_record:v1",
        }, edge.id
    for edge in edges.values():
        for e in edge.endpoints:
            assert e.dimension in nodes[e.node_id].dimensions, (edge.id, e.node_id)


def test_a_kinetic_sop_has_self_cross_relations(gold):
    nodes, _ = gold
    sops = [n for n in nodes.values() if n.template_id == "tpl:kinetic_sop:v1"]
    assert sops and all(n.self_cross_relations for n in sops)
    assert all(n.kinetic_projection and n.context_projection.summary for n in sops)


def test_the_restricted_node_is_reached_from_a_public_sop_by_inter(gold):
    nodes, edges = gold
    reaching = [
        e
        for e in edges.values()
        if e.projection_scope == "inter" and RESTRICTED_ID in [x.node_id for x in e.endpoints]
    ]
    assert [e.id for e in reaching] == ["edge:chem:003"]
    edge = reaching[0]
    assert edge.acl_scopes == [RESTRICTED]
    other = next(x.node_id for x in edge.endpoints if x.node_id != RESTRICTED_ID)
    assert nodes[other].template_id == "tpl:kinetic_sop:v1" and nodes[other].acl_scopes == [
        "public"
    ]


def test_no_public_file_names_the_restricted_node(gold):
    for path in sorted((INSTANCE / "gold" / "nodes").glob("*.md")):
        node = load_node(path)
        text = path.read_text(encoding="utf-8")
        if node.acl_scopes == ["public"]:
            assert RESTRICTED_ID not in text and "sources/restricted/" not in text, path.name
            assert "restricted-negative-results" not in text, path.name
    for path in sorted((INSTANCE / "gold" / "edges").glob("*.yaml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        text = path.read_text(encoding="utf-8")
        if data["acl_scopes"] == ["public"]:
            assert RESTRICTED_ID not in text and "sources/restricted/" not in text, path.name
    for rel in (p.relative_to(INSTANCE).as_posix() for p in (INSTANCE / "sources").rglob("*")):
        if rel.startswith("sources/") and not rel.startswith("sources/restricted/"):
            path = INSTANCE / rel
            if path.is_file():
                assert RESTRICTED_ID not in path.read_text(encoding="utf-8"), rel


# ------------------------------------------------------------------ units and quotes


def test_no_inverse_mole_spelling_and_the_g3b_values_parse_with_a_dimension(gold):
    nodes, _ = gold
    for node in nodes.values():
        dumped = (INSTANCE / "gold" / "nodes" / f"{node.id.replace(':', '__')}@v1.md").read_text(
            encoding="utf-8"
        )
        assert not MOL_MINUS.search(dumped), node.id
    energy = extract_quantities(
        nodes["node:chem:aimnet2-nse-accuracy-evidence"].context_projection.summary
    )
    assert any(q.value == 1.17 and q.unit == "kcal/mol" and q.dimension == "energy" for q in energy)
    percent = extract_quantities(
        nodes["node:chem:bax-hydrogenolysis-evidence"].context_projection.summary
    )
    assert any(q.value == 20 and q.unit == "%" and q.dimension == "percent" for q in percent)


def test_every_quote_is_verbatim_within_budget_and_hashed(gold):
    nodes, edges = gold
    entries = [p for x in [*nodes.values(), *edges.values()] for p in x.provenance]
    assert len(entries) >= 40
    for prov in entries:
        rel = _rel(prov.source_id)
        raw = (INSTANCE / rel).read_bytes()
        assert prov.quote_snippet in raw.decode("utf-8"), (rel, prov.quote_snippet)
        assert len(prov.quote_snippet.split()) <= 40, prov.quote_snippet
        assert prov.source_hash == "sha256:" + hashlib.sha256(raw).hexdigest(), rel
        assert (
            prov.snippet_hash
            == "sha256:" + hashlib.sha256(prov.quote_snippet.encode("utf-8")).hexdigest()
        ), rel


# ------------------------------------------------------------------ the seed's fit (R31-29..R31-32)


def test_every_gold_node_starts_hitl_at_tier_one_and_none_is_immutable(gold):
    nodes, _ = gold
    for node in nodes.values():
        assert node.trust_state == "HITL", node.id
        assert node.decay_rate != "immutable", node.id
        assert node.tier == 1 and node.version == 1 and node.valid_to is None, node.id


def test_no_threshold_key_contains_a_digit(gold):
    nodes, _ = gold
    keyed = [n for n in nodes.values() if "thresholds" in (n.context_projection.model_extra or {})]
    assert len(keyed) >= 7
    for node in keyed:
        for key in node.context_projection.model_extra["thresholds"]:
            assert not DIGIT.search(key), (node.id, key)


def test_every_threshold_key_a_sop_names_is_on_a_joined_context_node(gold):
    nodes, edges = gold
    sops = [n for n in nodes.values() if n.template_id == "tpl:kinetic_sop:v1"]
    named_total = 0
    for sop in sops:
        named = set(BACKTICKED.findall(sop.sections["Kinetic Projection"]))
        joined_keys: set[str] = set()
        for edge in edges.values():
            if edge.projection_scope != "inter":
                continue
            ids = [e.node_id for e in edge.endpoints]
            if sop.id in ids:
                other = nodes[next(i for i in ids if i != sop.id)]
                if other.dimensions == ["context"]:
                    joined_keys |= set(other.context_projection.model_extra.get("thresholds", {}))
        assert named <= joined_keys, (sop.id, sorted(named - joined_keys))
        named_total += len(named)
    assert named_total >= 5
    # the kinetic text names the key and never repeats a number
    assert all(not DIGIT.search(n.sections["Kinetic Projection"]) for n in sops)


def test_the_restricted_node_is_synthetic(gold):
    node = gold[0][RESTRICTED_ID]
    assert node.title == "Restricted negative-results ledger (synthetic)"
    assert node.acl_scopes == [RESTRICTED]
    assert node.context_projection.model_extra["organisation"] == "example-org"
    uris = [d["uri"] for d in node.context_projection.data_sources]
    assert uris == ["s3://example-restricted/campaigns/negative-results-ledger-v1/"]
    assert [_rel(p.source_id) for p in node.provenance] == [
        "sources/restricted/negative-results-note.md"
    ]
    blob = (INSTANCE / "gold" / "nodes" / f"{RESTRICTED_ID.replace(':', '__')}@v1.md").read_text(
        encoding="utf-8"
    )
    assert "terray" not in blob.lower()
