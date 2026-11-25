"""Injectable clock (R27). The only module allowed to read the wall clock."""

import time
from datetime import datetime, timedelta, timezone
from typing import Protocol, runtime_checkable


@runtime_checkable
class Clock(Protocol):
    """Source of tz-aware UTC time."""

    def now(self) -> datetime:
        """Return the current time as a tz-aware UTC datetime."""
        ...


class SystemClock:
    """The real clock."""

    def now(self) -> datetime:
        """Return the wall-clock time in UTC."""
        return datetime.now(timezone.utc)


class FixedClock:
    """A deterministic clock that starts at ``dt`` and advances ``step`` per call."""

    def __init__(self, dt: datetime, step: timedelta = timedelta(0)) -> None:
        """Pin the clock.

        Args:
            dt: Start time; must be tz-aware.
            step: Added after every ``now()`` call.
        """
        if dt.tzinfo is None or dt.utcoffset() is None:
            raise ValueError("FixedClock needs a tz-aware datetime")
        self._current = dt.astimezone(timezone.utc)
        self._step = step

    def now(self) -> datetime:
        """Return the current fixed time, then advance by ``step``."""
        value = self._current
        self._current = value + self._step
        return value


def perf_counter() -> float:
    """Return a monotonic high-resolution timer reading in seconds, for benchmarks (R36)."""
    return time.perf_counter()
