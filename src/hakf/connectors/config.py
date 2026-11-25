"""``config/connectors.yaml``: roots, validated by Pydantic (R15)."""

import re
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

DEFAULT_INCLUDE = ["**/*.md", "**/*.txt", "**/*.vtt"]
DEFAULT_SCOPES = ["instance"]
#: A domain becomes the ``node:<domain>:<slug>`` segment, so it is a lowercase slug.
DOMAIN_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")


def validate_domain(value: str | None) -> str | None:
    """Return ``value`` if it is ``None`` or a valid domain slug; else raise ``ValueError``."""
    if value is not None and DOMAIN_RE.fullmatch(value) is None:
        raise ValueError(f"domain must match {DOMAIN_RE.pattern}")
    return value


class RootConfig(BaseModel):
    """One watched root. ``source_type`` and ``acl_scopes`` come only from here (R14)."""

    model_config = ConfigDict(extra="forbid")

    path: str
    source_type: str
    acl_scopes: list[str] = Field(default_factory=lambda: list(DEFAULT_SCOPES))
    include: list[str] = Field(default_factory=lambda: list(DEFAULT_INCLUDE))
    domain: str | None = None

    @field_validator("domain")
    @classmethod
    def _domain_slug(cls, value: str | None) -> str | None:
        return validate_domain(value)

    @field_validator("acl_scopes")
    @classmethod
    def _default_scope(cls, value: list[str]) -> list[str]:
        return value or list(DEFAULT_SCOPES)


class ConnectorsConfig(BaseModel):
    """The whole file."""

    model_config = ConfigDict(extra="forbid")

    roots: list[RootConfig] = Field(default_factory=list)


def load_connectors_config(instance_root: Path | str) -> ConnectorsConfig:
    """Read ``<instance_root>/config/connectors.yaml``; a missing file means no roots."""
    path = Path(instance_root) / "config" / "connectors.yaml"
    if not path.exists():
        return ConnectorsConfig()
    return ConnectorsConfig.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")) or {})
