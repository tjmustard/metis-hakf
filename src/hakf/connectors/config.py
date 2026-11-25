"""``config/connectors.yaml``: roots, validated by Pydantic (R15)."""

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

DEFAULT_INCLUDE = ["**/*.md", "**/*.txt", "**/*.vtt"]
DEFAULT_SCOPES = ["instance"]


class RootConfig(BaseModel):
    """One watched root. ``source_type`` and ``acl_scopes`` come only from here (R14)."""

    model_config = ConfigDict(extra="forbid")

    path: str
    source_type: str
    acl_scopes: list[str] = Field(default_factory=lambda: list(DEFAULT_SCOPES))
    include: list[str] = Field(default_factory=lambda: list(DEFAULT_INCLUDE))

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
