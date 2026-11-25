"""The packaged starter Canon: Q4 B / Q8 A edits and RATIFICATION.json hashes."""

import hashlib
import json
from pathlib import Path

import pytest
import yaml

CANON = Path(__file__).resolve().parents[2] / "src" / "hakf" / "_data" / "canon"
SEED = Path(__file__).resolve().parents[2] / "incoming" / "handoff-v0.1.3" / "canon"
NAMES = [
    "constitution.yaml",
    "templates/domain_concept.yaml",
    "templates/decision_record.yaml",
    "templates/kinetic_sop.yaml",
]


def _load(p: Path):
    return yaml.safe_load(p.read_text(encoding="utf-8"))


def test_kinetic_sop_has_the_authorised_changes():
    tpl = _load(CANON / "templates/kinetic_sop.yaml")
    assert tpl["required_dimensions"] == ["context", "kinetic"]
    fields = tpl["required_frontmatter_fields"]
    assert fields[fields.index("valid_from") + 1] == "context_projection.summary"
    assert (
        fields[fields.index("kinetic_projection.decision_authority") + 1] == "self_cross_relations"
    )
    assert tpl["required_markdown_sections"] == ["Context Projection", "Kinetic Projection"]
    assert tpl["template_id"] == "tpl:kinetic_sop:v1"


@pytest.mark.skipif(not SEED.exists(), reason="incoming/ seed is untracked and absent")
def test_other_files_equal_the_seed_and_kinetic_differs_only_by_q4_q8():
    for name in NAMES[:3]:
        assert _load(CANON / name) == _load(SEED / name), name
    new, old = _load(CANON / NAMES[3]), _load(SEED / NAMES[3])
    old["required_dimensions"] = ["context", "kinetic"]
    f = old["required_frontmatter_fields"]
    f.insert(f.index("valid_from") + 1, "context_projection.summary")
    f.insert(f.index("kinetic_projection.decision_authority") + 1, "self_cross_relations")
    assert new == old


def test_ratification_records_authority_and_hashes():
    rat = json.loads((CANON / "RATIFICATION.json").read_text(encoding="utf-8"))
    assert rat["constitution_version"] == "1.0.0"
    assert rat["date"] == "2026-11-25"
    assert [(c["decision"], c["row"]) for c in rat["changes"]] == [
        ("Q4 B", "qitem-20261125060700-dea7d8e2835f7167"),
        ("Q8 A", "qitem-20261125062651-7897551fa5c439fd"),
    ]
    assert set(rat["files"]) == set(NAMES)
    for rel, sha in rat["files"].items():
        assert hashlib.sha256((CANON / rel).read_bytes()).hexdigest() == sha, rel
