"""Keyed quarantine hashes (R338, OPR.0.3.0.5): HMAC-SHA256 under a per-instance 0600 key.

A source id or section path can itself be the secret, so a plain sha256 of it is a confirmation
oracle. Every identity hash stored about a quarantined chunk is keyed instead.
"""

import hashlib
import hmac
import logging
import os
import sqlite3
import stat
import subprocess
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path

import pytest

from hakf.connectors.base import SourceConnector, StateStore
from hakf.connectors.keyed import (
    KEY_RELPATH,
    MissingInstanceKey,
    instance_key,
    keyed_sha256,
)
from hakf.connectors.scanner import SCANNER_VERSION, scan
from hakf.core.clock import FixedClock
from hakf.core.models import SourceEnvelope
from hakf.curate.stage_a import StageA
from hakf.queue.flags import read_flags

REPO = Path(__file__).resolve().parents[2]
T0 = datetime(2026, 11, 25, 12, 0, 0, tzinfo=timezone.utc)


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()


class Stub(SourceConnector):
    """A connector yielding fixed envelopes: lets a test choose the source id and the path."""

    def __init__(self, *envelopes: SourceEnvelope) -> None:
        super().__init__()
        self._envelopes = envelopes

    @property
    def connector_id(self) -> str:
        return "stub"

    def scan(self):
        yield from self._envelopes


def _env(
    source_id="stub:one", path="one.md", text="# Notes\n\nA clean paragraph.\n"
) -> SourceEnvelope:
    return SourceEnvelope(
        source_id=source_id,
        source_type="doc",
        acl_scopes=["instance"],
        path=path,
        text=text,
        sha256="0" * 64,
        fetched_at=T0,
    )


def _stage(tmp_path, name="inst"):
    inst = tmp_path / name
    inst.mkdir()
    return inst, StageA(inst, clock=FixedClock(T0))


def _quarantine_rows(inst):
    db = sqlite3.connect(inst / "queue" / "state" / "connector_state.sqlite")
    try:
        return db.execute("SELECT * FROM quarantined_chunks ORDER BY chunk_hash").fetchall()
    finally:
        db.close()


def _all_bytes(inst) -> dict[str, bytes]:
    """Every file under the instance except the key itself (the sqlite file, -wal, -shm, flags)."""
    return {
        str(p.relative_to(inst)): p.read_bytes()
        for p in sorted(inst.rglob("*"))
        if p.is_file() and p.name != "instance_hmac.key"
    }


# --- the key ------------------------------------------------------------------------------------


def test_the_key_is_created_on_first_use_with_32_random_bytes_and_mode_0600(tmp_path):
    assert not (tmp_path / KEY_RELPATH).exists()
    key = instance_key(tmp_path)
    path = tmp_path / "queue" / "state" / "instance_hmac.key"
    assert KEY_RELPATH == Path("queue/state/instance_hmac.key")
    assert len(key) == 32 and path.read_bytes() == key
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert instance_key(tmp_path) == key  # read, not recreated


def test_the_key_is_0600_even_under_a_permissive_umask(tmp_path):
    old = os.umask(0)
    try:
        instance_key(tmp_path)
    finally:
        os.umask(old)
    assert stat.S_IMODE((tmp_path / KEY_RELPATH).stat().st_mode) == 0o600


def test_two_instances_get_different_keys(tmp_path):
    assert instance_key(tmp_path / "a") != instance_key(tmp_path / "b")


