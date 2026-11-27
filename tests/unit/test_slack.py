"""The Slack connector's worker and backfill (OPR.0.3.0.6).

No test opens a socket or needs a real token: a ``FakeSlack`` transport answers
``conversations.history`` and ``conversations.replies`` from in-memory threads, the clock is fixed
and every token is fake and built at run time. Nothing here uses a real workspace's content.
"""

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import ValidationError

from hakf.connectors import slack as slack_mod
from hakf.connectors.base import StateStore
from hakf.connectors.chunking import chunk_envelope, chunk_slack
from hakf.connectors.config import (
    ConnectorsConfig,
    SlackChannelConfig,
    SlackConfig,
    load_connectors_config,
)
from hakf.connectors.http import ConnectorError, HttpResponse
from hakf.connectors.secrets import Secret
from hakf.connectors.slack import SlackWorker, thread_source_id, tombstone_key
from hakf.core.clock import FixedClock
from hakf.core.models import GapFlag, SourceEnvelope
from hakf.queue.flags import read_flags

T0 = datetime(2026, 11, 25, 12, 0, 0, tzinfo=timezone.utc)
EPOCH = int(T0.timestamp())
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "connectors" / "slack"
TEAM, CHAN = "T0TEAM", "C0CHAN"


def ts(offset: int, seq: int = 1) -> str:
    """A Slack ts ``offset`` seconds before ``T0``."""
    return f"{EPOCH - offset}.{seq:06d}"


def _fake_bot_token() -> str:
    return "".join(["xo", "xb-", "0000000000-", "FAKE" * 4, "-bot"])


def msg(stamp: str, text: str, user: str = "U0ALICE", **extra: Any) -> dict[str, Any]:
    """One message as the Web API returns it."""
    return {"type": "message", "user": user, "text": text, "ts": stamp, **extra}


# --- the fake Web API ---------------------------------------------------------------------------


class FakeSlack:
    """An ``HttpTransport`` serving ``conversations.history`` and ``conversations.replies``."""

    def __init__(self, page_size: int = 200) -> None:
        self.page_size = page_size
        self.history_msgs: dict[str, list[dict[str, Any]]] = {}
        self.threads: dict[tuple[str, str], list[dict[str, Any]]] = {}
        #: ``(method, channel, ts-or-None) -> "ok_false:<code>" | "status:<n>" | "no_cursor"``
        self.faults: dict[tuple[str, str, str | None], str] = {}
        #: ``(method, channel, ts-or-None, page) -> same``, to fail only one page
        self.page_faults: dict[tuple[str, str, str | None, int], str] = {}
        self.calls: list[tuple[str, dict[str, str], str | None]] = []

    def put_thread(self, channel: str, messages: list[dict[str, Any]]) -> str:
        """Store a thread (root first) and its root's ``conversations.history`` entry."""
        root = messages[0]
        replies = messages[1:]
        stored = [dict(m, thread_ts=root["ts"]) if len(messages) > 1 else dict(m) for m in messages]
        if replies:
            stored[0].update(reply_count=len(replies), latest_reply=replies[-1]["ts"])
        self.threads[(channel, root["ts"])] = stored
        entry = dict(root)
        if replies:
            entry.update(
                thread_ts=root["ts"], reply_count=len(replies), latest_reply=replies[-1]["ts"]
            )
        rows = [m for m in self.history_msgs.get(channel, []) if m["ts"] != root["ts"]]
        self.history_msgs[channel] = [*rows, entry]
        return root["ts"]

    def delete(self, channel: str, stamp: str) -> None:
        """Remove one message from its thread, and from history when it is a root."""
        for (chan, root), items in list(self.threads.items()):
            if chan == channel:
                self.threads[(chan, root)] = [m for m in items if m["ts"] != stamp]
        self.history_msgs[channel] = [m for m in self.history_msgs[channel] if m["ts"] != stamp]

    def edit(self, channel: str, stamp: str, text: str) -> None:
        """Change one message's text wherever it appears."""
        for items in [*self.threads.values(), self.history_msgs.get(channel, [])]:
            for m in items:
                if m["ts"] == stamp:
                    m["text"] = text

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: Any = None,
        params: Any = None,
        auth: Secret | None = None,
    ) -> HttpResponse:
        name = url.rsplit("/", 1)[-1]
        query = dict(params or {})
        self.calls.append((name, query, None if auth is None else repr(auth)))
        channel, stamp = query["channel"], query.get("ts")
        if name == "conversations.history":
            oldest = float(query["oldest"])
            items = sorted(
                (m for m in self.history_msgs.get(channel, []) if float(m["ts"]) >= oldest),
                key=lambda m: -float(m["ts"]),
            )
        else:
            items = list(self.threads.get((channel, stamp or ""), []))
            if not items:  # Slack reports a missing thread as an error, not an empty page
                return self._reply(200, {"ok": False, "error": "thread_not_found"})
        offset = int(query["cursor"][1:]) if "cursor" in query else 0
        page = offset // self.page_size
        fault = self.page_faults.get((name, channel, stamp, page)) or self.faults.get(
            (name, channel, stamp)
        )
        if fault and fault.startswith("ok_false:"):
            return self._reply(200, {"ok": False, "error": fault.split(":", 1)[1]})
        if fault and fault.startswith("status:"):
            return self._reply(int(fault.split(":", 1)[1]), {"ok": False})
        chunk = items[offset : offset + self.page_size]
        more = offset + self.page_size < len(items)
        body: dict[str, Any] = {"ok": True, "messages": chunk, "has_more": more}
        if more and fault != "no_cursor":
            body["response_metadata"] = {"next_cursor": f"c{offset + self.page_size}"}
        return self._reply(200, body)

    @staticmethod
    def _reply(status: int, body: dict[str, Any]) -> HttpResponse:
        return HttpResponse(status, {}, json.dumps(body).encode())


