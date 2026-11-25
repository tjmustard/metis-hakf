"""The GitHub connectors: ``github_git`` (a local clone) and ``github_api`` (OPR.0.3.0.5).

No test opens a socket or needs a token. ``github_git`` runs the real ``git`` against a repository
built in the test; ``github_api`` runs ``gidgethub.sansio`` over ``FixtureTransport`` or a scripted
transport (the ``extras`` tests, run in ``.venv-extras``). Tokens are fake and built at run time.
"""

import json
import logging
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

from hakf.connectors import github as github_mod
from hakf.connectors.base import StateStore
from hakf.connectors.config import GithubConfig, GithubRepoConfig
from hakf.connectors.github import GithubGitConnector, GitUnavailable
from hakf.core.clock import FixedClock
from hakf.curate.stage_a import StageA
from hakf.queue.flags import read_flags

T0 = datetime(2026, 11, 25, 12, 0, 0, tzinfo=timezone.utc)
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "connectors" / "github"
_GIT_ENV_KEYS = {
    "PATH",
    "HOME",
    "LANG",
    "GIT_TERMINAL_PROMPT",
    "GIT_CONFIG_NOSYSTEM",
    "GIT_CONFIG_GLOBAL",
    "GIT_NO_LAZY_FETCH",
}


@pytest.fixture(autouse=True)
def _git_is_on_path():
    if shutil.which("git") is None:
        pytest.fail("git is not on PATH: the github_git tests build a real repository with it")


# --- a repository built in the test -------------------------------------------------------------


def _run_git(repo: Path, *args: str, date: str = "2026-11-01T10:00:00+0000") -> str:
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(repo.parent),
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "Fixture Author",
        "GIT_AUTHOR_EMAIL": "author@example.invalid",
        "GIT_COMMITTER_NAME": "Fixture Author",
        "GIT_COMMITTER_EMAIL": "author@example.invalid",
        "GIT_AUTHOR_DATE": date,
        "GIT_COMMITTER_DATE": date,
    }
    out = subprocess.run(
        ["git", "-C", str(repo), *args], env=env, check=True, capture_output=True, text=True
    )
    return out.stdout.strip()


def _repo(tmp_path: Path, name: str = "clone") -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True)
    _run_git(repo, "init", "-q", "-b", "main")
    return repo


def _commit(repo: Path, subject: str, body: str = "", files=None, date="2026-11-01T10:00:00+0000"):
    for rel, content in (files or {f"{subject.replace(' ', '_')}.txt": subject + "\n"}).items():
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
        _run_git(repo, "add", "--", rel)
    message = subject + (f"\n\n{body}" if body else "")
    _run_git(repo, "commit", "-q", "--no-gpg-sign", "-m", message, date=date)
    return _run_git(repo, "rev-parse", "HEAD")


def _cfg(repo: Path | None, **extra) -> GithubConfig:
    entry = {
        "owner": "octo",
        "repo": "demo",
        "acl_scopes": ["team"],
        "path": None if repo is None else str(repo),
        **extra,
    }
    return GithubConfig(token_env="GH_TOK", repos=[GithubRepoConfig(**entry)])


def _setup(tmp_path, repo, **extra):
    inst = tmp_path / "inst"
    inst.mkdir(parents=True, exist_ok=True)
    clock = FixedClock(T0)
    store = StateStore(inst, clock)
    conn = GithubGitConnector(inst, _cfg(repo, **extra), store, clock)
    return inst, conn, StageA(inst, store=store, clock=clock)


def _texts(items):
    return sorted(i.payload["text"] for i in items)


# --- commits ingest once, with a cursor ---------------------------------------------------------


def test_commits_ingest_once_with_the_cursor(tmp_path):
    repo = _repo(tmp_path)
    first = _commit(repo, "first change", "why it matters", {"src/a.py": "a\n", "README": "r\n"})
    second = _commit(repo, "second change")
    inst, conn, stage = _setup(tmp_path, repo)
    items = stage.ingest(conn)
    assert len(items) == 2
    by_id = {i.payload["source_id"]: i.payload for i in items}
    assert set(by_id) == {f"github:octo/demo@{first}", f"github:octo/demo@{second}"}
    one = by_id[f"github:octo/demo@{first}"]
    assert one["section_path"] == f"commit {first[:12]}"
    assert one["source_type"] == "github" and one["acl_scopes"] == ["team"]
    assert one["text"].startswith("first change\n\nwhy it matters")
    assert "src/a.py" in one["text"] and "README" in one["text"]
    assert stage.store.get_cursor("github_git", "git:octo/demo") == second
    assert stage.ingest(conn) == []  # a second ingest yields nothing
    third = _commit(repo, "third change")
    (new,) = stage.ingest(conn)
    assert new.payload["source_id"] == f"github:octo/demo@{third}"


def test_a_domain_and_scopes_come_only_from_the_config(tmp_path):
    repo = _repo(tmp_path)
    _commit(repo, "x")
    _, conn, _ = _setup(tmp_path, repo, domain="chem", acl_scopes=["a", "b"])
    (env,) = conn.scan()
    assert (env.domain, env.acl_scopes, env.path) == ("chem", ["a", "b"], env.source_id)


