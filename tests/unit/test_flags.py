"""The hardened flag queue: atomic appends, the line limit and the token bucket (R11)."""

import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from hakf.core.clock import FixedClock
from hakf.core.models import MAX_FLAG_LINE_BYTES, GapFlag
from hakf.queue.flags import (
    FlagTooLarge,
    InvalidFlagConfig,
    RateLimited,
    append_flag,
    flags_path,
    load_flag_config,
    read_flag_ids,
    reset_rate_limiter,
)

NOW = datetime(2026, 6, 1, tzinfo=timezone.utc)

_WRITER = """
import sys
from datetime import datetime, timezone
from hakf.core.models import GapFlag
from hakf.queue.flags import append_flag
root, tag = sys.argv[1], sys.argv[2]
for i in range(500):
    append_flag(root, GapFlag(
        flag_id=f"flag:{tag}-{i}", ts=datetime(2026, 6, 1, tzinfo=timezone.utc), kind="gap",
        effective_scopes=["public"], intent="x" * 200, node_refs=[], detail="d" * 200,
        graph_revision="0",
    ))
"""


@pytest.fixture(autouse=True)
def _fresh_limiter():
    reset_rate_limiter()


def make_flag(flag_id="flag:one", kind="gap", detail="d", **over) -> GapFlag:
    data = dict(
        flag_id=flag_id,
        ts=NOW,
        kind=kind,
        effective_scopes=["public"],
        intent="needs a step",
        node_refs=[],
        detail=detail,
        graph_revision="3",
    )
    data.update(over)
    return GapFlag(**data)


class Ticking:
    """A clock the test moves by hand."""

    def __init__(self):
        self.t = NOW

    def now(self):
        return self.t


def set_rate(root, rate):
    (root / "config").mkdir(parents=True, exist_ok=True)
    (root / "config" / "flags.yaml").write_text(f"rate_per_minute: {rate}\n")


def test_two_processes_appending_500_lines_each_leave_1000_intact_lines(tmp_path):
    set_rate(tmp_path, 100000)
    procs = [
        subprocess.Popen([sys.executable, "-c", _WRITER, str(tmp_path), tag]) for tag in ("a", "b")
    ]
    assert [p.wait(timeout=120) for p in procs] == [0, 0]
    lines = flags_path(tmp_path).read_text(encoding="utf-8").split("\n")
    assert lines.pop() == ""  # the file ends with a newline, and nothing after it
    assert len(lines) == 1000
    flags = [GapFlag.model_validate(json.loads(line)) for line in lines]
    assert len({f.flag_id for f in flags}) == 1000
    assert read_flag_ids(tmp_path) == {f.flag_id for f in flags}


def test_a_line_over_16384_bytes_is_refused_and_16384_is_accepted(tmp_path):
    base = make_flag(detail="")
    room = MAX_FLAG_LINE_BYTES - len(base.to_json_line().encode())
    exact = make_flag(detail="x" * room)
    assert len(exact.to_json_line().encode()) == 16384
    append_flag(tmp_path, exact)
    over = GapFlag.model_construct(**{**exact.model_dump(), "detail": "x" * (room + 1)})
    assert len(over.to_json_line().encode()) == 16385
    with pytest.raises(FlagTooLarge):
        append_flag(tmp_path, over)
    with pytest.raises(ValidationError):  # the model refuses it before it reaches the writer
        make_flag(detail="x" * (room + 1))
    assert len(read_flag_ids(tmp_path)) == 1  # only the exact line landed


def test_the_line_limit_can_be_lowered_in_config(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "flags.yaml").write_text("max_line_bytes: 300\n")
    append_flag(tmp_path, make_flag())
    with pytest.raises(FlagTooLarge):
        append_flag(tmp_path, make_flag("flag:two", detail="x" * 400))


def test_a_mapping_is_validated_as_a_gapflag(tmp_path):
    good = make_flag().model_dump(mode="json")
    append_flag(tmp_path, good)
    with pytest.raises(ValidationError):
        append_flag(tmp_path, {**good, "kind": "nonsense", "flag_id": "flag:bad"})
    with pytest.raises(ValidationError):
        append_flag(tmp_path, {**good, "flag_id": "flag:extra", "surprise": 1})
    assert read_flag_ids(tmp_path) == {"flag:one"}


def test_the_effective_scopes_are_recorded_on_the_line(tmp_path):
    append_flag(tmp_path, make_flag(effective_scopes=["public", "restricted:x"]))
    line = json.loads(flags_path(tmp_path).read_text())
    assert line["effective_scopes"] == ["public", "restricted:x"]


def test_rate_limit_of_5_a_minute_refuses_the_6th(tmp_path):
    set_rate(tmp_path, 5)
    clock = FixedClock(NOW)
    for i in range(5):
        append_flag(tmp_path, make_flag(f"flag:{i}"), clock=clock)
    with pytest.raises(RateLimited):
        append_flag(tmp_path, make_flag("flag:6"), clock=clock)
    assert len(read_flag_ids(tmp_path)) == 5


def test_the_bucket_refills_with_time(tmp_path):
    set_rate(tmp_path, 5)
    clock = Ticking()
    for i in range(5):
        append_flag(tmp_path, make_flag(f"flag:{i}"), clock=clock)
    clock.t += timedelta(seconds=11)  # 5 per minute: one token every 12 s
    with pytest.raises(RateLimited):
        append_flag(tmp_path, make_flag("flag:early"), clock=clock)
    clock.t += timedelta(seconds=2)
    append_flag(tmp_path, make_flag("flag:later"), clock=clock)
    assert "flag:later" in read_flag_ids(tmp_path)


def test_system_raised_kinds_are_not_rate_limited(tmp_path):
    set_rate(tmp_path, 1)
    clock = FixedClock(NOW)
    for i in range(4):
        append_flag(tmp_path, make_flag(f"flag:r{i}", kind="ratification_missing"), clock=clock)
    assert len(read_flag_ids(tmp_path)) == 4


def test_each_instance_has_its_own_bucket(tmp_path):
    clock = FixedClock(NOW)
    for name in ("a", "b"):
        root = tmp_path / name
        set_rate(root, 1)
        append_flag(root, make_flag(), clock=clock)
        with pytest.raises(RateLimited):
            append_flag(root, make_flag("flag:two"), clock=clock)


def test_the_default_rate_is_60_a_minute(tmp_path):
    assert load_flag_config(tmp_path).rate_per_minute == 60
    clock = FixedClock(NOW)
    for i in range(60):
        append_flag(tmp_path, make_flag(f"flag:{i}"), clock=clock)
    with pytest.raises(RateLimited):
        append_flag(tmp_path, make_flag("flag:61"), clock=clock)


@pytest.mark.parametrize(
    "bad", ["rate_per_minute: 0", "rate_per_minute: x", "- 1", "max_line_bytes: true"]
)
def test_a_bad_flag_config_is_refused(tmp_path, bad):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "flags.yaml").write_text(bad + "\n")
    with pytest.raises(InvalidFlagConfig):
        load_flag_config(tmp_path)
