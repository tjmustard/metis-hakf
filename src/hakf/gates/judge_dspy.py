"""A DSPy-backed judge, available only with the ``judge`` extra. Nothing else imports dspy."""

import time
from typing import Any

from hakf.core.ids import version_ref
from hakf.core.models import JudgeError, JudgeInvariants, JudgeVerdict, Node
from hakf.errors import MissingExtra
from hakf.gates.judge import (
    JudgeContext,
    Outcome,
    canon_compliant,
    deterministic_invariants,
    no_unresolved_contradiction,
)

_COMMON = (
    "Judge the candidate knowledge node against its parent (when given) and the deterministic "
    "findings. Report four booleans and one verdict: CONFIDENT_ACCEPT, ESCALATE_TO_HUMAN or REJECT."
)
PERSONA_INSTRUCTIONS = {
    "SchemaProvenanceAuditor": "You audit schema completeness and provenance grounding. " + _COMMON,
    "ContradictionCritic": "You look for contradictions with the parent and known claims. "
    + _COMMON,
    "KineticCompletenessReviewer": "You review whether a procedure is complete and executable. "
    + _COMMON,
}


def _import_dspy() -> Any:
    try:
        import dspy
    except ImportError as exc:
        raise MissingExtra("judge") from exc
    return dspy


def _signature(dspy: Any, persona: str) -> Any:
    """Build the persona's ``dspy.Signature``: JSON-ish inputs, four booleans and a verdict."""

    class PersonaSignature(dspy.Signature):
        candidate: str = dspy.InputField(desc="candidate node as JSON")
        parent: str = dspy.InputField(desc="parent node as JSON, or 'null'")
        findings: str = dspy.InputField(desc="deterministic findings as JSON")
        canon_compliant: bool = dspy.OutputField()
        provenance_grounded: bool = dspy.OutputField()
        no_contradiction: bool = dspy.OutputField()
        template_complete: bool = dspy.OutputField()
        verdict: str = dspy.OutputField(desc="one of CONFIDENT_ACCEPT, ESCALATE_TO_HUMAN, REJECT")

    PersonaSignature.__doc__ = PERSONA_INSTRUCTIONS[persona]
    return PersonaSignature.with_instructions(PERSONA_INSTRUCTIONS[persona])


class DspyJudge:
    """Evaluates through ``dspy.Predict``; every failure becomes a ``JudgeError`` (fail closed)."""

    def __init__(self, judge_id: str, persona: str, model: str) -> None:
        """Import dspy lazily and build the persona's predictor.

        Raises:
            MissingExtra: when the ``judge`` extra (dspy) is not installed.
        """
        self.judge_id, self.persona, self.model = judge_id, persona, model
        self._dspy = _import_dspy()
        self._predict = self._dspy.Predict(_signature(self._dspy, persona))

    def _error(self, kind: str, detail: str) -> JudgeError:
        return JudgeError(judge_id=self.judge_id, model=self.model, kind=kind, detail=detail)  # type: ignore[arg-type]

    def evaluate(self, candidate: Node, parent: Node | None, context: JudgeContext) -> Outcome:
        """Ask the model; time out, refuse, or fail to parse → ``JudgeError``."""
        import json

        complete, grounded = deterministic_invariants(candidate, context)
        findings = {
            "version_ref": version_ref(candidate.id, candidate.version),
            "canon_compliant": canon_compliant(candidate, context),
            "provenance_grounded": grounded,
            "no_contradiction": no_unresolved_contradiction(candidate, context),
            "template_complete": complete,
        }
        started = time.monotonic()
        try:
            lm = self._dspy.LM(f"anthropic/{self.model}")
            with self._dspy.context(lm=lm):
                out = self._predict(
                    candidate=candidate.model_dump_json(),
                    parent=parent.model_dump_json() if parent else "null",
                    findings=json.dumps(findings),
                )
            verdict = str(out.verdict).strip().upper()
            if verdict not in ("CONFIDENT_ACCEPT", "ESCALATE_TO_HUMAN", "REJECT"):
                return self._error("parse_failure", f"unknown verdict {verdict!r}")
            inv = JudgeInvariants(
                canon_compliant=_as_bool(out.canon_compliant),
                provenance_grounded=_as_bool(out.provenance_grounded),
                no_contradiction=_as_bool(out.no_contradiction),
                template_complete=_as_bool(out.template_complete),
            )
        except TimeoutError as exc:
            return self._error("timeout", str(exc))
        except (ValueError, KeyError, AttributeError, TypeError) as exc:
            return self._error("parse_failure", f"{type(exc).__name__}: {exc}")
        except Exception as exc:  # noqa: BLE001 - fail closed on any provider failure
            return self._error("other", f"{type(exc).__name__}: {exc}")
        return JudgeVerdict(
            judge_id=self.judge_id,
            model=self.model,
            verdict=verdict,  # type: ignore[arg-type]
            invariants=inv,
            input_tokens=0,
            output_tokens=0,
            cost_usd=0.0,
            latency_ms=int((time.monotonic() - started) * 1000),
        )


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in ("true", "yes", "1"):
        return True
    if text in ("false", "no", "0"):
        return False
    raise ValueError(f"not a boolean: {value!r}")
