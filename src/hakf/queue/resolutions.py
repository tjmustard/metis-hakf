"""Append-only flag resolutions at ``queue/flags/resolutions.jsonl`` and flag attribution (R1).

A flag of any kind is attributed to a template through its ``node_refs``. It blocks HOTL
promotion of that template until a resolution line names its ``flag_id``. Resolution lines are
never rewritten.
"""

import json
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from hakf.core.models import FlagResolution
from hakf.queue.flags import flags_path
from hakf.queue.purge_pending import open_append_locked

RESOLUTIONS_RELPATH = Path("queue") / "flags" / "resolutions.jsonl"


def resolutions_path(root: Path | str) -> Path:
    """Return the resolution log path under an instance root."""
    return Path(root) / RESOLUTIONS_RELPATH


def append_resolution(root: Path | str, resolution: FlagResolution) -> None:
    """Append one resolution as a single line, written with one ``write()`` under ``flock``."""
    path = resolutions_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(
        resolution.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    fd = open_append_locked(Path(root), path)  # flock held, inode re-checked, no purge journal
    try:
        os.write(fd, (line + "\n").encode("utf-8"))  # one write per line
        os.fsync(fd)
    finally:
        os.close(fd)  # closing releases the lock


def _read_lines(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def read_resolved_ids(root: Path | str) -> set[str]:
    """Return the ``flag_id`` of every resolution line; a missing log is empty."""
    return {r["flag_id"] for r in _read_lines(resolutions_path(root))}


def blocks(flag: Mapping[str, Any], resolved: set[str]) -> bool:
    """Return True when ``flag`` is unresolved and attributed to at least one node (R211).

    The kind is deliberately ignored: any flag with ``node_refs`` blocks, so the count here and
    the resolving subtraction in ``approve`` share one predicate and cannot drift apart.
    """
    return flag.get("flag_id") not in resolved and bool(flag.get("node_refs"))


def unresolved_flags(root: Path | str, template_id: str, snapshot_nodes: Mapping[str, Any]) -> int:
    """Count unresolved flags of any kind attributed to a template.

    Args:
        root: The instance root.
        template_id: The template to count for.
        snapshot_nodes: Node id to a node (anything with ``template_id``) or to a template id.
            A ref that is not in the mapping attributes to nothing.

    A flag with empty ``node_refs`` is attributed to no template. A flag counts once even when
    several of its refs belong to the template.
    """
    resolved = read_resolved_ids(root)

    def template_of(ref: str) -> str | None:
        node = snapshot_nodes.get(ref)
        return node if isinstance(node, str) or node is None else getattr(node, "template_id", None)

    count = 0
    for flag in _read_lines(flags_path(root)):
        if not blocks(flag, resolved):
            continue
        if any(template_of(ref) == template_id for ref in flag["node_refs"]):
            count += 1
    return count
