"""NLI calibration: a numpy temperature fit, ECE and a label-order check (OPR.0.2.0.6).

Pure functions plus ``run_calibration``. Nothing here writes a file; the CLI writes the report
under ``--out`` only, and the proposed config patch is returned as a string, never applied.
"""

import hashlib
import itertools
import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from hakf.core.clock import Clock
from hakf.curate.nli import LABELS, NLIScorer, pair_key, reorder_logits
from hakf.curate.triage import softmax
from hakf.errors import HakfError

#: A configured order whose eval accuracy trails the best permutation by this much is suspect.
SUSPECT_GAP = 0.05
_GOLD = frozenset(LABELS)
_PHI = (np.sqrt(5.0) - 1.0) / 2.0


class CalibrationError(HakfError):
    """Raised for bad calibration input: an unreadable dev file or no usable rows."""


@dataclass
class DevSet:
    """One parsed dev file: usable rows ``(premise, hypothesis, gold)``, its hash and skips."""

    name: str
    sha256: str
    rows: list[tuple[str, str, str]] = field(default_factory=list)
    skipped: int = 0


def nll(logits: np.ndarray, labels: np.ndarray, T: float) -> float:
    """Mean negative log-likelihood of ``labels`` under ``softmax(logits / T)``."""
    z = np.asarray(logits, dtype=np.float64) / T
    z = z - z.max(axis=1, keepdims=True)
    logp = z - np.log(np.exp(z).sum(axis=1, keepdims=True))
    return float(-logp[np.arange(len(labels)), np.asarray(labels)].mean())


def fit_temperature(
    logits: np.ndarray, labels: np.ndarray, lo: float = 0.05, hi: float = 20.0, tol: float = 1e-4
) -> float:
    """Return the T minimising ``nll``: golden-section search over ``log T`` in ``[lo, hi]``."""
    a, b = float(np.log(lo)), float(np.log(hi))
    c, d = b - _PHI * (b - a), a + _PHI * (b - a)
    fc, fd = nll(logits, labels, float(np.exp(c))), nll(logits, labels, float(np.exp(d)))
    while b - a > tol:
        if fc < fd:
            b, d, fd = d, c, fc
            c = b - _PHI * (b - a)
            fc = nll(logits, labels, float(np.exp(c)))
        else:
            a, c, fc = c, d, fd
            d = a + _PHI * (b - a)
            fd = nll(logits, labels, float(np.exp(d)))
    return float(np.exp((a + b) / 2.0))


def ece(
    probs: np.ndarray, labels: np.ndarray, n_bins: int = 15
) -> tuple[float, list[dict[str, Any]]]:
    """Expected calibration error on equal-width bins of the max probability.

    Returns:
        ``(ece, bins)``; each bin is ``{lo, hi, count, conf, acc}`` (empty bins have zeros).
    """
    probs = np.asarray(probs, dtype=np.float64)
    labels = np.asarray(labels)
    conf = probs.max(axis=1)
    hit = (probs.argmax(axis=1) == labels).astype(np.float64)
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    idx = np.minimum(np.digitize(conf, edges[1:-1], right=True), n_bins - 1)
    total, bins = 0.0, []
    for b in range(n_bins):
        mask = idx == b
        count = int(mask.sum())
        c = float(conf[mask].mean()) if count else 0.0
        a = float(hit[mask].mean()) if count else 0.0
        bins.append(
            {"lo": float(edges[b]), "hi": float(edges[b + 1]), "count": count, "conf": c, "acc": a}
        )
        if count:
            total += count / len(labels) * abs(a - c)
    return float(total), bins


def split_half(premise: str, hypothesis: str) -> int:
    """Return 0 (fit half) or 1 (eval half), fixed by the pair's ``pair_key``."""
    return int(pair_key(premise, hypothesis), 16) % 2


