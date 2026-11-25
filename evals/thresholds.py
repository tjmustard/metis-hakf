"""Load and validate ``config/evals.yaml`` (US-302).

The YAML is the only source of numbers: nothing here has a numeric default, so a missing key,
group or leaf raises instead of silently falling back.
"""

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, model_validator

SCHEMA = 1
GROUPS = ("nli", "judges", "ux", "offline")


class ThresholdError(ValueError):
    """The thresholds file is missing something, has something extra, or is malformed."""


class Leaf(BaseModel):
    """One threshold: exactly one of ``min``/``max`` (a number or null) plus a status."""

    model_config = ConfigDict(extra="forbid")

    min: float | None = None
    max: float | None = None
    status: Literal["measure", "enforce"]

    @model_validator(mode="before")
    @classmethod
    def _one_bound(cls, data):
        if not isinstance(data, dict):
            raise ValueError("a threshold leaf must be a mapping")
        present = [k for k in ("min", "max") if k in data]
        if len(present) != 1:
            raise ValueError("a threshold leaf needs exactly one of min/max")
        return data


class Thresholds(BaseModel):
    """The validated file: a schema number and the four groups of leaves."""

    model_config = ConfigDict(extra="forbid")

    schema_: int
    nli: dict[str, Leaf]
    judges: dict[str, Leaf]
    ux: dict[str, Leaf]
    offline: dict[str, Leaf]

    def group(self, name: str) -> dict[str, Leaf]:
        """Return one group's leaves by name."""
        return getattr(self, name)


def load_thresholds(path: Path | str) -> Thresholds:
    """Parse and validate ``path``; raise ``ThresholdError`` on any problem."""
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ThresholdError("thresholds file must be a mapping")
    if raw.get("schema") != SCHEMA:
        raise ThresholdError(f"schema must be {SCHEMA}, got {raw.get('schema')!r}")
    body = {k: v for k, v in raw.items() if k != "schema"}
    unknown = sorted(set(body) - set(GROUPS))
    missing = sorted(set(GROUPS) - set(body))
    if unknown or missing:
        raise ThresholdError(f"groups: unknown {unknown}, missing {missing}")
    empty = sorted(g for g in GROUPS if not body[g])
    if empty:
        raise ThresholdError(f"groups with no leaves: {empty}")
    try:
        return Thresholds.model_validate({"schema_": SCHEMA, **body})
    except ValueError as exc:  # pydantic.ValidationError is a ValueError
        raise ThresholdError(str(exc)) from exc
