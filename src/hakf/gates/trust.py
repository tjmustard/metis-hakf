"""TrustGate: the per-template HITL/HOTL ledger (R1, R3, R4, R13).

Pure functions over ``TrustLedger``. Thresholds and demotion policy come from each template's
``promotion_policy``; nothing here hard-codes them. Applying a promoted bundle and deciding HOTL
auto-approval belong to the curator (slice 10), which uses the state exposed here.
"""

import difflib
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from hakf.core.clock import Clock
from hakf.core.templates import Template
from hakf.errors import HakfError

LEDGER_RELPATH = Path("graph") / "trust_ledger.json"
Trigger = Literal["human_edit", "human_override", "contradiction", "escalate", "reject"]
TRIGGERS: tuple[str, ...] = ("human_edit", "human_override", "contradiction", "escalate", "reject")


class TrustError(HakfError):
    """Raised for an unknown template or trigger."""


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class HistoryRow(_Model):
    """One append-only ledger event."""

    ts: str
    event: str
    from_state: str
    to_state: str
    reason: str
    bundle_id: str | None = None


class TemplateTrust(_Model):
    """The trust state and ROI counters of one template."""

    state: Literal["HITL", "HOTL"] = "HITL"
    consecutive_passes: int = 0
    total_runs: int = 0
    human_overrides: int = 0
    contradictions: int = 0
    retrieval_count: int = 0
    gap_flag_count: int = 0
    gap_flag_rate: float = 0.0
    human_edit_distance: float = 0.0
    human_edit_count: int = 0
    cumulative_judge_cost_usd: float = 0.0
    history: list[HistoryRow] = Field(default_factory=list)


class TrustLedger(_Model):
    """``graph/trust_ledger.json``: one ``TemplateTrust`` per template id."""

    templates: dict[str, TemplateTrust] = Field(default_factory=dict)

    def get(self, template_id: str) -> TemplateTrust:
        """Return the entry for a template, creating a default HITL one on first use."""
        return self.templates.setdefault(template_id, TemplateTrust())


def load_ledger(path: Path | str) -> TrustLedger:
    """Load a ledger; an absent file is an empty ledger."""
    p = Path(path)
    if not p.exists():
        return TrustLedger()
    return TrustLedger.model_validate(json.loads(p.read_text(encoding="utf-8")))


def ledger_to_dict(ledger: TrustLedger) -> dict[str, Any]:
    """Return the JSON-ready dict form (what a store's ``ledger_update`` exchanges)."""
    return ledger.model_dump(mode="json")


def ledger_from_dict(data: Mapping[str, Any]) -> TrustLedger:
    """Build a ledger from its dict form; ``{}`` is an empty ledger."""
    return TrustLedger.model_validate(dict(data)) if data else TrustLedger()


def dump_ledger(ledger: TrustLedger) -> str:
    """Serialize deterministically: sorted keys, compact separators."""
    return json.dumps(
        ledger_to_dict(ledger), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )


def _append(
    entry: TemplateTrust,
    clock: Clock,
    event: str,
    from_state: str,
    reason: str,
    bundle_id: str | None,
) -> None:
    entry.history.append(
        HistoryRow(
            ts=clock.now().isoformat(),
            event=event,
            from_state=from_state,
            to_state=entry.state,
            reason=reason,
            bundle_id=bundle_id,
        )
    )


def _policy(templates: Mapping[str, Template], template_id: str) -> Template:
    try:
        return templates[template_id]
    except KeyError:
        raise TrustError(f"unknown template {template_id!r}") from None


def _is_pass(result: Any, approved: bool, require_unanimous: bool) -> bool:
    if not approved or result is None:
        return False
    if require_unanimous and not result.unanimous:
        return False
    return result.verdict == "CONFIDENT_ACCEPT"


