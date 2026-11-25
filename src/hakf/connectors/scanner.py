"""A pure, bounded secret scanner (R307, R323, D-303).

``scan`` returns where a pattern matched, never what it matched: ``Hit`` holds offsets and a
``pattern_id`` only, and no caller may slice the text with them into a log, flag, row or exception.
Every quantifier is bounded (at most 512) and every pattern is compiled once. A change to the table
bumps ``SCANNER_VERSION``.
"""

import math
import re
from collections import Counter
from dataclasses import dataclass

SCANNER_VERSION = 1
MAX_FIELD_BYTES = 1024 * 1024  # a field over 1 MiB is quarantined unscanned


@dataclass(frozen=True)
class Hit:
    """One match: which pattern and where. It never holds the matched text."""

    pattern_id: str
    start: int
    end: int


#: ``(pattern_id, regex)``, in table order; ties on a start offset sort in this order.
PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (pid, re.compile(rx, flags))
    for pid, rx, flags in (
        ("slack_token", r"xox[abeoprs]-[A-Za-z0-9-]{10,512}", 0),
        ("slack_token", r"xoxe\.xox[bp]-[A-Za-z0-9-]{10,512}", 0),
        ("slack_app_token", r"xap{2}-[0-9]-[A-Za-z0-9-]{10,512}", 0),
        (
            "slack_webhook",
            r"https://hooks\.slack\.com/(?:services|workflows)/[A-Za-z0-9/_-]{20,512}",
            0,
        ),
        ("github_token", r"gh[pousr]_[A-Za-z0-9]{36,512}", 0),
        ("github_pat", r"github_pa[t]_[A-Za-z0-9_]{22,512}", 0),
        ("gitlab_pat", r"glpat-[A-Za-z0-9_-]{20,512}", 0),
        ("anthropic_key", r"sk-ant-[A-Za-z0-9_-]{20,512}", 0),
        ("sk_key", r"sk-(?:proj-|svcacct-|admin-)?[A-Za-z0-9_-]{20,512}", 0),
        ("stripe_key", r"(?:sk|rk)_live_[A-Za-z0-9]{20,512}", 0),
        ("hf_token", r"hf_[A-Za-z0-9]{30,512}", 0),
        ("aws_access_key", r"(?:AKIA|ASIA)[0-9A-Z]{16}", 0),
        ("google_api_key", r"AIza[0-9A-Za-z_-]{35}", 0),
        ("npm_token", r"npm_[A-Za-z0-9]{36}", 0),
        ("pypi_token", r"pypi-AgE[A-Za-z0-9_-]{50,512}", 0),
        ("private_key", r"-----BEGIN [A-Z ]{0,40}PRIVATE KEY(?: BLOCK)?-----", 0),
        (
            "pem_body",
            r"^(?:[A-Za-z0-9+/]{60,76}={0,2}\r?\n){2}[A-Za-z0-9+/]{60,76}={0,2}[ \t]{0,8}\r?$",
            re.MULTILINE,
        ),
        ("jwt", r"eyJ[\w-]{10,512}\.eyJ[\w-]{10,512}\.[\w-]{10,512}", 0),
        (
            "url_credentials",
            r"[a-z][a-z0-9+.-]{1,20}://[^\s/:@]{1,128}:[^\s/@]{1,256}@",
            0,
        ),
    )
)

# A key-like word; the secret is a hex or base64 run that starts within 20 characters after it.
_KEYWORD = re.compile(r"key|token|secret|password|passwd|bearer", re.IGNORECASE)
_HEX = re.compile(r"(?<![0-9A-Fa-f])[0-9A-Fa-f]{32,512}")
_B64 = re.compile(r"(?<![A-Za-z0-9+/=_-])[A-Za-z0-9+/_-][A-Za-z0-9+/=_-]{31,511}")
_WINDOW = 20
HEX_MIN_ENTROPY = 3.0
BASE64_MIN_ENTROPY = 4.3


def _entropy(run: str) -> float:
    """Return the Shannon entropy of ``run`` in bits per character."""
    n = len(run)
    return -sum(c / n * math.log2(c / n) for c in Counter(run).values())


def _entropy_hits(text: str) -> list[Hit]:
    """Return a hit for each hex or base64 run that starts within 20 characters of a keyword."""
    found: dict[tuple[int, int], Hit] = {}
    for kw in _KEYWORD.finditer(text):
        base = kw.end()
        tail = text[base : base + _WINDOW + 513]
        for rx, floor in ((_HEX, HEX_MIN_ENTROPY), (_B64, BASE64_MIN_ENTROPY)):
            for m in rx.finditer(tail):
                if m.start() > _WINDOW:
                    break
                if _entropy(m.group()) >= floor:
                    key = (base + m.start(), base + m.end())
                    found[key] = Hit("high_entropy", *key)
    return list(found.values())


def scan(text: str) -> list[Hit]:
    """Return every match in ``text``, ordered by start offset then table order.

    A field over 1 MiB returns ``[Hit("oversize", 0, 0)]`` without scanning.
    """
    if len(text) > MAX_FIELD_BYTES or len(text.encode("utf-8", "surrogatepass")) > MAX_FIELD_BYTES:
        return [Hit("oversize", 0, 0)]
    order = {pid: i for i, (pid, _rx) in enumerate(PATTERNS)}
    order["high_entropy"] = len(order)
    hits = [Hit(pid, m.start(), m.end()) for pid, rx in PATTERNS for m in rx.finditer(text)]
    hits += _entropy_hits(text)
    return sorted(hits, key=lambda h: (h.start, order[h.pattern_id]))