class Env(SimpleNamespace):
    """A worker over a tmp instance, with handles on everything a test inspects."""

    def work_items(self) -> list[Any]:
        return self.store.work_items()

    def texts(self) -> list[str]:
        return sorted(w.payload["text"] for w in self.store.work_items())

    def flags(self, kind: str | None = None) -> list[dict[str, Any]]:
        rows = read_flags(self.root)
        return [r for r in rows if kind is None or r["kind"] == kind]

    def pending(self) -> int:
        return len(self.store.inbox_pending())

    def sql(self, query: str, *args: Any) -> list[tuple[Any, ...]]:
        return self.store._db.execute(query, args).fetchall()


def make_env(tmp_path: Path, *, max_inferred: int = 5, channels: int = 1) -> Env:
    root = tmp_path / "inst"
    root.mkdir()
    clock = FixedClock(T0)
    config = SlackConfig(
        team_id=TEAM,
        token_env="HAKF_TEST_SLACK_BOT",
        app_token_env="HAKF_TEST_SLACK_APP",
        max_inferred_deletions=max_inferred,
        channels=[
            SlackChannelConfig(id=CHAN, acl_scopes=["team"], domain="ops"),
            *[
                SlackChannelConfig(id=f"C0EXTRA{i}", acl_scopes=["team"])
                for i in range(channels - 1)
            ],
        ],
    )
    store = StateStore(root, clock)
    api = FakeSlack()
    worker = SlackWorker(
        root, config, store, api, Secret(_fake_bot_token()), clock, sleeper=lambda _s: None
    )
    return Env(root=root, clock=clock, config=config, store=store, api=api, worker=worker)


def push(env: Env, kind: str, stamp: str, thread_ts: str | None = None, eid: str | None = None):
    """Store one intent, as the Socket Mode listener does."""
    env.store.inbox_insert(
        eid or f"env-{kind}-{stamp}", kind, CHAN, stamp, thread_ts or stamp, T0.isoformat()
    )


def standard_thread(env: Env) -> tuple[str, str, str, str]:
    """A root and three replies, the last two minutes after the first."""
    root, r1, r2, r3 = ts(7200), ts(7100), ts(7000), ts(6900)
    env.api.put_thread(
        CHAN,
        [
            msg(root, "decision: use the blue supplier"),
            msg(r1, "agreed, order 40 units", "U0BOB"),
            msg(r2, "which warehouse takes delivery?", "U0CAROL"),
            msg(r3, "the north warehouse"),
        ],
    )
    return root, r1, r2, r3


# --- config -------------------------------------------------------------------------------------


def test_slack_config_defaults_and_validation():
    cfg = SlackConfig(
        team_id=TEAM,
        token_env="A_B",
        app_token_env="C_D",
        channels=[SlackChannelConfig(id=CHAN, acl_scopes=["team"], domain="ops")],
    )
    assert (cfg.lag_window_hours, cfg.max_inferred_deletions) == (72, 5)
    with pytest.raises(ValidationError):  # US-309: no default scopes
        SlackChannelConfig(id=CHAN)  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        SlackChannelConfig(id=CHAN, acl_scopes=[])
    with pytest.raises(ValidationError):
        SlackChannelConfig(id=CHAN, acl_scopes=["  "])
    with pytest.raises(ValidationError):
        SlackChannelConfig(id=CHAN, acl_scopes=["x"], domain="Not A Slug")
    with pytest.raises(ValidationError):
        SlackChannelConfig(id="C/../x", acl_scopes=["x"])
    with pytest.raises(ValidationError):  # extra="forbid"
        SlackConfig(team_id=TEAM, token_env="A", app_token_env="B", surprise=1)  # type: ignore[call-arg]
    with pytest.raises(ValidationError):  # a token setting is a variable name, not a token
        SlackConfig(team_id=TEAM, token_env=_fake_bot_token(), app_token_env="B")
    with pytest.raises(ValidationError):
        SlackConfig(
            team_id=TEAM,
            token_env="A",
            app_token_env="B",
            channels=[SlackChannelConfig(id=CHAN, acl_scopes=["x"])] * 2,
        )


def test_connectors_yaml_loads_a_slack_section(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "connectors.yaml").write_text(
        "roots: []\nslack:\n  team_id: T0TEAM\n  token_env: BOT_VAR\n  app_token_env: APP_VAR\n"
        "  channels:\n    - {id: C0CHAN, acl_scopes: [team], domain: ops}\n"
    )
    cfg = load_connectors_config(tmp_path)
    assert cfg.slack is not None and cfg.slack.channels[0].domain == "ops"
    assert ConnectorsConfig().slack is None