def record_bundle(
    ledger: TrustLedger,
    bundle_nodes_by_template: Mapping[str, Sequence[str]],
    ensemble_results: Mapping[str, Any],
    approved: bool,
    bundle_id: str,
    clock: Clock,
    *,
    templates: Mapping[str, Template],
    unresolved: Mapping[str, int] | None = None,
) -> list[str]:
    """Apply one bundle outcome to the ledger and return the templates promoted to HOTL (R4).

    Args:
        ledger: Mutated in place.
        bundle_nodes_by_template: Template id to the ids of that template's nodes in the bundle.
        ensemble_results: Node id to its ``EnsembleResult``; a missing result is not a pass.
        approved: Whether the bundle was approved.
        bundle_id: Recorded on history rows.
        clock: Source of history timestamps.
        templates: Loaded templates, the source of every threshold.
        unresolved: Template id to its count of unresolved attributed flags (default none).
    """
    promoted: list[str] = []
    for tid, node_ids in bundle_nodes_by_template.items():
        if not node_ids:
            continue
        tpl = _policy(templates, tid)
        policy = tpl.promotion_policy
        entry = ledger.get(tid)
        entry.total_runs += len(node_ids)
        for node_id in node_ids:
            if _is_pass(
                ensemble_results.get(node_id), approved, policy.require_unanimous_confident_accept
            ):
                entry.consecutive_passes += 1
            else:
                entry.consecutive_passes = 0
        if (
            entry.state == "HITL"
            and entry.consecutive_passes >= policy.min_consecutive_passes
            and (unresolved or {}).get(tid, 0) == 0
        ):
            entry.state = "HOTL"
            _append(
                entry,
                clock,
                "promote",
                "HITL",
                f"{entry.consecutive_passes} consecutive passes "
                f"(min {policy.min_consecutive_passes})",
                bundle_id,
            )
            promoted.append(tid)
    return promoted


def demote(
    ledger: TrustLedger,
    template_id: str,
    trigger: str,
    *,
    templates: Mapping[str, Template],
    clock: Clock,
    reason: str = "",
    bundle_id: str | None = None,
) -> bool:
    """Demote a template on a trigger when its policy allows; return whether it applied (R4).

    ``escalate`` and ``reject`` always apply. ``human_edit`` and ``human_override`` need
    ``demote_on_human_edit``; ``contradiction`` needs ``demote_on_contradiction``.
    """
    if trigger not in TRIGGERS:
        raise TrustError(f"unknown demotion trigger {trigger!r}")
    policy = _policy(templates, template_id).promotion_policy
    if trigger in ("human_edit", "human_override") and not policy.demote_on_human_edit:
        return False
    if trigger == "contradiction" and not policy.demote_on_contradiction:
        return False
    entry = ledger.get(template_id)
    previous = entry.state
    entry.state = "HITL"
    entry.consecutive_passes = 0
    if trigger in ("human_edit", "human_override"):
        entry.human_overrides += 1
    elif trigger == "contradiction":
        entry.contradictions += 1
    _append(entry, clock, f"demote:{trigger}", previous, reason or trigger, bundle_id)
    return True


def record_retrieval(ledger: TrustLedger, template_id: str, n: int) -> None:
    """Add ``n`` retrievals and refresh ``gap_flag_rate``."""
    entry = ledger.get(template_id)
    entry.retrieval_count += n
    _refresh_rate(entry)


def record_gap_flag(ledger: TrustLedger, template_id: str) -> None:
    """Count one gap flag and refresh ``gap_flag_rate`` (gap flags / retrievals)."""
    entry = ledger.get(template_id)
    entry.gap_flag_count += 1
    _refresh_rate(entry)


def _refresh_rate(entry: TemplateTrust) -> None:
    entry.gap_flag_rate = (
        entry.gap_flag_count / entry.retrieval_count if entry.retrieval_count else 0.0
    )


def record_cost(ledger: TrustLedger, template_id: str, usd: float) -> None:
    """Add judge spend to the template's cumulative cost."""
    ledger.get(template_id).cumulative_judge_cost_usd += usd


def edit_distance(candidate_body: str, edited_body: str) -> float:
    """Return ``1 - SequenceMatcher(None, a, b).ratio()`` for two bodies."""
    return 1 - difflib.SequenceMatcher(None, candidate_body, edited_body).ratio()


def record_human_edit(ledger: TrustLedger, template_id: str, distance: float) -> None:
    """Fold one edit distance into ``human_edit_distance``, kept as the running mean."""
    entry = ledger.get(template_id)
    total = entry.human_edit_distance * entry.human_edit_count + distance
    entry.human_edit_count += 1
    entry.human_edit_distance = total / entry.human_edit_count