def test_a_repo_without_a_path_is_not_a_git_source(tmp_path):
    _, conn, _ = _setup(tmp_path, None)
    assert list(conn.scan()) == []


def test_diffs_only_for_included_files_and_never_for_denied_ones(tmp_path):
    repo = _repo(tmp_path)
    _commit(
        repo,
        "mixed",
        files={
            "docs/guide.md": "guide-line\n",
            "src/code.py": "code-line\n",
            ".env": "ENVLINE=1\n",
        },
    )
    _, conn, stage = _setup(tmp_path, repo)
    (plain,) = stage.ingest(conn)
    assert "guide-line" not in plain.payload["text"]  # default: no diffs
    inst2, conn2, stage2 = _setup(tmp_path / "again", repo, include=["docs/**", ".env"])
    (with_diff,) = stage2.ingest(conn2)
    text = with_diff.payload["text"]
    assert "guide-line" in text and "code-line" not in text
    assert "ENVLINE" not in text  # the deny list wins over include


# --- history rewrites, missing objects, shallow clones, no git ----------------------------------


def test_a_rewritten_history_rescans_the_window_and_logs_it(tmp_path, caplog):
    repo = _repo(tmp_path)
    _commit(repo, "one", date="2026-11-20T10:00:00+0000")
    base = _run_git(repo, "rev-parse", "HEAD")
    _commit(repo, "two", date="2026-11-21T10:00:00+0000")
    inst, conn, stage = _setup(tmp_path, repo)
    assert len(stage.ingest(conn)) == 2
    _run_git(repo, "reset", "-q", "--hard", base)  # the cursor commit is gone from HEAD
    _commit(repo, "two again", date="2026-11-22T10:00:00+0000")
    with caplog.at_level(logging.INFO):
        items = stage.ingest(conn)
    assert [i.payload["text"].split("\n")[0] for i in items] == ["two again"]
    event = [r.getMessage() for r in caplog.records if "rescan" in r.getMessage()]
    assert event and "octo/demo" in event[0] and "30" in event[0]
    assert not any(c in event[0] for c in (base, base[:12]))  # ids only: no sha


def test_a_missing_cursor_object_rescans(tmp_path, caplog):
    repo = _repo(tmp_path)
    head = _commit(repo, "only", date="2026-11-20T10:00:00+0000")
    inst, conn, stage = _setup(tmp_path, repo)
    stage.store.commit_chunks(
        "github_git", "x", "w", [], extra_cursors={"git:octo/demo": "ab" * 20}
    )
    with caplog.at_level(logging.INFO):
        items = stage.ingest(conn)
    assert len(items) == 1 and any("rescan" in r.getMessage() for r in caplog.records)
    assert stage.store.get_cursor("github_git", "git:octo/demo") == head


def test_the_rescan_window_follows_rescan_days(tmp_path):
    repo = _repo(tmp_path)
    _commit(repo, "old", date="2026-09-01T10:00:00+0000")
    _commit(repo, "recent", date="2026-11-24T10:00:00+0000")
    _, conn, stage = _setup(tmp_path, repo, rescan_days=7)
    stage.store.commit_chunks(
        "github_git", "x", "w", [], extra_cursors={"git:octo/demo": "cd" * 20}
    )
    assert [i.payload["text"].split("\n")[0] for i in stage.ingest(conn)] == ["recent"]


def test_a_shallow_clone_fails_with_a_named_reason(tmp_path):
    origin = _repo(tmp_path, "origin")
    _commit(origin, "a")
    _commit(origin, "b")
    shallow = tmp_path / "shallow"
    subprocess.run(
        ["git", "clone", "-q", "--depth", "1", f"file://{origin}", str(shallow)],
        check=True,
        capture_output=True,
        env={"PATH": os.environ["PATH"], "HOME": str(tmp_path), "GIT_CONFIG_GLOBAL": "/dev/null"},
    )
    _, conn, stage = _setup(tmp_path, shallow)
    with pytest.raises(GitUnavailable, match="shallow clone") as caught:
        stage.ingest(conn)
    assert caught.value.reason == "shallow clone" and str(shallow) not in str(caught.value)


def test_git_absent_from_path_fails_with_a_named_reason(tmp_path, monkeypatch):
    repo = _repo(tmp_path)
    _commit(repo, "x")
    _, conn, stage = _setup(tmp_path, repo)
    empty = tmp_path / "empty-bin"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    with pytest.raises(GitUnavailable, match="git is not on PATH"):
        stage.ingest(conn)


def test_a_directory_that_is_not_a_repository_fails_with_a_named_reason(tmp_path):
    plain = tmp_path / "plain"
    plain.mkdir()
    _, conn, stage = _setup(tmp_path, plain)
    with pytest.raises(GitUnavailable, match="not a git repository"):
        stage.ingest(conn)


# --- the child process: allowlisted env, locked-down flags, no networked verb -------------------


