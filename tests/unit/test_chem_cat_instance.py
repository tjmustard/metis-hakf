"""The ``chem-cat-opt-v1`` instance skeleton (US-313, R31-01; US-310 (2); R31-24).

``hakf init`` wrote revision 0, as it did for ``reaction-screening``. Everything here runs on
``tmp_path`` copies or reads files: nothing writes into the checked-in directory.
"""

import filecmp
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from hakf import cli
from hakf.connectors.config import load_connectors_config
from hakf.core.canon import PACKAGED_CANON, load_ratifications, verify_drift
from hakf.core.templates import TemplateRegistry
from hakf.instance import PACKAGED_RIG

ROOT = Path(__file__).resolve().parents[2]
INSTANCE = ROOT / "examples" / "chem-cat-opt-v1"
RELATIVE = "examples/chem-cat-opt-v1"
DOI_RE = re.compile(r"10\.\d{4,9}/[^\s\"'<>\])]+")
GOVERNANCE_DIRS = ("policy", "decisions", "transcripts", "restricted")
EXPECTED_ROOTS = [
    ("sources/papers", "doc", ["public"]),
    ("sources/policy", "doc", ["public"]),
    ("sources/decisions", "decision_record", ["public"]),
    ("sources/transcripts", "transcript", ["public"]),
    ("sources/restricted", "doc", ["restricted:comp-chem-leads"]),
]


def _files(base: Path, skip: frozenset[str] = frozenset()) -> list[Path]:
    return sorted(
        p.relative_to(base) for p in base.rglob("*") if p.is_file() and p.name not in skip
    )


def _git_files(*paths: str) -> list[str]:
    if not (ROOT / ".git").exists() or shutil.which("git") is None:
        pytest.skip("no .git directory or no git binary: the tracked-file check cannot run")
    out = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "-co", "--exclude-standard", "--", *paths],
        capture_output=True,
        check=True,
        text=True,
    )
    return out.stdout.splitlines()


def test_canon_is_byte_identical_to_the_package_data():
    expected = _files(PACKAGED_CANON, frozenset({"RATIFICATION.json"}))
    assert expected
    assert _files(INSTANCE / "canon") == expected
    for rel in expected:
        assert filecmp.cmp(PACKAGED_CANON / rel, INSTANCE / "canon" / rel, shallow=False), rel


def test_rig_metis_is_byte_identical_to_the_package_data():
    expected = _files(PACKAGED_RIG)
    assert expected
    assert _files(INSTANCE / "rig" / "metis") == expected
    for rel in expected:
        assert filecmp.cmp(PACKAGED_RIG / rel, INSTANCE / "rig" / "metis" / rel, shallow=False), rel


def test_the_canon_matches_its_ratification_and_loads():
    verify_drift(INSTANCE)
    assert len(TemplateRegistry.load(INSTANCE / "canon").templates) == 3


def test_the_ratifications_hold_only_the_init_record():
    records = load_ratifications(INSTANCE)
    assert [r["kind"] for r in records] == ["init"]
    assert len((INSTANCE / "ratifications.jsonl").read_text(encoding="utf-8").splitlines()) == 1


def test_validate_on_a_copy_is_valid(tmp_path):
    copy = tmp_path / "chem-cat-opt-v1"
    shutil.copytree(INSTANCE, copy)
    result = CliRunner().invoke(cli.app, ["validate", "--root", str(copy)])
    assert result.exit_code == 0, result.output
    assert result.output.rstrip().endswith("valid")


def test_only_revision_zero_of_the_graph_is_tracked():
    tracked = _git_files(f"{RELATIVE}/graph")
    assert tracked, "revision 0 must be tracked, as for reaction-screening"
    assert not [t for t in tracked if "/graph/.snapshots/1" in t]
    assert not [t for t in tracked if "/graph/.staging" in t]
    snapshots = {
        t.split("/graph/.snapshots/")[1].split("/")[0] for t in tracked if ".snapshots" in t
    }
    assert snapshots == {"0"}
    assert f"{RELATIVE}/graph/.compiled/revision.json" in tracked
    assert f"{RELATIVE}/graph/.lock" in tracked


def test_connector_roots_are_the_five_source_roots_and_gold_is_not_one():
    config = load_connectors_config(INSTANCE)
    roots = [(r.path, r.source_type, list(r.acl_scopes)) for r in config.roots]
    assert roots == EXPECTED_ROOTS
    assert not [r for r in config.roots if r.path.startswith("gold")]


def test_the_judges_are_the_mock_panel():
    data = yaml.safe_load((INSTANCE / "config" / "judges.yaml").read_text(encoding="utf-8"))
    assert data["backend"] == "mock"
    assert all(j["model"] is None for j in data["judges"])


def test_every_governance_and_restricted_source_says_synthetic():
    for sub in GOVERNANCE_DIRS:
        files = [p for p in (INSTANCE / "sources" / sub).rglob("*") if p.is_file()]
        assert files, sub
        for path in files:
            text = path.read_text(encoding="utf-8")
            assert "synthetic" in text.lower(), path
            if path.suffix == ".md":
                front = text.split("---\n")[1]
                assert yaml.safe_load(front)["synthetic"] is True, path


def test_no_doi_in_governance_or_restricted_sources():
    for sub in GOVERNANCE_DIRS:
        for path in (INSTANCE / "sources" / sub).rglob("*"):
            if path.is_file():
                assert not DOI_RE.search(path.read_text(encoding="utf-8")), path


def test_policy_states_the_gate_words_g5_needs():
    policy = " ".join(
        p.read_text(encoding="utf-8") for p in (INSTANCE / "sources" / "policy").glob("*.md")
    )
    assert " must " in policy and " must not " in policy


def test_later_sources_exist_and_are_the_three_held_back_paths():
    from evals.corpus import LATER_SOURCES

    assert len(LATER_SOURCES) == 3
    assert [p.split("/")[1] for p in LATER_SOURCES] == ["papers", "decisions", "transcripts"]
    for rel in LATER_SOURCES:
        assert not rel.startswith("/") and (INSTANCE / rel).is_file(), rel
