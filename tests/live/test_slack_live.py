"""L1: the Slack push and backfill path against TJ's test channel. TJ runs it; no seat does.

Run this file by name (never the whole directory: ``test_licence_refresh.py`` reaches pypi.org)::

    HAKF_LIVE=1 HAKF_ROOT=<instance outside the repo> UV_PROJECT_ENVIRONMENT=.venv-extras \
        uv run --frozen --extra slack pytest -q tests/live/test_slack_live.py

Credentials come only from the environment named in ``config/connectors.yaml``. Under
``HAKF_LIVE=1`` a missing input fails with a named reason before any call; nothing here reads,
prints or writes a token. NLI and the judges are mocks. Outputs go to the git-ignored
``tests/candidate_outputs/v0.3.0/<run_id>/``.
"""

import pytest

from hakf.cli import _make_transport
from hakf.connectors.base import StateStore
from hakf.connectors.secrets import read_token
from hakf.connectors.slack import CONNECTOR_ID, SlackWorker
from hakf.live.connectors import (
    LiveInputError,
    curate_pending,
    flag_ids,
    open_live_run,
    quarantine_counts,
    state_counts,
    tombstone_ids,
)

pytestmark = pytest.mark.live


@pytest.fixture(scope="module")
def run():
    try:
        live = open_live_run(("slack",))
    except LiveInputError as exc:
        pytest.fail(str(exc), pytrace=False)  # a missing input is a failure, never a skip
    yield live
    problems = live.finish()
    assert not problems, problems  # names only: nothing of a value is in them


def test_slack_push_backfill_and_curate(run):
    cfg = run.config.slack
    channels = [c.id for c in cfg.channels]

    # Push: the watcher (TJ ran `hakf watch slack`) stored content-free intents in slack_inbox.
    before = state_counts(run.root, channels)
    assert before["inbox_total"] > 0, (
        "slack_inbox holds no intents for the configured channels: the synthetic thread's events"
        " did not arrive by push (run `hakf watch slack` while posting the thread)"
    )

    store = StateStore(run.root)
    try:
        worker = SlackWorker(
            run.root, cfg, store, _make_transport(CONNECTOR_ID), read_token(cfg.token_env)
        )
        worker.drain()  # fetch and commit what push announced
        drained = state_counts(run.root, channels)
        assert drained["inbox_processed"] == drained["inbox_total"], "an intent was left unread"
        assert drained["work_items"] > 0, "the pushed thread produced no work items"

        worker.backfill()  # the 72 h polling path over the same window
        backfilled = state_counts(run.root, channels)
    finally:
        store.close()
    # Push and backfill share one dedup table: a backfill finds nothing the push did not.
    assert backfilled["work_items"] == drained["work_items"], "backfill enqueued something new"

    bundle = curate_pending(run.root)
    assert bundle is not None, "nothing was staged from the pushed thread"
    run.write("slack_bundle.json", bundle)

    tombstones = tombstone_ids(run.root)
    deleted = flag_ids(run.root, "source_tombstoned")
    run.write("tombstones.json", {"tombstone_ids": tombstones, "flag_ids": deleted})
    assert tombstones and deleted, "the deleted reply left no tombstone and flag (ids only)"

    quarantined = quarantine_counts(run.root)
    run.write("quarantine.json", {"by_pattern": quarantined})

    run.counts.update(
        work_items=backfilled["work_items"],
        inbox_total=backfilled["inbox_total"],
        tombstones=len(tombstones),
        tombstone_flags=len(deleted),
        quarantined=sum(q["count"] for q in quarantined),
    )