# --- tables and chunking ------------------------------------------------------------------------


def test_the_slack_tables_are_created_if_absent_and_existing_ones_kept(tmp_path):
    store = StateStore(tmp_path)
    names = {r[0] for r in store._db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"slack_messages", "slack_threads", "slack_inbox", "source_tombstones"} <= names
    assert {"cursors", "processed_chunks", "work_items", "quarantined_chunks"} <= names
    store.close()
    StateStore(tmp_path).close()  # reopening changes nothing


def test_chunk_slack_is_one_chunk_per_message_with_a_msg_section():
    source_id = thread_source_id(TEAM, CHAN, "1.000001")
    lines = [
        json.dumps({"ts": "1.000001", "user": "U1", "text": "root text"}),
        json.dumps({"ts": "2.000002", "user": "U2", "text": "reply\nwith two lines"}),
        json.dumps({"ts": "3.000003", "user": "U3", "text": "   "}),  # blank: no chunk
        "not json at all",
        json.dumps(["a", "list"]),
        json.dumps({"ts": "../x", "user": "U3", "text": "bad ts"}),
    ]
    env = SourceEnvelope(
        source_id=source_id,
        source_type="slack",
        acl_scopes=["team"],
        path=source_id,
        text="\n".join(lines),
        sha256="0" * 64,
        fetched_at=T0,
    )
    chunks = chunk_envelope(env)
    assert [c.section_path for c in chunks] == ["msg 1.000001", "msg 2.000002"]
    assert [c.text for c in chunks] == ["root text", "reply\nwith two lines"]
    assert chunks == chunk_slack(env)
    assert chunks[0].source_id == source_id


def test_a_local_root_labelled_slack_keeps_suffix_chunking():
    env = SourceEnvelope(
        source_id="notes.md",
        source_type="slack",
        acl_scopes=["team"],
        path="notes.md",
        text="# Title\n\nbody\n",
        sha256="0" * 64,
        fetched_at=T0,
    )
    assert [c.section_path for c in chunk_envelope(env)] == ["Title"]


# --- push: the worker ---------------------------------------------------------------------------


def test_a_pushed_thread_is_fetched_scanned_and_committed(tmp_path):
    env = make_env(tmp_path)
    root, r1, _r2, r3 = standard_thread(env)
    push(env, "new", r1, root)
    report = env.worker.drain()
    assert report.threads == 1 and env.pending() == 0
    assert env.texts() == [
        "agreed, order 40 units",
        "decision: use the blue supplier",
        "the north warehouse",
        "which warehouse takes delivery?",
    ]
    item = env.work_items()[0]
    assert item.payload["source_id"] == thread_source_id(TEAM, CHAN, root)
    assert item.payload["source_type"] == "slack" and item.payload["domain"] == "ops"
    assert item.payload["acl_scopes"] == ["team"]
    assert {i.payload["section_path"] for i in env.work_items()} == {
        f"msg {s}" for s in (root, r1, r3, ts(7000))
    }
    assert len(env.sql("SELECT 1 FROM slack_messages")) == 4
    [(latest, count, activity)] = env.sql(
        "SELECT latest_reply, reply_count, last_activity FROM slack_threads"
    )
    assert (latest, count, activity) == (r3, 3, r3)
    assert [c[0] for c in env.api.calls] == ["conversations.replies"]


def test_bot_messages_and_system_subtypes_are_skipped(tmp_path):
    env = make_env(tmp_path)
    root = ts(5000)
    env.api.put_thread(
        CHAN,
        [
            msg(root, "a human wrote this"),
            msg(ts(4900), "build passed", subtype="bot_message", bot_id="B0BOT"),
            msg(ts(4800), "joined", subtype="channel_join"),
            msg(ts(4700), "a webhook posted", bot_id="B0HOOK"),
            msg(ts(4600), "also broadcast", subtype="thread_broadcast"),
        ],
    )
    push(env, "new", root)
    env.worker.drain()
    assert env.texts() == ["a human wrote this", "also broadcast"]
    assert len(env.sql("SELECT 1 FROM slack_messages")) == 2


def test_the_envelope_text_is_canonical_json_lines_sorted_by_ts(tmp_path):
    env = make_env(tmp_path)
    root = ts(900)
    env.api.put_thread(CHAN, [msg(root, "root"), msg(ts(800), "b"), msg(ts(850), "a")])
    # the API returns them in this (unsorted) order
    env.api.threads[(CHAN, root)].reverse()
    built = env.worker._envelope(
        slack_mod._Thread(
            env.config.channels[0],
            root,
            [slack_mod._Msg.model_validate(m) for m in env.api.threads[(CHAN, root)]],
            True,
        )
    )
    assert built is not None
    lines = built.text.split("\n")
    assert [json.loads(line)["text"] for line in lines] == ["root", "a", "b"]
    assert lines[0] == json.dumps(
        {"text": "root", "ts": root, "user": "U0ALICE"}, sort_keys=True, separators=(",", ":")
    )
    assert built.source_id == built.path == f"slack:{TEAM}/{CHAN}/{root}"
    assert built.source_type == "slack"


