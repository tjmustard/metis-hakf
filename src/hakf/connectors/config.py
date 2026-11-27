"""``config/connectors.yaml``: roots, validated by Pydantic (R15)."""

import re
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

DEFAULT_INCLUDE = ["**/*.md", "**/*.txt", "**/*.vtt", "**/*.srt"]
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


#: An owner or repository name goes into a URL path, so it is a conservative slug.
_REPO_PART_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
_ENV_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")


class GithubRepoConfig(BaseModel):
    """One GitHub repository. ``acl_scopes`` has no default: a live entry fails closed (US-309)."""

    model_config = ConfigDict(extra="forbid")

    owner: str
    repo: str
    path: str | None = None  # a local clone: enables ``github_git``
    acl_scopes: list[str] = Field(min_length=1)
    domain: str | None = None
    include: list[str] = Field(default_factory=list)  # globs whose diffs are ingested; none
    rescan_days: int = Field(default=30, ge=1, le=3650)

    @field_validator("owner", "repo")
    @classmethod
    def _slug(cls, value: str) -> str:
        if _REPO_PART_RE.fullmatch(value) is None or value in {".", ".."}:
            raise ValueError("owner and repo must be plain names")
        return value

    @field_validator("domain")
    @classmethod
    def _domain_slug(cls, value: str | None) -> str | None:
        return validate_domain(value)

    @field_validator("acl_scopes")
    @classmethod
    def _scopes_not_blank(cls, value: list[str]) -> list[str]:
        if any(not scope.strip() for scope in value):
            raise ValueError("acl_scopes must not hold a blank scope")
        return value


class GithubConfig(BaseModel):
    """The ``github:`` section: the token's environment variable name and the repositories."""

    model_config = ConfigDict(extra="forbid")

    token_env: str
    repos: list[GithubRepoConfig] = Field(default_factory=list)

    @field_validator("token_env")
    @classmethod
    def _env_name(cls, value: str) -> str:
        if _ENV_NAME_RE.fullmatch(value) is None:
            raise ValueError("token_env must be an environment variable name")
        return value


#: A Slack team or channel id: upper-case letters and digits, as Slack issues them.
_SLACK_ID_RE = re.compile(r"^[A-Za-z0-9]{1,32}$")


class SlackChannelConfig(BaseModel):
    """One Slack channel. ``acl_scopes`` has no default: a live entry fails closed (US-309)."""

    model_config = ConfigDict(extra="forbid")

    id: str
    acl_scopes: list[str] = Field(min_length=1)
    domain: str | None = None

    @field_validator("id")
    @classmethod
    def _channel_id(cls, value: str) -> str:
        if _SLACK_ID_RE.fullmatch(value) is None:
            raise ValueError("a channel id is letters and digits only")
        return value

    @field_validator("domain")
    @classmethod
    def _domain_slug(cls, value: str | None) -> str | None:
        return validate_domain(value)

    @field_validator("acl_scopes")
    @classmethod
    def _scopes_not_blank(cls, value: list[str]) -> list[str]:
        if any(not scope.strip() for scope in value):
            raise ValueError("acl_scopes must not hold a blank scope")
        return value


class SlackConfig(BaseModel):
    """The ``slack:`` section (D-309). Both tokens are named here and read from the environment."""

    model_config = ConfigDict(extra="forbid")

    team_id: str
    token_env: str
    app_token_env: str
    lag_window_hours: int = Field(default=72, ge=1, le=24 * 365)
    max_inferred_deletions: int = Field(default=5, ge=0, le=100000)
    channels: list[SlackChannelConfig] = Field(default_factory=list)

    @field_validator("team_id")
    @classmethod
    def _team_id(cls, value: str) -> str:
        if _SLACK_ID_RE.fullmatch(value) is None:
            raise ValueError("team_id is letters and digits only")
        return value

    @field_validator("token_env", "app_token_env")
    @classmethod
    def _env_name(cls, value: str) -> str:
        if _ENV_NAME_RE.fullmatch(value) is None:
            raise ValueError("a token setting must be an environment variable name")
        return value

    @field_validator("channels")
    @classmethod
    def _unique_channels(cls, value: list[SlackChannelConfig]) -> list[SlackChannelConfig]:
        ids = [c.id for c in value]
        if len(ids) != len(set(ids)):
            raise ValueError("a channel is listed twice")
        return value


class ConnectorsConfig(BaseModel):
    """The whole file."""

    model_config = ConfigDict(extra="forbid")

    roots: list[RootConfig] = Field(default_factory=list)
    github: GithubConfig | None = None
    slack: SlackConfig | None = None


def load_connectors_config(instance_root: Path | str) -> ConnectorsConfig:
    """Read ``<instance_root>/config/connectors.yaml``; a missing file means no roots."""
    path = Path(instance_root) / "config" / "connectors.yaml"
    if not path.exists():
        return ConnectorsConfig()
    return ConnectorsConfig.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")) or {})
