"""The NLI scorer protocol: raw logits only, never route labels."""

import hashlib
import re
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

import numpy as np

from hakf.curate.retrieval import tokenize
from hakf.errors import MissingExtra

if TYPE_CHECKING:
    from hakf.curate.triage import TriageConfig

LABELS = ("entailment", "neutral", "contradiction")
_NEGATIONS = frozenset({"not", "no", "never", "without"})
_STOPWORDS = (
    frozenset(
        "a an the of to in on at for and or is are was were be been by with as it its this that "
        "these those from into than then so if but".split()
    )
    | _NEGATIONS
)


@runtime_checkable
class NLIScorer(Protocol):
    """Scores (premise, hypothesis) pairs as raw logits in ``LABELS`` order."""

    def score(self, pairs: Sequence[tuple[str, str]]) -> np.ndarray:
        """Return an ``(n, 3)`` array of logits ``(entailment, neutral, contradiction)``."""
        ...


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def pair_key(premise: str, hypothesis: str) -> str:
    """Return the ``table`` key of a pair: sha256 of the normalised texts joined by NUL."""
    return hashlib.sha256((_norm(premise) + "\x00" + _norm(hypothesis)).encode()).hexdigest()


def _stable_int(premise: str, hypothesis: str) -> int:
    digest = hashlib.blake2b(f"{premise}\x00{hypothesis}".encode(), digest_size=8).digest()
    return int.from_bytes(digest, "big")


def reorder_logits(raw: Any, label_order: Sequence[str]) -> np.ndarray:
    """Map native columns named by ``label_order`` into ``LABELS`` order."""
    arr = np.asarray(raw, dtype=np.float64)
    return arr[:, [list(label_order).index(label) for label in LABELS]]


class MockNLIScorer:
    """Rule-driven stand-in: lexical coverage and negation decide the base logits."""

    def __init__(self, seed: int = 0, table: Mapping[str, Sequence[float]] | None = None) -> None:
        """Set the noise seed and optional explicit logits keyed by ``pair_key``."""
        self.seed = seed
        self.table = dict(table or {})

    def score(self, pairs: Sequence[tuple[str, str]]) -> np.ndarray:
        """Return logits for each pair; table entries are returned exactly, rules get noise."""
        out = np.zeros((len(pairs), 3), dtype=np.float64)
        for i, (premise, hyp) in enumerate(pairs):
            explicit = self.table.get(pair_key(premise, hyp))
            if explicit is not None:
                out[i] = explicit
                continue
            ptoks, htoks = set(tokenize(premise)), set(tokenize(hyp))
            content = htoks - _STOPWORDS
            cov = len(content & (ptoks - _STOPWORDS)) / len(content) if content else 0.0
            neg = bool(ptoks & _NEGATIONS) != bool(htoks & _NEGATIONS)
            if neg and cov >= 0.5:
                base = (0.0, 0.0, 4.0)
            elif cov >= 0.8:
                base = (4.0, 0.0, 0.0)
            else:
                base = (0.0, 3.0, 0.0)
            rng = np.random.default_rng(self.seed + _stable_int(premise, hyp))
            out[i] = np.asarray(base) + rng.normal(0.0, 0.01, 3)
        return out


class CrossEncoderNLIScorer:
    """Adapter over ``sentence_transformers.CrossEncoder`` (needs the ``triage`` extra).

    It never downloads, never sends a token and never runs remote code: the model must already
    be on disk (``local_files_only``), and the credential argument is pinned to ``False``.
    """

    def __init__(
        self,
        model_id: str | None = None,
        label_order: Sequence[str] | None = None,
        *,
        config: "TriageConfig | None" = None,
    ):
        """Load the model lazily; with ``config`` every value comes from it.

        Raises:
            MissingExtra: when ``sentence_transformers`` is not installed.
        """
        try:
            from sentence_transformers import CrossEncoder
        except ImportError as exc:
            raise MissingExtra("triage") from exc
        from hakf.curate.triage import TriageConfig

        cfg = config or TriageConfig()
        self.config = cfg
        self.model_id = cfg.model if config else (model_id or cfg.model)
        self.label_order = list(cfg.label_order if config else (label_order or cfg.label_order))
        self.batch_size = cfg.batch_size
        self.model = CrossEncoder(
            self.model_id,
            device=cfg.device,
            local_files_only=cfg.local_files_only,
            token=False,
            trust_remote_code=False,
            revision=cfg.revision,
            max_length=cfg.max_length,
        )

    @property
    def model_revision(self) -> str | None:
        """The loaded model's commit hash, read as an attribute of its config (never a path)."""
        cfg = getattr(self.model, "config", None) or getattr(
            getattr(self.model, "model", None), "config", None
        )
        return getattr(cfg, "_commit_hash", None)

    def score(self, pairs: Sequence[tuple[str, str]]) -> np.ndarray:
        """Return the model's raw logits mapped into ``LABELS`` order."""
        raw = self.model.predict(list(pairs), apply_softmax=False, batch_size=self.batch_size)
        return reorder_logits(raw, self.label_order)
