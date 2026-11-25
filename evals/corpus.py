"""Publish the ``chem-cat-opt-v1`` gold graph through the store API (US-311, R31-02).

The gold files carry root-relative source ids (``local_fs:<path under the instance root>``), so
the checked-in files hold no machine path. :func:`publish_gold` rewrites each id to the absolute
id the local-file connector gives the same file, then stages and promotes one bundle exactly as
``tests/contract/store_contract.py`` does. Run it on a copy of the instance, never on the
checked-in directory.
"""

from collections.abc import Sequence
from pathlib import Path, PurePosixPath, PureWindowsPath

import yaml

from hakf.core.clock import Clock
from hakf.core.models import Hyperedge, Node, Provenance
from hakf.core.nodefile import load_node
from hakf.store.git_markdown import GitMarkdownStore

#: Sources that arrive after the seed: a gap-closing paper-fact file (G2), a decision record and a
#: transcript (G4). Paths are relative to the instance root. No gold node or edge cites them.
LATER_SOURCES: tuple[str, ...] = (
    "sources/papers/dalmau-descriptor-limits.md",
    "sources/decisions/relax-descriptor-review.md",
    "sources/transcripts/2026-11-20-screening-sync.vtt",
)

_PREFIX = "local_fs:"
ACTOR = "agent:evals-corpus"
ROUTE = "gold"


class GoldSourceError(ValueError):
    """A gold provenance id is absolute, outside the instance root, or names no file."""


def _resolve_source(root: Path, source_id: str) -> str:
    """Return the absolute ``local_fs:`` id for a root-relative gold source id."""
    if not source_id.startswith(_PREFIX):
        raise GoldSourceError(f"gold source id must start with {_PREFIX!r}: {source_id!r}")
    rel = source_id[len(_PREFIX) :]
    if (
        not rel
        or "\\" in rel
        or PurePosixPath(rel).is_absolute()
        or PureWindowsPath(rel).is_absolute()
        or PureWindowsPath(rel).drive
        or ".." in PurePosixPath(rel).parts
    ):
        raise GoldSourceError(f"gold source path must be relative and inside the root: {rel!r}")
    resolved = (root / rel).resolve()
    if not resolved.is_relative_to(root.resolve()) or not resolved.is_file():
        raise GoldSourceError(f"gold source is not a file under the root: {rel!r}")
    return f"{_PREFIX}{resolved}"


def _rewrite(root: Path, provenance: Sequence[Provenance]) -> list[Provenance]:
    return [
        p.model_copy(update={"source_id": _resolve_source(root, p.source_id)}) for p in provenance
    ]


def load_gold(root: Path | str) -> tuple[list[Node], list[Hyperedge]]:
    """Load ``gold/nodes/*.md`` and ``gold/edges/*.yaml`` as written, source ids still relative."""
    base = Path(root) / "gold"
    nodes = [load_node(p) for p in sorted((base / "nodes").glob("*.md"))]
    edges = [
        Hyperedge.model_validate(yaml.safe_load(p.read_text(encoding="utf-8")))
        for p in sorted((base / "edges").glob("*.yaml"))
    ]
    return nodes, edges


def publish_gold(
    root: Path | str, *, store: GitMarkdownStore | None = None, clock: Clock | None = None
) -> int:
    """Stage the gold graph as one bundle and promote it; return the new revision.

    Args:
        root: Instance root that holds ``gold/``, ``sources/`` and ``graph/``.
        store: The store to publish through; defaults to ``GitMarkdownStore(root, clock)``.
        clock: Clock for a store this function opens (ignored when ``store`` is given).

    Returns:
        The revision the promotion created (1 on a fresh revision-0 instance).

    Raises:
        GoldSourceError: when a provenance id is absolute, unknown, or outside ``root``.
    """
    root = Path(root)
    nodes, edges = load_gold(root)
    nodes = [n.model_copy(update={"provenance": _rewrite(root, n.provenance)}) for n in nodes]
    edges = [e.model_copy(update={"provenance": _rewrite(root, e.provenance)}) for e in edges]
    store = store or GitMarkdownStore(root, clock)
    manifest = {"base_revision": str(store.current().revision), "actor": ACTOR, "route": ROUTE}
    bundle_id = store.stage_bundle(manifest, nodes, edges, [])
    return store.promote(bundle_id, ledger_update=None)