def test_an_intent_for_a_channel_no_longer_configured_is_closed_unread(tmp_path):
    env = make_env(tmp_path)
    env.store.inbox_insert("env-x", "new", "C0GONE", ts(10), ts(10), T0.isoformat())
    env.worker.drain()
    assert env.pending() == 0 and env.api.calls == [] and env.work_items() == []


def test_an_unread_thread_leaves_its_intents_pending_for_the_next_drain(tmp_path):
    env = make_env(tmp_path)
    root, r1, *_ = standard_thread(env)
    push(env, "new", r1, root)
    env.api.faults[("conversations.replies", CHAN, root)] = "status:500"
    report = env.worker.drain()
    assert report.deferred == 1 and env.pending() == 1 and env.work_items() == []
    del env.api.faults[("conversations.replies", CHAN, root)]
    env.worker.drain()
    assert env.pending() == 0 and len(env.work_items()) == 4


def _replies_calls(env: Env) -> int:
    return sum(1 for name, _q, _a in env.api.calls if name == "conversations.replies")


def test_a_post_then_delete_of_a_never_ingested_root_closes_after_one_read(tmp_path):
    """P8: the thread is gone (``thread_not_found``), so both rows close and nothing re-reads."""
    env = make_env(tmp_path)
    root = ts(50)
    push(env, "new", root, root, "env-p8-new")
    push(env, "delete", root, root, "env-p8-del")
    for _ in range(5):
        env.worker.drain()
    assert env.pending() == 0
    assert _replies_calls(env) == 1  # the permanent error stops the re-reading
    assert env.store.tombstones() == [] and env.work_items() == []


def test_an_explicit_delete_of_an_ingested_root_tombstones_whatever_its_read_does(tmp_path):
    """P1: edit then delete of an ingested standalone root; Slack answers ``thread_not_found``."""
    env = make_env(tmp_path)
    root = ts(3000)
    env.api.put_thread(CHAN, [msg(root, "a standalone note")])
    env.worker.backfill()
    assert len(env.sql("SELECT 1 FROM slack_messages")) == 1
    env.api.delete(CHAN, root)
    push(env, "edit", root, root, "env-p1-edit")
    push(env, "delete", root, root, "env-p1-del")
    report = env.worker.drain()
    assert env.pending() == 0 and report.tombstones == 1
    assert len(env.store.tombstones()) == 1 and len(env.flags("source_tombstoned")) == 1
    calls = _replies_calls(env)
    env.worker.drain()
    assert _replies_calls(env) == calls  # nothing is left to re-read


def test_an_explicit_delete_is_not_held_by_a_not_in_channel_read(tmp_path):
    """P2: a delete and a new in one group; the read fails with ``not_in_channel``."""
    env = make_env(tmp_path)
    root, r1, *_ = standard_thread(env)
    env.worker.backfill()
    env.api.faults[("conversations.replies", CHAN, root)] = "ok_false:not_in_channel"
    push(env, "delete", r1, root, "env-p2-del")
    push(env, "new", ts(6800), root, "env-p2-new")
    env.worker.drain()
    assert env.pending() == 0
    assert len(env.store.tombstones()) == 1 and len(env.flags("source_tombstoned")) == 1
    calls = _replies_calls(env)
    for _ in range(3):
        env.worker.drain()
    assert _replies_calls(env) == calls


@pytest.mark.parametrize("code", ["thread_not_found", "channel_not_found", "is_archived"])
def test_a_permanent_read_error_closes_its_intents_counted_with_no_inference(tmp_path, code):
    env = make_env(tmp_path)
    root, r1, *_ = standard_thread(env)
    env.worker.backfill()
    before = len(env.work_items())
    env.api.faults[("conversations.replies", CHAN, root)] = f"ok_false:{code}"
    push(env, "edit", r1, root, "env-perm-edit")
    report = env.worker.drain()
    assert env.pending() == 0 and report.abandoned == 1 and report.deferred == 0
    assert env.store.tombstones() == [] and env.flags() == []  # no inference from an errored read
    assert len(env.work_items()) == before


def test_a_transient_read_error_retries_a_bounded_number_of_times(tmp_path):
    env = make_env(tmp_path)  # the worker's default: 5 attempts per intent
    root, r1, *_ = standard_thread(env)
    push(env, "new", r1, root, "env-trans")
    env.api.faults[("conversations.replies", CHAN, root)] = "status:500"
    deferred = [env.worker.drain().deferred for _ in range(4)]
    assert deferred == [1, 1, 1, 1] and env.pending() == 1
    last = env.worker.drain()  # the fifth failed attempt closes the intent
    assert env.pending() == 0 and last.abandoned == 1 and last.deferred == 0
    calls = _replies_calls(env)
    env.worker.drain()
    assert _replies_calls(env) == calls