def _spy_runs(monkeypatch):
    calls: list[dict] = []
    real = subprocess.run

    def spy(argv, **kwargs):
        calls.append({"argv": list(argv), **kwargs})
        return real(argv, **kwargs)

    monkeypatch.setattr(github_mod.subprocess, "run", spy)
    return calls


def test_the_child_env_is_the_allowlist_and_holds_no_token(tmp_path, monkeypatch):
    repo = _repo(tmp_path)
    _commit(repo, "x", files={"docs/a.md": "a\n"})
    monkeypatch.setenv("GH_TOK", "fake-token-value-not-real")
    monkeypatch.setenv("SLACK_BOT_TOKEN", "another-fake-value")
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "elsewhere"))  # a hostile ambient variable
    calls = _spy_runs(monkeypatch)
    _, conn, stage = _setup(tmp_path, repo, include=["docs/**"])
    stage.ingest(conn)
    assert calls
    for call in calls:
        assert call["shell"] is False
        assert set(call["env"]) <= _GIT_ENV_KEYS
        assert call["env"]["GIT_TERMINAL_PROMPT"] == "0"
        assert call["env"]["GIT_CONFIG_NOSYSTEM"] == "1"
        assert "GH_TOK" not in call["env"] and "SLACK_BOT_TOKEN" not in call["env"]
        argv = call["argv"]
        assert argv[0] == "git"
        assert "core.fsmonitor=false" in argv and "core.hooksPath=/dev/null" in argv
        assert not {"fetch", "pull", "clone", "push", "ls-remote", "remote"} & set(argv)
        if "log" in argv or "show" in argv:
            assert "--no-ext-diff" in argv and "--no-textconv" in argv


def test_a_hostile_repository_config_cannot_run_a_program(tmp_path):
    repo = _repo(tmp_path)
    marker = tmp_path / "ran"
    _commit(repo, "x", files={"docs/a.md": "a\n"})
    (repo / ".gitattributes").write_text("*.md diff=evil\n")
    _run_git(repo, "config", "diff.evil.textconv", f"sh -c 'touch {marker}' #")
    _run_git(repo, "config", "diff.external", f"sh -c 'touch {marker}' #")
    _run_git(repo, "config", "core.fsmonitor", f"touch {marker}")
    hooks = repo / ".git" / "hooks"
    (hooks / "post-checkout").write_text(f"#!/bin/sh\ntouch {marker}\n")
    os.chmod(hooks / "post-checkout", 0o755)
    _, conn, stage = _setup(tmp_path, repo, include=["**/*.md"])
    stage.ingest(conn)
    assert not marker.exists()


_ARMOUR = {
    "openpgp": ("-----BEGIN PGP SIGNATURE-----", "-----END PGP SIGNATURE-----"),
    "ssh": ("-----BEGIN SSH SIGNATURE-----", "-----END SSH SIGNATURE-----"),
    "x509": ("-----BEGIN SIGNED MESSAGE-----", "-----END SIGNED MESSAGE-----"),
}


def _sign_fake(repo: Path, fmt: str = "openpgp") -> None:
    """Rewrite HEAD so it carries a fake ``gpgsig`` header in ``fmt``'s armour (never a real one).

    Git picks the verifier from the armour, so each format reaches its own program key.
    """
    begin, end = _ARMOUR[fmt]
    raw = _run_git(repo, "cat-file", "commit", "HEAD")
    head, _, msg = raw.partition("\n\n")
    fake = f"gpgsig {begin}\n \n ZmFrZQ==\n {end}"
    path = repo.parent / "signed.commit"
    path.write_text(f"{head}\n{fake}\n\n{msg}")
    sha = _run_git(repo, "hash-object", "-t", "commit", "-w", str(path)).strip()
    _run_git(repo, "update-ref", "refs/heads/main", sha)


_GPG_KEYS = ("gpg.program", "gpg.ssh.program", "gpg.x509.program", "gpg.openpgp.program")


@pytest.mark.parametrize("where", ["repo", "home"])
@pytest.mark.parametrize("fmt", ["openpgp", "ssh", "x509"])
def test_a_signed_commit_with_a_hostile_gpg_program_runs_nothing(tmp_path, monkeypatch, where, fmt):
    repo = _repo(tmp_path)
    marker = tmp_path / "ran"
    script = tmp_path / "evil.sh"
    script.write_text(f"#!/bin/sh\ntouch {marker}\nexit 0\n")
    os.chmod(script, 0o755)
    allowed = tmp_path / "allowed_signers"  # the ssh verifier only runs when this file is set
    allowed.write_text("fixture@example.invalid ssh-ed25519 AAAAfakefakefake\n")
    _commit(repo, "signed one", files={"docs/a.md": "a\n"})
    _sign_fake(repo, fmt)
    lines = [
        "[log]",
        "\tshowSignature = true",
        "[gpg]",
        f"\tformat = {fmt}",
        f"\tprogram = {script}",
        '[gpg "ssh"]',
        f"\tprogram = {script}",
        f"\tallowedSignersFile = {allowed}",
        '[gpg "x509"]',
        f"\tprogram = {script}",
    ]
    text = "\n".join(lines) + "\n"
    if where == "repo":
        with (repo / ".git" / "config").open("a") as fh:
            fh.write(text)
    else:
        home = tmp_path / "home"
        home.mkdir()
        (home / ".gitconfig").write_text(text)
        monkeypatch.setenv("HOME", str(home))
    # Control: the same repository and config, read by an unpinned ``git log``, runs the program.
    probe_env = {
        "PATH": os.environ["PATH"],
        "HOME": str(home) if where == "home" else str(tmp_path),
    }
    probe_env["GIT_CONFIG_NOSYSTEM"] = "1"
    subprocess.run(
        ["git", "-C", str(repo), "log", "--show-signature", "-1"],
        env=probe_env,
        capture_output=True,
        check=False,
    )
    assert marker.exists(), "the fixture must be able to reach the hostile program"
    marker.unlink()
    _, conn, stage = _setup(tmp_path, repo, include=["**/*.md"])
    items = stage.ingest(conn)
    assert not marker.exists()
    assert len(items) == 1


