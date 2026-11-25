"""Deterministic atomic-claim decomposition."""

import re
from dataclasses import dataclass

_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")
_LIST_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
_HEADING_RE = re.compile(r"^\s*(#{1,6})\s+(.*?)\s*#*\s*$")
MIN_TOKENS = 3


@dataclass(frozen=True)
class Claim:
    """One atomic claim and the heading path it was found under."""

    text: str
    section_path: str = ""


def _split(chunk: str) -> list[str]:
    return [p.strip() for s in _SENTENCE_RE.split(chunk) for p in s.split(";")]


def decompose(text: str) -> list[Claim]:
    """Split ``text`` on sentence ends, ``;`` and Markdown list items.

    Claims under 3 whitespace tokens are dropped; order is preserved.
    """
    claims: list[Claim] = []
    headings: list[tuple[int, str]] = []
    para: list[str] = []

    def emit(chunk: str) -> None:
        path = " > ".join(h for _, h in headings)
        claims.extend(Claim(p, path) for p in _split(chunk.strip()) if len(p.split()) >= MIN_TOKENS)

    def flush() -> None:
        if para:
            emit(" ".join(para))
            para.clear()

    for line in text.splitlines():
        heading = _HEADING_RE.match(line)
        if heading:
            flush()
            level = len(heading.group(1))
            while headings and headings[-1][0] >= level:
                headings.pop()
            headings.append((level, heading.group(2)))
        elif not line.strip():
            flush()
        elif _LIST_RE.match(line):
            flush()
            emit(_LIST_RE.sub("", line))
        else:
            para.append(line.strip())
    flush()
    return claims
