"""Fixtures for the TJ-run live tests (T3, T4, R1). None of this runs under a plain ``pytest``.

Under ``HAKF_LIVE=1`` a missing input is a **failure with a named reason**, never a skip (US-223),
and it fails before anything is written or any model is called. Credentials are read only from
the environment by the provider library; nothing here reads, prints or logs a value (RT-M06).
"""

import os
import re
import secrets
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

from hakf import __version__
from hakf.live.outputs import inside_repo, scan_for_secrets, write_json

REPO = Path(__file__).resolve().parents[2]
CANDIDATES = REPO / "tests" / "candidate_outputs" / "v0.2.0"
CANDIDATES_V032 = REPO / "tests" / "candidate_outputs" / "v0.3.2"  # the cassette record runs
ENV_DEV = "HAKF_NLI_DEV"
ENV_KEY = "ANTHROPIC_API_KEY"


def model_slug(model_id: str) -> str:
    """A directory-safe slug for a model id."""
    return re.sub(r"[^A-Za-z0-9._-]+", "-", model_id).strip("-")


def new_run_id(now: datetime) -> str:
    """UTC ``YYYYMMDDTHHMMSSZ``, a dash and six hex characters."""
    return f"{now:%Y%m%dT%H%M%SZ}-{secrets.token_hex(3)}"


@pytest.fixture
def candidates_v032() -> Path:
    """``tests/candidate_outputs/v0.3.2/<run_id>/``, not yet created.

    The record test creates it after its preflight. It does not depend on ``live_env``: recording
    loads no weights.
    """
    return CANDIDATES_V032 / new_run_id(datetime.now(timezone.utc))


@pytest.fixture(scope="session")
def live_env() -> None:
    """Fail unless the run is offline for weights: HF_HUB_OFFLINE=1 and TRANSFORMERS_OFFLINE=1."""
    problems = [
        f"{name} must be 1 (weights must already be on disk; RT-209)"
        for name in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE")
        if os.environ.get(name) != "1"
    ]
    if problems:
        pytest.fail("live inputs: " + "; ".join(problems), pytrace=False)


@pytest.fixture(scope="session")
def dev_paths(live_env) -> list[Path]:
    """The NYU dev files from ``HAKF_NLI_DEV`` (``os.pathsep``-joined), outside the repository."""
    raw = os.environ.get(ENV_DEV, "")
    paths = [Path(p) for p in raw.split(os.pathsep) if p]
    problems = []
    if not paths:
        problems.append(f"{ENV_DEV} is not set (paths joined by os.pathsep)")
    for i, p in enumerate(paths, start=1):
        if inside_repo(p):
            problems.append(f"{ENV_DEV} entry {i} is inside the repository (R210)")
        if not p.is_file():
            problems.append(f"{ENV_DEV} entry {i} is not a file")
    if problems:
        pytest.fail("live inputs: " + "; ".join(problems), pytrace=False)
    return paths


@pytest.fixture(scope="session")
def require_api_key(live_env) -> None:
    """Fail when ``ANTHROPIC_API_KEY`` is unset. Only its presence is checked, never its value."""
    if not os.environ.get(ENV_KEY):
        pytest.fail(f"live inputs: {ENV_KEY} is not set", pytrace=False)


@pytest.fixture(scope="session")
def run_info(live_env) -> dict:
    """The ``run.json`` content, filled in by the live tests and written at session end."""
    now = datetime.now(timezone.utc)
    return {
        "run_id": new_run_id(now),
        "started": now.isoformat(),
        "hakf_version": __version__,
        "models": [],
        "nli_revisions": {},
        "judge_models": [],
        "budget_usd": None,
        "spent_usd": None,
        "mode": "shadow",
    }


def _git_sha() -> str | None:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True, check=True
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return out.stdout.strip() or None


@pytest.fixture(scope="session")
def run_dir(run_info, request) -> Path:
    """``tests/candidate_outputs/v0.2.0/<run_id>/``; ``run.json`` is written at session end."""
    path = CANDIDATES / run_info["run_id"]
    path.mkdir(parents=True, exist_ok=True)

    def finish() -> None:
        write_json(path, "run.json", {**run_info, "git_sha": _git_sha()})
        leaked = scan_for_secrets(path, os.environ)
        assert not leaked, f"secret scan: a secret env value reached {leaked}"

    request.addfinalizer(finish)
    return path