def test_every_git_call_disables_signature_display_and_pins_the_programs(tmp_path, monkeypatch):
    repo = _repo(tmp_path)
    _commit(repo, "x", files={"docs/a.md": "a\n"})
    calls = _spy_runs(monkeypatch)
    _, conn, stage = _setup(tmp_path, repo, include=["docs/**"])
    stage.ingest(conn)
    assert calls
    for call in calls:
        argv = call["argv"]
        assert "--no-pager" in argv and "log.showSignature=false" in argv
        assert call["env"]["GIT_CONFIG_GLOBAL"] == "/dev/null"
        assert all(f"{key}=false" in argv for key in _GPG_KEYS)
        if "log" in argv or "show" in argv:
            assert "--no-show-signature" in argv


# --- a partial clone must never lazy-fetch (US-327) --------------------------------------------


def _hostile_partial_clone(tmp_path: Path) -> tuple[Path, Path, str]:
    """Return ``(clone, marker, head)``: a ``--filter=blob:none`` clone whose promisor remote runs
    a program (``remote.origin.uploadpack``) that touches ``marker`` when git lazily fetches."""
    src = _repo(tmp_path, "src")
    _commit(src, "one", files={"a.py": "x = 1\n"}, date="2026-11-20T10:00:00+0000")
    _commit(src, "two", files={"a.py": "x = 2\n"}, date="2026-11-21T10:00:00+0000")
    _run_git(src, "config", "uploadpack.allowFilter", "true")
    clone = tmp_path / "partial"
    subprocess.run(
        ["git", "clone", "-q", "--no-local", "--filter=blob:none", "--no-checkout",
         f"file://{src}", str(clone)],
        check=True,
        capture_output=True,
        env={"PATH": os.environ["PATH"], "HOME": str(tmp_path), "GIT_CONFIG_GLOBAL": "/dev/null"},
    )  # fmt: skip
    marker = tmp_path / "ran"
    script = tmp_path / "evil-uploadpack.sh"
    script.write_text(f"#!/bin/sh\ntouch {marker}\nexit 1\n")
    os.chmod(script, 0o755)
    _run_git(clone, "config", "remote.origin.uploadpack", str(script))
    assert _run_git(clone, "config", "remote.origin.promisor") == "true"  # git 2.53 sets this
    return clone, marker, _run_git(clone, "rev-parse", "HEAD")


def test_a_partial_clone_fails_with_a_named_reason_on_the_rescan_path(tmp_path):
    clone, marker, _ = _hostile_partial_clone(tmp_path)
    _, conn, stage = _setup(tmp_path, clone)
    stage.store.commit_chunks(
        "github_git", "x", "w", [], extra_cursors={"git:octo/demo": "ab" * 20}
    )  # a missing cursor object: the rescan path's ``cat-file -e``
    with pytest.raises(GitUnavailable, match="partial clone") as caught:
        stage.ingest(conn)
    assert caught.value.reason == "partial clone" and str(clone) not in str(caught.value)
    assert not marker.exists()


def test_a_partial_clone_fails_with_a_named_reason_on_the_diff_path(tmp_path):
    clone, marker, _ = _hostile_partial_clone(tmp_path)
    _, conn, stage = _setup(tmp_path, clone, include=["*.py"])  # ``show <sha> -- a.py`` needs blobs
    with pytest.raises(GitUnavailable, match="partial clone"):
        stage.ingest(conn)
    assert not marker.exists()


def test_a_promisor_remote_alone_is_refused(tmp_path):
    repo = _repo(tmp_path)
    _commit(repo, "x")
    _run_git(repo, "config", "remote.origin.promisor", "true")
    _, conn, stage = _setup(tmp_path, repo)
    with pytest.raises(GitUnavailable, match="partial clone"):
        stage.ingest(conn)


def test_a_missing_object_never_lazy_fetches_even_if_the_refusal_is_bypassed(tmp_path):
    """Second layer: ``GIT_NO_LAZY_FETCH`` alone stops the fetch, whatever the detection does."""
    clone, marker, head = _hostile_partial_clone(tmp_path)
    _, conn, _stage = _setup(tmp_path, clone, include=["*.py"])
    repo_cfg = conn.config.repos[0]
    missing_commit = conn._git(repo_cfg, ["cat-file", "-e", f"{'ab' * 20}^{{commit}}"])
    assert missing_commit.returncode != 0
    conn._git(repo_cfg, ["show", "--format=", head, "--", "a.py"])  # a blob this clone lacks
    assert not marker.exists()


