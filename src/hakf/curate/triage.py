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
from hakf.defaults import NLI_MODEL, TRIAGE_DEFAULTS
from hakf.errors import HakfError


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
    """Stage B thresholds and the selected NLI model (defaults live in ``config/triage.yaml``).

    ``temperature`` and ``label_order`` are resolved from the selected model's entry, so the
    engine reads them as flat fields.
    """

    k: int = 5
    min_retrieval: float = 0.0
    temperature: float = 1.0
    entail_threshold: float = 0.6
    contra_threshold: float = 0.5
    veto_band_hi: float = 0.9
    veto_threshold: float = 0.5
    numeric_rel_tol: float = 0.01
    label_order: tuple[str, ...] = ("contradiction", "entailment", "neutral")
    model: str = NLI_MODEL
    device: str = "cpu"
    local_files_only: bool = True
    batch_size: int = 16
    max_length: int = 1024
    revision: str | None = None


class TriageConfigError(HakfError):
    """Raised when ``triage.yaml`` mixes the two NLI shapes or selects a model with no entry."""


def _merge_file(data: dict[str, Any], loaded: dict[str, Any]) -> None:
    """Merge a parsed ``triage.yaml`` into ``data`` under the per-model rules (R218)."""
    nli_in = loaded.get("nli")
    if nli_in is not None and not isinstance(nli_in, dict):
        raise TriageConfigError("`nli` must be a mapping")
    nli_in = dict(nli_in or {})
    legacy = {k: nli_in.pop(k) for k in ("temperature", "label_order") if k in nli_in}
    if legacy and "models" in nli_in:
        raise TriageConfigError(
            f"nli has both the v0.1.0 field(s) {sorted(legacy)} and `models`: "
            "move them into the model's entry under `models`, or remove `models`"
        )
    nli = data["nli"]
    for key, val in nli_in.items():
        nli[key] = copy.deepcopy(val)  # a file's `models` replaces the default mapping whole
    if legacy:
        models = nli["models"]
        if nli["model"] not in models:
            raise TriageConfigError(f"nli.model {nli['model']!r} has no entry in nli.models")
        models[nli["model"]].update(legacy)
    for key, val in loaded.items():
        if key == "nli":
            continue
        if isinstance(val, dict) and isinstance(data.get(key), dict):
            data[key].update(val)
        else:
            data[key] = val


def _resolve(path: Path | str | None) -> dict[str, Any]:
    """Return the defaults overlaid with ``path``'s content; a missing file gives the defaults."""
    data: dict[str, Any] = copy.deepcopy(TRIAGE_DEFAULTS)
    if path is not None and Path(path).is_file():
        loaded = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        if not isinstance(loaded, dict):
            raise TriageConfigError("triage.yaml must be a mapping")
        _merge_file(data, loaded)
    nli = data["nli"]
    if not isinstance(nli.get("models"), dict) or nli["model"] not in nli["models"]:
        raise TriageConfigError(f"nli.model {nli['model']!r} has no entry in nli.models")
    return data


def load_nli_models(path: Path | str | None = None) -> dict[str, dict[str, Any]]:
    """Return the full per-model NLI mapping (``model id -> entry``) after the merge rules."""
    return _resolve(path)["nli"]["models"]


def load_triage_config(path: Path | str | None = None) -> TriageConfig:
    """Load ``triage.yaml`` over the built-in defaults; a missing file gives the defaults.

    Raises:
        TriageConfigError: when the file mixes the two NLI shapes or selects a missing model.
    """
    data = _resolve(path)
    nli, ret = data["nli"], data["retrieval"]
    entry = nli["models"][nli["model"]]
    try:
        temperature, label_order = float(entry["temperature"]), tuple(entry["label_order"])
    except KeyError as exc:
        raise TriageConfigError(f"nli.models.{nli['model']} lacks {exc.args[0]!r}") from exc
    revision = entry.get("revision")
    return TriageConfig(
        k=int(ret["k"]),
        min_retrieval=float(ret["min_retrieval"]),
        temperature=temperature,
        entail_threshold=float(nli["entail_threshold"]),
        contra_threshold=float(nli["contra_threshold"]),
        veto_band_hi=float(nli["veto_band_hi"]),
        veto_threshold=float(nli["veto_threshold"]),
        numeric_rel_tol=float(data["numeric_rel_tol"]),
        label_order=label_order,
        model=str(nli["model"]),
        device=str(nli["device"]),
        local_files_only=bool(nli["local_files_only"]),
        batch_size=int(nli["batch_size"]),
        max_length=int(nli["max_length"]),
        revision=None if revision is None else str(revision),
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
