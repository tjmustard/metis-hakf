"""Bundle manifest and the human-readable ``bundle.diff.md`` written into the staging dir."""

import difflib
import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from hakf.core.ids import version_ref
from hakf.core.models import Node
from hakf.core.nodefile import dump_node
from hakf.core.paths import resolve_inside

DIFF_NAME = "bundle.diff.md"


@dataclass(frozen=True)
class DiffEntry:
    """One staged version, its parent (if any) and its judge outcome."""

    node: Node
    parent: Node | None
    verdict: str = ""


def build_manifest(
    *,
    base_revision: int | str,
    actor: str,
    resolves_flags: Sequence[str],
    verdicts: Mapping[str, Any],
    route: str,
) -> dict[str, Any]:
    """Return the manifest fields the curator supplies; the store sets id, time and node refs."""
    return {
        "base_revision": str(base_revision),
        "actor": actor,
        "resolves_flags": sorted(resolves_flags),
        "verdicts": dict(verdicts),
        "route": route,
    }


def _unified(entry: DiffEntry) -> str:
    ref = version_ref(entry.node.id, entry.node.version)
    old = dump_node(entry.parent) if entry.parent is not None else ""
    old_name = version_ref(entry.parent.id, entry.parent.version) if entry.parent else "/dev/null"
    lines = difflib.unified_diff(
        old.splitlines(keepends=True),
        dump_node(entry.node).splitlines(keepends=True),
        fromfile=old_name,
        tofile=ref,
    )
    return "".join(lines)


def render_diff(
    bundle_id: str,
    entries: Sequence[DiffEntry],
    escalations: Sequence[Mapping[str, Any]] = (),
) -> str:
    """Render the review document: one unified diff per version against its parent."""
    out = [f"# Bundle {bundle_id}\n"]
    for entry in entries:
        node = entry.node
        ref = version_ref(node.id, node.version)
        kind = (
            f"supersedes {version_ref(node.id, node.supersedes_version)} "
            f"({node.supersedes_dimension})"
            if node.supersedes_version is not None
            else "extends the parent"
            if entry.parent is not None
            else "new node"
        )
        out.append(f"\n## {ref} ({kind}; template {node.template_id}; {entry.verdict})\n")
        out.append("\n```diff\n" + _unified(entry) + "```\n")
    if escalations:
        out.append("\n## Pending escalations\n\n")
        out += [
            f"- {e.get('reason', '?')}: {e.get('ref') or e.get('target') or '-'}"
            f" ({e.get('template_id', '-')})\n"
            for e in escalations
        ]
    return "".join(out)


def write_diff(root: Path | str, bundle_id: str, text: str) -> Path:
    """Write ``bundle.diff.md`` into ``graph/.staging/<bundle_id>/`` (atomic, fsynced)."""
    staging = Path(root) / "graph" / ".staging"
    path = resolve_inside(staging, bundle_id, DIFF_NAME)
    tmp = path.with_name(f".{DIFF_NAME}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    try:
        os.write(fd, text.encode("utf-8"))
        os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(tmp, path)
    return path
