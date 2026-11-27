"""SourceConnector, StateStore, chunking and local_fs (R14, R15, R17)."""

import builtins
import os
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from hakf.connectors.base import SourceConnector, StateStore
from hakf.connectors.chunking import chunk_markdown, chunk_source, chunk_text, chunk_vtt
from hakf.connectors.config import ConnectorsConfig, RootConfig, load_connectors_config
from hakf.connectors.local_fs import LocalFsConnector, is_denied
from hakf.core.clock import FixedClock
from hakf.errors import MissingExtra

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "sources"
CLOCK = FixedClock(datetime(2026, 1, 1, tzinfo=timezone.utc))


def _fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_markdown_sections_and_paragraphs():
    chunks = chunk_markdown("s", _fixture("release.md"))
    assert [(c.section_path, c.text) for c in chunks] == [
        ("Release process", "Intro paragraph about releases."),
        ("Release process > Steps", "First, tag the commit."),
        ("Release process > Steps", "Second, publish the artefacts."),
        ("Release process > Steps > Rollback", "Revert the tag and notify the owner."),
    ]


def test_markdown_frontmatter_is_not_a_chunk():
    assert all("source_type" not in c.text for c in chunk_markdown("s", _fixture("release.md")))


def test_editing_one_paragraph_changes_exactly_one_hash():
    before = {c.chunk_hash for c in chunk_markdown("s", _fixture("release.md"))}
    edited = _fixture("release.md").replace("First, tag the commit.", "First, sign the tag.")
    after = {c.chunk_hash for c in chunk_markdown("s", edited)}
    assert len(before - after) == 1 and len(after - before) == 1


def test_hash_ignores_trailing_whitespace_and_cr():
    a = chunk_text("s", "one  \r\ntwo\r\n")
    b = chunk_text("s", "one\ntwo\n")
    assert a[0].chunk_hash == b[0].chunk_hash


def test_hash_depends_on_source_and_section():
    a = chunk_text("s1", "same")[0]
    assert a.chunk_hash != chunk_text("s2", "same")[0].chunk_hash


def test_fenced_hash_lines_are_not_headings():
    text = "# T\n\n```\n# not a heading\n```\n"
    assert [c.section_path for c in chunk_markdown("s", text)] == ["T"]


def test_vtt_merges_same_speaker_cues():
    chunks = chunk_vtt("s", _fixture("meeting.vtt"))
    assert [(c.section_path, c.text) for c in chunks] == [
        (
            "cue 00:00:01.000-00:00:05.000",
            "Alice: We should ship on Friday.\nAfter the audit passes.",
        ),
        ("cue 00:00:05.000-00:00:08.000", "Bob: Agreed, the audit comes first."),
    ]


def test_plain_text_paragraphs_and_dispatch():
    chunks = chunk_source("s", "notes.txt", _fixture("notes.txt"))
    assert [c.text for c in chunks] == [
        "First paragraph of plain notes.\nIt wraps onto a second line.",
        "Second paragraph stands alone.",
    ]


