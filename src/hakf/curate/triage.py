"""Stage B routing: every claim becomes SKIP, NOVEL_EXTENSION or CONTRADICTION."""

import copy
from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from hakf.core.models import Node
from hakf.curate.claims import Claim, decompose
from hakf.curate.nli import LABELS, NLIScorer
from hakf.curate.quantities import numeric_divergence
from hakf.curate.retrieval import HybridNodeIndex, tokenize
from hakf.defaults import TRIAGE_DEFAULTS


class RouteLabel(str, Enum):
    """The three Stage B outcomes."""

    SKIP = "SKIP"
    NOVEL_EXTENSION = "NOVEL_EXTENSION"
    CONTRADICTION = "CONTRADICTION"


_PRECEDENCE = {RouteLabel.CONTRADICTION: 2, RouteLabel.SKIP: 1, RouteLabel.NOVEL_EXTENSION: 0}


@dataclass(frozen=True)
class Route:
    """The routing decision for one claim."""

    label: RouteLabel
    matched_ref: str | None = None
    reason: str = ""
    probs: dict[str, float] = field(default_factory=dict)
    section: str | None = None


@dataclass(frozen=True)
class TriageConfig:
    """Stage B thresholds (defaults live in ``config/triage.yaml``)."""

    k: int = 5
    min_retrieval: float = 0.0
    temperature: float = 1.0
    entail_threshold: float = 0.6
    contra_threshold: float = 0.5
    veto_band_hi: float = 0.9
    veto_threshold: float = 0.5
    numeric_rel_tol: float = 0.01
    label_order: tuple[str, ...] = ("contradiction", "entailment", "neutral")


def load_triage_config(path: Path | str | None = None) -> TriageConfig:
    """Load ``triage.yaml`` over the built-in defaults; a missing file gives the defaults."""
    data: dict[str, Any] = copy.deepcopy(TRIAGE_DEFAULTS)
    if path is not None and Path(path).is_file():
        loaded = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        for key, val in loaded.items():
            if isinstance(val, dict) and isinstance(data.get(key), dict):
                data[key].update(val)
            else:
                data[key] = val
    nli, ret = data["nli"], data["retrieval"]
    return TriageConfig(
        k=int(ret["k"]),
        min_retrieval=float(ret["min_retrieval"]),
        temperature=float(nli["temperature"]),
        entail_threshold=float(nli["entail_threshold"]),
        contra_threshold=float(nli["contra_threshold"]),
        veto_band_hi=float(nli["veto_band_hi"]),
        veto_threshold=float(nli["veto_threshold"]),
        numeric_rel_tol=float(data["numeric_rel_tol"]),
        label_order=tuple(nli["label_order"]),
    )


def softmax(logits: np.ndarray, temperature: float = 1.0) -> np.ndarray:
    """Row-wise ``softmax(logits / temperature)``."""
    z = np.asarray(logits, dtype=np.float64) / temperature
    z = z - z.max(axis=-1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=-1, keepdims=True)


def _sentences(node: Node) -> list[tuple[str, str]]:
    """Return ``(sentence, section)`` for the node's summary and sections."""
    out: list[tuple[str, str]] = []
    if node.context_projection is not None:
        out += [(c.text, "Context Projection") for c in decompose(node.context_projection.summary)]
    for name, body in node.sections.items():
        out += [(c.text, name) for c in decompose(body)]
    return out


def _jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0


class StageBTriageEngine:
    """Routes claims against retrieved nodes with the NLI protocol, veto and numeric check."""

    def __init__(
        self,
        index: HybridNodeIndex,
        scorer: NLIScorer,
        config: TriageConfig | None = None,
    ) -> None:
        """Bind the retrieval index, the scorer and the thresholds."""
        self.index, self.scorer, self.cfg = index, scorer, config or TriageConfig()

    def _probs(self, logits: np.ndarray) -> np.ndarray:
        return softmax(logits, self.cfg.temperature)

    def route(self, claim: Claim, candidates: Sequence[tuple[str, float]] | None = None) -> Route:
        """Route one claim; ``candidates`` default to the index's top ``k`` for the claim."""
        cfg = self.cfg
        if candidates is None:
            candidates = self.index.search(claim.text, cfg.k)
        cands = [(r, s) for r, s in candidates[: cfg.k] if s > cfg.min_retrieval]
        if not cands:
            return Route(RouteLabel.NOVEL_EXTENSION, reason="no_retrieval")
        texts = [self.index.texts[r] for r, _ in cands]
        fwd = self._probs(self.scorer.score([(t, claim.text) for t in texts]))
        best: Route | None = None
        for (ref, _), text, p in zip(cands, texts, fwd, strict=True):
            probs = dict(zip(LABELS, (float(x) for x in p), strict=True))
            route = self._route_node(claim, ref, text, p, probs)
            if best is None or _PRECEDENCE[route.label] > _PRECEDENCE[best.label]:
                best = route
            elif (
                route.label is RouteLabel.NOVEL_EXTENSION
                and best.label is RouteLabel.NOVEL_EXTENSION
                and best.matched_ref is None
                and route.matched_ref is not None
            ):
                best = route  # a NOVEL with an aligned ref beats an earlier NOVEL without one
        assert best is not None
        return best

    def _route_node(
        self, claim: Claim, ref: str, text: str, p: np.ndarray, probs: dict[str, float]
    ) -> Route:
        cfg = self.cfg
        ctoks = set(tokenize(claim.text))
        scored = [
            (_jaccard(ctoks, set(tokenize(s))), s, sec)
            for s, sec in _sentences(self.index.nodes[ref])
        ]
        scored = [t for t in scored if t[0] >= 0.3]
        aligned = max(scored, key=lambda t: t[0]) if scored else None
        section = aligned[2] if aligned else None
        if aligned and numeric_divergence(claim.text, aligned[1], cfg.numeric_rel_tol):
            return Route(RouteLabel.CONTRADICTION, ref, "numeric", probs, section)
        if p[2] >= cfg.contra_threshold:
            return Route(RouteLabel.CONTRADICTION, ref, "nli", probs, section)
        if p[0] >= cfg.entail_threshold:
            if p[0] < cfg.veto_band_hi:
                rev = self._probs(self.scorer.score([(claim.text, text)]))[0]
                if rev[2] >= cfg.veto_threshold:
                    return Route(RouteLabel.CONTRADICTION, ref, "veto", probs, section)
            return Route(RouteLabel.SKIP, ref, "entailed", probs, section)
        matched = ref if aligned else None
        return Route(RouteLabel.NOVEL_EXTENSION, matched, "neutral", probs, section)

    def triage(self, text: str) -> list[tuple[Claim, Route]]:
        """Decompose ``text`` and route every claim."""
        return [(c, self.route(c)) for c in decompose(text)]