def read_dev(path: Path | str) -> DevSet:
    """Read an NYU-format JSONL dev file; ``-`` and unusable rows are counted as skipped.

    Raises:
        CalibrationError: when the file cannot be read.
    """
    p = Path(path)
    try:
        raw = p.read_bytes()
    except OSError as exc:
        raise CalibrationError(f"cannot read dev file {p}: {exc}") from exc
    dev = DevSet(name=p.name, sha256=hashlib.sha256(raw).hexdigest())
    for line in raw.decode("utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
            premise, hyp, gold = obj["sentence1"], obj["sentence2"], obj["gold_label"]
        except (ValueError, KeyError, TypeError):
            dev.skipped += 1
            continue
        if gold not in _GOLD or not isinstance(premise, str) or not isinstance(hyp, str):
            dev.skipped += 1
            continue
        dev.rows.append((premise, hyp, gold))
    return dev


def _dedupe(devs: Sequence[DevSet]) -> tuple[list[tuple[str, str, str, int]], int]:
    """Dedupe by ``pair_key`` across files: first wins; conflicting gold drops every copy."""
    first: dict[str, tuple[str, str, str, int]] = {}
    conflicted: set[str] = set()
    for i, dev in enumerate(devs):
        for premise, hyp, gold in dev.rows:
            key = pair_key(premise, hyp)
            if key in conflicted:
                continue
            if key not in first:
                first[key] = (premise, hyp, gold, i)
            elif first[key][2] != gold:
                conflicted.add(key)
                del first[key]
    return list(first.values()), len(conflicted)


def _accuracy(logits: np.ndarray, labels: np.ndarray) -> float:
    return float((logits.argmax(axis=1) == labels).mean()) if len(labels) else 0.0


def run_calibration(
    dev_paths: Sequence[Path | str],
    scorer: NLIScorer,
    model_id: str,
    label_order: Sequence[str],
    *,
    clock: Clock,
    model_revision: str | None = None,
) -> dict[str, Any]:
    """Fit T* on the fit half and report on the eval half (§5.4 record).

    ``scorer.score`` must return the model's native columns; the configured ``label_order`` is
    applied here, so all six permutations can be compared.

    Raises:
        CalibrationError: when no dev file yields a usable row.
    """
    devs = [read_dev(p) for p in dev_paths]
    rows, n_conflicts = _dedupe(devs)
    if not rows:
        raise CalibrationError("no usable rows in the dev files")
    native = np.asarray(scorer.score([(p, h) for p, h, _g, _i in rows]), dtype=np.float64).reshape(
        len(rows), 3
    )
    labels = np.array([LABELS.index(g) for _p, _h, g, _i in rows])
    source = np.array([i for _p, _h, _g, i in rows])
    half = np.array([split_half(p, h) for p, h, _g, _i in rows])
    fit, ev = half == 0, half == 1
    if not fit.any() or not ev.any():
        raise CalibrationError("a half of the split is empty; supply more rows")

    perms = []
    for order in itertools.permutations(LABELS):
        acc = _accuracy(reorder_logits(native[ev], order), labels[ev])
        perms.append({"order": list(order), "accuracy": acc})
    configured = _accuracy(reorder_logits(native[ev], label_order), labels[ev])
    suspect = max(p["accuracy"] for p in perms) - configured >= SUSPECT_GAP

    logits = reorder_logits(native, label_order)
    t_star = fit_temperature(logits[fit], labels[fit])
    ece_before, _ = ece(softmax(logits[ev], 1.0), labels[ev])
    ece_after, bins = ece(softmax(logits[ev], t_star), labels[ev])
    per_dev = []
    for i, dev in enumerate(devs):
        m = ev & (source == i)
        if m.any():
            b, _ = ece(softmax(logits[m], 1.0), labels[m])
            a, _ = ece(softmax(logits[m], t_star), labels[m])
        else:
            b = a = 0.0
        per_dev.append(
            {
                "name": dev.name,
                "dev_sha256": dev.sha256,
                "n_eval": int(m.sum()),
                "accuracy": _accuracy(logits[m], labels[m]),
                "ece_before": b,
                "ece_after": a,
            }
        )
    record: dict[str, Any] = {
        "model_id": model_id,
        "model_revision": model_revision,
        "dev_sha256s": [d.sha256 for d in devs],
        "n_fit": int(fit.sum()),
        "n_eval": int(ev.sum()),
        "n_conflicts": n_conflicts,
        "n_skipped": sum(d.skipped for d in devs),
        "label_order": list(label_order),
        "permutations": perms,
        "label_order_suspect": bool(suspect),
        "accuracy": configured,
        "nll_before": nll(logits[ev], labels[ev], 1.0),
        "nll_after": nll(logits[ev], labels[ev], t_star),
        "ece_before": ece_before,
        "ece_after": ece_after,
        "t_star": t_star,
        "t_star_valid": not suspect,
        "bins": bins,
        "per_dev": per_dev,
        "proposed_patch": None,
    }
    if not suspect:
        patch = {
            "nli": {
                "models": {
                    model_id: {
                        "temperature": round(t_star, 4),
                        "calibrated": {
                            "dev_sha256s": record["dev_sha256s"],
                            "ece": round(ece_after, 6),
                            "n": record["n_eval"],
                            "model_revision": model_revision,
                            "fitted_at": clock.now().isoformat(),
                        },
                    }
                }
            }
        }
        record["proposed_patch"] = yaml.safe_dump(patch, sort_keys=False)
    return record


def report_markdown(record: dict[str, Any]) -> str:
    """Render ``report.md``: summary, per-dev table, reliability bins and the proposed patch."""
    r = record
    lines = [
        f"# Calibration report: {r['model_id']}",
        "",
        "| field | value |",
        "|---|---|",
        f"| model_revision | {r['model_revision']} |",
        f"| n_fit / n_eval | {r['n_fit']} / {r['n_eval']} |",
        f"| n_conflicts | {r['n_conflicts']} |",
        f"| label_order | {', '.join(r['label_order'])} |",
        f"| label_order_suspect | {r['label_order_suspect']} |",
        f"| accuracy | {r['accuracy']:.4f} |",
        f"| T* (valid: {r['t_star_valid']}) | {r['t_star']:.4f} |",
        f"| NLL before / after | {r['nll_before']:.4f} / {r['nll_after']:.4f} |",
        f"| ECE before / after | {r['ece_before']:.4f} / {r['ece_after']:.4f} |",
        "",
        "## Per dev file",
        "",
        "| name | sha256 | n_eval | accuracy | ece_before | ece_after |",
        "|---|---|---|---|---|---|",
    ]
    for d in r["per_dev"]:
        lines.append(
            f"| {d['name']} | {d['dev_sha256'][:12]} | {d['n_eval']} | {d['accuracy']:.4f} "
            f"| {d['ece_before']:.4f} | {d['ece_after']:.4f} |"
        )
    lines += ["", "## Label-order permutations", "", "| order | accuracy |", "|---|---|"]
    lines += [f"| {', '.join(p['order'])} | {p['accuracy']:.4f} |" for p in r["permutations"]]
    lines += [
        "",
        "## Reliability bins",
        "",
        "| lo | hi | count | conf | acc |",
        "|---|---|---|---|---|",
    ]
    lines += [
        f"| {b['lo']:.3f} | {b['hi']:.3f} | {b['count']} | {b['conf']:.4f} | {b['acc']:.4f} |"
        for b in r["bins"]
    ]
    lines += ["", "## Proposed config patch", ""]
    if r["proposed_patch"]:
        lines += ["```yaml", r["proposed_patch"].rstrip(), "```"]
    else:
        lines.append("None: the configured `label_order` is suspect; fix it and rerun.")
    return "\n".join(lines) + "\n"
