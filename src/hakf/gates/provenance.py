"""The provenance gate: every claim must be grounded in a verbatim, hash-checked source quote."""

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass, field

from hakf.core.models import Node, SourceEnvelope
from hakf.core.templates import TemplateRegistry


@dataclass(frozen=True)
class ProvenanceResult:
    """The outcome of the provenance gate."""

    ok: bool
    problems: list[str] = field(default_factory=list)


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _bare(digest: str) -> str:
    return digest.removeprefix("sha256:")


def check(
    node: Node,
    sources: Mapping[str, SourceEnvelope | str],
    registry: TemplateRegistry,
) -> ProvenanceResult:
    """Check a node's provenance entries.

    Args:
        node: The candidate node.
        sources: Source text by ``source_id``, as a ``SourceEnvelope`` or a plain string. A
            source that is absent is not checked against its text.
        registry: Supplies the template's ``min_provenance_refs``.

    Returns:
        ``ProvenanceResult(ok, problems)``; ``ok`` is True only when ``problems`` is empty.
    """
    problems: list[str] = []
    template = registry.templates.get(node.template_id)
    if template is None:
        problems.append(f"template {node.template_id!r} is not registered")
    elif len(node.provenance) < template.min_provenance_refs:
        problems.append(
            f"{len(node.provenance)} provenance refs; the template needs "
            f"{template.min_provenance_refs}"
        )
    if node.valid_to is not None and node.valid_to < node.valid_from:
        problems.append("valid_from is after valid_to")
    for i, prov in enumerate(node.provenance):
        where = f"provenance[{i}] ({prov.source_id})"
        if not prov.quote_snippet.strip():
            problems.append(f"{where}: empty quote_snippet")
            continue
        if prov.snippet_hash != "sha256:" + _sha(prov.quote_snippet):
            problems.append(f"{where}: snippet_hash does not match quote_snippet")
        source = sources.get(prov.source_id)
        if source is None:
            continue
        text = source.text if isinstance(source, SourceEnvelope) else source
        expected = source.sha256 if isinstance(source, SourceEnvelope) else _sha(text)
        if prov.quote_snippet not in text:
            problems.append(f"{where}: quote_snippet is not in the source text")
        if _bare(prov.source_hash) != _bare(expected):
            problems.append(f"{where}: source_hash does not match the source")
    return ProvenanceResult(not problems, problems)
