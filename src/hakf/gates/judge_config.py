"""Judge configuration: ``judges.yaml`` plus ``HAKF_JUDGE_MODEL__<NAME>`` overrides."""

import os
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from hakf.defaults import JUDGE_DEFAULTS, PERSONA_DEFAULT_MODEL
from hakf.errors import HakfError
from hakf.gates.budget import BudgetMeter, PriceTable, get_budget_meter
from hakf.gates.judge import Judge, JudgeEnsemble, MockJudge

PERSONAS = ("SchemaProvenanceAuditor", "ContradictionCritic", "KineticCompletenessReviewer")
ENV_PREFIX = "HAKF_JUDGE_MODEL__"
_ID_RE = re.compile(r"^judge:[a-z0-9-]+$")


class JudgeConfigError(HakfError):
    """Raised when ``judges.yaml`` is unreadable or invalid."""


class JudgeSpec(BaseModel):
    """One configured judge. ``model`` is optional: the persona default fills it."""

    model_config = ConfigDict(extra="forbid")

    id: str
    persona: Literal[
        "SchemaProvenanceAuditor", "ContradictionCritic", "KineticCompletenessReviewer"
    ]
    model: str | None = None

    @field_validator("id")
    @classmethod
    def _id_grammar(cls, v: str) -> str:
        if _ID_RE.fullmatch(v) is None:
            raise ValueError(f"judge id {v!r} must match {_ID_RE.pattern}")
        return v


class JudgeConfig(BaseModel):
    """The validated ``judges.yaml``."""

    model_config = ConfigDict(extra="forbid")

    backend: Literal["mock", "dspy"] = "mock"
    judges: list[JudgeSpec]
    max_tokens: int = Field(default=1024, ge=1)
    budget_usd: float | None = None

    @model_validator(mode="after")
    def _unique_ids(self) -> "JudgeConfig":
        ids = [j.id for j in self.judges]
        if len(set(ids)) != len(ids):
            raise ValueError("judge ids must be unique")
        return self


def env_name(judge_id: str) -> str:
    """Return the override variable for ``judge_id``: ``HAKF_JUDGE_MODEL__<NAME>``."""
    return ENV_PREFIX + judge_id.removeprefix("judge:").upper().replace("-", "_")


def default_config() -> JudgeConfig:
    """The built-in panel (mock backend)."""
    return JudgeConfig.model_validate({"backend": "mock", "judges": JUDGE_DEFAULTS})


def load_config(root: Path | str | None = None) -> JudgeConfig:
    """Load ``<root>/config/judges.yaml``; a missing file gives the default panel.

    Raises:
        JudgeConfigError: when the file is unreadable or fails validation.
    """
    path = Path(root) / "config" / "judges.yaml" if root is not None else None
    if path is None or not path.is_file():
        return default_config()
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        return JudgeConfig.model_validate(data)
    except (OSError, yaml.YAMLError, ValueError) as exc:
        raise JudgeConfigError(f"invalid judge config {path}: {exc}") from exc


def resolve_model(spec: JudgeSpec, env: Mapping[str, str] | None = None) -> str:
    """Resolve a judge's model: env override, else ``judges.yaml``, else the persona default."""
    env = os.environ if env is None else env
    return env.get(env_name(spec.id)) or spec.model or PERSONA_DEFAULT_MODEL[spec.persona]


def build_ensemble(
    config: JudgeConfig,
    env: Mapping[str, str] | None = None,
    *,
    prices: PriceTable | None = None,
    meter: BudgetMeter | None = None,
) -> JudgeEnsemble:
    """Build the ensemble: mock judges for ``mock``, ``DspyJudge`` for ``dspy``.

    The ``dspy`` judges share one meter (the process-wide one unless ``meter`` is given), so the
    cost cap holds across ensembles. The mock backend ignores ``prices``, ``meter`` and the cap.

    Raises:
        MissingExtra: for ``backend: dspy`` when the ``judge`` extra is not installed.
    """
    judges: list[Judge] = []
    for spec in config.judges:
        model = resolve_model(spec, env)
        if config.backend == "mock":
            judges.append(MockJudge(spec.id, model))
        else:
            from hakf.gates.judge_dspy import DspyJudge

            judges.append(
                DspyJudge(
                    spec.id,
                    spec.persona,
                    model,
                    prices=prices or PriceTable(),
                    meter=meter or get_budget_meter(config_cap=config.budget_usd),
                    max_tokens=config.max_tokens,
                    env=env,
                )
            )
    return JudgeEnsemble(judges)
