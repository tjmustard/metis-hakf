"""Stage A: exactly-once enqueueing, crash safety, R14 flags."""

import json
import subprocess
import sys
import textwrap
from datetime import datetime, timezone
from pathlib import Path

import pytest

from hakf.connectors.base import StateStore
from hakf.connectors.config import ConnectorsConfig, RootConfig
from hakf.connectors.local_fs import LocalFsConnector
from hakf.core.clock import FixedClock
from hakf.curate.stage_a import StageA
from hakf.queue.flags import flags_path

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "sources"


def _clock():
    return FixedClock(datetime(2026, 1, 1, tzinfo=timezone.utc))


def _setup(tmp_path, source_type="doc", fault=None):
    inst, src = tmp_path / "inst", tmp_path / "src"
    inst.mkdir()
    src.mkdir()
    (src / "doc.md").write_text((FIXTURES / "release.md").read_text())
    cfg = ConnectorsConfig(roots=[RootConfig(path=str(src), source_type=source_type)])
    conn = LocalFsConnector(inst, cfg, _clock())
    return inst, src, conn, StageA(inst, clock=_clock(), fault=fault)


def test_reingest_unchanged_enqueues_nothing(tmp_path):
    _inst, _src, conn, stage = _setup(tmp_path)
    first = stage.ingest(conn)
    assert len(first) == 4
    assert stage.ingest(conn) == []
    assert all(i.state == "pending" and i.payload["source_type"] == "doc" for i in first)


def test_editing_one_paragraph_enqueues_one(tmp_path):
    _inst, src, conn, stage = _setup(tmp_path)
    stage.ingest(conn)
    doc = src / "doc.md"
    doc.write_text(doc.read_text().replace("First, tag the commit.", "First, sign the tag."))
    (item,) = stage.ingest(conn)
    assert item.payload["text"] == "First, sign the tag."


def test_watermark_persists(tmp_path):
    inst, _src, conn, stage = _setup(tmp_path)
    stage.ingest(conn)
    assert StateStore(inst).get_cursor("local_fs", "scan") is not None


def test_fault_leaves_no_rows_and_rerun_enqueues_once(tmp_path):
    def boom():
        raise RuntimeError("fault")

    inst, _src, conn, stage = _setup(tmp_path, fault=boom)
    with pytest.raises(RuntimeError):
        stage.ingest(conn)
    assert StateStore(inst).work_items() == []
    assert StateStore(inst).get_cursor("local_fs", "scan") is None
    stage.fault = None
    assert len(stage.ingest(conn)) == 4
    assert len(StateStore(inst).work_items()) == 4


def test_hard_crash_before_commit_leaves_no_rows(tmp_path):
    inst, src, conn, stage = _setup(tmp_path)
    script = textwrap.dedent(
        f"""
        import os
        from datetime import datetime, timezone
        from hakf.connectors.config import ConnectorsConfig, RootConfig
        from hakf.connectors.local_fs import LocalFsConnector
        from hakf.core.clock import FixedClock
        from hakf.curate.stage_a import StageA

        clock = FixedClock(datetime(2026, 1, 1, tzinfo=timezone.utc))
        cfg = ConnectorsConfig(roots=[RootConfig(path={str(src)!r}, source_type="doc")])
        StageA({str(inst)!r}, clock=clock, fault=lambda: os._exit(1)).ingest(
            LocalFsConnector({str(inst)!r}, cfg, clock)
        )
        """
    )
    proc = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True)
    assert proc.returncode == 1, proc.stderr
    assert StateStore(inst).work_items() == []
    assert len(stage.ingest(conn)) == 4
    hashes = [i.chunk_hash for i in StateStore(inst).work_items()]
    assert len(hashes) == len(set(hashes)) == 4