def test_concurrent_first_use_settles_on_one_key(tmp_path):
    keys, barrier = [], threading.Barrier(8)

    def grab():
        barrier.wait()
        keys.append(instance_key(tmp_path))

    threads = [threading.Thread(target=grab) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(keys) == 8 and len(set(keys)) == 1
    assert [p.name for p in (tmp_path / "queue" / "state").iterdir()] == ["instance_hmac.key"]


def test_keyed_sha256_is_hmac_sha256_hex_of_the_value(tmp_path):
    key = instance_key(tmp_path)
    got = keyed_sha256(tmp_path, "some value")
    assert got == hmac.new(key, b"some value", hashlib.sha256).hexdigest()
    assert got != _sha("some value") and len(got) == 64
    assert keyed_sha256(tmp_path, "some value") == got
    assert keyed_sha256(tmp_path, "other") != got
    assert keyed_sha256(tmp_path / "elsewhere", "some value") != got


def test_a_wrong_sized_or_unreadable_key_is_refused_never_replaced(tmp_path):
    path = tmp_path / KEY_RELPATH
    path.parent.mkdir(parents=True)
    path.write_bytes(b"too short")
    with pytest.raises(MissingInstanceKey):
        instance_key(tmp_path)
    assert path.read_bytes() == b"too short"
    path.unlink()
    path.symlink_to(tmp_path / "elsewhere")
    with pytest.raises(MissingInstanceKey):
        instance_key(tmp_path)


def test_the_key_never_reaches_a_log_or_an_exception(tmp_path, caplog, capsys):
    with caplog.at_level(logging.DEBUG):
        key = instance_key(tmp_path)
        keyed_sha256(tmp_path, "x")
    out = capsys.readouterr()
    for form in (key.hex(), key.hex().upper(), repr(key), str(key)):
        assert form not in caplog.text and form not in out.out + out.err
    path = tmp_path / KEY_RELPATH
    path.write_bytes(b"short")
    with pytest.raises(MissingInstanceKey) as caught:
        instance_key(tmp_path)
    assert key.hex() not in str(caught.value) + repr(caught.value)


# --- Stage A stores keyed values only -----------------------------------------------------------


def test_the_quarantine_row_and_the_flag_id_are_keyed(tmp_path, fake_tokens):
    token = fake_tokens["github_token"]
    inst, stage = _stage(tmp_path)
    env = _env(text=f"# Notes\n\nFirst clean.\n\nA pasted value:\n\n{token}\n")
    stage.ingest(Stub(env))
    (row,) = _quarantine_rows(inst)
    chunk_hash, connector, source_h, section_h, pattern, version, _ts = row
    from hakf.connectors.chunking import chunk_envelope

    leaky = next(c for c in chunk_envelope(env) if token in c.text)
    assert chunk_hash == keyed_sha256(inst, leaky.chunk_hash) != leaky.chunk_hash
    assert source_h == keyed_sha256(inst, env.source_id) != _sha(env.source_id)
    assert section_h == keyed_sha256(inst, "Notes") != _sha("Notes")  # keyed although it was clean
    assert (connector, pattern, version) == ("stub", "github_token", SCANNER_VERSION)
    (flag,) = read_flags(inst)
    digest = keyed_sha256(inst, env.source_id + str(SCANNER_VERSION))[:16]
    assert flag["flag_id"] == f"flag:secret-quarantined:{digest}"
    plain = _sha(_sha(env.source_id) + str(SCANNER_VERSION))[:16]
    assert plain not in flag["flag_id"]


def test_the_flag_is_still_deduplicated_within_one_instance(tmp_path, fake_tokens):
    inst, stage = _stage(tmp_path)
    env = _env(text=f"# N\n\n{fake_tokens['github_token']}\n\n{fake_tokens['slack_token']}\n")
    stage.ingest(Stub(env))
    stage.ingest(Stub(env))
    assert len(read_flags(inst)) == 1 and len(_quarantine_rows(inst)) == 2


def test_two_instances_store_different_values_for_the_same_chunk(tmp_path, fake_tokens):
    env = _env(text=f"# N\n\n{fake_tokens['github_token']}\n")
    stored, flags = [], []
    for name in ("one", "two"):
        inst, stage = _stage(tmp_path, name)
        stage.ingest(Stub(env))
        (row,) = _quarantine_rows(inst)
        stored.append(row[0:1] + row[2:4])
        flags.append(read_flags(inst)[0]["flag_id"])
    assert not set(stored[0]) & set(stored[1]) and flags[0] != flags[1]


def test_a_clean_ingest_creates_no_key_and_a_quarantine_creates_it(tmp_path, fake_tokens):
    inst, stage = _stage(tmp_path)
    stage.ingest(Stub(_env()))
    assert not (inst / KEY_RELPATH).exists()
    stage.ingest(Stub(_env(source_id="stub:two", text=f"# N\n\n{fake_tokens['github_token']}\n")))
    assert stat.S_IMODE((inst / KEY_RELPATH).stat().st_mode) == 0o600


_SINGLE_LINE = [
    "slack_token", "slack_app_token", "slack_webhook", "github_token", "github_pat", "gitlab_pat",
    "anthropic_key", "sk_key", "stripe_key", "hf_token", "aws_access_key", "google_api_key",
    "npm_token", "pypi_token", "private_key", "jwt", "url_credentials", "high_entropy",
]  # fmt: skip


def _candidates(*values: str) -> set[str]:
    """Every plain hash form an old implementation stored: sha256, its first 16 hex, flag ids."""
    out = set()
    for v in values:
        digest = _sha(v)
        out |= {digest, digest[:16], _sha(digest + str(SCANNER_VERSION))[:16]}
    return out


def _assert_no_plain_hash(inst, plain: set[str], token: str):
    for name, data in _all_bytes(inst).items():
        for needle in plain | {token}:
            assert needle.encode() not in data, f"a plain value reached {name}"


@pytest.mark.parametrize("shape", sorted(set(_SINGLE_LINE) | {"pem_body", "oversize"}))
def test_a_source_id_that_is_a_secret_leaves_no_plain_hash(tmp_path, fake_tokens, shape):
    token = fake_tokens[shape]
    inst, stage = _stage(tmp_path)
    env = _env(source_id=token, path="notes.md")
    assert scan(token) and stage.ingest(Stub(env)) == []
    assert _quarantine_rows(inst)
    plain = _candidates(token, "Notes")
    _assert_no_plain_hash(inst, plain, token)


@pytest.mark.parametrize("shape", _SINGLE_LINE)
def test_a_section_path_that_is_a_secret_leaves_no_plain_hash(tmp_path, fake_tokens, shape):
    token = fake_tokens[shape]
    inst, stage = _stage(tmp_path)
    env = _env(text=f"# {token}\n\nA paragraph under the secret heading.\n")
    assert scan(token) and stage.ingest(Stub(env)) == []
    assert _quarantine_rows(inst)
    _assert_no_plain_hash(inst, _candidates(token, env.source_id), token)


def test_the_plain_chunk_hash_of_a_quarantined_chunk_is_not_stored(tmp_path, fake_tokens):
    from hakf.connectors.chunking import chunk_envelope

    token = fake_tokens["github_token"]
    inst, stage = _stage(tmp_path)
    env = _env(text=f"# Notes\n\nclean paragraph\n\n{token}\n")
    leaky = next(c for c in chunk_envelope(env) if token in c.text)
    stage.ingest(Stub(env))
    for name, data in _all_bytes(inst).items():
        assert leaky.chunk_hash.encode() not in data, f"the plain chunk hash reached {name}"


def test_the_key_never_appears_in_the_state_the_flags_or_the_output(
    tmp_path, fake_tokens, caplog, capsys
):
    inst, stage = _stage(tmp_path)
    with caplog.at_level(logging.DEBUG):
        stage.ingest(Stub(_env(text=f"# N\n\n{fake_tokens['github_token']}\n")))
    key = (inst / KEY_RELPATH).read_bytes()
    for name, data in _all_bytes(inst).items():
        assert key not in data and key.hex().encode() not in data, name
    out = capsys.readouterr()
    assert key.hex() not in caplog.text + out.out + out.err
    assert stat.S_IMODE((inst / KEY_RELPATH).stat().st_mode) == 0o600


# --- the migration marker -----------------------------------------------------------------------

_OLD_QUARANTINE = (
    "CREATE TABLE quarantined_chunks (chunk_hash TEXT PRIMARY KEY, connector_id TEXT NOT NULL,"
    " source_id_sha256 TEXT NOT NULL, section_path_sha256 TEXT NOT NULL, pattern_id TEXT NOT NULL,"
    " scanner_version INTEGER NOT NULL, ts TEXT NOT NULL)"
)


def _old_instance(root: Path) -> Path:
    path = root / "queue" / "state" / "connector_state.sqlite"
    path.parent.mkdir(parents=True)
    db = sqlite3.connect(path)
    db.execute(_OLD_QUARANTINE)
    db.execute(
        "INSERT INTO quarantined_chunks"
        " VALUES ('plain1', 'c', 'plainsrc', 'plainsec', 'github_token', 1, 't')"
    )
    db.commit()
    db.close()
    return path


def test_the_migration_deletes_old_rows_once_and_sets_the_marker(tmp_path):
    path = _old_instance(tmp_path)
    StateStore(tmp_path).close()
    db = sqlite3.connect(path)
    assert db.execute("SELECT COUNT(*) FROM quarantined_chunks").fetchone() == (0,)
    assert db.execute("SELECT value FROM state_meta WHERE key='keyed_hash'").fetchone() == ("1",)
    db.execute("INSERT INTO quarantined_chunks VALUES ('k1','c','s','p','github_token',1,'t')")
    db.commit()
    db.close()
    StateStore(tmp_path).close()  # the marker is present: nothing is deleted again
    db = sqlite3.connect(path)
    assert db.execute("SELECT chunk_hash FROM quarantined_chunks").fetchall() == [("k1",)]
    db.close()


def test_a_fresh_store_sets_the_marker_and_the_migrated_rows_are_rederived_keyed(
    tmp_path, fake_tokens
):
    path = _old_instance(tmp_path)
    stage = StageA(tmp_path, clock=FixedClock(T0))
    stage.ingest(Stub(_env(text=f"# N\n\n{fake_tokens['github_token']}\n")))
    rows = _quarantine_rows(tmp_path)
    assert len(rows) == 1 and rows[0][0] != "plain1" and path.exists()


def test_the_key_file_is_not_deleted_by_the_migration(tmp_path):
    _old_instance(tmp_path)
    key = instance_key(tmp_path)
    StateStore(tmp_path).close()
    assert (tmp_path / KEY_RELPATH).read_bytes() == key


# --- fail closed --------------------------------------------------------------------------------


def test_a_missing_key_with_quarantine_rows_refuses_and_is_not_recreated(tmp_path, fake_tokens):
    inst, stage = _stage(tmp_path)
    stage.ingest(Stub(_env(text=f"# N\n\n{fake_tokens['github_token']}\n")))
    rows_before = _quarantine_rows(inst)
    (inst / KEY_RELPATH).unlink()
    with pytest.raises(MissingInstanceKey) as caught:
        stage.ingest(Stub(_env(source_id="stub:other")))  # even a clean source is refused
    assert not (inst / KEY_RELPATH).exists()
    assert _quarantine_rows(inst) == rows_before
    assert fake_tokens["github_token"] not in str(caught.value)


def test_a_missing_key_with_no_rows_is_created_on_the_first_hit(tmp_path, fake_tokens):
    inst, stage = _stage(tmp_path)
    stage.ingest(Stub(_env()))  # clean, no rows, no key: fine
    assert not (inst / KEY_RELPATH).exists()
    stage.ingest(Stub(_env(source_id="stub:t", text=f"# N\n\n{fake_tokens['jwt']}\n")))
    assert (inst / KEY_RELPATH).stat().st_size == 32 and len(_quarantine_rows(inst)) == 1


def test_purged_rows_also_need_the_key(tmp_path):
    """Slice 09 adds purged_* tables; a row in any of them makes a missing key fatal."""
    inst, stage = _stage(tmp_path)
    stage.store._db.execute(
        "CREATE TABLE purged_chunks (chunk_hash TEXT PRIMARY KEY, purge_id TEXT)"
    )
    stage.store._db.execute("INSERT INTO purged_chunks VALUES ('h', 'p')")
    with pytest.raises(MissingInstanceKey):
        stage.ingest(Stub(_env()))


# --- git never sees the key ---------------------------------------------------------------------


def _check_ignore(path: Path) -> int:
    return subprocess.run(
        ["git", "check-ignore", "-q", str(path)], cwd=REPO, capture_output=True
    ).returncode


def test_the_key_path_is_git_ignored_at_the_example_path_and_at_any_depth():
    assert _check_ignore(REPO / "examples/reaction-screening/queue/state/instance_hmac.key") == 0
    with tempfile.TemporaryDirectory(dir=REPO, prefix=".tmp-instance-") as tmp:
        key = Path(tmp) / "queue" / "state" / "instance_hmac.key"
        assert _check_ignore(key) == 0
        assert _check_ignore(Path(tmp) / "queue" / "state" / "connector_state.sqlite") == 0
    assert _check_ignore(REPO / "examples/reaction-screening/queue/flags/flags.jsonl") != 0


def test_nothing_tracked_lives_under_a_queue_state_directory():
    tracked = subprocess.run(
        ["git", "ls-files"], cwd=REPO, capture_output=True, text=True, check=True
    ).stdout.splitlines()
    assert [p for p in tracked if "/queue/state/" in "/" + p] == []