def test_a_transient_failure_that_recovers_is_not_counted_against_the_intent(tmp_path):
    env = make_env(tmp_path)
    root, r1, *_ = standard_thread(env)
    push(env, "new", r1, root, "env-recover")
    env.api.faults[("conversations.replies", CHAN, root)] = "ok_false:ratelimited"
    for _ in range(3):
        env.worker.drain()
    del env.api.faults[("conversations.replies", CHAN, root)]
    env.worker.drain()
    assert env.pending() == 0 and len(env.work_items()) == 4


def test_an_auth_error_leaves_the_intents_pending_and_unbounded(tmp_path):
    """A revoked token is the operator's to fix; the intents must survive until then."""
    env = make_env(tmp_path)
    root, r1, *_ = standard_thread(env)
    push(env, "new", r1, root, "env-auth")
    env.api.faults[("conversations.replies", CHAN, root)] = "ok_false:invalid_auth"
    for _ in range(8):
        env.worker.drain()
    assert env.pending() == 1
    del env.api.faults[("conversations.replies", CHAN, root)]
    env.worker.drain()
    assert env.pending() == 0 and len(env.work_items()) == 4


def test_a_kill_before_commit_loses_nothing_acked(tmp_path):
    """``processed_at`` is committed with the chunks: a fault before COMMIT leaves both undone."""
    env = make_env(tmp_path)
    root, r1, *_ = standard_thread(env)
    push(env, "new", r1, root)

    def boom() -> None:
        raise RuntimeError("killed")

    env.worker.fault = boom
    with pytest.raises(RuntimeError):
        env.worker.drain()
    assert env.pending() == 1 and env.work_items() == []
    assert env.sql("SELECT 1 FROM slack_messages") == []
    assert env.sql("SELECT 1 FROM processed_chunks") == []
    env.worker.fault = None
    env.worker.drain()
    assert env.pending() == 0 and len(env.work_items()) == 4


# --- push and backfill share one dedup table ------------------------------------------------------


def test_one_message_seen_by_push_and_by_backfill_is_enqueued_once(tmp_path):
    env = make_env(tmp_path)
    root, r1, *_ = standard_thread(env)
    push(env, "new", r1, root)
    env.worker.drain()
    first = len(env.work_items())
    report = env.worker.backfill()
    assert report.threads >= 1
    assert len(env.work_items()) == first == 4
    env.worker.backfill()
    env.worker.drain()
    assert len(env.work_items()) == 4
    assert len(env.sql("SELECT 1 FROM slack_messages")) == 4


def test_backfill_ingests_the_window_and_advances_the_cursor_to_the_newest_root(tmp_path):
    env = make_env(tmp_path)
    root, *_ = standard_thread(env)
    newer = ts(3600)
    env.api.put_thread(CHAN, [msg(newer, "a later standalone message")])
    old = ts(80 * 3600)  # far outside the 72 h window
    env.api.put_thread(CHAN, [msg(old, "ancient")])
    env.worker.backfill()
    assert "ancient" not in env.texts() and "a later standalone message" in env.texts()
    assert env.store.get_cursor("slack", f"history:{TEAM}/{CHAN}") == newer
    history = [c for c in env.api.calls if c[0] == "conversations.history"]
    assert float(history[0][1]["oldest"]) == pytest.approx(EPOCH - 72 * 3600, abs=1)
    env.worker.backfill()  # the next window starts at cursor - 72 h
    second = [c for c in env.api.calls if c[0] == "conversations.history"][1]
    assert float(second[1]["oldest"]) == pytest.approx(float(newer) - 72 * 3600, abs=1)


def test_backfill_pages_through_history_and_replies(tmp_path):
    env = make_env(tmp_path)
    env.api.page_size = 2
    root = ts(9000)
    env.api.put_thread(CHAN, [msg(root, "r"), *[msg(ts(8900 - i), f"reply {i}") for i in range(5)]])
    for i in range(4):
        env.api.put_thread(CHAN, [msg(ts(5000 - i), f"standalone {i}")])
    env.worker.backfill()
    assert len(env.work_items()) == 6 + 4
    pages = [c for c in env.api.calls if c[0] == "conversations.history"]
    assert len(pages) == 3 and "cursor" in pages[1][1]


def test_an_edit_makes_a_new_chunk_and_the_old_chunk_stays_processed(tmp_path):
    env = make_env(tmp_path)
    root, r1, *_ = standard_thread(env)
    env.worker.backfill()
    before = {w.chunk_hash for w in env.work_items()}
    env.api.edit(CHAN, r1, "agreed, order 50 units")  # a non-last reply
    env.worker.backfill()
    after = env.work_items()
    new = [w for w in after if w.chunk_hash not in before]
    assert [w.payload["text"] for w in new] == ["agreed, order 50 units"]
    assert new[0].payload["section_path"] == f"msg {r1}"
    assert before <= {w.chunk_hash for w in after}
    assert len(env.sql("SELECT 1 FROM processed_chunks")) == 5
    assert env.flags("source_tombstoned") == []


def test_a_pushed_edit_is_picked_up_by_the_worker(tmp_path):
    env = make_env(tmp_path)
    root, r1, *_ = standard_thread(env)
    push(env, "new", r1, root)
    env.worker.drain()
    env.api.edit(CHAN, r1, "agreed, order 50 units")
    push(env, "edit", r1, root, "env-edit")
    env.worker.drain()
    assert "agreed, order 50 units" in env.texts() and len(env.work_items()) == 5