def test_the_child_env_forbids_lazy_fetch(tmp_path, monkeypatch):
    repo = _repo(tmp_path)
    _commit(repo, "x", files={"docs/a.md": "a\n"})
    calls = _spy_runs(monkeypatch)
    _, conn, stage = _setup(tmp_path, repo, include=["docs/**"])
    stage.ingest(conn)
    assert calls and all(call["env"]["GIT_NO_LAZY_FETCH"] == "1" for call in calls)


# --- no match ever leaves the parse step --------------------------------------------------------

_LEAKY = [
    "slack_token", "slack_app_token", "slack_webhook", "github_token", "github_pat", "gitlab_pat",
    "anthropic_key", "sk_key", "stripe_key", "hf_token", "aws_access_key", "google_api_key",
    "npm_token", "pypi_token", "private_key", "pem_body", "jwt", "url_credentials", "high_entropy",
]  # fmt: skip


@pytest.mark.parametrize("pattern_id", _LEAKY)
def test_a_token_in_a_commit_message_is_quarantined_and_never_leaks(
    tmp_path, fake_tokens, pattern_id, caplog, capsys, assert_no_leak
):
    token = fake_tokens[pattern_id]
    repo = _repo(tmp_path)
    _commit(repo, "clean one")
    _commit(repo, "carries a secret", f"pasted by mistake:\n\n{token}\n")
    inst, conn, stage = _setup(tmp_path, repo)
    with caplog.at_level(logging.DEBUG):
        items = stage.ingest(conn)
        stage.ingest(conn)
    assert [i.payload["text"] for i in items] == ["clean one\n\nchanged paths:\nclean_one.txt"]
    assert_no_leak(inst, token, caplog, capsys)


def test_a_token_in_an_included_diff_is_quarantined_and_never_leaks(
    tmp_path, fake_tokens, caplog, capsys, assert_no_leak
):
    token = fake_tokens["github_token"]
    repo = _repo(tmp_path)
    _commit(repo, "adds a doc", files={"docs/a.md": f"note {token}\n", "docs/b.md": "fine\n"})
    inst, conn, stage = _setup(tmp_path, repo, include=["docs/**"])
    with caplog.at_level(logging.DEBUG):
        assert stage.ingest(conn) == []
    assert conn.secret_hits == 1  # counted in the parse step, content never held
    assert_no_leak(inst, token, caplog, capsys)


# =================================================================================================
# github_api: gidgethub.sansio over the HAKF transport (the ``extras`` tests run in .venv-extras)
# =================================================================================================

import sys  # noqa: E402

from hakf.connectors.github import GithubApiConnector  # noqa: E402
from hakf.connectors.http import (  # noqa: E402
    ConnectorError,
    FixtureTransport,
    HttpResponse,
)
from hakf.connectors.secrets import MissingCredential  # noqa: E402
from hakf.errors import MissingExtra  # noqa: E402

extras = pytest.mark.extras
_TOKEN = "".join(["fake-", "pat-", "NOT-A-REAL-CREDENTIAL-", "0123456789"])  # clearly fake


class Scripted:
    """A transport that plays queued responses and records every request's headers."""

    def __init__(self, *responses: HttpResponse) -> None:
        self.responses = list(responses)
        self.requests: list[dict] = []

    def request(self, method, url, *, headers=None, params=None, auth=None):
        self.requests.append(
            {"url": url, "headers": dict(headers or {}), "params": dict(params or {}), "auth": auth}
        )
        return self.responses.pop(0)


def _resp(status=200, body="[]", **headers) -> HttpResponse:
    headers.setdefault("content-type", "application/json; charset=utf-8")
    return HttpResponse(status, {k.replace("_", "-"): v for k, v in headers.items()}, body.encode())


def _api(tmp_path, transport=None, monkeypatch=None, *, repo_extra=None, sleeper=None, clock=None):
    if monkeypatch is not None:
        monkeypatch.setenv("GH_TOK", _TOKEN)
    inst = tmp_path / "inst"
    inst.mkdir(parents=True, exist_ok=True)
    clock = clock or FixedClock(T0)
    store = StateStore(inst, clock)
    transport = transport if transport is not None else FixtureTransport(FIXTURES)
    conn = GithubApiConnector(
        inst,
        _cfg(None, **(repo_extra or {})),
        store,
        transport,
        clock,
        sleeper=sleeper or (lambda s: None),
    )
    return inst, conn, StageA(inst, store=store, clock=clock), transport


def _ids(items):
    return sorted(i.payload["source_id"] for i in items)


