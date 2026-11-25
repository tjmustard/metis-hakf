"""CanonGuard: human-only Canon writes, ratification records, the Canon hash and drift (R12, R34).

``CanonGuard`` is a policy check on HAKF's own write paths plus detection. It is not a sandbox:
anything with filesystem access can edit ``canon/`` directly, and what stops that from going
unnoticed is ``verify_drift``. "Signed" in v0.1.0 means a record made only through a confirmer, an
injected callable that returns True. There is no environment variable, flag or default actor that
bypasses it.
"""

import fcntl
import hashlib
import json
import os
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from hakf.core.clock import Clock, SystemClock
from hakf.core.paths import resolve_inside
from hakf.core.templates import Constitution, _read_yaml
from hakf.errors import HakfError

Confirmer = Callable[[str], bool]

RATIFICATIONS = "ratifications.jsonl"
PACKAGED_CANON = Path(__file__).resolve().parent.parent / "_data" / "canon"


class CanonViolation(HakfError):
    """Raised when a Canon or ratification write is not authorised."""


class CanonDrift(HakfError):
    """Raised when the Canon on disk differs from the latest ratification record."""


class UnknownSourceType(HakfError):
    """Raised when a source type has no authority in the constitution."""


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path | str) -> str:
    """Return the hex sha256 of a file's bytes."""
    return _sha256_bytes(Path(path).read_bytes())


def canon_sha256(root: Path | str) -> str:
    """Hash the Canon: sha256 over sorted relpath-TAB-file-sha256 lines.

    Covers ``canon/constitution.yaml`` and ``canon/templates/*.yaml`` under ``root``.
    """
    base = Path(root)
    files = [base / "canon" / "constitution.yaml", *(base / "canon" / "templates").glob("*.yaml")]
    lines = sorted(
        f"{p.relative_to(base).as_posix()}\t{sha256_file(p)}\n" for p in files if p.is_file()
    )
    return _sha256_bytes("".join(lines).encode("utf-8"))


def _ledger_path(root: Path | str) -> Path:
    return Path(root) / RATIFICATIONS


def load_ratifications(root: Path | str) -> list[dict[str, Any]]:
    """Return every ratification record, oldest first. A missing file is an empty list."""
    path = _ledger_path(root)
    if not path.exists():
        return []
    records: list[dict[str, Any]] = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise CanonViolation(f"{path} line {n} is not valid JSON") from exc
    return records


def append_ratification(
    root: Path | str,
    *,
    kind: str,
    actor: str,
    path: str,
    sha256: str,
    reason: str,
    clock: Clock | None = None,
) -> dict[str, Any]:
    """Append one record under an exclusive flock and return it. ``kind``: init|canon|source."""
    record = {
        "ts": (clock or SystemClock()).now().isoformat(),
        "kind": kind,
        "actor": actor,
        "path": path,
        "sha256": sha256,
        "canon_sha256": canon_sha256(root),
        "reason": reason,
    }
    line = (json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
    fd = os.open(_ledger_path(root), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        os.write(fd, line)  # one write per line
        os.fsync(fd)
    finally:
        os.close(fd)  # closing releases the lock
    return record


def require_human(actor: str, confirmer: Confirmer | None, summary: str) -> None:
    """Refuse unless ``actor`` is ``human:*`` and ``confirmer(summary)`` returns True."""
    if actor.startswith("agent:"):
        raise CanonViolation(f"agent actors may not write the Canon: {actor!r}")
    if not actor.startswith("human:"):
        raise CanonViolation(f"actor must be 'human:<name>', got {actor!r}")
    if confirmer is None:
        raise CanonViolation("a confirmer is required")
    if confirmer(summary) is not True:
        raise CanonViolation("the confirmer declined")


def write_canon(
    root: Path | str,
    relpath: str,
    content: str | bytes,
    actor: str,
    confirmer: Confirmer | None,
    reason: str,
    clock: Clock | None = None,
) -> dict[str, Any]:
    """Write ``canon/<relpath>`` through a human confirmer and append a ``canon`` record.

    Raises:
        CanonViolation: for an agent or non-human actor, no confirmer, or a declining confirmer.
        PathEscape: when ``relpath`` leaves ``canon/``.
    """
    data = content.encode("utf-8") if isinstance(content, str) else content
    sha = _sha256_bytes(data)
    require_human(actor, confirmer, f"{actor} writes canon/{relpath} (sha256 {sha}): {reason}")
    target = resolve_inside(Path(root) / "canon", relpath)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=".canon-")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.replace(tmp, target)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return append_ratification(
        root,
        kind="canon",
        actor=actor,
        path=f"canon/{target.relative_to(Path(root).resolve() / 'canon').as_posix()}",
        sha256=sha,
        reason=reason,
        clock=clock,
    )


def verify_drift(root: Path | str) -> None:
    """Raise ``CanonDrift`` unless the Canon hash equals the latest record's ``canon_sha256``."""
    records = load_ratifications(root)
    if not records:
        raise CanonDrift("no ratification record exists for this Canon")
    expected, actual = records[-1].get("canon_sha256"), canon_sha256(root)
    if expected != actual:
        raise CanonDrift(f"Canon hash {actual} differs from the last ratified {expected}")


def ratify_source(
    root: Path | str,
    path: Path | str,
    actor: str,
    confirmer: Confirmer | None,
    reason: str,
    clock: Clock | None = None,
) -> dict[str, Any]:
    """Append a ``source`` record for the file at ``path`` (its sha256) through a confirmer.

    Raises:
        CanonDrift: when the Canon has drifted, so a record never blesses a tampered Canon.
    """
    sha = sha256_file(path)
    require_human(actor, confirmer, f"{actor} ratifies source {path} (sha256 {sha}): {reason}")
    verify_drift(root)
    return append_ratification(
        root, kind="source", actor=actor, path=str(path), sha256=sha, reason=reason, clock=clock
    )


def authority(source_type: str, root: Path | str | None = None) -> int:
    """Return a source type's authority from the constitution's precedence.

    Reads the instance Canon under ``root`` when given, else the packaged starter Canon.

    Raises:
        UnknownSourceType: for a type the constitution does not list.
    """
    path = (Path(root) / "canon" if root is not None else PACKAGED_CANON) / "constitution.yaml"
    precedence = Constitution.model_validate(_read_yaml(path)).source_authority_precedence
    if source_type not in precedence:
        raise UnknownSourceType(f"unknown source type: {source_type!r}")
    return precedence[source_type]


class CanonGuard:
    """The guard bound to one instance root; each method is the module function of that name."""

    def __init__(self, root: Path | str) -> None:
        """Bind the guard to an instance ``root``."""
        self.root = Path(root)

    def canon_sha256(self) -> str:
        """See ``canon_sha256``."""
        return canon_sha256(self.root)

    def load_ratifications(self) -> list[dict[str, Any]]:
        """See ``load_ratifications``."""
        return load_ratifications(self.root)

    def write_canon(
        self,
        relpath: str,
        content: str | bytes,
        actor: str,
        confirmer: Confirmer | None,
        reason: str,
    ) -> dict[str, Any]:
        """See ``write_canon``."""
        return write_canon(self.root, relpath, content, actor, confirmer, reason)

    def ratify_source(
        self, path: Path | str, actor: str, confirmer: Confirmer | None, reason: str
    ) -> dict[str, Any]:
        """See ``ratify_source``."""
        return ratify_source(self.root, path, actor, confirmer, reason)

    def verify_drift(self) -> None:
        """See ``verify_drift``."""
        verify_drift(self.root)

    def authority(self, source_type: str) -> int:
        """See ``authority``."""
        return authority(source_type, self.root)