def test_a_reply_on_a_thread_older_than_the_window_is_found_through_push(tmp_path):
    env = make_env(tmp_path)
    old_root, old_reply = ts(100 * 3600), ts(100 * 3600 - 10)
    env.api.put_thread(CHAN, [msg(old_root, "an old decision"), msg(old_reply, "an old reply")])
    push(env, "new", old_reply, old_root)
    env.worker.drain()
    assert len(env.work_items()) == 2
    fresh = ts(3600)  # a new reply arrives; push sees it
    env.api.put_thread(
        CHAN,
        [msg(old_root, "an old decision"), msg(old_reply, "an old reply"), msg(fresh, "new news")],
    )
    push(env, "new", fresh, old_root, "env-fresh")
    env.worker.drain()
    [(activity,)] = env.sql("SELECT last_activity FROM slack_threads")
    assert activity == fresh  # now inside the window, so the backfill tracks it
    env.api.edit(CHAN, old_reply, "an old reply, corrected")  # an edit of a non-last reply
    env.worker.backfill()
    assert "an old reply, corrected" in env.texts()
    fetched = [
        c for c in env.api.calls if c[0] == "conversations.replies" and c[1]["ts"] == old_root
    ]
    assert len(fetched) == 3  # two drains and the backfill


# --- deletions ----------------------------------------------------------------------------------


def _node_index(refs: list[str]):
    """Stand in for the published graph: these nodes cite every Slack message."""
    return SimpleNamespace(revision="7", citing=lambda source_id, section: list(refs))


def test_an_explicit_delete_records_a_tombstone_and_a_flag_with_node_refs(tmp_path, monkeypatch):
    env = make_env(tmp_path)
    root, r1, *_ = standard_thread(env)
    push(env, "new", r1, root)
    env.worker.drain()
    items_before = env.work_items()
    chunks_before = env.sql("SELECT chunk_hash FROM processed_chunks")
    seen = []
    monkeypatch.setattr(
        slack_mod,
        "_NodeIndex",
        lambda _root, _clock: SimpleNamespace(
            revision="7",
            citing=lambda sid, sec: seen.append((sid, sec)) or ["node:ops:supplier"],
        ),
    )
    env.api.delete(CHAN, r1)
    push(env, "delete", r1, root, "env-del")
    report = env.worker.drain()
    assert report.tombstones == 1 and env.pending() == 0
    key = tombstone_key(TEAM, CHAN, root, r1)
    assert [(t[0], t[1]) for t in env.store.tombstones()] == [(key, "slack")]
    [flag] = env.flags("source_tombstoned")
    GapFlag.model_validate(flag)
    assert flag["node_refs"] == ["node:ops:supplier"] and flag["effective_scopes"] == ["team"]
    assert flag["graph_revision"] == "7"
    assert json.loads(flag["detail"]) == {"source_id": thread_source_id(TEAM, CHAN, root), "ts": r1}
    assert seen == [(thread_source_id(TEAM, CHAN, root), f"msg {r1}")]
    # a tombstone never purges (D-306): chunks and work items are untouched
    assert env.work_items() == items_before
    assert env.sql("SELECT chunk_hash FROM processed_chunks") == chunks_before
    assert env.sql("SELECT 1 FROM slack_messages WHERE ts = ?", r1) == []
    env.worker.drain()
    env.worker.backfill()
    assert len(env.flags("source_tombstoned")) == 1 and len(env.store.tombstones()) == 1


def test_a_delete_of_a_message_never_ingested_records_nothing(tmp_path):
    env = make_env(tmp_path)
    push(env, "delete", ts(50), ts(50), "env-del")
    env.worker.drain()
    assert env.pending() == 0 and env.store.tombstones() == [] and env.flags() == []


def test_backfill_finds_a_deleted_non_last_reply_in_a_complete_read(tmp_path):
    env = make_env(tmp_path)
    root, r1, r2, r3 = standard_thread(env)
    env.worker.backfill()
    env.api.delete(CHAN, r2)  # neither the root nor the last reply
    env.worker.backfill()
    keys = [t[0] for t in env.store.tombstones()]
    assert keys == [tombstone_key(TEAM, CHAN, root, r2)]
    [flag] = env.flags("source_tombstoned")
    assert json.loads(flag["detail"])["ts"] == r2
    assert len(env.work_items()) == 4  # nothing purged
    assert env.sql("SELECT 1 FROM slack_messages WHERE ts = ?", r2) == []


def test_backfill_finds_a_deleted_standalone_message_from_the_history_window(tmp_path):
    env = make_env(tmp_path)
    one, two = ts(4000), ts(3000)
    env.api.put_thread(CHAN, [msg(one, "first")])
    env.api.put_thread(CHAN, [msg(two, "second")])
    env.worker.backfill()
    env.api.delete(CHAN, one)
    env.worker.backfill()
    assert [t[0] for t in env.store.tombstones()] == [tombstone_key(TEAM, CHAN, one, one)]