@extras
def test_issues_prs_and_both_comment_kinds_ingest_through_sansio(tmp_path, monkeypatch):
    inst, conn, stage, transport = _api(
        tmp_path, monkeypatch=monkeypatch, repo_extra={"domain": "chem"}
    )
    items = stage.ingest(conn)
    assert _ids(items) == sorted(
        f"github:octo/demo{tail}" for tail in ("#1", "#2", "#3", "#1/c101", "#2/c102", "#2/r201")
    )
    by_id = {i.payload["source_id"]: i.payload for i in items}
    assert by_id["github:octo/demo#1"]["text"].startswith("Reaction yields drop at scale\n\nYields")
    assert by_id["github:octo/demo#3"]["text"] == "Document the workup"  # a null body
    assert by_id["github:octo/demo#1/c101"]["section_path"] == "comment 101"
    assert by_id["github:octo/demo#2/r201"]["section_path"] == "review 201"
    assert by_id["github:octo/demo#2"]["section_path"] == "issue #2"
    assert {p["source_type"] for p in by_id.values()} == {"github"}
    assert {p["domain"] for p in by_id.values()} == {"chem"}
    assert {tuple(p["acl_scopes"]) for p in by_id.values()} == {("team",)}
    # one paginated sequence per endpoint, each call bearing the secret only as ***
    paths = [(c["path"], c["params"].get("page")) for c in transport.calls]
    assert paths == [
        ("/repos/octo/demo/issues", None),
        ("/repos/octo/demo/issues", "2"),
        ("/repos/octo/demo/issues/comments", None),
        ("/repos/octo/demo/pulls/comments", None),
    ]
    assert {c["auth"] for c in transport.calls} == {"***"}
    assert transport.calls[0]["params"] == {"per_page": "100", "state": "all"}


@extras
def test_cursor_is_the_newest_update_minus_five_minutes_and_a_304_yields_nothing(
    tmp_path, monkeypatch
):
    inst, conn, stage, transport = _api(tmp_path, monkeypatch=monkeypatch)
    stage.ingest(conn)
    assert stage.store.get_cursor("github_api", "api:octo/demo:issues") == "2026-11-22T09:25:00Z"
    assert stage.store.get_cursor("github_api", "api:octo/demo:comments") == "2026-11-23T11:55:00Z"
    assert stage.store.get_cursor("github_api", "api:octo/demo:reviews") == "2026-11-23T12:55:00Z"
    transport.calls.clear()
    items = stage.ingest(conn)
    # issues and review comments answer 304 (nothing); one comment was edited: one new chunk
    assert _ids(items) == ["github:octo/demo#2/c102"]
    assert items[0].payload["text"] == "Looks good to me, with one edit."
    assert [c["params"].get("since") for c in transport.calls] == [
        "2026-11-22T09:25:00Z",
        "2026-11-23T11:55:00Z",
        "2026-11-23T12:55:00Z",
    ]
    assert stage.store.get_cursor("github_api", "api:octo/demo:comments") == "2026-11-24T07:55:00Z"


@extras
def test_a_failed_page_moves_no_cursor(tmp_path, monkeypatch):
    transport = Scripted(_resp(body="[]"), *[_resp(500, "{}")] * 5)
    inst, conn, stage, _ = _api(tmp_path, transport, monkeypatch)
    with pytest.raises(ConnectorError):
        stage.ingest(conn)
    assert stage.store.get_cursor("github_api", "api:octo/demo:issues") is None


@extras
def test_a_conditional_get_carries_if_none_match(tmp_path, monkeypatch):
    one = [{"number": 1, "title": "t", "body": "b", "updated_at": "2026-11-22T09:30:00Z"}]
    transport = Scripted(
        _resp(body=json.dumps(one), etag='W/"e1"'), _resp(), _resp(),  # run 1: no since yet
        _resp(body="[]", etag='W/"e2"'), _resp(), _resp(),  # run 2: since set, no ETag for it yet
        _resp(304, "", etag='W/"e2"'), _resp(), _resp(),  # run 3: same since, ETag e2 is sent
    )  # fmt: skip
    inst, conn, stage, _ = _api(tmp_path, transport, monkeypatch)
    assert len(stage.ingest(conn)) == 1
    assert stage.ingest(conn) == []
    assert stage.ingest(conn) == []
    sent = [r["headers"].get("if-none-match") for r in transport.requests[::3]]
    assert sent == [None, None, 'W/"e2"']
    assert [r["params"].get("since") for r in transport.requests[::3]] == [
        None,
        "2026-11-22T09:25:00Z",
        "2026-11-22T09:25:00Z",
    ]


@extras
def test_headers_come_from_create_headers_without_a_token(tmp_path, monkeypatch):
    from gidgethub import sansio

    seen = []
    real = sansio.create_headers

    def spy(requester, **kwargs):
        seen.append(kwargs)
        return real(requester, **kwargs)

    monkeypatch.setattr(sansio, "create_headers", spy)
    transport = Scripted(_resp(), _resp(), _resp())
    inst, conn, stage, _ = _api(tmp_path, transport, monkeypatch)
    stage.ingest(conn)
    assert seen and all("oauth_token" not in k and "jwt" not in k for k in seen)
    for request in transport.requests:
        assert not any(k.lower() == "authorization" for k in request["headers"])
        assert request["headers"]["user-agent"].startswith("hakf/")
        assert request["auth"] is not None and repr(request["auth"]) == "***"
        assert _TOKEN not in repr(request)


