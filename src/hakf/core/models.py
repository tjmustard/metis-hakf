"""Pydantic v2 models for nodes, edges, flags, judge output, packets and bundles.

Canon-enum membership (families, dimensions, scopes, decay rates, trust states, source types)
is deliberately not checked here: those fields are ``str`` and the TemplateRegistry validates
them against the loaded constitution.
"""

import json
from typing import Any, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

from hakf.core.ids import EDGE_ID_RE, NODE_ID_RE, parse_version_ref

MAX_FLAG_LINE_BYTES = 16384


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Provenance(_Strict):
    """Where a claim came from."""

    source_id: str
    source_type: str
    source_hash: str
    section_path: str
    quote_snippet: str
    snippet_hash: str
    verified_by: str | None = None
    verified_at: AwareDatetime | None = None


class SelfCrossRelation(_Strict):
    """A relation between a node's own two dimensions."""

    relation: str
    from_dimension: str
    to_dimension: str


class ContextProjection(BaseModel):
    """The context dimension of a node. Extra fields are allowed."""

    model_config = ConfigDict(extra="allow")

    summary: str
    canonical_terms: list[str] = Field(default_factory=list)
    data_sources: list[dict[str, Any]] = Field(default_factory=list)


class KineticProjection(BaseModel):
    """The kinetic dimension of a node. Extra fields are allowed."""

    model_config = ConfigDict(extra="allow")

    owner_role: str
    decision_authority: str
    triggers: list[str] = Field(default_factory=list)
    steps_ref: str | None = None


class Node(_Strict):
    """A dual-projection knowledge node (seed 4.1 plus version fields)."""

    id: str
    title: str
    tier: int
    node_family: str
    dimensions: list[str]
    template_id: str
    acl_scopes: list[str]
    decay_rate: str
    trust_state: str
    valid_from: AwareDatetime
    valid_to: AwareDatetime | None = None
    self_cross_relations: list[SelfCrossRelation] = Field(default_factory=list)
    context_projection: ContextProjection | None = None
    kinetic_projection: KineticProjection | None = None
    provenance: list[Provenance] = Field(default_factory=list)
    version: int = Field(ge=1)
    supersedes_version: int | None = None
    supersedes_dimension: Literal["context", "kinetic"] | None = None
    updated_at: AwareDatetime
    sections: dict[str, str] = Field(default_factory=dict)

    @field_validator("id")
    @classmethod
    def _id_matches_grammar(cls, v: str) -> str:
        if NODE_ID_RE.fullmatch(v) is None:
            raise ValueError(f"invalid node id: {v!r}")
        return v

    @model_validator(mode="after")
    def _ordering_rules(self) -> "Node":
        if self.supersedes_version is not None:
            if self.supersedes_version < 1 or self.supersedes_version >= self.version:
                raise ValueError("supersedes_version must be >= 1 and < version")
        if (self.supersedes_version is None) != (self.supersedes_dimension is None):
            raise ValueError("supersedes_dimension is set iff supersedes_version is set")
        if self.valid_to is not None and self.valid_to < self.valid_from:
            raise ValueError("valid_to must be >= valid_from")
        return self


class Endpoint(_Strict):
    """One end of a hyperedge."""

    node_id: str
    dimension: str
    role: str

    @field_validator("node_id")
    @classmethod
    def _node_id_matches_grammar(cls, v: str) -> str:
        if NODE_ID_RE.fullmatch(v) is None:
            raise ValueError(f"invalid node id: {v!r}")
        return v


JudgeVerdictName = Literal["CONFIDENT_ACCEPT", "ESCALATE_TO_HUMAN", "REJECT"]


class JudgeInvariants(_Strict):
    """The four hard binary invariants."""

    canon_compliant: bool
    provenance_grounded: bool
    no_contradiction: bool
    template_complete: bool


class JudgeVerdict(_Strict):
    """One judge's tri-state verdict with its cost."""

    judge_id: str
    model: str
    verdict: JudgeVerdictName
    invariants: JudgeInvariants
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    cost_usd: float = Field(ge=0)
    latency_ms: int = Field(ge=0)