@pytest.mark.parametrize(
    "fault",
    ["ok_false:not_in_channel", "ok_false:ratelimited", "status:500", "status:429", "no_cursor"],
)
def test_an_incomplete_thread_read_infers_no_deletion(tmp_path, fault):
    env = make_env(tmp_path)
    env.api.page_size = 1
    root, r1, r2, r3 = standard_thread(env)
    env.worker.backfill()
    env.api.delete(CHAN, r1)
    env.api.delete(CHAN, r2)
    if fault == "no_cursor":
        env.api.page_faults[("conversations.replies", CHAN, root, 0)] = fault
    else:
        env.api.page_faults[("conversations.replies", CHAN, root, 1)] = fault
    report = env.worker.backfill()
    assert report.complete is False
    assert env.store.tombstones() == [] and env.flags() == []
    assert len(env.sql("SELECT 1 FROM slack_messages")) == 4  # nothing forgotten
    env.api.page_faults.clear()
    env.worker.backfill()  # a complete read now finds both
    assert len(env.store.tombstones()) == 2


def test_a_truncated_history_window_infers_no_deletion_and_keeps_the_cursor(tmp_path):
    env = make_env(tmp_path)
    one, two = ts(4000), ts(3000)
    env.api.put_thread(CHAN, [msg(one, "first")])
    env.api.put_thread(CHAN, [msg(two, "second")])
    env.worker.backfill()
    cursor = env.store.get_cursor("slack", f"history:{TEAM}/{CHAN}")
    env.api.delete(CHAN, one)
    env.api.faults[("conversations.history", CHAN, None)] = "ok_false:not_in_channel"
    report = env.worker.backfill()
    assert report.complete is False and env.store.tombstones() == []
    assert env.store.get_cursor("slack", f"history:{TEAM}/{CHAN}") == cursor


def test_a_malformed_message_makes_the_read_incomplete(tmp_path):
    env = make_env(tmp_path)
    root, r1, r2, r3 = standard_thread(env)
    env.worker.backfill()
    env.api.delete(CHAN, r2)
    env.api.threads[(CHAN, root)].append({"type": "message", "text": "no ts at all"})
    env.api.threads[(CHAN, root)].append(msg("../../x", "bad ts"))
    assert env.worker.backfill().complete is False
    assert env.store.tombstones() == []


def test_more_than_the_cap_of_inferred_deletions_raises_one_flag_and_no_tombstone(tmp_path):
    env = make_env(tmp_path, max_inferred=5)
    stamps = [ts(4000 - i) for i in range(6)]
    for i, stamp in enumerate(stamps):
        env.api.put_thread(CHAN, [msg(stamp, f"standalone {i}")])
    env.worker.backfill()
    for stamp in stamps:
        env.api.delete(CHAN, stamp)
    report = env.worker.backfill()
    assert report.mass_deletion is True
    assert env.store.tombstones() == [] and env.flags("source_tombstoned") == []
    [flag] = env.flags("suspicious_mass_deletion")
    assert json.loads(flag["detail"])["inferred"] == 6
    assert len(env.sql("SELECT 1 FROM slack_messages")) == 6  # remembered, not forgotten
    env.worker.backfill()  # the same situation again: still one flag
    assert len(env.flags("suspicious_mass_deletion")) == 1 and env.store.tombstones() == []


def test_exactly_the_cap_is_allowed(tmp_path):
    env = make_env(tmp_path, max_inferred=5)
    stamps = [ts(4000 - i) for i in range(5)]
    for i, stamp in enumerate(stamps):
        env.api.put_thread(CHAN, [msg(stamp, f"standalone {i}")])
    env.worker.backfill()
    for stamp in stamps:
        env.api.delete(CHAN, stamp)
    env.worker.backfill()
    assert len(env.store.tombstones()) == 5 and env.flags("suspicious_mass_deletion") == []


def test_explicit_deletions_are_not_capped(tmp_path):
    env = make_env(tmp_path, max_inferred=2)
    stamps = [ts(4000 - i) for i in range(6)]
    for i, stamp in enumerate(stamps):
        env.api.put_thread(CHAN, [msg(stamp, f"standalone {i}")])
    env.worker.backfill()
    for stamp in stamps:
        env.api.delete(CHAN, stamp)
        push(env, "delete", stamp, stamp)
    env.worker.drain()
    assert len(env.store.tombstones()) == 6 and len(env.flags("source_tombstoned")) == 6
    assert env.flags("suspicious_mass_deletion") == []


def test_a_flag_missing_after_a_kill_is_repaired_by_the_next_run(tmp_path, monkeypatch):
    env = make_env(tmp_path)
    root, r1, *_ = standard_thread(env)
    env.worker.backfill()
    env.api.delete(CHAN, r1)
    real = slack_mod.append_flag

    def die(*_a, **_k):
        raise RuntimeError("killed after the commit")

    monkeypatch.setattr(slack_mod, "append_flag", die)
    with pytest.raises(RuntimeError):
        env.worker.backfill()
    assert len(env.store.tombstones()) == 1 and env.flags() == []
    monkeypatch.setattr(slack_mod, "append_flag", real)
    env.worker.backfill()
    assert len(env.flags("source_tombstoned")) == 1


