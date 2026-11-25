"""Node file IO: YAML frontmatter plus H2 sections, loaded and dumped deterministically."""

import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import yaml

from hakf.core.models import Node

DEFAULT_SECTION_ORDER: tuple[str, ...] = ("Context Projection", "Kinetic Projection")

_H2_RE = re.compile(r"^## (?P<title>.+?)(?:\s+\{#(?P<anchor>[^}\s]+)\})?\s*$")
_FENCE_RE = re.compile(r"^\s*(```|~~~)")


def _anchor(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def _split_frontmatter(text: str) -> tuple[str, str]:
    text = text.replace("\r\n", "\n")
    if not text.startswith("---\n"):
        raise ValueError("node file must start with '---' frontmatter")
    end = text.find("\n---\n", 3)
    if end == -1:
        if text.endswith("\n---"):
            return text[4:-4], ""
        raise ValueError("node file frontmatter is not closed")
    return text[4 : end + 1], text[end + 5 :]


def _parse_sections(body: str) -> dict[str, str]:
    sections: dict[str, list[str]] = {}
    current: str | None = None
    in_fence = False
    for line in body.split("\n"):
        if _FENCE_RE.match(line):
            in_fence = not in_fence
        m = None if in_fence else _H2_RE.match(line)
        if m:
            current = m.group("title")
            if current in sections:
                raise ValueError(f"duplicate section: {current!r}")
            sections[current] = []
        elif current is None:
            if line.strip():
                raise ValueError("text before the first H2 section is not allowed")
        else:
            sections[current].append(line)
    return {k: "\n".join(v).strip("\n") for k, v in sections.items()}


def parse_node(text: str) -> Node:
    """Parse node-file text into a ``Node`` (``yaml.safe_load`` only)."""
    front, body = _split_frontmatter(text)
    data: Any = yaml.safe_load(front)
    if not isinstance(data, dict):
        raise ValueError("node frontmatter must be a YAML mapping")
    if "sections" in data:
        raise ValueError("'sections' belongs to the Markdown body, not the frontmatter")
    data["sections"] = _parse_sections(body)
    return Node.model_validate(data)


def load_node(path: Path | str) -> Node:
    """Read and parse a node file."""
    return parse_node(Path(path).read_text(encoding="utf-8"))


def dump_node(node: Node, section_order: Sequence[str] = DEFAULT_SECTION_ORDER) -> str:
    """Render ``node`` deterministically.

    Keys are sorted, sections follow ``section_order`` first and then alphabetical order, line
    endings are LF and the text ends with one newline.
    """
    front = yaml.safe_dump(
        node.model_dump(mode="json", exclude={"sections"}),
        sort_keys=True,
        allow_unicode=True,
        default_flow_style=False,
        width=10**9,
    )
    rank = {t: i for i, t in enumerate(section_order)}
    titles = sorted(node.sections, key=lambda t: (rank.get(t, len(rank)), t))
    parts = ["---\n" + front + "---\n"]
    for title in titles:
        body = node.sections[title].strip("\n")
        parts.append(f"\n## {title} {{#{_anchor(title)}}}\n" + (f"\n{body}\n" if body else ""))
    return "".join(parts)
