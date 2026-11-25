"""Closed id grammar, an injective slug and versioned node-file naming (R8, R16)."""

import re

NODE_ID_RE = re.compile(r"^node:[a-z0-9][a-z0-9-]*(:[a-z0-9][a-z0-9-]*)+$")
EDGE_ID_RE = re.compile(r"^edge:[a-z0-9][a-z0-9-]*(:[a-z0-9][a-z0-9-]*)*$")

_VERSION_REF_RE = re.compile(r"^(?P<id>.+)@v(?P<n>[1-9][0-9]*)$")


def is_node_id(value: object) -> bool:
    """Return True when ``value`` is a string that fully matches ``NODE_ID_RE``."""
    return isinstance(value, str) and NODE_ID_RE.fullmatch(value) is not None


def is_edge_id(value: object) -> bool:
    """Return True when ``value`` is a string that fully matches ``EDGE_ID_RE``."""
    return isinstance(value, str) and EDGE_ID_RE.fullmatch(value) is not None


def validate_id(value: str) -> str:
    """Return ``value`` when it is a valid node or edge id, else raise ``ValueError``."""
    if not (is_node_id(value) or is_edge_id(value)):
        raise ValueError(f"invalid id: {value!r}")
    return value


def slug(id_: str) -> str:
    """Return the filesystem slug of an id: ``:`` becomes ``__``.

    Injective because id segments never contain ``_``.
    """
    return validate_id(id_).replace(":", "__")


def unslug(value: str) -> str:
    """Invert ``slug``; raise ``ValueError`` when the result is not a valid id."""
    return validate_id(value.replace("__", ":"))


def domain_of(node_id: str) -> str:
    """Return the first segment after ``node:``."""
    if not is_node_id(node_id):
        raise ValueError(f"invalid node id: {node_id!r}")
    return node_id.split(":")[1]


def _check_version(n: object) -> int:
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise ValueError(f"version must be an int >= 1, got {n!r}")
    return n


def version_ref(id_: str, n: int) -> str:
    """Return ``"<id>@v<n>"``."""
    return f"{validate_id(id_)}@v{_check_version(n)}"


def parse_version_ref(ref: str) -> tuple[str, int]:
    """Split ``"<id>@v<n>"`` into ``(id, n)``; raise ``ValueError`` on anything else."""
    m = _VERSION_REF_RE.fullmatch(ref) if isinstance(ref, str) else None
    if m is None:
        raise ValueError(f"invalid version reference: {ref!r}")
    return validate_id(m.group("id")), int(m.group("n"))


def node_file_name(id_: str, n: int) -> str:
    """Return the versioned node file name ``"<slug>@v<n>.md"``."""
    return f"{slug(id_)}@v{_check_version(n)}.md"