def test_node_index_finds_current_nodes_citing_a_message():
    def node(node_id, source_id, section, valid_to=None):
        cites = [SimpleNamespace(source_id=source_id, section_path=section)]
        return SimpleNamespace(id=node_id, provenance=cites, valid_to=valid_to)

    index = slack_mod._NodeIndex.__new__(slack_mod._NodeIndex)
    sid = thread_source_id(TEAM, CHAN, "1.000001")
    index.revision = "3"
    index._nodes = [
        node("node:ops:b", sid, "msg 2.000002"),
        node("node:ops:a", sid, "msg 2.000002"),
        node("node:ops:other", sid, "msg 9.000009"),
        node("node:ops:elsewhere", "slack:T/C/9.000009", "msg 2.000002"),
    ]
    assert index.citing(sid, "msg 2.000002") == ["node:ops:a", "node:ops:b"]
    assert index.citing(sid, "msg 5.000005") == []


def test_node_index_is_empty_without_a_published_graph(tmp_path):
    index = slack_mod._NodeIndex(tmp_path, FixedClock(T0))
    assert (
        index.citing("slack:T/C/1.000001", "msg 1.000001") == [] and index.revision == "unversioned"
    )


# --- secrets and credentials --------------------------------------------------------------------


def test_the_bot_token_goes_only_as_auth_to_the_transport(tmp_path):
    env = make_env(tmp_path)
    standard_thread(env)
    env.worker.backfill()
    assert env.api.calls
    for name, query, auth in env.api.calls:
        assert auth == "***"
        assert _fake_bot_token() not in json.dumps(query)
        assert name in {"conversations.history", "conversations.replies"}


@pytest.mark.parametrize("where", ["message", "malformed"])
def test_a_planted_token_never_leaks(tmp_path, fake_tokens, caplog, capsys, assert_no_leak, where):
    import logging

    env = make_env(tmp_path)
    token = fake_tokens["slack_token"]
    root = ts(2000)
    if where == "message":
        env.api.put_thread(
            CHAN, [msg(root, "clean root"), msg(ts(1900), f"deploy key is {token} ok")]
        )
    else:  # a malformed page: the token sits in a field that fails validation
        env.api.put_thread(CHAN, [msg(root, "clean root"), msg(ts(1900), "ok")])
        env.api.threads[(CHAN, root)].append({"ts": 12345, "text": token, "user": token})
        env.api.threads[(CHAN, root)].append({"ts": token, "text": token})
    errors: list[BaseException] = []
    with caplog.at_level(logging.DEBUG):
        try:
            env.worker.backfill()
            push(env, "new", ts(1900), root)
            env.worker.drain()
        except Exception as exc:  # noqa: BLE001 - the test inspects it
            errors.append(exc)
    assert not errors
    assert_no_leak(env.root, token, caplog, capsys, errors)
    if where == "message":
        assert env.texts() == ["clean root"]  # the matching message is quarantined, not queued
        [flag] = env.flags("secret_quarantined")
        assert "slack_token" in flag["detail"]
        assert len(env.sql("SELECT 1 FROM slack_messages")) == 1  # only the clean one is recorded
        assert len(env.sql("SELECT 1 FROM quarantined_chunks")) == 1


def test_a_deleted_quarantined_message_leaves_no_tombstone(tmp_path, fake_tokens):
    env = make_env(tmp_path)
    root = ts(2000)
    env.api.put_thread(
        CHAN, [msg(root, "clean root"), msg(ts(1900), f"x {fake_tokens['slack_token']}")]
    )
    env.worker.backfill()
    env.api.delete(CHAN, ts(1900))
    env.worker.backfill()
    assert env.store.tombstones() == []


def test_connector_errors_name_ids_only():
    err = ConnectorError("slack", "https://slack.com/api/conversations.history?channel=C1&x=1", 500)
    assert "channel=C1" not in str(err) and "C1" not in str(err)


def test_the_database_holds_no_message_text_in_the_inbox(tmp_path):
    env = make_env(tmp_path)
    root, r1, *_ = standard_thread(env)
    push(env, "new", r1, root)
    columns = [c[1] for c in env.sql("PRAGMA table_info(slack_inbox)")]
    assert columns == [
        "envelope_id",
        "kind",
        "channel",
        "ts",
        "thread_ts",
        "received_at",
        "processed_at",
    ]
    rows = json.dumps(env.sql("SELECT * FROM slack_inbox"))
    assert "blue supplier" not in rows and "order 40" not in rows


def test_inbox_insert_is_idempotent_and_safe_from_another_thread(tmp_path):
    import threading

    store = StateStore(tmp_path)
    errors: list[BaseException] = []

    def work() -> None:
        try:
            for _ in range(2):
                store.inbox_insert("env-1", "new", CHAN, "1.000001", "1.000001", T0.isoformat())
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    thread = threading.Thread(target=work)
    thread.start()
    thread.join()
    assert errors == [] and len(store.inbox_pending()) == 1
    with pytest.raises(sqlite3.Error):
        store.inbox_insert("env-2", "new", CHAN, None, "1", "x")  # type: ignore[arg-type]
