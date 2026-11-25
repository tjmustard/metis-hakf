"""Instance bootstrap: ``init_instance`` creates a fresh instance root (R34)."""

import shutil
from pathlib import Path

import yaml

from hakf.core.canon import (
    PACKAGED_CANON,
    CanonViolation,
    Confirmer,
    append_ratification,
    require_human,
    sha256_file,
)
from hakf.core.clock import Clock
from hakf.errors import HakfError

PACKAGED_RIG = Path(__file__).resolve().parent / "_data" / "rig" / "metis"

_JUDGES = ["judge:schema-auditor", "judge:contradiction-critic", "judge:kinetic-reviewer"]
_PERSONAS = ["SchemaProvenanceAuditor", "ContradictionCritic", "KineticCompletenessReviewer"]

# model is None until slice 08's loader fills it from hakf.defaults.
_DEFAULT_CONFIGS: dict[str, dict] = {
    "judges.yaml": {
        "backend": "mock",
        "judges": [
            {"id": i, "persona": p, "model": None} for i, p in zip(_JUDGES, _PERSONAS, strict=True)
        ],
    },
    "connectors.yaml": {"roots": []},
    "store.yaml": {"journal_mode": "WAL", "retain_snapshots": 3},
    "packet.yaml": {"min_budget": 256, "token_margin": 0.10},
    "flags.yaml": {"max_line_bytes": 16384},
    "bootstrap.yaml": {"cap": 25},
}


class AlreadyInitialised(HakfError):
    """Raised when ``init_instance`` finds an existing ``canon/``."""


def init_instance(
    root: Path | str, actor: str, confirmer: Confirmer | None, clock: Clock | None = None
) -> None:
    """Create an instance at ``root``: the starter Canon, empty tiers, default configs.

    This is the only write to ``canon/`` that is not ``write_canon``, and it is allowed only
    while ``canon/`` is absent. Like every Canon write it needs a ``human:*`` actor and a
    confirmer that returns True.

    Raises:
        AlreadyInitialised: when ``root/canon`` exists.
        CanonViolation: for an agent actor, no confirmer, or a declining confirmer.
    """
    base = Path(root)
    if (base / "canon").exists():
        raise AlreadyInitialised(f"{base / 'canon'} already exists")
    ratification = PACKAGED_CANON / "RATIFICATION.json"
    ratification_sha = sha256_file(ratification)
    require_human(
        actor, confirmer, f"{actor} initialises {base} with the starter Canon ({ratification_sha})"
    )
    base.mkdir(parents=True, exist_ok=True)
    staging = base / ".canon-init"
    shutil.rmtree(staging, ignore_errors=True)
    shutil.copytree(PACKAGED_CANON, staging, ignore=shutil.ignore_patterns("RATIFICATION.json"))
    staging.rename(base / "canon")  # all-or-nothing, so a retry is never blocked by a half copy
    for sub in ("graph", "queue/flags", "queue/state", "config"):
        (base / sub).mkdir(parents=True, exist_ok=True)
    for name, body in _DEFAULT_CONFIGS.items():
        (base / "config" / name).write_text(yaml.safe_dump(body, sort_keys=False), encoding="utf-8")
    shutil.copytree(PACKAGED_RIG, base / "rig" / "metis", dirs_exist_ok=True)
    append_ratification(
        base,
        kind="init",
        actor=actor,
        path="canon/",
        sha256=ratification_sha,
        reason=f"init from RATIFICATION.json sha256 {ratification_sha}",
        clock=clock,
    )


__all__ = ["AlreadyInitialised", "CanonViolation", "init_instance"]