def _flags(inst):
    path = flags_path(inst)
    return [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []


def test_unratified_decision_record_is_doc_with_one_flag(tmp_path):
    inst, _src, conn, stage = _setup(tmp_path, source_type="decision_record")
    items = stage.ingest(conn)
    assert {i.payload["source_type"] for i in items} == {"doc"}
    (flag,) = _flags(inst)
    assert flag["kind"] == "ratification_missing" and flag["effective_scopes"] == ["instance"]
    stage.ingest(conn)  # nothing new, no second flag
    assert len(_flags(inst)) == 1


def test_ratified_decision_record_keeps_type(tmp_path):
    from hakf.core.canon import append_ratification, sha256_file
    from hakf.instance import init_instance

    inst, src, conn, stage = _setup(tmp_path, source_type="decision_record")
    init_instance(inst / "i", "human:tj", lambda _s: True)  # a Canon to hash for the record
    sha = sha256_file(src / "doc.md")
    append_ratification(
        inst / "i", kind="source", actor="human:tj", path="doc.md", sha256=sha, reason="t"
    )
    conn.instance_root = inst / "i"
    stage.root = inst / "i"
    items = stage.ingest(conn)
    assert {i.payload["source_type"] for i in items} == {"decision_record"}
    assert _flags(inst / "i") == []


def _synth_id(item, inst):
    from hakf.core.models import SourceEnvelope
    from hakf.curate.synth import TemplateFillSynthesizer

    src = SourceEnvelope(
        source_id=item.payload["source_id"],
        source_type="doc",
        acl_scopes=["instance"],
        path=item.payload["path"],
        text=item.payload["text"],
        sha256=item.payload["source_sha256"],
        fetched_at=_clock().now(),
    )
    return TemplateFillSynthesizer._identity(None, src, item.payload)[0]


def test_domain_reaches_the_meta_and_the_node_id(tmp_path):
    inst, src, _conn, stage = _setup(tmp_path)
    cfg = ConnectorsConfig(roots=[RootConfig(path=str(src), source_type="doc", domain="chem")])
    items = stage.ingest(LocalFsConnector(inst, cfg, _clock()))
    assert items and all(i.payload["domain"] == "chem" for i in items)
    assert _synth_id(items[0], inst).startswith("node:chem:")


def test_unset_domain_adds_no_meta_key_and_keeps_general(tmp_path):
    inst, _src, conn, stage = _setup(tmp_path)
    items = stage.ingest(conn)
    assert all("domain" not in i.payload for i in items)
    assert _synth_id(items[0], inst).startswith("node:general:")


# --- the secret scanner in Stage A (OPR.0.3.0.2) -------------------------------------------------

import hashlib  # noqa: E402
import logging  # noqa: E402
import sqlite3  # noqa: E402

from hakf.connectors.keyed import keyed_sha256  # noqa: E402
from hakf.connectors.scanner import SCANNER_VERSION, scan  # noqa: E402

LEAKY = [
    "slack_token", "slack_app_token", "slack_webhook", "github_token", "github_pat", "gitlab_pat",
    "anthropic_key", "sk_key", "stripe_key", "hf_token", "aws_access_key", "google_api_key",
    "npm_token", "pypi_token", "private_key", "pem_body", "jwt", "url_credentials", "high_entropy",
]  # fmt: skip


def _secret_setup(tmp_path, token, where="text"):
    inst, src = tmp_path / "inst", tmp_path / "src"
    inst.mkdir()
    src.mkdir()
    name = f"{token}.md" if where == "path" else "doc.md"
    body = "# Notes\n\nFirst clean paragraph.\n\nSecond clean paragraph.\n"
    if where == "text":
        body += f"\nA pasted value:\n\n{token}\n"
    if where == "heading":
        body += f"\n## {token}\n\nUnder a heading.\n"
    (src / name).write_text(body)
    cfg = ConnectorsConfig(roots=[RootConfig(path=str(src), source_type="doc")])
    return inst, LocalFsConnector(inst, cfg, _clock()), StageA(inst, clock=_clock())


def _rows(inst, table):
    db = sqlite3.connect(inst / "queue" / "state" / "connector_state.sqlite")
    try:
        return db.execute(f"SELECT * FROM {table}").fetchall()  # noqa: S608 - fixed names
    finally:
        db.close()


@pytest.mark.parametrize("pattern_id", LEAKY)
def test_a_secret_is_quarantined_and_never_leaks(
    tmp_path, fake_tokens, pattern_id, caplog, capsys, assert_no_leak
):
    token = fake_tokens[pattern_id]
    assert scan(token)
    inst, conn, stage = _secret_setup(tmp_path, token)
    with caplog.at_level(logging.DEBUG):
        items = stage.ingest(conn)
        stage.ingest(conn)  # a quarantined chunk is re-scanned each run: still no second flag
    assert all(token not in i.payload["text"] for i in items)
    (flag,) = _flags(inst)
    assert flag["kind"] == "secret_quarantined"
    detail = json.loads(flag["detail"])
    assert detail["count"] >= 1 and pattern_id in detail["pattern_ids"]
    assert flag["flag_id"].startswith("flag:secret-quarantined:")
    quarantined = _rows(inst, "quarantined_chunks")
    assert len(quarantined) == detail["count"]
    hashes = {r[0] for r in quarantined}
    assert not hashes & {r[0] for r in _rows(inst, "processed_chunks")}
    assert not hashes & {r[1] for r in _rows(inst, "work_items")}
    for row in quarantined:
        assert row[5] == SCANNER_VERSION and len(row[2]) == len(row[3]) == 64
    assert_no_leak(inst, token, caplog, capsys)


def test_the_quarantine_row_has_hashes_and_the_first_hit(tmp_path, fake_tokens):
    inst, conn, stage = _secret_setup(tmp_path, fake_tokens["github_token"])
    stage.ingest(conn)
    (row,) = _rows(inst, "quarantined_chunks")
    env = next(iter(conn.scan()))
    # R338: the stored hashes are HMAC-SHA256 under the instance key, never a plain sha256
    assert (
        row[2]
        == keyed_sha256(inst, env.source_id)
        != hashlib.sha256(env.source_id.encode()).hexdigest()
    )
    assert row[3] == keyed_sha256(inst, "Notes") != hashlib.sha256(b"Notes").hexdigest()
    assert row[4] == "github_token" and row[1] == "local_fs"


def test_only_the_leaking_chunk_is_withheld(tmp_path, fake_tokens):
    inst, conn, stage = _secret_setup(tmp_path, fake_tokens["github_token"])
    items = stage.ingest(conn)
    assert items and not any("FAKE" in i.payload["text"] for i in items)
    assert len(_rows(inst, "quarantined_chunks")) == 1


def test_flag_text_holds_no_content(tmp_path, fake_tokens):
    inst, conn, stage = _secret_setup(tmp_path, fake_tokens["slack_token"])
    stage.ingest(conn)
    (flag,) = _flags(inst)
    assert set(json.loads(flag["detail"])) == {"count", "pattern_ids"}
    assert flag["node_refs"] == [] and flag["effective_scopes"] == ["instance"]


def test_a_secret_in_the_path_quarantines_the_whole_source(
    tmp_path, fake_tokens, caplog, capsys, assert_no_leak
):
    token = fake_tokens["github_token"]
    inst, conn, stage = _secret_setup(tmp_path, token, where="path")
    with caplog.at_level(logging.DEBUG):
        assert stage.ingest(conn) == []
    assert _rows(inst, "work_items") == [] and len(_rows(inst, "quarantined_chunks")) >= 1
    assert_no_leak(inst, token, caplog, capsys)


def test_a_secret_in_a_heading_is_quarantined(
    tmp_path, fake_tokens, caplog, capsys, assert_no_leak
):
    token = fake_tokens["slack_app_token"]
    inst, conn, stage = _secret_setup(tmp_path, token, where="heading")
    with caplog.at_level(logging.DEBUG):
        stage.ingest(conn)
    assert len(_rows(inst, "quarantined_chunks")) >= 1
    assert_no_leak(inst, token, caplog, capsys)


def test_a_secret_in_meta_is_quarantined(tmp_path, fake_tokens, caplog, capsys, assert_no_leak):
    token = fake_tokens["hf_token"]
    inst, conn, stage = _secret_setup(tmp_path, token, where="none")
    real = conn.scan

    def scan_with_meta():
        for env in real():
            yield env.model_copy(update={"acl_scopes": [token]})

    conn.scan = scan_with_meta
    with caplog.at_level(logging.DEBUG):
        assert stage.ingest(conn) == []
    assert len(_rows(inst, "quarantined_chunks")) >= 1
    assert_no_leak(inst, token, caplog, capsys)
    (flag,) = _flags(inst)
    assert flag["effective_scopes"] and token not in json.dumps(flag)


def test_the_flag_scope_is_independent_of_the_secret(tmp_path, fake_tokens):
    """A flagged scope becomes a fixed marker: different secrets give an identical flag."""
    seen = []
    for i, key in enumerate(("hf_token", "github_pat")):
        token = fake_tokens[key]
        (tmp_path / str(i)).mkdir()
        inst, conn, stage = _secret_setup(tmp_path / str(i), token, where="none")
        real = conn.scan

        def scan_with_meta(real=real, token=token):
            for env in real():
                yield env.model_copy(update={"acl_scopes": [token]})

        conn.scan = scan_with_meta
        stage.ingest(conn)
        (flag,) = _flags(inst)
        seen.append((flag["effective_scopes"], flag["detail"]))
    assert seen[0][0] == seen[1][0] == ["quarantined"]


def test_quarantine_and_enqueue_are_one_transaction(tmp_path, fake_tokens):
    def boom():
        raise RuntimeError("fault")

    inst, conn, stage = _secret_setup(tmp_path, fake_tokens["github_token"])
    stage.fault = boom
    with pytest.raises(RuntimeError):
        stage.ingest(conn)
    assert _rows(inst, "quarantined_chunks") == [] and _rows(inst, "work_items") == []
    stage.fault = None
    stage.ingest(conn)
    assert len(_rows(inst, "quarantined_chunks")) == 1 and _rows(inst, "work_items")


def test_a_clean_source_writes_no_quarantine_and_no_secret_flag(tmp_path):
    inst, _src, conn, stage = _setup(tmp_path)
    assert len(stage.ingest(conn)) == 4
    assert _rows(inst, "quarantined_chunks") == [] and _flags(inst) == []
