"""Deterministic node synthesis (R2): the ``NodeSynthesizer`` protocol and its template-fill form.

The synthesizer never paraphrases. It copies claim text, labelled source lines and fields of the
matched node into a candidate ``Node``. When a required field cannot be filled that way it raises
``SynthesisIncomplete`` and the caller routes ``ESCALATE_TO_HUMAN``.
"""

import hashlib
import re
from collections.abc import Mapping, Sequence
from pathlib import PurePosixPath
from typing import Any, Protocol, runtime_checkable

from hakf.core.clock import Clock
from hakf.core.ids import NODE_ID_RE, version_ref
from hakf.core.models import (
    Node,
    Provenance,
    SelfCrossRelation,
    SourceEnvelope,
)
from hakf.core.templates import Template, TemplateRegistry
from hakf.curate.claims import Claim, decompose
from hakf.curate.retrieval import tokenize
from hakf.curate.triage import Route, RouteLabel
from hakf.errors import HakfError

CONTEXT_SECTION = "Context Projection"
KINETIC_SECTION = "Kinetic Projection"
DEFAULT_DOMAIN = "general"
DEFAULT_DECAY = "medium"
DEFAULT_SCOPE = "instance"
SUMMARY_MAX = 300
NEW_NODE_TIER = 1
RELATION_DEFAULT = "governs_execution"

#: Node family for a new node, by template id. A matched node's own family always wins.
FAMILY_BY_TEMPLATE = {
    "tpl:domain_concept:v1": "term",
    "tpl:kinetic_sop:v1": "sop",
    "tpl:decision_record:v1": "evidence",
}
FALLBACK_FAMILY = "term"

_OWNER_RE = re.compile(r"^\s*(?:[-*+]\s+)?Owner:\s*(?P<v>\S.*?)\s*$", re.IGNORECASE | re.MULTILINE)
_AUTH_RE = re.compile(
    r"^\s*(?:[-*+]\s+)?Decision authority:\s*(?P<v>\S.*?)\s*$", re.IGNORECASE | re.MULTILINE
)
_LABELLED_RE = re.compile(r"^\s*(?:[-*+]\s+)?(?:Owner|Decision authority):", re.IGNORECASE)
_SLUG_RE = re.compile(r"[^a-z0-9]+")

ClaimRoute = tuple[Claim, Route]


class SynthesisIncomplete(HakfError):
    """Raised when a candidate cannot be built from the claims, source lines and matched node."""


class ScopeConflict(SynthesisIncomplete):
    """Raised when the sources of a node carry different non-public scope sets (R5(d))."""


@runtime_checkable
class NodeSynthesizer(Protocol):
    """Turns routed claims into a candidate node version."""

    def synthesize(
        self,
        claims: Sequence[ClaimRoute],
        matched: Node | None,
        template: Template,
        source: SourceEnvelope,
        chunk_meta: Mapping[str, Any],
        clock: Clock,
    ) -> Node:
        """Build the candidate; raise ``SynthesisIncomplete`` when it cannot be filled."""
        ...


def derive_scopes(matched: Node | None, source: SourceEnvelope) -> list[str]:
    """Return the scopes of the most restrictive source (R5(d)).

    A non-public scope set beats ``public``. When the matched node and the incoming source carry
    *different* non-public sets the result is a conflict.

    Raises:
        ScopeConflict: for two different non-public scope sets.
    """
    sets = [frozenset(source.acl_scopes or [DEFAULT_SCOPE])]
    if matched is not None:
        sets.append(frozenset(matched.acl_scopes))
    restricted = {s for s in sets if s != frozenset({"public"})}
    if not restricted:
        return ["public"]
    if len(restricted) > 1:
        shown = sorted(sorted(s) for s in restricted)
        raise ScopeConflict(f"sources carry different non-public scopes: {shown}")
    return sorted(next(iter(restricted)))


def narrow_scopes(scopes: Sequence[str], limit: Sequence[str]) -> list[str] | None:
    """Intersect ``scopes`` with ``limit``, treating ``public`` as visible to every scope.

    Returns:
        The narrowed sorted scopes, or ``None`` when the intersection is empty.
    """
    a, b = frozenset(scopes), frozenset(limit)
    public = frozenset({"public"})
    out = b if a == public else a if b == public else a & b
    return sorted(out) if out else None


def _slug(text: str) -> str:
    return _SLUG_RE.sub("-", text.lower()).strip("-")


def _title(source: SourceEnvelope, meta: Mapping[str, Any], matched: Node | None) -> str:
    if matched is not None:
        return matched.title
    path = str(meta.get("section_path") or "")
    first = next((seg.strip() for seg in path.split(">") if seg.strip()), "")
    return first or PurePosixPath(source.path).stem


def _labelled(text: str, pattern: re.Pattern[str]) -> str | None:
    m = pattern.search(text)
    return m.group("v") if m else None


