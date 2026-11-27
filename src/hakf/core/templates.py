"""TemplateRegistry: validates nodes and edges against the Tier 0 Canon (R32).

The registry loads the constitution and the templates with Pydantic models, then enforces closed
enums, required fields and sections, and the per-dimension projection rule.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, field_validator

from hakf.core.models import Hyperedge, Node
from hakf.errors import HakfError

_PROJECTION_SECTION = {"context": "Context Projection", "kinetic": "Kinetic Projection"}


class CanonLoadError(HakfError):
    """Raised when the constitution or a template is missing or malformed."""


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Immutability(_Model):
    """Who may change the Canon."""

    agent_write_allowed: bool
    amendment_authority: str
    require_signed_provenance: bool


class ClosedEnums(_Model):
    """The closed enumerations of the constitution."""

    node_families: list[str]
    dimensions: list[str]
    hyperedge_scopes: list[str]
    decay_rates: list[str]
    trust_states: list[str]


class Constitution(_Model):
    """``canon/constitution.yaml``."""

    version: str
    tier: int
    immutability: Immutability
    closed_enums: ClosedEnums
    source_authority_precedence: dict[str, int]
    global_invariants: list[str]


class PromotionPolicy(_Model):
    """Per-template HITL to HOTL graduation policy."""

    min_consecutive_passes: int
    require_unanimous_confident_accept: bool
    demote_on_human_edit: bool
    demote_on_contradiction: bool


class Template(_Model):
    """One ``canon/templates/*.yaml`` file."""

    template_id: str
    name: str
    tier: int
    required_dimensions: list[str]
    required_frontmatter_fields: list[str]
    required_markdown_sections: list[str]
    min_provenance_refs: int
    promotion_policy: PromotionPolicy

    @field_validator("min_provenance_refs", mode="before")
    @classmethod
    def _at_least_one_ref(cls, value: Any) -> Any:
        """Require a real int >= 1 (US-216); a bool, string or float is not one."""
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError(f"min_provenance_refs must be an int >= 1, got {value!r}")
        return value


@dataclass(frozen=True)
class ValidationResult:
    """The outcome of validating a node or an edge. ``ok`` is True only when nothing is wrong."""

    ok: bool
    missing_fields: list[str] = field(default_factory=list)
    missing_sections: list[str] = field(default_factory=list)
    enum_errors: list[str] = field(default_factory=list)
    dimension_errors: list[str] = field(default_factory=list)

    @classmethod
    def of(
        cls,
        missing_fields: list[str],
        missing_sections: list[str],
        enum_errors: list[str],
        dimension_errors: list[str],
    ) -> "ValidationResult":
        """Build a result whose ``ok`` is derived from the four problem lists."""
        ok = not (missing_fields or missing_sections or enum_errors or dimension_errors)
        return cls(ok, missing_fields, missing_sections, enum_errors, dimension_errors)


def _empty(value: Any) -> bool:
    """A value is missing when it is None, an empty string or an empty list."""
    return value is None or value == "" or value == []


def _dotted(data: Mapping[str, Any], path: str) -> Any:
    cur: Any = data
    for part in path.split("."):
        if not isinstance(cur, Mapping) or part not in cur:
            return None
        cur = cur[part]
    return cur


def _as_mapping(obj: Any) -> Mapping[str, Any]:
    if isinstance(obj, (Node, Hyperedge)):
        return obj.model_dump(mode="json")
    if isinstance(obj, Mapping):
        return obj
    raise TypeError(f"expected a Node, Hyperedge or mapping, got {type(obj).__name__}")


def _read_yaml(path: Path) -> Any:
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise CanonLoadError(f"cannot read {path}: {exc}") from exc


class TemplateRegistry:
    """The loaded constitution plus its registered templates."""

    def __init__(self, constitution: Constitution, templates: dict[str, Template]) -> None:
        """Hold a constitution and its templates, keyed by ``template_id``."""
        self.constitution = constitution
        self.templates = templates

    @classmethod
    def load(cls, canon_dir: Path | str) -> "TemplateRegistry":
        """Load and validate ``constitution.yaml`` and ``templates/*.yaml`` under ``canon_dir``.

        Raises:
            CanonLoadError: when a file is missing, malformed or fails its model.
        """
        base = Path(canon_dir)
        try:
            constitution = Constitution.model_validate(_read_yaml(base / "constitution.yaml"))
            templates: dict[str, Template] = {}
            for path in sorted((base / "templates").glob("*.yaml")):
                try:
                    tpl = Template.model_validate(_read_yaml(path))
                except ValueError as exc:
                    raise CanonLoadError(f"invalid template {path.name}: {exc}") from exc
                if tpl.template_id in templates:
                    raise CanonLoadError(f"duplicate template_id {tpl.template_id!r}")
                templates[tpl.template_id] = tpl
        except ValueError as exc:  # pydantic.ValidationError is a ValueError
            raise CanonLoadError(f"invalid canon under {base}: {exc}") from exc
        if not templates:
            raise CanonLoadError(f"no templates under {base / 'templates'}")
        return cls(constitution, templates)

    def validate(self, node: Node | Mapping[str, Any]) -> ValidationResult:
        """Validate a node against its registered template and the closed enums."""
        data = _as_mapping(node)
        enums = self.constitution.closed_enums
        missing_fields: list[str] = []
        missing_sections: list[str] = []
        enum_errors: list[str] = []
        dimension_errors: list[str] = []

        def check_enum(name: str, value: Any, allowed: list[str]) -> None:
            if value not in allowed:
                enum_errors.append(f"{name}: {value!r} is not one of {allowed}")

        check_enum("node_family", data.get("node_family"), enums.node_families)
        check_enum("decay_rate", data.get("decay_rate"), enums.decay_rates)
        check_enum("trust_state", data.get("trust_state"), enums.trust_states)
        dims = list(data.get("dimensions") or [])
        for d in dims:
            check_enum("dimensions", d, enums.dimensions)
        for prov in data.get("provenance") or []:
            check_enum(
                "provenance.source_type",
                prov.get("source_type"),
                list(self.constitution.source_authority_precedence),
            )
        for rel in data.get("self_cross_relations") or []:
            check_enum(
                "self_cross_relations.from_dimension", rel.get("from_dimension"), enums.dimensions
            )
            check_enum(
                "self_cross_relations.to_dimension", rel.get("to_dimension"), enums.dimensions
            )

        template = self.templates.get(data.get("template_id"))  # type: ignore[arg-type]
        if template is None:
            if _empty(data.get("template_id")):
                missing_fields.append("template_id")
            enum_errors.append(f"template_id: {data.get('template_id')!r} is not registered")
        else:
            missing_fields = [
                f for f in template.required_frontmatter_fields if _empty(_dotted(data, f))
            ]
            if len(data.get("provenance") or []) < template.min_provenance_refs and (
                "provenance" not in missing_fields
            ):
                missing_fields.append("provenance")
            sections = data.get("sections") or {}
            missing_sections = [
                s
                for s in template.required_markdown_sections
                if _empty(sections.get(s, "").strip())
            ]
            for required in template.required_dimensions:  # R32: declared must cover required
                if required not in dims:
                    dimension_errors.append(f"required dimension {required!r} is not declared")

        sections = data.get("sections") or {}
        for d in dims:  # R32: each declared dimension needs its projection and its section
            if d not in _PROJECTION_SECTION:
                continue
            if _empty(data.get(f"{d}_projection")):
                dimension_errors.append(f"{d}_projection is missing or empty")
            if _empty((sections.get(_PROJECTION_SECTION[d]) or "").strip()):
                dimension_errors.append(f"section {_PROJECTION_SECTION[d]!r} is missing or empty")
        return ValidationResult.of(missing_fields, missing_sections, enum_errors, dimension_errors)

    def validate_edge(
        self, edge: Hyperedge | Mapping[str, Any], authored: bool = True
    ) -> ValidationResult:
        """Validate a hyperedge's scope, authorship rules and endpoint dimensions."""
        data = _as_mapping(edge)
        enums = self.constitution.closed_enums
        enum_errors: list[str] = []
        dimension_errors: list[str] = []
        scope = data.get("projection_scope")
        if scope not in enums.hyperedge_scopes:
            enum_errors.append(
                f"projection_scope: {scope!r} is not one of {enums.hyperedge_scopes}"
            )
        if authored:
            if scope == "self_cross":
                enum_errors.append("an authored edge may not have projection_scope 'self_cross'")
            if data.get("relation") == "supersedes":
                enum_errors.append("an authored edge may not have relation 'supersedes'")
        dims = [e.get("dimension") for e in data.get("endpoints") or []]
        for d in dims:
            if d not in enums.dimensions:
                enum_errors.append(f"endpoint dimension: {d!r} is not one of {enums.dimensions}")
        if scope == "intra_context" and any(d != "context" for d in dims):
            dimension_errors.append(
                "intra_context requires every endpoint dimension to be 'context'"
            )
        elif scope == "intra_kinetic" and any(d != "kinetic" for d in dims):
            dimension_errors.append(
                "intra_kinetic requires every endpoint dimension to be 'kinetic'"
            )
        elif scope == "inter" and not {"context", "kinetic"} <= set(dims):
            dimension_errors.append("inter requires both 'context' and 'kinetic' endpoints")
        return ValidationResult.of([], [], enum_errors, dimension_errors)
