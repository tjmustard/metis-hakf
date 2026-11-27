"""A DSPy-backed judge, available only with the ``judge`` extra. Nothing else imports dspy."""

import json
import math
import os
import time
from collections.abc import Mapping
from typing import Any

from hakf.core.ids import version_ref
from hakf.core.models import JudgeError, JudgeInvariants, JudgeVerdict, Node
from hakf.defaults import JUDGE_PROVIDER_PREFIX
from hakf.errors import MissingExtra
from hakf.gates.budget import (
    DETAIL_BUDGET_EXCEEDED,
    DETAIL_UNPRICED_MODEL,
    DETAIL_UNVERIFIED_PRICE,
    DETAIL_USAGE_UNAVAILABLE,
    ENV_ACCEPT_UNVERIFIED,
    BudgetMeter,
    PriceTable,
    cost,
    get_budget_meter,
    redact,
)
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


def _usage_tokens(out: Any) -> tuple[int, int] | None:
    """Sum provider usage over ``out.get_lm_usage()``; ``None`` when absent or unreadable."""
    try:
        usage = out.get_lm_usage()
        if not usage:
            return None
        total_in = total_out = 0
        for entry in usage.values():
            prompt = int(entry.get("prompt_tokens", entry.get("input_tokens", 0)) or 0)
            completion = int(entry.get("completion_tokens", entry.get("output_tokens", 0)) or 0)
            if prompt < 0 or completion < 0:  # a negative count is no usage: charge the ceiling
                return None
            total_in += prompt
            total_out += completion
    except Exception:  # noqa: BLE001 - an unreadable usage is charged at the ceiling
        return None
    return (total_in, total_out) if total_in + total_out > 0 else None


class DspyJudge:
    """Evaluates through ``dspy.Predict``; every failure becomes a ``JudgeError`` (fail closed)."""

    def __init__(
        self,
        judge_id: str,
        persona: str,
        model: str,
        *,
        prices: PriceTable | None = None,
        meter: BudgetMeter | None = None,
        max_tokens: int = 1024,
        env: Mapping[str, str] | None = None,
    ) -> None:
        """Import dspy lazily and build the persona's predictor.

        Raises:
            MissingExtra: when the ``judge`` extra (dspy) is not installed.
        """
        self.judge_id, self.persona, self.model = judge_id, persona, model
        self.prices = prices or PriceTable()
        self.meter = meter or get_budget_meter()
        self.max_tokens = max_tokens
        self._env = env
        self._dspy = _import_dspy()
        self._predict = self._dspy.Predict(_signature(self._dspy, persona))

    def _error(self, kind: str, detail: str) -> JudgeError:
        env = os.environ if self._env is None else self._env
        return JudgeError(
            judge_id=self.judge_id,
            model=self.model,
            kind=kind,  # type: ignore[arg-type]
            detail=redact(detail, env),
        )

    def _charge(
        self, price: Any, usage: tuple[int, int] | None, ceiling: tuple[int, int], outcome: str
    ) -> tuple[int, int, float]:
        """Charge the meter now: the usage when known, else the ceiling (estimated)."""
        in_tok, out_tok = usage or ceiling
        usd = cost(price, in_tok, out_tok)
        self.meter.charge(
            self.judge_id,
            self.model,
            in_tok,
            out_tok,
            usd,
            estimated=usage is None,
            outcome=outcome,
        )
        return in_tok, out_tok, usd

    def evaluate(self, candidate: Node, parent: Node | None, context: JudgeContext) -> Outcome:
        """Ask the model; refuse before spend, charge every started call, never fail open."""
        env = os.environ if self._env is None else self._env
        price = self.prices.price(self.model)
        if price is None:
            return self._error("other", DETAIL_UNPRICED_MODEL)
        if price.input <= 0 or price.output <= 0:
            # R230: a non-positive price is no price. No env var admits it (a $0 charge never
            # trips the cap), and nothing is charged or called.
            return self._error("other", DETAIL_UNPRICED_MODEL)
        if price.unverified and env.get(ENV_ACCEPT_UNVERIFIED) != "1":
            return self._error("other", DETAIL_UNVERIFIED_PRICE)
        if not self.meter.check():
            return self._error("other", DETAIL_BUDGET_EXCEEDED)

        complete, grounded = deterministic_invariants(candidate, context)
        findings = {
            "version_ref": version_ref(candidate.id, candidate.version),
            "canon_compliant": canon_compliant(candidate, context),
            "provenance_grounded": grounded,
            "no_contradiction": no_unresolved_contradiction(candidate, context),
            "template_complete": complete,
        }
        inputs = {
            "candidate": candidate.model_dump_json(),
            "parent": parent.model_dump_json() if parent else "null",
            "findings": json.dumps(findings),
        }
        # Conservative ceiling: one token per two UTF-8 bytes in, the full max_tokens out.
        prompt_bytes = len(PERSONA_INSTRUCTIONS[self.persona].encode()) + sum(
            len(v.encode()) for v in inputs.values()
        )
        ceiling = (math.ceil(prompt_bytes / 2), self.max_tokens)

        started = time.monotonic()
        try:
            lm = self._dspy.LM(
                JUDGE_PROVIDER_PREFIX + self.model, cache=False, max_tokens=self.max_tokens
            )
            with self._dspy.context(lm=lm, track_usage=True):
                out = self._predict(**inputs)
        except Exception as exc:  # noqa: BLE001 - fail closed on any provider failure
            kind = "timeout" if isinstance(exc, TimeoutError) else "other"
            self._charge(price, None, ceiling, kind)
            return self._error(kind, f"{type(exc).__name__}: {exc}")

        # Charge immediately, before parsing; a missing usage is the ceiling and fails closed.
        usage = _usage_tokens(out)
        in_tok, out_tok, usd = self._charge(
            price, usage, ceiling, "ok" if usage else DETAIL_USAGE_UNAVAILABLE
        )
        if usage is None:
            return self._error("other", DETAIL_USAGE_UNAVAILABLE)
        try:
            verdict = str(out.verdict).strip().upper()
            if verdict not in ("CONFIDENT_ACCEPT", "ESCALATE_TO_HUMAN", "REJECT"):
                raise ValueError(f"unknown verdict {verdict!r}")
            inv = JudgeInvariants(
                canon_compliant=_as_bool(out.canon_compliant),
                provenance_grounded=_as_bool(out.provenance_grounded),
                no_contradiction=_as_bool(out.no_contradiction),
                template_complete=_as_bool(out.template_complete),
            )
        except (ValueError, KeyError, AttributeError, TypeError) as exc:
            return self._error("parse_failure", f"{type(exc).__name__}: {exc}")
        return JudgeVerdict(
            judge_id=self.judge_id,
            model=self.model,
            verdict=verdict,  # type: ignore[arg-type]
            invariants=inv,
            input_tokens=in_tok,
            output_tokens=out_tok,
            cost_usd=usd,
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