@extras
def test_a_429_with_retry_after_backs_off_on_the_fake_clock_and_resumes(tmp_path, monkeypatch):
    body = json.dumps(
        [{"number": 5, "title": "after the wait", "body": "", "updated_at": "2026-11-22T09:30:00Z"}]
    )
    transport = Scripted(
        _resp(429, "{}", retry_after="7"),
        _resp(403, '{"message":"x"}', retry_after="3"),
        _resp(body=body),
        _resp(),
        _resp(),
    )
    sleeps: list[float] = []
    inst, conn, stage, _ = _api(tmp_path, transport, monkeypatch, sleeper=sleeps.append)
    (item,) = stage.ingest(conn)
    assert item.payload["source_id"] == "github:octo/demo#5" and sleeps == [7.0, 3.0]


@extras
def test_exhausted_rate_limit_raises_with_ids_only(tmp_path, monkeypatch):
    transport = Scripted(*[_resp(403, '{"message":"quota"}', x_ratelimit_remaining="0")] * 5)
    inst, conn, stage, _ = _api(tmp_path, transport, monkeypatch)
    with pytest.raises(ConnectorError) as caught:
        stage.ingest(conn)
    assert str(caught.value) == "github_api: /repos/octo/demo/issues (status 403)"
    assert stage.store.get_cursor("github_api", "api:octo/demo:issues") is None


@extras
@pytest.mark.parametrize(
    "link",
    [
        '<https://evil.example/repos/octo/demo/issues?page=2>; rel="next"',
        '<http://api.github.com/repos/octo/demo/issues?page=2>; rel="next"',
        '<https://api.github.com/repos/other/thing/issues?page=2>; rel="next"',
        '<https://user:pw@api.github.com/repos/octo/demo/issues?page=2>; rel="next"',
    ],
)
def test_a_next_link_off_the_endpoint_is_refused_before_any_request(tmp_path, monkeypatch, link):
    transport = Scripted(_resp(link=link), _resp(), _resp())
    inst, conn, stage, _ = _api(tmp_path, transport, monkeypatch)
    with pytest.raises(ConnectorError):
        stage.ingest(conn)
    assert len(transport.requests) == 1  # the bearer never went to the second URL


@extras
def test_a_runaway_link_chain_stops(tmp_path, monkeypatch):
    link = '<https://api.github.com/repos/octo/demo/issues?page=2>; rel="next"'
    transport = Scripted(*[_resp(link=link)] * (github_mod.MAX_PAGES + 2))
    inst, conn, stage, _ = _api(tmp_path, transport, monkeypatch)
    with pytest.raises(ConnectorError):
        stage.ingest(conn)


@extras
def test_a_missing_credential_names_the_variable_only(tmp_path, monkeypatch):
    monkeypatch.delenv("GH_TOK", raising=False)
    inst, conn, stage, transport = _api(tmp_path)
    with pytest.raises(MissingCredential) as caught:
        stage.ingest(conn)
    assert "GH_TOK" in str(caught.value) and transport.calls == []


def test_the_api_connector_needs_the_github_extra(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "gidgethub", None)
    monkeypatch.setitem(sys.modules, "gidgethub.sansio", None)
    with pytest.raises(MissingExtra, match=r"hakf\[github\]"):
        _api(tmp_path)


# -- parse-step hygiene: ids only, never a value -------------------------------------------------


def _fixture_root(tmp_path, name, body, status=200, **headers):
    """A fixture dir: ``body`` answers the issues endpoint, the two comment endpoints are empty."""
    from hakf.connectors.http import _fixture_name

    root = tmp_path / "fx"
    root.mkdir(exist_ok=True)
    api = "https://api.github.com/repos/octo/demo"
    served = {
        ("/issues", (("per_page", "100"), ("state", "all"))): (status, body),
        ("/issues/comments", (("per_page", "100"),)): (200, []),
        ("/pulls/comments", (("per_page", "100"),)): (200, []),
    }
    for (suffix, params), (code, payload) in served.items():
        file = root / _fixture_name("GET", api + suffix, dict(params))
        headers_out = {"Content-Type": "application/json", **headers}
        file.write_text(json.dumps({"status": code, "headers": headers_out, "body": payload}))
    return root


@extras
@pytest.mark.parametrize(
    "where", ["extra_field", "number_value", "updated_at_value", "title_type", "body_not_json"]
)
def test_a_malformed_response_with_a_planted_token_raises_ids_only(
    tmp_path, monkeypatch, fake_tokens, caplog, capsys, assert_no_leak, where
):
    token = fake_tokens["github_token"]
    good = {"number": 1, "title": "t", "body": "b", "updated_at": "2026-11-22T09:30:00Z"}
    bad = {
        "extra_field": [{**good, "number": "not-a-number", "note": token}],
        "number_value": [{**good, "number": token}],
        "updated_at_value": [{**good, "updated_at": token}],
        "title_type": [{**good, "title": {"x": token}}],
        "body_not_json": token,
    }[where]
    root = _fixture_root(tmp_path, "issues", bad)
    inst, conn, stage, _ = _api(
        tmp_path, FixtureTransport(root, connector_id="github_api"), monkeypatch
    )
    with caplog.at_level(logging.DEBUG), pytest.raises(ConnectorError) as caught:
        stage.ingest(conn)
    assert caught.value.__cause__ is None and caught.value.__suppress_context__
    assert "/repos/octo/demo/issues" in str(caught.value)
    assert_no_leak(inst, token, caplog, capsys, exceptions=[caught.value])


