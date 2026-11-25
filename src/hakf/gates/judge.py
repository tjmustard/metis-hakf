"""The Judge protocol, a deterministic MockJudge and the JudgeEnsemble (R6, R19).

The two deterministic invariants (``template_complete``, ``provenance_grounded``) are computed in
code for every backend. A judge may report them, but the ensemble ANDs the judge's value with the
deterministic one, so a judge can never turn a deterministic ``false`` into ``true``. Any
``JudgeError`` or exception fails closed to ``ESCALATE_TO_HUMAN``.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

from hakf.core.ids import version_ref
from hakf.core.models import JudgeError, JudgeInvariants, JudgeVerdict, Node, SourceEnvelope
from hakf.core.templates import TemplateRegistry
from hakf.curate.triage import Route, RouteLabel
from hakf.gates import provenance

Outcome = JudgeVerdict | JudgeError
_INVARIANTS = ("canon_compliant", "provenance_grounded", "no_contradiction", "template_complete")


@dataclass(frozen=True)
class JudgeContext:
    """What a judge may look at besides the candidate and its parent."""

    canon: TemplateRegistry
    triage_routes: Sequence[Route] = ()
    sources: Mapping[str, SourceEnvelope | str] = field(default_factory=dict)


@runtime_checkable
class Judge(Protocol):
    """A judge returns a verdict, or a ``JudgeError`` that consumers treat as fail closed."""

    judge_id: str
    model: str

    def evaluate(self, candidate: Node, parent: Node | None, context: JudgeContext) -> Outcome:
        """Judge ``candidate`` (and ``parent``, when given) in ``context``."""
        ...


def deterministic_invariants(node: Node, context: JudgeContext) -> tuple[bool, bool]:
    """Return ``(template_complete, provenance_grounded)`` computed in code."""
    template_complete = context.canon.validate(node).ok
    grounded = provenance.check(node, context.sources, context.canon).ok
    return template_complete, grounded


def canon_compliant(node: Node, context: JudgeContext) -> bool:
    """True when every Canon-enum field is valid in the registry."""
    return not context.canon.validate(node).enum_errors


def no_unresolved_contradiction(node: Node, context: JudgeContext) -> bool:
    """True unless a Stage B route is a CONTRADICTION the candidate does not supersede."""
    if node.supersedes_version is not None:
        return True
    return all(r.label != RouteLabel.CONTRADICTION for r in context.triage_routes)


class MockJudge:
    """A deterministic judge: the default for every offline test."""

    def __init__(
        self,
        judge_id: str,
        model: str,
        overrides: Mapping[str, Outcome] | None = None,
    ) -> None:
        """Create a mock judge.

        Args:
            judge_id: The judge's id, recorded on its verdicts.
            model: The model name recorded on its verdicts (configuration, never a literal).
            overrides: Outcomes to force, keyed by the candidate's ``id@vN`` version ref.
        """
        self.judge_id, self.model = judge_id, model
        self.overrides = dict(overrides or {})

    def evaluate(self, candidate: Node, parent: Node | None, context: JudgeContext) -> Outcome:
        """Compute the four invariants in code; ACCEPT iff all are true, else REJECT."""
        forced = self.overrides.get(version_ref(candidate.id, candidate.version))
        if forced is not None:
            return forced
        complete, grounded = deterministic_invariants(candidate, context)
        inv = JudgeInvariants(
            canon_compliant=canon_compliant(candidate, context),
            provenance_grounded=grounded,
            no_contradiction=no_unresolved_contradiction(candidate, context),
            template_complete=complete,
        )
        accept = all(getattr(inv, name) for name in _INVARIANTS)
        return JudgeVerdict(
            judge_id=self.judge_id,
            model=self.model,
            verdict="CONFIDENT_ACCEPT" if accept else "REJECT",
            invariants=inv,
            input_tokens=0,
            output_tokens=0,
            cost_usd=0.0,
            latency_ms=0,
        )


@dataclass(frozen=True)
class EnsembleResult:
    """The aggregate of one ensemble run, with every judge's outcome and the totals."""

    verdict: str
    unanimous: bool
    outcomes: list[Outcome]
    invariants: dict[str, bool]
    pairwise_ok: bool | None = None
    regressions: list[str] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: int = 0


