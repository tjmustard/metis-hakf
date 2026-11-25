"""Shadow mode (R205): a mock judge drives state while a live judge's outcome is recorded."""

from collections.abc import Callable
from typing import Any

from hakf.core.ids import version_ref
from hakf.core.models import JudgeError, Node
from hakf.gates.budget import redact
from hakf.gates.judge import Judge, JudgeContext, JudgeEnsemble, Outcome


class ShadowSink:
    """Collects the shadow records of one run."""

    def __init__(self) -> None:
        """Start empty."""
        self.records: list[dict[str, Any]] = []

    def add(self, record: dict[str, Any]) -> None:
        """Append one record."""
        self.records.append(record)

    def __len__(self) -> int:
        """Return the number of recorded shadow calls."""
        return len(self.records)


def describe(outcome: Outcome) -> dict[str, Any]:
    """Return an outcome as JSON data, tagged ``verdict`` or ``error``; error detail is redacted."""
    data = outcome.model_dump(mode="json")
    if isinstance(outcome, JudgeError):
        data["detail"] = redact(data["detail"])
        return {"outcome": "error", **data}
    return {"outcome": "verdict", **data}


class ShadowJudge:
    """A ``Judge`` that returns ``primary``'s outcome and records ``shadow``'s beside it."""

    def __init__(
        self, primary: Judge, shadow: Judge, sink: ShadowSink, step_ref: Callable[[], str]
    ) -> None:
        """Wrap ``primary`` (drives state) and ``shadow`` (recorded only)."""
        self.primary, self.shadow, self.sink, self.step_ref = primary, shadow, sink, step_ref
        self.judge_id, self.model = primary.judge_id, primary.model

    def evaluate(self, candidate: Node, parent: Node | None, context: JudgeContext) -> Outcome:
        """Evaluate with both; record both outcomes; return the primary's unchanged."""
        primary = self.primary.evaluate(candidate, parent, context)
        try:
            shadow_out: Outcome = self.shadow.evaluate(candidate, parent, context)
            shadow = describe(shadow_out)
        except Exception as exc:  # noqa: BLE001 - a failing live judge is a finding, not a stop
            shadow = describe(
                JudgeError(
                    judge_id=self.shadow.judge_id,
                    model=self.shadow.model,
                    kind="other",
                    detail=f"{type(exc).__name__}: {exc}",
                )
            )
        self.sink.add(
            {
                "step": self.step_ref(),
                "judge_id": self.judge_id,
                "node_ref": version_ref(candidate.id, candidate.version),
                "primary": describe(primary),
                "shadow": shadow,
            }
        )
        return primary


def shadow_ensemble(
    primary: JudgeEnsemble, shadow: JudgeEnsemble, sink: ShadowSink, step_ref: Callable[[], str]
) -> JudgeEnsemble:
    """Pair the two panels judge by judge, by position, and wrap each pair in a ``ShadowJudge``.

    Raises:
        ValueError: when the panels differ in size or in judge ids.
    """
    if [j.judge_id for j in primary.judges] != [j.judge_id for j in shadow.judges]:
        raise ValueError("shadow panel must have the same judge ids, in order")
    return JudgeEnsemble(
        [
            ShadowJudge(p, s, sink, step_ref)
            for p, s in zip(primary.judges, shadow.judges, strict=True)
        ]
    )