def test_state_store_creates_wal_and_three_tables(tmp_path):
    store = StateStore(tmp_path)
    mode = store._db.execute("PRAGMA journal_mode").fetchone()[0]
    tables = {r[0] for r in store._db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert mode == "wal"
    assert {"cursors", "processed_chunks", "work_items"} <= tables


def test_watermark_persists_across_instances(tmp_path):
    chunks = chunk_text("s", "a\n\nb")
    StateStore(tmp_path, CLOCK).commit_chunks("c", "scan", "w1", chunks)
    again = StateStore(tmp_path, CLOCK)
    assert again.get_cursor("c", "scan") == "w1"
    assert again.commit_chunks("c", "scan", "w2", chunks) == []
    assert again.get_cursor("c", "scan") == "w2"


def test_commit_chunks_rolls_back_on_fault(tmp_path):
    store = StateStore(tmp_path, CLOCK)

    def boom():
        raise RuntimeError("fault")

    with pytest.raises(RuntimeError):
        store.commit_chunks("c", "scan", "w", chunk_text("s", "a\n\nb"), fault=boom)
    assert store.work_items() == [] and store.get_cursor("c", "scan") is None
    assert len(store.commit_chunks("c", "scan", "w", chunk_text("s", "a\n\nb"))) == 2


def test_abc_watch_default_and_abstract():
    with pytest.raises(TypeError):
        SourceConnector()  # type: ignore[abstract]

    class Bare(SourceConnector):
        connector_id = "bare"

        def scan(self):
            return iter(())

    with pytest.raises(NotImplementedError):
        Bare().watch(threading.Event())


# --- local_fs -------------------------------------------------------------------------------


def _connector(tmp_path, root_dir, source_type="doc", scopes=None, include=None):
    kwargs = {"path": str(root_dir), "source_type": source_type}
    if scopes is not None:
        kwargs["acl_scopes"] = scopes
    if include is not None:
        kwargs["include"] = include
    return LocalFsConnector(tmp_path, ConnectorsConfig(roots=[RootConfig(**kwargs)]), CLOCK)


def test_deny_list():
    for name in (
        ".env",
        ".env.local",
        "my_token.md",
        ".git/x.md",
        "a/.cache/b.md",
        "k.key",
        "k.pem",
    ):
        assert is_denied(Path(name))
    assert not is_denied(Path("notes/plan.md"))


def test_planted_secrets_are_never_opened(tmp_path, monkeypatch):
    root = tmp_path / "src"
    (root / ".cache" / "huggingface").mkdir(parents=True)
    (root / ".cache" / "huggingface" / "token").write_text("FAKE")
    (root / ".env").write_text("FAKE")
    (root / "api_token.txt").write_text("FAKE")
    (root / "ok.md").write_text("# Ok\n\nfine\n")
    opened: list[str] = []
    real_open, real_read_text = builtins.open, Path.read_text

    def spy_open(file, *a, **k):
        opened.append(str(file))
        return real_open(file, *a, **k)

    def spy_read_text(self, *a, **k):
        opened.append(str(self))
        return real_read_text(self, *a, **k)

    monkeypatch.setattr(builtins, "open", spy_open)
    monkeypatch.setattr(Path, "read_text", spy_read_text)
    envs = list(_connector(tmp_path, root, include=["**/*"]).scan())
    assert [Path(e.path).name for e in envs] == ["ok.md"]
    assert not any(n in p for p in opened for n in (".env", "token", ".cache"))
    assert any(p.endswith("ok.md") for p in opened)


def test_symlink_leaving_root_is_skipped(tmp_path):
    outside = tmp_path / "outside.md"
    outside.write_text("secret-ish\n")
    root = tmp_path / "src"
    root.mkdir()
    (root / "link.md").symlink_to(outside)
    (root / "real.md").write_text("real\n")
    (root / "denied.md").symlink_to(root / ".env")  # dangling target, denied name
    (root / ".env").write_text("FAKE")
    names = [Path(e.path).name for e in _connector(tmp_path, root).scan()]
    assert names == ["real.md"]


def test_undecodable_file_is_skipped_and_counted(tmp_path):
    root = tmp_path / "src"
    root.mkdir()
    (root / "bad.md").write_bytes(b"\xff\xfe\x00bad")
    (root / "good.md").write_text("good\n")
    conn = _connector(tmp_path, root)
    assert [Path(e.path).name for e in conn.scan()] == ["good.md"]
    assert conn.undecodable == 1


def test_default_scopes_and_include(tmp_path):
    root = tmp_path / "src"
    (root / "sub").mkdir(parents=True)
    for name in ("a.md", "sub/b.txt", "sub/c.vtt", "d.pdf"):
        (root / name).write_text("x\n")
    envs = list(_connector(tmp_path, root).scan())
    assert sorted(Path(e.path).name for e in envs) == ["a.md", "b.txt", "c.vtt"]
    assert all(e.acl_scopes == ["instance"] for e in envs)


def test_empty_scopes_default_to_instance():
    assert RootConfig(path="p", source_type="doc", acl_scopes=[]).acl_scopes == ["instance"]


def test_frontmatter_source_type_is_ignored(tmp_path):
    root = tmp_path / "src"
    root.mkdir()
    (root / "a.md").write_text(_fixture("release.md"))
    (env,) = _connector(tmp_path, root, source_type="doc").scan()
    assert env.source_type == "doc"


def _ratify(inst, path):
    from hakf.core.canon import CanonGuard

    CanonGuard(inst).ratify_source(path, "human:tj", lambda _s: True, "test")


@pytest.fixture
def inst(tmp_path):
    from hakf.instance import init_instance

    root = tmp_path / "inst"
    init_instance(root, "human:tj", lambda _s: True)
    return root


def test_decision_record_needs_ratification(inst, tmp_path):
    src = tmp_path / "records"
    src.mkdir()
    (src / "unratified.md").write_text("# A\n\nnot ratified\n")
    (src / "ratified.md").write_text("# B\n\nratified\n")
    _ratify(inst, src / "ratified.md")
    conn = _connector(inst, src, source_type="decision_record")
    got = {Path(e.path).name: e.source_type for e in conn.scan()}
    assert got == {"ratified.md": "decision_record", "unratified.md": "doc"}
    assert [Path(p).name for p, _ in conn.unratified] == ["unratified.md"]


def test_config_loader(inst):
    (inst / "config" / "connectors.yaml").write_text(
        yaml.safe_dump({"roots": [{"path": "docs", "source_type": "doc"}]})
    )
    (root,) = load_connectors_config(inst).roots
    assert root.acl_scopes == ["instance"] and "**/*.md" in root.include
    (inst / "config" / "connectors.yaml").write_text(yaml.safe_dump({"roots": [{"path": "x"}]}))
    with pytest.raises(ValidationError):
        load_connectors_config(inst)


def test_watch_without_extra_raises_missing_extra(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "watchfiles", None)  # makes `import watchfiles` fail
    with pytest.raises(MissingExtra):
        _connector(tmp_path, tmp_path).watch(threading.Event())


def test_watch_yields_changed_file(tmp_path):
    pytest.importorskip("watchfiles")
    root = tmp_path / "src"
    root.mkdir()
    stop = threading.Event()
    conn = _connector(tmp_path, root)
    gen = conn.watch(stop)
    threading.Timer(0.5, lambda: (root / "new.md").write_text("# N\n\nhello\n")).start()
    try:
        env = next(gen)
    finally:
        stop.set()
    assert Path(env.path).name == "new.md"
    assert os.path.exists(env.path)


# -- domain key (OPR.0.3.0.1) ----------------------------------------------------------------


@pytest.mark.parametrize("bad", ["Chem", "-x", "a b", "a:b", ""])
def test_invalid_domain_fails_config_load(inst, bad):
    (inst / "config" / "connectors.yaml").write_text(
        yaml.safe_dump({"roots": [{"path": "docs", "source_type": "doc", "domain": bad}]})
    )
    with pytest.raises(ValidationError, match="domain"):
        load_connectors_config(inst)


def test_valid_domain_loads_and_defaults_to_none(inst):
    from hakf.connectors.config import DOMAIN_RE, validate_domain

    assert DOMAIN_RE.pattern == r"^[a-z0-9][a-z0-9-]*$"
    assert validate_domain(None) is None and validate_domain("chem-2") == "chem-2"
    (inst / "config" / "connectors.yaml").write_text(
        yaml.safe_dump(
            {
                "roots": [
                    {"path": "a", "source_type": "doc", "domain": "chem"},
                    {"path": "b", "source_type": "doc"},
                ]
            }
        )
    )
    a, b = load_connectors_config(inst).roots
    assert (a.domain, b.domain) == ("chem", None)


def test_local_fs_envelope_carries_the_root_domain(tmp_path):
    root = tmp_path / "src"
    root.mkdir()
    (root / "a.md").write_text("x\n")
    cfg = ConnectorsConfig(roots=[RootConfig(path=str(root), source_type="doc", domain="chem")])
    (env,) = LocalFsConnector(tmp_path, cfg, CLOCK).scan()
    assert env.domain == "chem"
    (plain,) = _connector(tmp_path, root).scan()
    assert plain.domain is None


# -- github config and chunk dispatch (OPR.0.3.0.5) ------------------------------------------

_REPO = {"owner": "octo", "repo": "demo", "acl_scopes": ["team"]}


def _gh_yaml(inst, **repo):
    entry = {**_REPO, **repo}
    entry = {k: v for k, v in entry.items() if v is not None}
    (inst / "config" / "connectors.yaml").write_text(
        yaml.safe_dump({"github": {"token_env": "GH_TOK", "repos": [entry]}})
    )


def test_github_section_loads_with_defaults(inst):
    _gh_yaml(inst, domain="chem")
    cfg = load_connectors_config(inst)
    (repo,) = cfg.github.repos
    assert cfg.github.token_env == "GH_TOK" and cfg.roots == []
    assert (repo.owner, repo.repo, repo.acl_scopes, repo.domain) == (
        "octo",
        "demo",
        ["team"],
        "chem",
    )
    assert repo.path is None and repo.include == [] and repo.rescan_days == 30


def test_no_github_section_means_none(inst):
    (inst / "config" / "connectors.yaml").write_text(yaml.safe_dump({"roots": []}))
    assert load_connectors_config(inst).github is None


@pytest.mark.parametrize("scopes", [None, []])
def test_a_repo_without_acl_scopes_fails_closed(inst, scopes):
    _gh_yaml(inst, acl_scopes=scopes)
    with pytest.raises(ValidationError, match="acl_scopes"):
        load_connectors_config(inst)


@pytest.mark.parametrize(
    "bad",
    [
        {"domain": "Chem"},
        {"owner": "a/b"},
        {"repo": "../x"},
        {"owner": ""},
        {"rescan_days": 0},
        {"unknown": 1},
        {"acl_scopes": [""]},
    ],
)
def test_github_entry_is_validated(inst, bad):
    _gh_yaml(inst, **bad)
    with pytest.raises(ValidationError):
        load_connectors_config(inst)


def test_github_token_env_must_be_an_env_name(inst):
    (inst / "config" / "connectors.yaml").write_text(
        yaml.safe_dump({"github": {"token_env": "not a name", "repos": []}})
    )
    with pytest.raises(ValidationError, match="token_env"):
        load_connectors_config(inst)


# The v0.2.0 chunk hashes of tests/fixtures/sources/release.md under source id
# "local_fs:/x/release.md". chunk_envelope must reproduce them exactly (R315).
_PINNED_LOCAL_FS = [
    ("Release process", "b2a68cb2d84d07c1d1a271b6d0ab5ee470e6f39d2621c6197767ebebddb770a1"),
    ("Release process > Steps", "fdee099106dc820000baaa4441ec5c017fce701db8d5cb72c3407babce0609ba"),
    ("Release process > Steps", "b8575ea3520f6b2c7da77ebb3a919bb7d9ccee963e0ccf2275bfb6097c859e70"),
    (
        "Release process > Steps > Rollback",
        "89011a06254f630cbeccf58fda851d701ea46864c71c1291b0974b52d94cd4c3",
    ),
]


def _env(source_id, source_type, path, text):
    from hakf.core.models import SourceEnvelope

    return SourceEnvelope(
        source_id=source_id,
        source_type=source_type,
        acl_scopes=["team"],
        path=path,
        text=text,
        sha256="0" * 64,
        fetched_at=CLOCK.now(),
    )


@pytest.mark.parametrize("source_type", ["doc", "decision_record", "slack", "github"])
def test_chunk_envelope_leaves_local_fs_chunk_hashes_unchanged(source_type):
    from hakf.connectors.chunking import chunk_envelope

    env = _env("local_fs:/x/release.md", source_type, "/x/release.md", _fixture("release.md"))
    assert [(c.section_path, c.chunk_hash) for c in chunk_envelope(env)] == _PINNED_LOCAL_FS


def test_chunk_envelope_dispatches_github_by_source_id_shape():
    from hakf.connectors.chunking import chunk_envelope

    cases = {
        "github:o/r@" + "a" * 40: "commit " + "a" * 12,
        "github:o/r#7": "issue #7",
        "github:o/r#7/c99": "comment 99",
        "github:o/r#7/r5": "review 5",
    }
    for source_id, section in cases.items():
        (chunk,) = chunk_envelope(_env(source_id, "github", source_id, "# not a heading\n\nbody"))
        assert chunk.section_path == section
        assert chunk.text == "# not a heading\n\nbody"  # one chunk: no heading or paragraph split


def test_github_chunk_hash_follows_the_text_so_an_edit_is_a_new_chunk():
    from hakf.connectors.chunking import chunk_envelope

    a = chunk_envelope(_env("github:o/r#7/c9", "github", "p", "before"))
    b = chunk_envelope(_env("github:o/r#7/c9", "github", "p", "after"))
    assert a[0].chunk_hash != b[0].chunk_hash
    assert chunk_envelope(_env("github:o/r#7/c9", "github", "p", "  \n")) == []


def test_an_unrecognised_github_source_id_falls_back_to_the_suffix_dispatch():
    from hakf.connectors.chunking import chunk_envelope

    env = _env("github:o/r#7/zz1", "github", "x.md", "# H\n\npara")
    assert [c.section_path for c in chunk_envelope(env)] == ["H"]