def _fail_closed(judge: Judge, exc: Exception) -> JudgeError:
    kind = "timeout" if isinstance(exc, TimeoutError) else "other"
    return JudgeError(
        judge_id=judge.judge_id, model=judge.model, kind=kind, detail=f"{type(exc).__name__}: {exc}"
    )


def _enforce(outcome: Outcome, complete: bool, grounded: bool) -> Outcome:
    """AND the deterministic invariants into a verdict.

    A flip to false forces REJECT, and so does a CONFIDENT_ACCEPT whose merged
    ``template_complete`` or ``provenance_grounded`` is false (a judge self-reported false).
    """
    if isinstance(outcome, JudgeError):
        return outcome
    inv = outcome.invariants
    merged = inv.model_copy(
        update={
            "template_complete": inv.template_complete and complete,
            "provenance_grounded": inv.provenance_grounded and grounded,
        }
    )
    deterministic_false = not (merged.template_complete and merged.provenance_grounded)
    if merged == inv and not (deterministic_false and outcome.verdict == "CONFIDENT_ACCEPT"):
        return outcome
    return outcome.model_copy(update={"invariants": merged, "verdict": "REJECT"})


def _aggregate(outcomes: Sequence[Outcome]) -> str:
    """R19: any REJECT wins; else any ESCALATE, JudgeError or empty panel escalates."""
    verdicts = [o.verdict for o in outcomes if isinstance(o, JudgeVerdict)]
    if "REJECT" in verdicts:
        return "REJECT"
    if not outcomes or len(verdicts) != len(outcomes) or "ESCALATE_TO_HUMAN" in verdicts:
        return "ESCALATE_TO_HUMAN"
    return "CONFIDENT_ACCEPT"


class JudgeEnsemble:
    """Runs a panel of judges and aggregates their outcomes."""

    def __init__(self, judges: Sequence[Judge]) -> None:
        """Hold the panel."""
        self.judges = list(judges)

    def _outcomes(self, node: Node, parent: Node | None, context: JudgeContext) -> list[Outcome]:
        complete, grounded = deterministic_invariants(node, context)
        out: list[Outcome] = []
        for judge in self.judges:
            try:
                result = judge.evaluate(node, parent, context)
            except Exception as exc:  # noqa: BLE001 - fail closed on any judge failure
                result = _fail_closed(judge, exc)
            out.append(_enforce(result, complete, grounded))
        return out

    @staticmethod
    def _invariants(outcomes: Sequence[Outcome]) -> dict[str, bool]:
        verdicts = [o for o in outcomes if isinstance(o, JudgeVerdict)]
        if not verdicts:
            return {}
        return {n: all(getattr(v.invariants, n) for v in verdicts) for n in _INVARIANTS}

    def run(self, candidate: Node, parent: Node | None, context: JudgeContext) -> EnsembleResult:
        """Judge ``candidate``; with a ``parent``, also run the pairwise regression check."""
        outcomes = self._outcomes(candidate, parent, context)
        verdict = _aggregate(outcomes)
        invariants = self._invariants(outcomes)
        everything = list(outcomes)
        pairwise: bool | None = None
        regressions: list[str] = []
        if parent is not None:
            parent_outcomes = self._outcomes(parent, None, context)
            everything += parent_outcomes
            parent_inv = self._invariants(parent_outcomes)
            regressions = [
                n for n in _INVARIANTS if parent_inv.get(n) is True and invariants.get(n) is False
            ]
            pairwise = not regressions
            if not pairwise and verdict != "REJECT":
                verdict = "ESCALATE_TO_HUMAN"
        verdicts = [o for o in everything if isinstance(o, JudgeVerdict)]
        return EnsembleResult(
            verdict=verdict,
            unanimous=bool(outcomes)
            and all(
                isinstance(o, JudgeVerdict) and o.verdict == "CONFIDENT_ACCEPT" for o in outcomes
            ),
            outcomes=outcomes,
            invariants=invariants,
            pairwise_ok=pairwise,
            regressions=regressions,
            input_tokens=sum(v.input_tokens for v in verdicts),
            output_tokens=sum(v.output_tokens for v in verdicts),
            cost_usd=sum(v.cost_usd for v in verdicts),
            latency_ms=sum(v.latency_ms for v in verdicts),
        )
