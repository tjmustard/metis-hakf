"""The README's source-authority list must match the Canon's precedence, in order (OPR.0.2.0.11)."""

import re
from pathlib import Path

import yaml

from hakf.core.canon import authority

REPO = Path(__file__).resolve().parents[2]
CONSTITUTION = REPO / "src" / "hakf" / "_data" / "canon" / "constitution.yaml"
README = REPO / "README.md"
HEADING = "## 🏛️ Source authority"


def _section() -> str:
    text = README.read_text(encoding="utf-8")
    assert HEADING in text, f"README has no {HEADING!r} section"
    body = text.split(HEADING, 1)[1]
    return re.split(r"^## ", body, maxsplit=1, flags=re.M)[0]


def _readme_list() -> list[tuple[str, int]]:
    return [
        (m.group(1), int(m.group(2)))
        for m in re.finditer(r"^\d+\. `([a-z_]+)` \((\d+)\)", _section(), flags=re.M)
    ]


def test_readme_authority_list_matches_the_canon_in_order() -> None:
    canon = yaml.safe_load(CONSTITUTION.read_text(encoding="utf-8"))["source_authority_precedence"]
    assert _readme_list() == list(canon.items())


def test_readme_authority_values_match_core_authority() -> None:
    for source_type, value in _readme_list():
        assert authority(source_type) == value


def test_readme_names_the_canon_file_as_the_source_of_truth() -> None:
    assert "source_authority_precedence" in _section()
    assert "constitution.yaml" in _section()
