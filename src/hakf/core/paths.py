"""Tier-confined path resolution (R16)."""

from pathlib import Path

from hakf.errors import HakfError


class PathEscape(HakfError):
    """Raised when a resolved path lies outside its base directory."""


def resolve_inside(base: Path | str, *parts: Path | str) -> Path:
    """Join ``parts`` onto ``base``, resolve symlinks, and require the result inside ``base``.

    Raises:
        PathEscape: for ``..``, an absolute part, or a symlink that leaves ``base``.
    """
    root = Path(base).resolve()
    candidate = root.joinpath(*parts).resolve()
    if not candidate.is_relative_to(root):
        raise PathEscape(f"{candidate} is outside {root}")
    return candidate
