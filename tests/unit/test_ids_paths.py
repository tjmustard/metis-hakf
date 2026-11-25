"""Ids, slugs, version refs, path confinement and the clock."""

import random
import re
import string
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from hakf.core.clock import Clock, FixedClock, SystemClock
from hakf.core.ids import (
    EDGE_ID_RE,
    NODE_ID_RE,
    domain_of,
    node_file_name,
    parse_version_ref,
    slug,
    unslug,
    version_ref,
)
from hakf.core.paths import PathEscape, resolve_inside

GOOD = "node:chem:reaction-screening-sop"
BAD_NODE_IDS = [
    "node:x",
    "node:../../canon",
    "node:a/b",
    "node:A:b",
    "node:a__b:c",
    "node:a::b",
    "node:a:b:",
    "node:a:b\n",
    "",
    "node:-a:b",
    "node:a:_b",
]


def test_node_id_accepts_good():
    assert NODE_ID_RE.fullmatch(GOOD)
    assert domain_of(GOOD) == "chem"


@pytest.mark.parametrize("bad", BAD_NODE_IDS)
def test_node_id_refuses_bad(bad):
    assert NODE_ID_RE.fullmatch(bad) is None
    with pytest.raises(ValueError):
        slug(bad)
    with pytest.raises(ValueError):
        domain_of(bad)


def test_edge_id_grammar():
    assert EDGE_ID_RE.fullmatch("edge:001")
    assert EDGE_ID_RE.fullmatch("edge:a:b")
    for bad in ["edge:", "edge:A", "edge:a/b", "edge:a::b", "edge:a_b", "node:a:b"]:
        assert EDGE_ID_RE.fullmatch(bad) is None


def test_slug_round_trip_and_shape():
    assert slug(GOOD) == "node__chem__reaction-screening-sop"
    assert unslug(slug(GOOD)) == GOOD
    assert slug("edge:001") == "edge__001"
    with pytest.raises(ValueError):
        unslug("node__a")  # one segment after the prefix


def _random_id(rng: random.Random) -> str:
    alphabet = string.ascii_lowercase + string.digits + "-"

    def seg() -> str:
        head = rng.choice(string.ascii_lowercase + string.digits)
        return head + "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 6)))

    return "node:" + ":".join(seg() for _ in range(rng.randint(2, 4)))


def test_slug_is_injective_over_1000_seeded_ids():
    rng = random.Random(20261125)
    ids = {_random_id(rng) for _ in range(1000)}
    assert len(ids) > 900
    slugs = {}
    for i in ids:
        assert NODE_ID_RE.fullmatch(i)
        s = slug(i)
        assert unslug(s) == i
        assert s not in slugs, f"collision: {i} and {slugs.get(s)}"
        slugs[s] = i


def test_version_refs_and_file_names():
    assert version_ref("node:chem:sop", 2) == "node:chem:sop@v2"
    assert parse_version_ref("node:chem:sop@v2") == ("node:chem:sop", 2)
    assert node_file_name("node:chem:sop", 2) == "node__chem__sop@v2.md"


@pytest.mark.parametrize("n", [0, -1, "1", 1.0, True, None])
def test_bad_versions_raise(n):
    with pytest.raises(ValueError):
        version_ref("node:chem:sop", n)
    with pytest.raises(ValueError):
        node_file_name("node:chem:sop", n)


@pytest.mark.parametrize(
    "ref", ["node:chem:sop", "node:chem:sop@v0", "node:chem:sop@v01", "x@v1", "node:chem:sop@v1\n"]
)
def test_bad_version_refs_raise(ref):
    with pytest.raises(ValueError):
        parse_version_ref(ref)


def test_resolve_inside_ok(tmp_path):
    (tmp_path / "a").mkdir()
    assert resolve_inside(tmp_path, "a", "f.md") == tmp_path.resolve() / "a" / "f.md"


def test_resolve_inside_refuses_dotdot_and_absolute(tmp_path):
    with pytest.raises(PathEscape):
        resolve_inside(tmp_path, "..", "x")
    with pytest.raises(PathEscape):
        resolve_inside(tmp_path, "a/../../x")
    with pytest.raises(PathEscape):
        resolve_inside(tmp_path, "/etc/passwd")


def test_resolve_inside_refuses_symlink_escape(tmp_path):
    base = tmp_path / "base"
    outside = tmp_path / "outside"
    base.mkdir()
    outside.mkdir()
    (base / "link").symlink_to(outside, target_is_directory=True)
    with pytest.raises(PathEscape):
        resolve_inside(base, "link", "f.md")
    assert issubclass(PathEscape, Exception)


def test_fixed_clock_steps_and_requires_tz():
    t0 = datetime(2026, 11, 25, tzinfo=timezone.utc)
    clock = FixedClock(t0, step=timedelta(seconds=5))
    assert isinstance(clock, Clock)
    assert clock.now() == t0
    assert clock.now() == t0 + timedelta(seconds=5)
    assert FixedClock(t0).now() == FixedClock(t0).now() == t0
    with pytest.raises(ValueError):
        FixedClock(datetime(2026, 11, 25))


def test_system_clock_is_tz_aware_utc():
    now = SystemClock().now()
    assert now.tzinfo is not None and now.utcoffset() == timedelta(0)


def test_no_wall_clock_calls_outside_clock_py():
    src = Path(__file__).resolve().parents[2] / "src" / "hakf"
    pattern = re.compile(r"datetime\.now\(|datetime\.utcnow\(|time\.time\(")
    offenders = [
        str(p.relative_to(src))
        for p in src.rglob("*.py")
        if p.name != "clock.py" and pattern.search(p.read_text(encoding="utf-8"))
    ]
    assert offenders == []
    assert pattern.search((src / "core" / "clock.py").read_text(encoding="utf-8"))