def _overlap(a: str, b: str) -> int:
    return len(set(tokenize(a)) & set(tokenize(b)))


def _sentences(body: str) -> list[str]:
    return [c.text for c in decompose(body)]


def _quote(claim: str, source: SourceEnvelope, meta: Mapping[str, Any]) -> str | None:
    """Return a verbatim quote from the source for ``claim``, or ``None``."""
    if claim in source.text:
        return claim
    lines = [ln.strip() for ln in str(meta.get("text", source.text)).splitlines() if ln.strip()]
    lines = [ln for ln in lines if ln in source.text]
    return max(lines, key=lambda ln: _overlap(ln, claim), default=None)


class TemplateFillSynthesizer:
    """The deterministic field-map synthesizer (mission §5.4)."""

    def __init__(self, registry: TemplateRegistry) -> None:
        """Hold the registry used to validate every candidate."""
        self.registry = registry

    # -- public ---------------------------------------------------------------------------

    def synthesize(
        self,
        claims: Sequence[ClaimRoute],
        matched: Node | None,
        template: Template,
        source: SourceEnvelope,
        chunk_meta: Mapping[str, Any],
        clock: Clock,
    ) -> Node:
        """Build the candidate version of ``matched`` (N+1) or a new version-1 node.

        Args:
            claims: ``(claim, route)`` pairs, all for this one node.
            matched: The node version the claims were routed against, or ``None``.
            template: The template the candidate must satisfy.
            source: The source the claims came from.
            chunk_meta: The work item payload (``section_path``, ``text``, ``domain`` ...).
            clock: Supplies ``valid_from`` and ``updated_at``.

        Raises:
            SynthesisIncomplete: when a field cannot be filled or the result fails validation.
            ScopeConflict: when the sources carry different non-public scopes.
        """
        if not claims:
            raise SynthesisIncomplete("no claims to synthesize")
        now = clock.now()
        scopes = derive_scopes(matched, source)
        dims = list(matched.dimensions) if matched else list(template.required_dimensions)
        sections = dict(matched.sections) if matched else {}
        context = (
            matched.context_projection.model_dump()
            if matched and matched.context_projection
            else None
        )
        supersedes_version, supersedes_dim = None, None
        contradiction = [c for c, r in claims if r.label == RouteLabel.CONTRADICTION]
        if matched is not None and contradiction:
            supersedes_version = matched.version
        plain: list[str] = []
        for claim, route in claims:
            if _LABELLED_RE.match(claim.text):
                continue
            if matched is not None and route.label == RouteLabel.CONTRADICTION:
                dim = self._replace(sections, context, claim.text, route.section)
                supersedes_dim = supersedes_dim or dim
            elif matched is not None:
                self._append(sections, claim.text, route.section)
            else:
                plain.append(claim.text)
        if matched is None and "context" in dims:
            if not plain:
                raise SynthesisIncomplete("no claim text for the context projection")
            sections[CONTEXT_SECTION] = "\n".join(plain)
            context = {"summary": plain[0][:SUMMARY_MAX]}
        kinetic = self._kinetic(matched, source, dims, sections)
        node_id, title = self._identity(matched, source, chunk_meta)
        quote_text = next((c.text for c, _ in claims if not _LABELLED_RE.match(c.text)), None)
        quote = _quote(quote_text, source, chunk_meta) if quote_text else None
        if quote is None:
            raise SynthesisIncomplete("no verbatim quote in the source grounds the claims")
        provenance = list(matched.provenance) if matched else []
        provenance.append(self._provenance(source, chunk_meta, quote))
        data: dict[str, Any] = {
            "id": node_id,
            "title": title,
            "tier": matched.tier if matched else NEW_NODE_TIER,
            "node_family": matched.node_family
            if matched
            else FAMILY_BY_TEMPLATE.get(template.template_id, FALLBACK_FAMILY),
            "dimensions": dims,
            "template_id": matched.template_id if matched else template.template_id,
            "acl_scopes": scopes,
            "decay_rate": matched.decay_rate if matched else DEFAULT_DECAY,
            "trust_state": "HITL",  # stamped by the curator from the ledger (R13)
            "valid_from": now,
            "context_projection": context,
            "kinetic_projection": kinetic,
            "self_cross_relations": self._relations(matched, dims),
            "provenance": [p.model_dump() for p in provenance],
            "version": (matched.version + 1) if matched else 1,
            "supersedes_version": supersedes_version,
            "supersedes_dimension": supersedes_dim or ("context" if supersedes_version else None),
            "updated_at": now,
            "sections": sections,
        }
        try:
            node = Node.model_validate(data)
        except ValueError as exc:
            raise SynthesisIncomplete(f"candidate is not a valid node: {exc}") from exc
        result = self.registry.validate(node)
        if not result.ok:
            raise SynthesisIncomplete(
                f"{version_ref(node.id, node.version)} fails {template.template_id}: "
                f"fields={result.missing_fields} sections={result.missing_sections} "
                f"enums={result.enum_errors} dimensions={result.dimension_errors}"
            )
        return node

    # -- helpers --------------------------------------------------------------------------

    @staticmethod
    def _identity(
        matched: Node | None, source: SourceEnvelope, meta: Mapping[str, Any]
    ) -> tuple[str, str]:
        if matched is not None:
            return matched.id, matched.title
        title = _title(source, meta, None)
        domain = _slug(str(meta.get("domain") or DEFAULT_DOMAIN))
        slug = _slug(title)
        node_id = f"node:{domain}:{slug}"
        if not domain or not slug or NODE_ID_RE.fullmatch(node_id) is None:
            raise SynthesisIncomplete(f"cannot derive a node id from title {title!r}")
        return node_id, title

    @staticmethod
    def _provenance(source: SourceEnvelope, meta: Mapping[str, Any], quote: str) -> Provenance:
        return Provenance(
            source_id=source.source_id,
            source_type=source.source_type,
            source_hash=source.sha256,
            section_path=str(meta.get("section_path") or ""),
            quote_snippet=quote,
            snippet_hash="sha256:" + hashlib.sha256(quote.encode("utf-8")).hexdigest(),
        )

    @staticmethod
    def _relations(matched: Node | None, dims: Sequence[str]) -> list[SelfCrossRelation]:
        if matched is not None and matched.self_cross_relations:
            return list(matched.self_cross_relations)
        if "context" in dims and "kinetic" in dims:
            return [
                SelfCrossRelation(
                    relation=RELATION_DEFAULT, from_dimension="context", to_dimension="kinetic"
                )
            ]
        return []

    @staticmethod
    def _kinetic(
        matched: Node | None,
        source: SourceEnvelope,
        dims: Sequence[str],
        sections: dict[str, str],
    ) -> dict[str, Any] | None:
        if "kinetic" not in dims:
            return None
        prior = (
            matched.kinetic_projection.model_dump()
            if matched and matched.kinetic_projection
            else {}
        )
        owner = _labelled(source.text, _OWNER_RE) or prior.get("owner_role")
        authority = _labelled(source.text, _AUTH_RE) or prior.get("decision_authority")
        missing = [
            n for n, v in (("owner_role", owner), ("decision_authority", authority)) if not v
        ]
        if missing:
            raise SynthesisIncomplete(
                f"kinetic projection needs {missing}: no labelled line or match"
            )
        body = sections.get(KINETIC_SECTION, "")  # already edited by _replace / _append
        if not body.strip():
            sections[KINETIC_SECTION] = f"Owner: {owner}\nDecision authority: {authority}"
        else:
            # Keep the body; only the Owner and Decision authority lines may change.
            before = matched.sections.get(KINETIC_SECTION, "") if matched else ""
            lines = body.split("\n")
            added: list[str] = []
            for label, pattern, key, value in (
                ("Owner", _OWNER_RE, "owner_role", owner),
                ("Decision authority", _AUTH_RE, "decision_authority", authority),
            ):
                # Match line by line: over a whole body an empty label takes the next line.
                found = next(
                    ((i, m) for i, ln in enumerate(lines) if (m := pattern.match(ln))), None
                )
                if found:  # update the first matching line, keeping its prefix and position
                    i, m = found
                    lines[i] = m.string[: m.start("v")] + value + m.string[m.end("v") :]
                    continue
                restore = any(pattern.match(ln) for ln in before.split("\n"))
                stated = _labelled(source.text, pattern)
                if restore or (stated and stated != prior.get(key)):
                    added.append(f"{label}: {value}")
            body = "\n".join(lines)
            if added:
                body = "\n".join([body.rstrip(), *added])
            sections[KINETIC_SECTION] = body
        return {**prior, "owner_role": owner, "decision_authority": authority}

    @staticmethod
    def _append(sections: dict[str, str], text: str, section: str | None) -> None:
        name = section if section in sections else CONTEXT_SECTION
        body = sections.get(name, "").rstrip()
        sections[name] = f"{body}\n\n{text}" if body else text

    @staticmethod
    def _replace(
        sections: dict[str, str],
        context: dict[str, Any] | None,
        text: str,
        section: str | None,
    ) -> str:
        """Swap the contradicted sentence for ``text``; return the dimension it was in."""
        name = section if section in sections else CONTEXT_SECTION
        body = sections.get(name, "")
        summary = context.get("summary", "") if context else ""
        pool = _sentences(body) or ([summary] if summary else [])
        target = max(pool, key=lambda s: _overlap(s, text), default=None)
        if target is not None and _overlap(target, text) > 0 and target in body:
            sections[name] = body.replace(target, text, 1)
        else:
            sections[name] = f"{body.rstrip()}\n\n{text}" if body.strip() else text
        if context is not None and target is not None and target == summary:
            context["summary"] = text[:SUMMARY_MAX]
        return "kinetic" if name == KINETIC_SECTION else "context"
