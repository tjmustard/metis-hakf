"""Judge metering: a price table, a process-wide fail-closed budget meter and redaction."""

import math
import os
import re
import threading
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from hakf.errors import HakfError

DETAIL_BUDGET_EXCEEDED = "budget_exceeded"
DETAIL_USAGE_UNAVAILABLE = "usage_unavailable"
DETAIL_UNPRICED_MODEL = "unpriced_model"
DETAIL_UNVERIFIED_PRICE = "unverified_price"

ENV_BUDGET = "HAKF_LIVE_MAX_USD"
ENV_ACCEPT_UNVERIFIED = "HAKF_ACCEPT_UNVERIFIED_PRICES"
DEFAULT_CAP_USD = 5.0
DETAIL_LIMIT = 300


class PriceConfigError(HakfError):
    """Raised when ``config/prices.yaml`` is unreadable or invalid."""


class BudgetConfigError(HakfError):
    """Raised when the cost cap is not a finite number above zero."""


class Price(BaseModel):
    """USD per million tokens for one model."""

    model_config = ConfigDict(extra="forbid")

    input: float = Field(ge=0)
    output: float = Field(ge=0)
    source: str | None = None
    as_of: str | None = None
    unverified: bool = True


class _PriceFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    currency: str = "USD"
    unit: str = "per_million_tokens"
    models: dict[str, Price] = {}


class PriceTable:
    """The validated ``prices.yaml``; an absent file is an empty table."""

    def __init__(self, models: Mapping[str, Price] | None = None) -> None:
        """Hold ``models`` by id."""
        self._models = dict(models or {})

    def price(self, model: str) -> Price | None:
        """Return the model's price, or ``None`` when it is not listed."""
        return self._models.get(model)

    def models(self) -> list[str]:
        """Return the listed model ids."""
        return sorted(self._models)


def _price_path(root: Path | str) -> Path:
    return Path(root) / "config" / "prices.yaml"


def load_prices(root: Path | str | None) -> PriceTable:
    """Load ``<root>/config/prices.yaml``; a missing file gives an empty table.

    Raises:
        PriceConfigError: when the file is unreadable or fails validation.
    """
    if root is None or not _price_path(root).is_file():
        return PriceTable()
    path = _price_path(root)
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        return PriceTable(_PriceFile.model_validate(data).models)
    except (OSError, yaml.YAMLError, ValidationError) as exc:
        raise PriceConfigError(f"invalid price table {path}: {exc}") from exc


def cost(price: Price, in_tok: int, out_tok: int) -> float:
    """Return the USD cost of one call at ``price``."""
    return round((in_tok * price.input + out_tok * price.output) / 1e6, 6)


def parse_cap(value: Any) -> float:
    """Parse a cap strictly: a finite float above zero.

    Raises:
        BudgetConfigError: for ``abc``, ``nan``, ``inf``, ``0``, a negative or a boolean.
    """
    if isinstance(value, bool):
        raise BudgetConfigError(f"cost cap must be a number above zero: {value!r}")
    try:
        cap = float(str(value).strip()) if not isinstance(value, (int, float)) else float(value)
    except ValueError as exc:
        raise BudgetConfigError(f"cost cap must be a number above zero: {value!r}") from exc
    if not math.isfinite(cap) or cap <= 0:
        raise BudgetConfigError(f"cost cap must be a finite number above zero: {value!r}")
    return cap


class BudgetMeter:
    """Counts judge spend against a cap; charged for every call that reached the provider."""

    def __init__(self, cap_usd: Any) -> None:
        """Parse ``cap_usd`` strictly.

        Raises:
            BudgetConfigError: when the cap is not a finite number above zero.
        """
        self.cap_usd = parse_cap(cap_usd)
        self._spent = 0.0
        self._charges: list[dict[str, Any]] = []
        self._lock = threading.Lock()

    @property
    def spent(self) -> float:
        """USD charged so far."""
        return self._spent

    def check(self) -> bool:
        """Return False once the spend has reached the cap."""
        with self._lock:
            return self._spent < self.cap_usd

    def charge(
        self,
        judge_id: str,
        model: str,
        in_tok: int,
        out_tok: int,
        usd: float,
        *,
        estimated: bool,
        outcome: str,
    ) -> None:
        """Record one call's spend."""
        with self._lock:
            self._spent = round(self._spent + usd, 6)
            self._charges.append(
                {
                    "judge_id": judge_id,
                    "model": model,
                    "input_tokens": in_tok,
                    "output_tokens": out_tok,
                    "cost_usd": usd,
                    "estimated": estimated,
                    "outcome": outcome,
                }
            )

    def report(self) -> dict[str, Any]:
        """Return ``{cap_usd, spent_usd, calls, charges}``."""
        with self._lock:
            return {
                "cap_usd": self.cap_usd,
                "spent_usd": self._spent,
                "calls": len(self._charges),
                "charges": list(self._charges),
            }


_meter: BudgetMeter | None = None
_meter_lock = threading.Lock()


def _configured_cap(root: Path | str | None, env: Mapping[str, str], config_cap: Any) -> Any:
    if ENV_BUDGET in env:
        return env[ENV_BUDGET]
    if config_cap is not None:
        return config_cap
    if root is not None:
        path = Path(root) / "config" / "judges.yaml"
        if path.is_file():
            try:
                data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            except (OSError, yaml.YAMLError) as exc:
                raise BudgetConfigError(f"unreadable {path}: {exc}") from exc
            if isinstance(data, dict) and data.get("budget_usd") is not None:
                return data["budget_usd"]
    return DEFAULT_CAP_USD


def get_budget_meter(root: Path | str | None = None, *, config_cap: Any = None) -> BudgetMeter:
    """Return the process-wide meter, built once from the env, ``judges.yaml`` or 5.0.

    ``config_cap`` is an already loaded ``judges.yaml: budget_usd`` (the env still wins).

    Raises:
        BudgetConfigError: when the configured cap is invalid.
    """
    global _meter
    with _meter_lock:
        if _meter is None:
            _meter = BudgetMeter(_configured_cap(root, os.environ, config_cap))
        return _meter


def reset_budget_meter() -> None:
    """Forget the process meter (tests)."""
    global _meter
    with _meter_lock:
        _meter = None


_SK = re.compile(r"sk-[A-Za-z0-9_-]{8,}")
_SECRET_NAME = ("KEY", "TOKEN", "SECRET")


def redact(detail: str, env: Mapping[str, str] | None = None) -> str:
    """Mask API keys and secret env values in ``detail``, then cap its length."""
    env = os.environ if env is None else env
    text = _SK.sub("sk-***", detail)
    for name, value in env.items():
        if any(part in name.upper() for part in _SECRET_NAME) and len(value) >= 8:
            # Mask any 8+ character run of the secret, comparing in memory only.
            for start in range(len(value) - 7):
                chunk = value[start : start + 8]
                if chunk in text:
                    end = start + 8
                    while end < len(value) and value[start : end + 1] in text:
                        end += 1
                    text = text.replace(value[start:end], "***")
    return text[:DETAIL_LIMIT]
