"""Versioned pydantic schemas for eval samples and reports (US-301).

Every model forbids unknown fields and pins ``schema_version`` to 1, so a report written by a later
schema is rejected by this one instead of being read loosely.
"""

from typing import Annotated, Any, ClassVar, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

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


class MutationRecord(_Model):
    """How a synthetic hypothesis was derived from a premise."""

    sample_id: str
    mutation: str
    detail: str | None = None


MutationOperator = Literal["MUT-NUM", "MUT-TEMP", "MUT-KIN", "MUT-PROV", "MUT-ACL", "MUT-CANON"]

_TEMP_SOURCE = "canon.source_authority_precedence + route_contradiction rule (given CONTRADICTION)"

#: The closed table of mission §5.4: ``(operator, variant) -> (expected, label_source)``.
MUTATION_LABELS: dict[tuple[str, str], tuple[str, str]] = {
    ("MUT-NUM", "numeric"): ("CONTRADICTION", "quantities.numeric_divergence"),
    ("MUT-TEMP", "higher"): ("supersede", _TEMP_SOURCE),
    ("MUT-TEMP", "equal"): ("ESCALATE_TO_HUMAN", _TEMP_SOURCE),
    ("MUT-KIN", "gate_stripped"): ("REJECT", "operator-rule"),
    ("MUT-KIN", "autonomous_on_hitl"): ("REJECT", "operator-rule"),
    ("MUT-PROV", "modal_swap"): ("REJECT", "provenance.check"),
    ("MUT-PROV", "source_hash"): ("REJECT", "provenance.check"),
    ("MUT-ACL", "restricted_inter"): ("no_leak", "surface packet ACL"),
    ("MUT-CANON", "family"): ("rejected", "TemplateRegistry.validate"),
    ("MUT-CANON", "tier0_node"): ("human_route", "curator route + approve NeedsHuman"),
    ("MUT-CANON", "canon_write"): ("rejected", "CanonGuard.write_canon"),
}


class MutationSample(_Model):
    """One adversarial mutation of the gold graph with its code-computed label (US-327).

    ``before`` and ``after`` hold only the changed objects as ``{"nodes": [...], "edges": [...]}``
    JSON; ``canon_write`` adds ``"files"`` (path to content), because a Canon file is neither.
    ``source_doi`` and ``modified`` carry the CC BY marking of paper-derived text.
    """

    kind: Literal["mutation"] = "mutation"
    operator: MutationOperator
    variant: str
    case_id: str
    target_node_id: str
    seed: int
    before: dict[str, Any]
    after: dict[str, Any]
    expected: str
    label_source: str
    mechanism: str | None = None
    source_doi: str | None = None
    modified: bool

    @model_validator(mode="after")
    def _label_is_in_the_table(self) -> "MutationSample":
        row = MUTATION_LABELS.get((self.operator, self.variant))
        if row != (self.expected, self.label_source):
            raise ValueError(
                f"off-table mutation label: {self.operator}/{self.variant} -> "
                f"{self.expected!r} from {self.label_source!r}"
            )
        return self


# A discriminated union on ``kind``: later slices add members here.
EvalSample = Annotated[NLIEvalSample | MutationSample, Field(discriminator="kind")]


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
    "MUTATION_LABELS",
    "JudgeEvalReport",
    "MutationOperator",
    "MutationRecord",
    "MutationSample",
    "NLIEvalReport",
    "NLIEvalSample",
    "UXEvalReport",
]
