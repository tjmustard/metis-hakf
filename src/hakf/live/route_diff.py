"""Route diff (R205): two Stage B engines over one index, same claims, same candidates."""

from collections.abc import Sequence
from typing import Any

from hakf.core.models import Node
from hakf.curate.claims import decompose
from hakf.curate.nli import NLIScorer, pair_key
from hakf.curate.retrieval import HybridNodeIndex
from hakf.curate.triage import StageBTriageEngine, TriageConfig


def diff_routes(
    nodes: Sequence[Node],
    texts: Sequence[str],
    mock_scorer: NLIScorer,
    live_scorer: NLIScorer,
    mock_cfg: TriageConfig,
    live_cfg: TriageConfig,
    step: str,
) -> list[dict[str, Any]]:
    """Route every claim of ``texts`` with both engines and return one row per claim.

    One ``HybridNodeIndex`` serves both engines and each claim's candidates are taken once, so a
    divergence can only come from the scorer and its thresholds.
    """
    index = HybridNodeIndex(list(nodes))
    mock = StageBTriageEngine(index, mock_scorer, mock_cfg)
    live = StageBTriageEngine(index, live_scorer, live_cfg)
    k = max(mock_cfg.k, live_cfg.k)
    rows: list[dict[str, Any]] = []
    for text in texts:
        for claim in decompose(text):
            candidates = index.search(claim.text, k)
            m, v = mock.route(claim, candidates), live.route(claim, candidates)
            rows.append(
                {
                    "step": step,
                    "claim_hash": pair_key(claim.text, ""),
                    "mock_route": m.label.value,
                    "live_route": v.label.value,
                    "mock_matched_ref": m.matched_ref,
                    "live_matched_ref": v.matched_ref,
                    "mock_probs": dict(m.probs),
                    "live_probs": dict(v.probs),
                    "diverged": (m.label, m.matched_ref) != (v.label, v.matched_ref),
                }
            )
    return rows
