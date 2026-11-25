"""Append-only flag log at ``queue/flags/flags.jsonl``.

This is the minimal writer slice 06 needs; slice 13 owns and hardens it.
"""

import fcntl
import json
import os
from pathlib import Path

from hakf.core.models import GapFlag

FLAGS_RELPATH = Path("queue") / "flags" / "flags.jsonl"


def flags_path(root: Path | str) -> Path:
    """Return the flag log path under an instance root."""
    return Path(root) / FLAGS_RELPATH


def append_flag(root: Path | str, flag: GapFlag) -> None:
    """Append one flag as a single line under an exclusive flock."""
    path = flags_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    line = (flag.to_json_line() + "\n").encode("utf-8")
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        os.write(fd, line)  # one write per line
        os.fsync(fd)
    finally:
        os.close(fd)  # closing releases the lock


def read_flag_ids(root: Path | str) -> set[str]:
    """Return the ``flag_id`` of every line in the log; a missing log is empty."""
    path = flags_path(root)
    if not path.exists():
        return set()
    ids: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            ids.add(json.loads(line)["flag_id"])
    return ids
