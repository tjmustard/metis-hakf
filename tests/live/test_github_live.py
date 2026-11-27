"""L2: the GitHub path against TJ's test repository. TJ runs it; no seat does.

Run this file by name (never the whole directory: ``test_licence_refresh.py`` reaches pypi.org)::

    HAKF_LIVE=1 HAKF_ROOT=<instance outside the repo> UV_PROJECT_ENVIRONMENT=.venv-extras \
        uv run --frozen --extra github pytest -q tests/live/test_github_live.py

The ``github_git`` leg reads a local clone and needs no network (marked ``live_offline``, so the
socket guard stays on); the ``github_api`` leg is the only one that reaches api.github.com. The PAT
comes only from the environment named in ``config/connectors.yaml``; nothing here reads, prints or
writes it. NLI and the judges are mocks.
"""

import pytest

from hakf.cli import _make_transport
from hakf.connectors.base import StateStore
from hakf.connectors.github import (
    API_CONNECTOR_ID,
    GIT_CONNECTOR_ID,
    GithubApiConnector,
    GithubGitConnector,
)
from hakf.core.clock import SystemClock
from hakf.curate.stage_a import StageA
from hakf.live.connectors import (
    LiveInputError,
    curate_pending,
    open_live_run,
    quarantine_counts,
    state_counts,
)


@pytest.fixture(scope="module")
def run():
    try:
        live = open_live_run(("github",))
    except LiveInputError as exc:
        pytest.fail(str(exc), pytrace=False)  # a missing input is a failure, never a skip
    yield live
    problems = live.finish()
    assert not problems, problems  # names only: nothing of a value is in them


@pytest.mark.live_offline
def test_github_git_ingest(run):
    gh = run.config.github
    assert any(r.path for r in gh.repos), "no github repo has a local path for github_git"
    store, clock = StateStore(run.root), SystemClock()
    try:
        StageA(run.root, store=store, clock=clock).ingest(
            GithubGitConnector(run.root, gh, store, clock)
        )
    finally:
        store.close()
    after = state_counts(run.root)
    assert after["work_items"] > 0, f"{GIT_CONNECTOR_ID} produced no work items"
    run.counts["git_work_items"] = after["work_items"]


@pytest.mark.live
def test_github_api_ingest_and_curate(run):
    gh = run.config.github
    before = state_counts(run.root)
    store, clock = StateStore(run.root), SystemClock()
    try:
        StageA(run.root, store=store, clock=clock).ingest(
            GithubApiConnector(run.root, gh, store, _make_transport(API_CONNECTOR_ID), clock)
        )
    finally:
        store.close()
    after = state_counts(run.root)
    assert after["work_items"] > before["work_items"], f"{API_CONNECTOR_ID} produced nothing new"

    bundle = curate_pending(run.root)
    assert bundle is not None, "nothing was staged from the repository"
    run.write("github_bundle.json", bundle)
    quarantined = quarantine_counts(run.root)
    run.counts.update(
        api_work_items=after["work_items"] - before["work_items"],
        quarantined=sum(q["count"] for q in quarantined),
    )