class JudgeError(_Strict):
    """A judge failure; consumers fail closed."""

    judge_id: str
    model: str
    kind: Literal["timeout", "parse_failure", "refusal", "other"]
    detail: str


class Hyperedge(_Strict):
    """A typed edge over two or more distinct nodes."""

    id: str
    relation: str
    projection_scope: str
    acl_scopes: list[str]
    endpoints: list[Endpoint]
    judge_verdicts: list[JudgeVerdict] = Field(default_factory=list)
    provenance: list[Provenance] = Field(default_factory=list)

    @field_validator("id")
    @classmethod
    def _id_matches_grammar(cls, v: str) -> str:
        if EDGE_ID_RE.fullmatch(v) is None:
            raise ValueError(f"invalid edge id: {v!r}")
        return v

    @model_validator(mode="after")
    def _distinct_endpoints(self) -> "Hyperedge":
        if len(self.endpoints) < 2:
            raise ValueError("a hyperedge needs at least 2 endpoints")
        ids = [e.node_id for e in self.endpoints]
        if len(set(ids)) != len(ids):
            raise ValueError("hyperedge endpoints must have distinct node_ids")
        return self


class SourceEnvelope(_Strict):
    """A fetched source document with its hash and scopes."""

    source_id: str
    source_type: str
    acl_scopes: list[str]
    path: str
    text: str
    sha256: str
    fetched_at: AwareDatetime
    domain: str | None = None


class GapFlag(_Strict):
    """One line of ``queue/flags/flags.jsonl``."""

    flag_id: str
    ts: AwareDatetime
    kind: Literal[
        "gap",
        "patch",
        "contradiction_rejected",
        "ratification_missing",
        "secret_quarantined",
        "source_tombstoned",
        "suspicious_mass_deletion",
        "purge_affected_template",
    ]
    effective_scopes: list[str]
    intent: str
    node_refs: list[str] = Field(default_factory=list)
    detail: str
    graph_revision: str

    def to_json_line(self) -> str:
        """Serialize as one canonical JSON line (no trailing newline)."""
        return json.dumps(
            self.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )

    @model_validator(mode="after")
    def _line_fits(self) -> "GapFlag":
        size = len(self.to_json_line().encode("utf-8"))
        if size > MAX_FLAG_LINE_BYTES:
            raise ValueError(f"flag line is {size} bytes; the limit is {MAX_FLAG_LINE_BYTES}")
        return self


class FlagResolution(_Strict):
    """One line of ``queue/flags/resolutions.jsonl`` (R1)."""

    flag_id: str
    resolution: Literal["resolved", "dismissed"]
    bundle_id: str | None = None
    actor: str
    ts: AwareDatetime


class Citation(_Strict):
    """Where a packet item is grounded."""

    node_id: str
    version: int = Field(ge=1)
    source_id: str
    section_path: str


class PacketItem(_Strict):
    """One rule, fact or step in a context packet."""

    kind: Literal["canon_rule", "context_fact", "kinetic_step"]
    text: str
    node_id: str
    version: int = Field(ge=1)
    source_type: str
    trust_state: str
    hitl_warning: bool
    citations: list[Citation] = Field(default_factory=list)


class ContextPacket(_Strict):
    """The result of an active-retrieval call."""

    schema_version: int
    revision: str
    etag: str
    effective_scopes: list[str]
    items: list[PacketItem] = Field(default_factory=list)
    truncated: bool = False
    omitted_count: int = Field(default=0, ge=0)


class PacketError(_Strict):
    """A packet request that cannot be served."""

    error: str
    min_budget: int = Field(ge=0)


class BundleManifest(_Strict):
    """``bundle.json`` of a staged bundle."""

    bundle_id: str
    base_revision: str | None = None
    created_at: AwareDatetime
    actor: str
    nodes: list[str]
    resolves_flags: list[str] = Field(default_factory=list)
    verdicts: dict[str, Any] = Field(default_factory=dict)
    route: str

    @field_validator("nodes")
    @classmethod
    def _nodes_are_version_refs(cls, v: list[str]) -> list[str]:
        for ref in v:
            parse_version_ref(ref)
        return v
