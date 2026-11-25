"""Store contract: the ``HypergraphStore`` ABC, snapshot value types and store errors (R9)."""

from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from hakf.core.models import BundleManifest, Hyperedge, Node
from hakf.errors import HakfError

FaultHook = Callable[[str], None]
FAULT_POINTS = ("after_copy", "after_compile", "before_rename", "before_swap", "after_swap")


class StoreError(HakfError):
    """Base class for store failures."""


class RevisionConflict(StoreError):
    """Raised when a bundle's ``base_revision`` is not the current revision."""


class IllegalPatch(StoreError):
    """Raised for a patch that is not exactly ``{ref, valid_to}`` on a still-open version."""


class VersionExists(StoreError):
    """Raised when a new version (or edge) file name already exists in the snapshot."""


class BundleNotFound(StoreError):
    """Raised when a bundle id names no staged bundle."""


class UnsupportedPlatform(StoreError):
    """Raised at construction where ``fcntl.flock`` and directory fsync are unavailable."""


class InvalidStoreConfig(StoreError):
    """Raised for a ``config/store.yaml`` value the store refuses."""


@dataclass(frozen=True)
class SnapshotRef:
    """A pointer-resolved snapshot: its revision, ETag and directory."""

    revision: int
    etag: str
    path: Path


@dataclass(frozen=True)
class SnapshotView:
    """A filtered read of one snapshot. Only visible, valid items are exposed."""

    revision: int
    etag: str
    effective_scopes: frozenset[str]
    as_of: datetime
    nodes: tuple[Node, ...] = field(default_factory=tuple)
    edges: tuple[dict[str, Any], ...] = field(default_factory=tuple)
    trust_ledger: dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class Embedder(Protocol):
    """Minimal text-embedding protocol. Slice 07 supplies the implementations."""

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Return one vector per input text."""
        ...


class VectorIndex(Embedder, Protocol):
    """Interface only (slice 07 implements it): an embedder that also indexes and searches."""

    def add(self, key: str, text: str) -> None:
        """Index ``text`` under ``key``."""
        ...

    def search(self, query: str, k: int) -> list[tuple[str, float]]:
        """Return up to ``k`` ``(key, score)`` pairs, best first."""
        ...


class HypergraphStore(ABC):
    """The v0.1.0 store interface. Readers see only the published snapshot."""

    @abstractmethod
    def current(self) -> SnapshotRef:
        """Resolve the revision pointer once and describe the snapshot it names."""

    @abstractmethod
    def read(
        self, effective_scopes: frozenset[str] | set[str], as_of: datetime | None = None
    ) -> SnapshotView:
        """Return the nodes and edges of the current snapshot visible to the scopes at ``as_of``."""

    @abstractmethod
    def stage_bundle(
        self,
        manifest: BundleManifest | Mapping[str, Any],
        nodes: Sequence[Node],
        edges: Sequence[Hyperedge],
        patches: Sequence[Mapping[str, Any]],
    ) -> str:
        """Write a bundle under staging (invisible to readers) and return its id."""

    @abstractmethod
    def promote(
        self,
        bundle_id: str,
        *,
        ledger_update: Callable[[dict[str, Any]], dict[str, Any]] | None,
        fault: FaultHook | None = None,
    ) -> int:
        """Publish a staged bundle as the next revision and return that revision.

        Raises:
            RevisionConflict: when the bundle's base is not the current revision.
        """

    @abstractmethod
    def list_bundles(self) -> list[str]:
        """Return the ids of staged bundles, oldest first."""
