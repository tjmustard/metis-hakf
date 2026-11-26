"""Load and validate ``config/evals.yaml`` (US-302).

The YAML is the only source of numbers: nothing here has a numeric default, so a missing key,
group or leaf raises instead of silently falling back.
"""

import math
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, model_validator

SCHEMA = 1
GROUPS = ("nli", "judges", "ux", "offline")
# The leaf NAMES each group must carry (mission 5.4). Names are not numbers: a missing or
# typo'd name would silently drop a gate, so both raise. The numbers still live only in the YAML.
LEAVES = {
    "nli": (
        "contradiction_recall", "mut_num_recall", "contradiction_precision",
        "skip_precision", "skip_yield", "ece", "cpu_p95_ms_batch16",
    ),
    "judges": (
        "invariant_recall", "canon_recall", "clean_false_reject",
        "parent_catch_rate", "fleiss_kappa_overall", "metered_usd_per_update",
    ),
    "ux": (
        "acl_leak_rate", "canon_leak_rate", "token_budget_adherence",
        "subgraph_completeness", "gap_flag_reduction", "hotl_false_promotion",
    ),
    "offline": ("tier_a_fast_s", "tier_a_full_s", "busy_load1_per_cpu"),
}  # fmt: skip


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
        (key,) = present
        value = data[key]
        # Strict: a real number or null. No "0.05" string, no bool (True is an int in Python).
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))):
            raise ValueError(f"{key} must be a number or null, got {value!r}")
        # NaN compares false with everything and infinity is never crossed: both disarm a gate.
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError(f"{key} must be finite, got {value!r}")
        return data


class Thresholds(BaseModel):
    """The validated file: a schema number and the four groups of leaves."""

    model_config = ConfigDict(extra="forbid")

    schema_: int
    nli: dict[str, Leaf]
    judges: dict[str, Leaf]
    ux: dict[str, Leaf]
    offline: dict[str, Leaf]

    @model_validator(mode="after")
    def _offline_bounds_are_positive_ceilings(self):
        # Wall times and load ratios: only a ceiling makes sense, and it has to be above zero.
        for name, leaf in self.offline.items():
            if "min" in leaf.model_fields_set:
                raise ValueError(f"offline.{name} takes max, not min")
            if leaf.max is not None and (not leaf.max or leaf.max != abs(leaf.max)):
                raise ValueError(f"offline.{name} max must be positive, got {leaf.max!r}")
        return self

    def group(self, name: str) -> dict[str, Leaf]:
        """Return one group's leaves by name."""
        return getattr(self, name)


def load_thresholds(path: Path | str) -> Thresholds:
    """Parse and validate ``path``; raise ``ThresholdError`` on any problem."""
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ThresholdError("thresholds file must be a mapping")
    found = raw.get("schema")
    if type(found) is not int or found != SCHEMA:  # strict int: True must not pass as 1
        raise ThresholdError(f"schema must be {SCHEMA}, got {found!r}")
    body = {k: v for k, v in raw.items() if k != "schema"}
    unknown = sorted(set(body) - set(GROUPS))
    missing = sorted(set(GROUPS) - set(body))
    if unknown or missing:
        raise ThresholdError(f"groups: unknown {unknown}, missing {missing}")
    empty = sorted(g for g in GROUPS if not body[g])
    if empty:
        raise ThresholdError(f"groups with no leaves: {empty}")
    for g in GROUPS:
        if not isinstance(body[g], dict):
            raise ThresholdError(f"group {g} must be a mapping of leaves")
        names = set(map(str, body[g]))
        unknown, missing = sorted(names - set(LEAVES[g])), sorted(set(LEAVES[g]) - names)
        if unknown or missing:
            raise ThresholdError(f"{g} leaves: unknown {unknown}, missing {missing}")
    try:
        return Thresholds.model_validate({"schema_": SCHEMA, **body})
    except ValueError as exc:  # pydantic.ValidationError is a ValueError
        raise ThresholdError(str(exc)) from exc
