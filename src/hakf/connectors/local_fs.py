"""``local_fs``: Markdown, text and VTT under configured roots (R15).

Source type and scopes come only from the root's config (R14). A fixed deny list always applies
and is checked before any file is opened. Every file is resolved and must stay inside its root.
"""

import fnmatch
import hashlib
import logging
import os
import re
import threading
from collections.abc import Iterator
from pathlib import Path, PurePosixPath

from hakf.connectors.base import SourceConnector
from hakf.connectors.config import ConnectorsConfig, RootConfig
from hakf.core.canon import load_ratifications
from hakf.core.clock import Clock, SystemClock
from hakf.core.models import SourceEnvelope
from hakf.errors import MissingExtra

log = logging.getLogger(__name__)

#: Matched case-insensitively against every path component. ``.git`` and ``.cache`` deny the
#: whole directory at any depth.
DENY_PATTERNS = (".env*", "*token*", ".git", ".cache", "*.key", "*.pem")


def is_denied(relpath: PurePosixPath) -> bool:
    """Return True when any component of ``relpath`` matches the fixed deny list."""
    return any(
        fnmatch.fnmatchcase(part.lower(), pat) for part in relpath.parts for pat in DENY_PATTERNS
    )


def _glob_regex(pattern: str) -> re.Pattern[str]:
    """Translate a glob where ``**/`` spans zero or more directories and ``*`` stays in one."""
    out, i = [], 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif pattern[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pattern[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    return re.compile("".join(out) + r"\Z")


class LocalFsConnector(SourceConnector):
    """Reads files under the configured roots."""

    def __init__(
        self,
        instance_root: Path | str,
        config: ConnectorsConfig,
        clock: Clock | None = None,
    ) -> None:
        """Bind to an instance root (for ratification records) and a validated config."""
        super().__init__()
        self.instance_root = Path(instance_root)
        self.config = config
        self.clock = clock or SystemClock()
        self.undecodable = 0

    @property
    def connector_id(self) -> str:
        """The id under which this connector's cursor and chunks are stored."""
        return "local_fs"

    def scan(self) -> Iterator[SourceEnvelope]:
        """Yield an envelope per readable, allowed file, in sorted path order."""
        self.unratified = []
        self.undecodable = 0
        ratified = self._ratified_hashes()
        for root_cfg in self.config.roots:
            base = self._base(root_cfg)
            if not base.is_dir():
                continue
            patterns = [_glob_regex(p) for p in root_cfg.include]
            for path in self._walk(base):
                envelope = self._envelope(base, path, root_cfg, patterns, ratified)
                if envelope is not None:
                    yield envelope

    def watch(self, stop_event: threading.Event) -> Iterator[SourceEnvelope]:
        """Yield envelopes for files that change, until ``stop_event`` is set.

        Raises:
            MissingExtra: when the ``connectors`` extra (watchfiles) is not installed.
        """
        try:
            import watchfiles
        except ImportError as exc:
            raise MissingExtra("connectors") from exc
        return self._watch(watchfiles, stop_event)

    def _watch(self, watchfiles, stop_event: threading.Event) -> Iterator[SourceEnvelope]:
        bases = {self._base(r): r for r in self.config.roots if self._base(r).is_dir()}
        if not bases:
            return
        for changes in watchfiles.watch(*bases, stop_event=stop_event):
            self.unratified = []
            ratified = self._ratified_hashes()
            for change, name in sorted(changes, key=lambda c: c[1]):
                if change == watchfiles.Change.deleted:
                    continue
                for base, root_cfg in bases.items():
                    if Path(name).is_relative_to(base):
                        patterns = [_glob_regex(p) for p in root_cfg.include]
                        env = self._envelope(base, Path(name), root_cfg, patterns, ratified)
                        if env is not None:
                            yield env

    def _base(self, root_cfg: RootConfig) -> Path:
        path = Path(root_cfg.path)
        return (path if path.is_absolute() else self.instance_root / path).resolve()

    def _ratified_hashes(self) -> set[str]:
        return {
            r["sha256"] for r in load_ratifications(self.instance_root) if r["kind"] == "source"
        }

    @staticmethod
    def _walk(base: Path) -> Iterator[Path]:
        """Walk ``base`` without following symlinked dirs, pruning denied directories."""
        for dirpath, dirnames, filenames in os.walk(base, followlinks=False):
            rel_dir = PurePosixPath(Path(dirpath).relative_to(base).as_posix())
            dirnames[:] = sorted(d for d in dirnames if not is_denied(rel_dir / d))
            for name in sorted(filenames):
                yield Path(dirpath) / name

    def _envelope(
        self,
        base: Path,
        path: Path,
        root_cfg: RootConfig,
        patterns: list[re.Pattern[str]],
        ratified: set[str],
    ) -> SourceEnvelope | None:
        # Decide from names and the resolved path only; nothing is opened until all checks pass.
        rel = PurePosixPath(path.relative_to(base).as_posix())
        if is_denied(rel) or not any(p.match(rel.as_posix()) for p in patterns):
            return None
        resolved = path.resolve()
        if not resolved.is_relative_to(base):
            log.warning("skipping %s: it resolves outside its root", path)
            return None
        if (
            is_denied(PurePosixPath(resolved.relative_to(base).as_posix()))
            or not resolved.is_file()
        ):
            return None
        with open(resolved, "rb") as handle:
            raw = handle.read()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            self.undecodable += 1
            log.warning("skipping %s: not valid UTF-8 (%d so far)", path, self.undecodable)
            return None
        sha = hashlib.sha256(raw).hexdigest()
        source_type = root_cfg.source_type
        if source_type == "decision_record" and sha not in ratified:
            source_type = "doc"
            self.unratified.append((str(resolved), sha))
        return SourceEnvelope(
            source_id=f"local_fs:{resolved}",
            source_type=source_type,
            acl_scopes=list(root_cfg.acl_scopes),
            path=str(resolved),
            text=text,
            sha256=sha,
            fetched_at=self.clock.now(),
            domain=root_cfg.domain,
        )