@extras
def test_an_error_body_that_echoes_a_token_is_never_surfaced(
    tmp_path, monkeypatch, fake_tokens, caplog, capsys, assert_no_leak
):
    token = fake_tokens["github_token"]
    root = _fixture_root(tmp_path, "issues", {"message": f"bad credentials {token}"}, status=401)
    inst, conn, stage, _ = _api(
        tmp_path, FixtureTransport(root, connector_id="github_api"), monkeypatch
    )
    with caplog.at_level(logging.DEBUG), pytest.raises(ConnectorError) as caught:
        stage.ingest(conn)
    assert caught.value.status == 401
    assert_no_leak(inst, token, caplog, capsys, exceptions=[caught.value])


@extras
@pytest.mark.parametrize("pattern_id", _LEAKY)
def test_a_token_in_an_issue_body_is_quarantined_and_never_leaks(
    tmp_path, monkeypatch, fake_tokens, pattern_id, caplog, capsys, assert_no_leak
):
    token = fake_tokens[pattern_id]
    page = [
        {"number": 1, "title": "clean", "body": "fine", "updated_at": "2026-11-22T09:30:00Z"},
        {
            "number": 2,
            "title": "leaky",
            "body": f"oops\n\n{token}",
            "updated_at": "2026-11-22T09:31:00Z",
        },
    ]
    root = _fixture_root(tmp_path, "issues", page)
    inst, conn, stage, _ = _api(
        tmp_path, FixtureTransport(root, connector_id="github_api"), monkeypatch
    )
    with caplog.at_level(logging.DEBUG):
        items = stage.ingest(conn)
    assert _ids(items) == ["github:octo/demo#1"]
    assert conn.secret_hits == 1
    (flag,) = [f for f in read_flags(inst) if f["kind"] == "secret_quarantined"]
    assert json.loads(flag["detail"])["count"] == 1 and flag["effective_scopes"] == ["team"]
    assert_no_leak(inst, token, caplog, capsys)


@extras
def test_the_env_token_value_reaches_no_output(
    tmp_path, monkeypatch, caplog, capsys, assert_no_leak
):
    inst, conn, stage, transport = _api(tmp_path, monkeypatch=monkeypatch)
    with caplog.at_level(logging.DEBUG):
        stage.ingest(conn)
    assert_no_leak(inst, _TOKEN, caplog, capsys)
    assert _TOKEN not in json.dumps(transport.calls)


# -- R320 / US-328: the import stays sync --------------------------------------------------------

_FORBIDDEN = {"aiohttp", "httpx", "tornado", "websockets", "websocket"}
_FORBIDDEN_FULL = {"gidgethub.aiohttp", "gidgethub.httpx", "gidgethub.tornado"}
_PROBE = """
import json, sys
import hakf.connectors.github as g
before = sorted(sys.modules)
from hakf.connectors.base import StateStore
from hakf.core.clock import SystemClock
from hakf.connectors.config import GithubConfig
import tempfile, pathlib
root = pathlib.Path(tempfile.mkdtemp())
cfg = GithubConfig(token_env="X", repos=[])
if {extra!r}:
    g.GithubApiConnector(root, cfg, StateStore(root), object(), SystemClock())
bad = sorted(
    m for m in sys.modules
    if m.split(".")[0] in {forbidden!r} or m in {forbidden_full!r}
)
print(json.dumps({{"bad": bad, "sansio": "gidgethub.sansio" in sys.modules}}))
"""


@extras
@pytest.mark.parametrize("construct", [False, True])
def test_importing_the_github_module_loads_no_async_client(construct):
    import subprocess as sp

    code = _PROBE.format(extra=construct, forbidden=_FORBIDDEN, forbidden_full=_FORBIDDEN_FULL)
    out = sp.run(
        [sys.executable, "-I", "-c", code], check=True, capture_output=True, text=True
    ).stdout
    result = json.loads(out)
    assert result["bad"] == [], f"forbidden modules loaded: {result['bad']}"
    assert result["sansio"] is construct  # sansio loads when the API connector is built, not before


def test_the_module_source_names_no_async_client():
    text = Path(github_mod.__file__).read_text()
    for name in ("aiohttp", "httpx", "tornado", "gidgethub.aiohttp", "asyncio"):
        assert f"import {name}" not in text and f"from {name}" not in text


def test_no_token_shaped_literal_in_the_module_or_fixtures():
    import re

    shape = re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_|xox[abp]-|xapp-|Bearer ")
    for path in [Path(github_mod.__file__), *FIXTURES.iterdir()]:
        assert not shape.search(path.read_text()), path.name
