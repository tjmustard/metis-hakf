"""Run-output helpers: sorted JSON writes, a secret scan that never prints a value, a repo test."""

import json
import os
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

SECRET_NAME_PARTS = ("KEY", "TOKEN", "SECRET")
MIN_SECRET_RUN = 8
_ROOT = Path(__file__).resolve().parents[3]


def write_json(run_dir: Path | str, name: str, obj: Any) -> Path:
    """Write ``obj`` as sorted-key JSON under ``run_dir`` (parents created) and return the path."""
    path = Path(run_dir) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def _secret_values(env: Mapping[str, str], extra_env_names: Iterable[str] = ()) -> list[str]:
    extra = set(extra_env_names)
    return [
        v
        for k, v in env.items()
        if (k in extra or any(p in k.upper() for p in SECRET_NAME_PARTS))
        and len(v) >= MIN_SECRET_RUN
    ]


def scan_for_secrets(
    run_dir: Path | str,
    env: Mapping[str, str] | None = None,
    extra_env_names: Iterable[str] = (),
) -> list[str]:
    """Return the relative names of files under ``run_dir`` holding a secret env value.

    A file matches when it contains any run of ``MIN_SECRET_RUN`` or more characters of a value
    whose variable name contains KEY, TOKEN or SECRET, or whose name is in ``extra_env_names``
    (a configured token variable may carry any name, R325). Comparison is in memory; no value is
    printed, logged or returned.
    """
    env = os.environ if env is None else env
    secrets = _secret_values(env, extra_env_names)
    base = Path(run_dir)
    hits: list[str] = []
    if not secrets or not base.is_dir():
        return hits
    for path in sorted(p for p in base.rglob("*") if p.is_file()):
        text = path.read_bytes().decode("utf-8", errors="replace")
        if any(v[i : i + MIN_SECRET_RUN] in text for v in secrets for i in range(len(v) - 7)):
            hits.append(path.relative_to(base).as_posix())
    return hits


def inside_repo(path: Path | str, repo: Path | str | None = None) -> bool:
    """True when ``path`` (resolved) is the repository root or below it."""
    root = Path(repo).resolve() if repo is not None else _ROOT
    target = Path(path).resolve()
    return target == root or root in target.parents
