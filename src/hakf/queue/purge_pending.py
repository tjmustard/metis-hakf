"""The purge journal's location and the one guard every writer calls (R301, R302, US-331).

A running or crashed purge leaves ``queue/purge-pending/<purge_id>.json``. While one exists every
other writer refuses with ``PurgeInProgress``, so nothing lands between a purge's steps. This
module has no HAKF imports beyond the error base, so any writer can import it without a cycle.
"""

import fcntl
import os
import re
from pathlib import Path

from hakf.errors import HakfError

PURGE_PENDING_RELPATH = Path("queue") / "purge-pending"
PURGE_ID_RE = re.compile(r"^[0-9a-f]{16}$")


class PurgeInProgress(HakfError):
    """Raised by a writer while a purge journal exists. Carries the purge id only."""

    def __init__(self, purge_id: str) -> None:
        """Name the purge that holds the instance."""
        self.purge_id = purge_id
        super().__init__(
            f"purge {purge_id} is in progress or interrupted: rerun its `hakf purge --apply"
            " --plan-sha ...` to finish it before writing"
        )


def pending_purges(root: Path | str) -> list[str]:
    """Return the ids of the purge journals under ``root``, sorted; none when there is no dir."""
    base = Path(root) / PURGE_PENDING_RELPATH
    if not base.is_dir():
        return []
    return sorted(
        p.stem for p in base.iterdir() if p.suffix == ".json" and PURGE_ID_RE.fullmatch(p.stem)
    )


def assert_no_purge_pending(root: Path | str) -> None:
    """Raise ``PurgeInProgress`` when a purge journal exists. Call it after taking your own lock."""
    pending = pending_purges(root)
    if pending:
        raise PurgeInProgress(pending[0])


def open_append_locked(root: Path | str, path: Path) -> int:
    """Open ``path`` for append and ``flock`` it; return the descriptor (the caller closes it).

    After the lock is held, the descriptor must still name the file at ``path``: a purge replaces a
    log by rename, so a descriptor opened before the rename points at the old, unlinked inode and
    its write would be lost (R302, US-332). On a mismatch the file is reopened and retried. Then
    the journal check runs, so a writer that was blocked by a purge refuses if one still exists.

    Raises:
        PurgeInProgress: when a purge journal exists once the lock is held.
    """
    while True:
        fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            try:
                same = os.fstat(fd).st_ino == os.stat(path).st_ino
            except FileNotFoundError:
                same = False
            if same:
                assert_no_purge_pending(root)
                return fd
        except BaseException:
            os.close(fd)
            raise
        os.close(fd)  # a stale inode: closing releases the lock; reopen the file at the path
