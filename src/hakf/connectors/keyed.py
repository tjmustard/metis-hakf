"""Keyed identity hashes for quarantined content (R338).

A source id or a section path can itself be the secret the scanner matched, so a plain sha256 of
it is a confirmation oracle: anyone holding a guess can test it against the stored value. Every
identity hash HAKF stores about a quarantined chunk is therefore ``HMAC-SHA256(instance key,
value)``. The key is 32 random bytes in ``<instance>/queue/state/instance_hmac.key`` (mode 0600,
created on first use, git-ignored); it is never logged, printed, put in an exception or a snapshot.
A lost key is never replaced silently, because a new key would re-admit what was quarantined.
"""

import hashlib
import hmac
import os
import secrets
from pathlib import Path

from hakf.errors import HakfError

KEY_RELPATH = Path("queue") / "state" / "instance_hmac.key"
KEY_BYTES = 32


class MissingInstanceKey(HakfError):
    """The instance key is missing or unusable while keyed rows need it. Carries no key."""

    def __init__(self) -> None:
        """Say what is wrong and what to do, without any path or key material."""
        super().__init__(
            "the instance HMAC key is missing or unusable; refusing to continue because a"
            " new key would re-admit quarantined or purged content. Restore"
            " queue/state/instance_hmac.key from a backup"
        )


def key_path(root: Path | str) -> Path:
    """Return the key file's path under an instance root."""
    return Path(root) / KEY_RELPATH


def key_exists(root: Path | str) -> bool:
    """Return True when something (a file or a link) sits at the key path."""
    return os.path.lexists(key_path(root))


def _read(path: Path) -> bytes:
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)  # a symlinked key is refused
    except OSError:
        raise MissingInstanceKey from None
    try:
        key = os.read(fd, KEY_BYTES + 1)
    except OSError:
        raise MissingInstanceKey from None
    finally:
        os.close(fd)
    if len(key) != KEY_BYTES:
        raise MissingInstanceKey
    return key


def _create(path: Path) -> None:
    """Create the key atomically: write a private temp file, then link it into place."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{secrets.token_hex(8)}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        os.fchmod(fd, 0o600)  # whatever the umask said
        os.write(fd, os.urandom(KEY_BYTES))
        os.fsync(fd)
    finally:
        os.close(fd)
    try:
        os.link(tmp, path)  # fails if another process won the race: then we read its key
    except FileExistsError:
        pass
    finally:
        os.unlink(tmp)


def instance_key(root: Path | str, *, create: bool = True) -> bytes:
    """Return the instance key, creating it on first use.

    Args:
        root: The instance root.
        create: When False a missing key raises instead of being created.

    Raises:
        MissingInstanceKey: the key is absent (and ``create`` is False), not 32 bytes, a symlink
            or unreadable. An existing key file is never overwritten.
    """
    path = key_path(root)
    if not os.path.lexists(path):
        if not create:
            raise MissingInstanceKey
        _create(path)
    return _read(path)


def hmac_sha256_hex(key: bytes, value: str) -> str:
    """Return ``HMAC-SHA256(key, value)`` as lowercase hex."""
    return hmac.new(key, value.encode("utf-8", "surrogatepass"), hashlib.sha256).hexdigest()


def keyed_sha256(root: Path | str, value: str) -> str:
    """Return the keyed hash of ``value`` under ``root``'s instance key (created on first use)."""
    return hmac_sha256_hex(instance_key(root), value)
