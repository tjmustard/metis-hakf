"""Append-only flag log at ``queue/flags/flags.jsonl`` (R11).

``append_flag`` validates the line as a ``GapFlag``, refuses an over-long line, applies a
per-process token bucket to the agent-facing kinds, and writes the whole line with one
``os.write`` under ``fcntl.flock(LOCK_EX)``.
"""

import json
import os
import threading
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from hakf.core.clock import Clock, SystemClock
from hakf.core.models import MAX_FLAG_LINE_BYTES, GapFlag
from hakf.errors import HakfError
from hakf.queue.purge_pending import open_append_locked

FLAGS_RELPATH = Path("queue") / "flags" / "flags.jsonl"
DEFAULT_RATE_PER_MINUTE = 60

#: The kinds an agent can raise through the tool surface. System-raised kinds (Stage A's
#: ``ratification_missing``, the curator's ``contradiction_rejected``) are never rate limited, so
#: a bulk ingest cannot be refused by the limiter that protects the tools.
RATE_LIMITED_KINDS = frozenset({"gap", "patch"})


class RateLimited(HakfError):
    """Raised by ``append_flag`` when the per-process token bucket is empty."""


class FlagTooLarge(HakfError, ValueError):
    """Raised for a flag line over the byte limit."""


class InvalidFlagConfig(HakfError):
    """Raised for a ``config/flags.yaml`` value that is refused."""


@dataclass(frozen=True)
class FlagConfig:
    """Settings from ``config/flags.yaml``."""

    rate_per_minute: int = DEFAULT_RATE_PER_MINUTE
    max_line_bytes: int = MAX_FLAG_LINE_BYTES


def load_flag_config(root: Path | str) -> FlagConfig:
    """Load ``<root>/config/flags.yaml`` over the defaults; a missing file gives the defaults.

    Raises:
        InvalidFlagConfig: for a non-mapping file or a value that is not an integer >= 1.
    """
    path = Path(root) / "config" / "flags.yaml"
    if not path.is_file():
        return FlagConfig()
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise InvalidFlagConfig(f"{path} is not valid YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise InvalidFlagConfig(f"{path} must be a mapping")
    values: dict[str, int] = {}
    for key, default in (
        ("rate_per_minute", DEFAULT_RATE_PER_MINUTE),
        ("max_line_bytes", MAX_FLAG_LINE_BYTES),
    ):
        value = data.get(key, default)
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise InvalidFlagConfig(f"{key} must be an integer >= 1, got {value!r}")
        values[key] = value
    return FlagConfig(**values)


class _Bucket:
    """A token bucket: capacity ``rate`` tokens, refilled at ``rate`` per minute."""

    def __init__(self, rate: int, now: float) -> None:
        self.rate, self.tokens, self.stamp = rate, float(rate), now

    def take(self, rate: int, now: float) -> bool:
        if rate != self.rate:  # the config changed: restart the bucket at the new size
            self.rate, self.tokens, self.stamp = rate, float(rate), now
        elapsed = max(0.0, now - self.stamp)
        self.tokens = min(float(self.rate), self.tokens + elapsed * self.rate / 60.0)
        self.stamp = now
        if self.tokens < 1.0:
            return False
        self.tokens -= 1.0
        return True


_BUCKETS: dict[str, _Bucket] = {}
_BUCKETS_LOCK = threading.Lock()


def reset_rate_limiter() -> None:
    """Forget every bucket (tests)."""
    with _BUCKETS_LOCK:
        _BUCKETS.clear()


def _take_token(root: Path, rate: int, clock: Clock) -> bool:
    now = clock.now().timestamp()
    key = str(root.resolve())
    with _BUCKETS_LOCK:
        bucket = _BUCKETS.get(key)
        if bucket is None:
            bucket = _BUCKETS[key] = _Bucket(rate, now)
        return bucket.take(rate, now)


def flags_path(root: Path | str) -> Path:
    """Return the flag log path under an instance root."""
    return Path(root) / FLAGS_RELPATH


def append_flag(
    root: Path | str, flag: GapFlag | Mapping[str, Any], *, clock: Clock | None = None
) -> None:
    """Validate ``flag`` and append it as one line under an exclusive flock.

    Raises:
        pydantic.ValidationError: when the mapping is not a valid ``GapFlag``.
        FlagTooLarge: when the line is over ``max_line_bytes`` (default 16384).
        RateLimited: when an agent-facing kind exceeds ``rate_per_minute`` for this process.
        PurgeInProgress: when a purge journal exists (US-331).
    """
    base = Path(root)
    if not isinstance(flag, GapFlag):
        flag = GapFlag.model_validate(flag)
    config = load_flag_config(base)
    line = (flag.to_json_line() + "\n").encode("utf-8")
    if len(line) - 1 > config.max_line_bytes:
        raise FlagTooLarge(
            f"flag line is {len(line) - 1} bytes; the limit is {config.max_line_bytes}"
        )
    if flag.kind in RATE_LIMITED_KINDS and not _take_token(
        base, config.rate_per_minute, clock or SystemClock()
    ):
        raise RateLimited(f"more than {config.rate_per_minute} flags a minute")
    path = flags_path(base)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = open_append_locked(base, path)  # flock held, inode re-checked, no purge journal (R302)
    try:
        written = os.write(fd, line)  # one write for the whole line
        if written != len(line):  # pragma: no cover - a short write on a regular file
            raise OSError(f"short write to {path}: {written} of {len(line)} bytes")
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


def read_flags(root: Path | str) -> list[dict[str, Any]]:
    """Return every flag line, oldest first; a missing log is empty."""
    path = flags_path(root)
    if not path.exists():
        return []
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
