"""Hybrid retrieval: in-house BM25 plus a dense index, fused with reciprocal rank fusion."""

import hashlib
import math
import re
from collections import Counter
from collections.abc import Sequence

import numpy as np

from hakf.core.ids import version_ref
from hakf.core.models import Node

_TOKEN_RE = re.compile(r"[a-z0-9]+")
RRF_K = 60


def tokenize(text: str) -> list[str]:
    """Lowercase ``text`` and split it into ``[a-z0-9]+`` tokens."""
    return _TOKEN_RE.findall(text.lower())


def node_text(node: Node) -> str:
    """Return the indexed text of a node: title, context summary and every section."""
    parts = [node.title]
    if node.context_projection is not None:
        parts.append(node.context_projection.summary)
    parts.extend(node.sections.values())
    return "\n".join(p for p in parts if p)


class BM25:
    """Okapi BM25 over pre-tokenised documents (Lucene-style non-negative IDF)."""

    def __init__(self, docs: Sequence[Sequence[str]], k1: float = 1.5, b: float = 0.75) -> None:
        """Index ``docs``.

        Args:
            docs: One token list per document.
            k1: Term-frequency saturation.
            b: Length normalisation.
        """
        self.k1, self.b = k1, b
        self._tf = [Counter(d) for d in docs]
        self._len = [len(d) for d in docs]
        self._avg = (sum(self._len) / len(docs)) if docs else 0.0
        df: Counter[str] = Counter()
        for tf in self._tf:
            df.update(tf.keys())
        n = len(docs)
        self._idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}

    def scores(self, query: Sequence[str]) -> list[float]:
        """Return the BM25 score of every document for the query tokens."""
        out = []
        for tf, length in zip(self._tf, self._len, strict=True):
            s = 0.0
            for t in set(query):
                f = tf.get(t, 0)
                if not f:
                    continue
                norm = 1 - self.b + self.b * (length / self._avg if self._avg else 0.0)
                s += self._idf[t] * f * (self.k1 + 1) / (f + self.k1 * norm)
            out.append(s)
        return out


def _h(feature: str) -> int:
    return int.from_bytes(hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest(), "big")


class HashingEmbedder:
    """Deterministic signed feature-hashing of unigrams and bigrams (lexical, not semantic)."""

    def __init__(self, d: int = 256, seed: int = 0) -> None:
        """Set the dimension and the hashing seed."""
        self.d, self.seed = d, seed

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        """Return an ``(n, d)`` array of L2-normalised vectors."""
        out = np.zeros((len(texts), self.d), dtype=np.float64)
        for i, text in enumerate(texts):
            toks = tokenize(text)
            for feat in toks + [f"{a} {b}" for a, b in zip(toks, toks[1:], strict=False)]:
                h = _h(f"{self.seed}\x00{feat}")
                out[i, h % self.d] += 1.0 if (h >> 63) & 1 else -1.0
            norm = np.linalg.norm(out[i])
            if norm:
                out[i] /= norm
        return out


class DenseIndex:
    """Cosine search over an embedder's vectors; implements ``store.base.VectorIndex``."""

    def __init__(self, embedder: HashingEmbedder) -> None:
        """Bind to an embedder."""
        self.embedder = embedder
        self._keys: list[str] = []
        self._vecs: list[np.ndarray] = []

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Return one vector per text."""
        return np.asarray(self.embedder.embed(texts)).tolist()

    def add(self, key: str, text: str) -> None:
        """Index ``text`` under ``key``."""
        self._keys.append(key)
        self._vecs.append(np.asarray(self.embedder.embed([text]))[0])

    def search(self, query: str, k: int) -> list[tuple[str, float]]:
        """Return up to ``k`` positive-cosine ``(key, score)`` pairs, best first, ties by key."""
        if not self._keys:
            return []
        q = np.asarray(self.embedder.embed([query]))[0]
        sims = np.vstack(self._vecs) @ q
        ranked = sorted(zip(self._keys, sims.tolist(), strict=True), key=lambda p: (-p[1], p[0]))
        return [(key, s) for key, s in ranked if s > 0][:k]


class HybridNodeIndex:
    """BM25 and dense rankings fused by RRF ``sum(1 / (60 + rank))``, ties broken by ref."""

    def __init__(self, nodes: Sequence[Node], embedder: HashingEmbedder | None = None) -> None:
        """Index every node under its version ref."""
        self.nodes = {version_ref(n.id, n.version): n for n in nodes}
        self.refs = sorted(self.nodes)
        self.texts = {r: node_text(self.nodes[r]) for r in self.refs}
        self._bm25 = BM25([tokenize(self.texts[r]) for r in self.refs])
        self._dense = DenseIndex(embedder or HashingEmbedder())
        for r in self.refs:
            self._dense.add(r, self.texts[r])

    def search(self, query: str, k: int) -> list[tuple[str, float]]:
        """Return up to ``k`` ``(version_ref, rrf_score)`` pairs, best first."""
        sparse = self._bm25.scores(tokenize(query))
        lists = [
            [
                r
                for r, s in sorted(zip(self.refs, sparse, strict=True), key=lambda p: (-p[1], p[0]))
                if s > 0
            ],
            [r for r, _ in self._dense.search(query, len(self.refs))],
        ]
        fused: dict[str, float] = {}
        for ranking in lists:
            for rank, ref in enumerate(ranking, start=1):
                fused[ref] = fused.get(ref, 0.0) + 1.0 / (RRF_K + rank)
        return sorted(fused.items(), key=lambda p: (-p[1], p[0]))[:k]
