"""Versioned pydantic schemas for eval samples and reports (US-301).

Every model forbids unknown fields and pins ``schema_version`` to 1, so a report written by a later
schema is rejected by this one instead of being read loosely.
"""

from typing import Annotated, Any, ClassVar, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

GateStatus = Literal["pass", "fail", "measure"]
NLILabel = Literal["entailment", "neutral", "contradiction"]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal[1] = 1


class NLIEvalSample(_Model):
    """One premise/hypothesis pair with its gold label; the hypothesis is always synthetic."""

    kind: Literal["nli"] = "nli"
    premise_node_id: str
    premise_text: str
    hypothesis: str
    label: NLILabel
    source_doi: str
    mutation: str | None = None
    hypothesis_origin: Literal["synthetic"] = "synthetic"


# A discriminated union on ``kind``: later slices add members here.
EvalSample = Annotated[NLIEvalSample, Field(discriminator="kind")]


class MutationRecord(_Model):
    """How a synthetic hypothesis was derived from a premise."""

    sample_id: str
    mutation: str
    detail: str | None = None


class _Report(_Model):
    report_name: ClassVar[str]
    version: str
    run_id: str
    created_at: AwareDatetime
    thresholds: dict[str, Any]
    metrics: dict[str, Any]
    gate_status: GateStatus


class NLIEvalReport(_Report):
    """Report for the NLI Stage A eval."""

    report_name: ClassVar[str] = "nli_report"


class JudgeEvalReport(_Report):
    """Report for the judge-panel eval."""

    report_name: ClassVar[str] = "judge_report"


class UXEvalReport(_Report):
    """Report for the agent-UX eval."""

    report_name: ClassVar[str] = "ux_report"


__all__ = [
    "EvalSample",
    "GateStatus",
    "JudgeEvalReport",
    "MutationRecord",
    "NLIEvalReport",
    "NLIEvalSample",
    "UXEvalReport",
]
