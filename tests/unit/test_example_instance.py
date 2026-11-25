"""R21: the checked-in example is ``hakf init`` output plus connectors and synthetic sources."""

import filecmp
import shutil
from pathlib import Path

from hakf.core.canon import PACKAGED_CANON, verify_drift
from hakf.core.templates import TemplateRegistry
from hakf.instance import PACKAGED_RIG
from tests.integration.conftest import EXAMPLE, make_world


def _files(base: Path, skip: frozenset[str] = frozenset()) -> list[Path]:
    return sorted(
        p.relative_to(base) for p in base.rglob("*") if p.is_file() and p.name not in skip
    )


def test_canon_is_byte_identical_to_the_package_data():
    expected = _files(PACKAGED_CANON, frozenset({"RATIFICATION.json"}))
    assert expected
    assert _files(EXAMPLE / "canon") == expected
    for rel in expected:
        assert filecmp.cmp(PACKAGED_CANON / rel, EXAMPLE / "canon" / rel, shallow=False), rel


def test_rig_metis_is_byte_identical_to_the_package_data():
    expected = _files(PACKAGED_RIG)
    assert expected
    assert _files(EXAMPLE / "rig" / "metis") == expected
    for rel in expected:
        assert filecmp.cmp(PACKAGED_RIG / rel, EXAMPLE / "rig" / "metis" / rel, shallow=False), rel


def test_the_example_canon_matches_its_ratification_and_loads():
    verify_drift(EXAMPLE)
    assert len(TemplateRegistry.load(EXAMPLE / "canon").templates) == 3


def test_every_source_is_synthetic_and_under_a_configured_root(tmp_path):
    world = make_world(tmp_path / "copy", hold_back=False)
    sources = _files(world.root / "sources")
    assert len(sources) == 6
    assert len(world.ingest()) == 6  # one paragraph or cue each: six chunks, six work items
    shutil.rmtree(world.root / "sources")
