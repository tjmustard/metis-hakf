"""GitHub connectors: ``github_git`` (a local clone) and ``github_api`` (REST, through gidgethub).

``github_git`` runs a locked-down ``git`` child process (an allowlisted environment, no shell, no
external diff or textconv program, no networked verb) and reads commits after a stored sha.
``github_api`` reads issues, pull requests and both kinds of comments through
``gidgethub.sansio`` over the HAKF transport: ``create_headers`` is called without a token and
only the transport adds the bearer (R309). Neither connector logs, raises or stores a match of
the secret scanner; each field is scanned in the parse step and the envelope goes on to Stage A,
which quarantines it by keyed hash (R308, R338).
"""

import hashlib
import json
import logging
import os
import re
import secrets as _secrets
import subprocess
import time
import urllib.parse
from collections.abc import Callable, Iterator
from datetime import datetime, timedelta, timezone
from pathlib import PurePosixPath
from typing import Any

from pydantic import AwareDatetime, BaseModel, ConfigDict, ValidationError

from hakf import __version__
from hakf.connectors.base import SourceConnector, StateStore
from hakf.connectors.config import GithubConfig, GithubRepoConfig
from hakf.connectors.http import ConnectorError, HttpTransport, with_backoff
from hakf.connectors.local_fs import _glob_regex, is_denied
from hakf.connectors.scanner import scan
from hakf.connectors.secrets import read_token
from hakf.core.clock import Clock, SystemClock
from hakf.core.models import SourceEnvelope
from hakf.errors import MissingExtra

log = logging.getLogger(__name__)

GIT_CONNECTOR_ID = "github_git"
API_CONNECTOR_ID = "github_api"
_HEX_SHA = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
_GIT_TIMEOUT_S = 300
#: Config keys that mark a partial clone (git 2.53 writes ``remote.<n>.promisor``; older git also
#: wrote ``extensions.partialClone``).
_PROMISOR_KEYS = r"^(extensions\.partialclone|remote\..*\.promisor)$"
#: The only environment variables a ``git`` child sees (R317). A token variable is never among them.
_ENV_ALLOWLIST = ("PATH", "HOME", "LANG")


class GitUnavailable(ConnectorError):
    """``github_git`` cannot read a repository. ``reason`` is a fixed phrase, never git's output."""

    def __init__(self, connector_id: str, what: str, reason: str) -> None:
        """Name the connector, the repository (``/<owner>/<repo>``) and the fixed reason."""
        super().__init__(connector_id, what)
        self.reason = reason
        Exception.__init__(self, f"{connector_id}: {self.path} ({reason})")


def _child_env() -> dict[str, str]:
    """Return the allowlisted environment for a ``git`` child (R317)."""
    env = {name: os.environ[name] for name in _ENV_ALLOWLIST if name in os.environ}
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    # Ignore the user's ~/.gitconfig and XDG config too: HOME is allowlisted, so a hostile one would
    # otherwise reach every key neutralised below.
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    # Never lazy-fetch a missing object from a promisor remote (git >= 2.44): that would run the
    # clone's ``remote.<n>.uploadpack`` program and, for https/ssh, make a network call (US-327).
    # A second layer: ``_scan_repo`` refuses a partial clone outright, so an older git that ignores
    # this variable is never asked to read a missing object either.
    env["GIT_NO_LAZY_FETCH"] = "1"
    return env


#: Config keys that can make a read-only ``git`` command spawn a program, each forced to a
#: non-executing value for every call (US-327). Repository config cannot override a ``-c`` flag.
#: ``log.showSignature`` makes ``log``/``show`` run ``gpg.program`` (or ``gpg.ssh.program`` /
#: ``gpg.x509.program`` by ``gpg.format``); the program keys are pinned to ``false`` as a second
#: layer. ``core.fsmonitor`` and ``core.hooksPath`` cover the fsmonitor hook and hooks;
#: ``core.pager``/``pager.*`` cover a pager (also ``--no-pager``); ``core.editor`` and
#: ``core.askPass`` cover an editor and a password prompt; ``diff.external`` and textconv are
#: covered by ``--no-ext-diff`` and ``--no-textconv``; ``core.sshCommand``, ``core.gitProxy`` and
#: ``credential.helper`` only act on a network operation, which this connector never runs.
_NEUTRAL_CONFIG = (
    "core.fsmonitor=false",
    "core.hooksPath=/dev/null",
    "core.quotepath=false",
    "log.showSignature=false",
    "gpg.program=false",
    "gpg.ssh.program=false",
    "gpg.x509.program=false",
    "gpg.openpgp.program=false",
    "core.pager=cat",
    "core.editor=false",
    "core.askPass=false",
    "core.sshCommand=false",
    "credential.helper=",
)


class GithubGitConnector(SourceConnector):
    """One envelope per commit of every configured repository that has a local ``path``."""

    def __init__(
        self,
        instance_root: object,
        config: GithubConfig,
        store: StateStore,
        clock: Clock | None = None,
    ) -> None:
        """Bind to a validated ``github:`` config and the state store that holds the cursors.

        Args:
            instance_root: The instance root (kept for symmetry with the other connectors).
            config: The ``github:`` section; only entries with a ``path`` are read here.
            store: Read for the last-sha cursor; the cursor moves through Stage A's commit.
            clock: Time source for envelopes and the rescan window.
        """
        super().__init__()
        self.instance_root = instance_root
        self.config = config
        self.store = store
        self.clock = clock or SystemClock()
        #: Fields (a commit message, one file's diff) in which the scanner matched, this scan.
        #: A count only: the match itself is never held.
        self.secret_hits = 0

    @property
    def connector_id(self) -> str:
        """The id under which the cursors and chunks are stored."""
        return GIT_CONNECTOR_ID

    def scan(self) -> Iterator[SourceEnvelope]:
        """Yield an envelope per new commit, oldest first, for each repository with a clone."""
        self.cursor_updates = {}
        self.secret_hits = 0
        for repo in self.config.repos:
            if repo.path is not None:
                yield from self._scan_repo(repo)

    # -- git -------------------------------------------------------------------------------------

    def _git(self, repo: GithubRepoConfig, args: list[str]) -> subprocess.CompletedProcess[bytes]:
        argv = [
            "git",
            "--no-pager",
            "--literal-pathspecs",
            *(part for pair in _NEUTRAL_CONFIG for part in ("-c", pair)),
            "-C",
            str(repo.path),
            *args,
        ]
        what = f"/{repo.owner}/{repo.repo}"
        try:
            return subprocess.run(  # noqa: S603 - fixed argv, allowlisted env, no shell
                argv,
                env=_child_env(),
                shell=False,
                capture_output=True,
                check=False,
                stdin=subprocess.DEVNULL,
                timeout=_GIT_TIMEOUT_S,
            )
        except FileNotFoundError:
            raise GitUnavailable(GIT_CONNECTOR_ID, what, "git is not on PATH") from None
        except subprocess.TimeoutExpired:
            raise ConnectorError(GIT_CONNECTOR_ID, what) from None

    def _out(self, repo: GithubRepoConfig, args: list[str]) -> str:
        proc = self._git(repo, args)
        if proc.returncode != 0:
            raise ConnectorError(GIT_CONNECTOR_ID, f"/{repo.owner}/{repo.repo}", proc.returncode)
        return proc.stdout.decode("utf-8", "replace")

    def _scan_repo(self, repo: GithubRepoConfig) -> Iterator[SourceEnvelope]:
        what = f"/{repo.owner}/{repo.repo}"
        probe = self._git(repo, ["rev-parse", "--is-shallow-repository"])
        if probe.returncode != 0:
            raise GitUnavailable(GIT_CONNECTOR_ID, what, "not a git repository")
        if probe.stdout.strip() == b"true":
            raise GitUnavailable(GIT_CONNECTOR_ID, what, "shallow clone")
        # A partial clone (``extensions.partialClone`` or a promisor remote) lazily fetches any
        # object it lacks; refused like a shallow clone so no read can reach a remote (US-327).
        promisor = self._git(
            repo,
            ["config", "--name-only", "--get-regexp", _PROMISOR_KEYS],
        )
        if promisor.returncode == 0:
            raise GitUnavailable(GIT_CONNECTOR_ID, what, "partial clone")
        head_proc = self._git(repo, ["rev-parse", "--verify", "-q", "HEAD^{commit}"])
        if head_proc.returncode != 0:
            return  # no commits yet
        head = head_proc.stdout.decode().strip()
        key = f"git:{repo.owner}/{repo.repo}"
        cursor = self.store.get_cursor(GIT_CONNECTOR_ID, key)
        revs: list[str]
        if cursor is None:
            revs = [head]
        elif _HEX_SHA.fullmatch(cursor) and self._is_ancestor(repo, cursor, head):
            revs = [f"{cursor}..{head}"]
        else:
            since = (self.clock.now() - timedelta(days=repo.rescan_days)).isoformat()
            log.warning(
                "github_git %s/%s: the cursor is not an ancestor of HEAD or its object is missing;"
                " rescanning the last %d days",
                repo.owner,
                repo.repo,
                repo.rescan_days,
            )
            revs = [f"--since={since}", head]
        for sha, subject, body, names in self._commits(repo, revs):
            yield self._envelope(repo, sha, subject, body, names)
        self.cursor_updates[key] = head

    def _is_ancestor(self, repo: GithubRepoConfig, cursor: str, head: str) -> bool:
        if self._git(repo, ["cat-file", "-e", f"{cursor}^{{commit}}"]).returncode != 0:
            return False
        return self._git(repo, ["merge-base", "--is-ancestor", cursor, head]).returncode == 0

    def _commits(
        self, repo: GithubRepoConfig, revs: list[str]
    ) -> list[tuple[str, str, str, list[str]]]:
        """Return ``(sha, subject, body, changed paths)`` for ``revs``, oldest first."""
        # A random marker no commit author can predict, so a message cannot forge a record split.
        nonce = _secrets.token_hex(12)
        out = self._out(
            repo,
            [
                "log",
                "--no-show-signature",
                "--no-ext-diff",
                "--no-textconv",
                "--name-only",
                f"--format={nonce}%H%x00%s%x00%b%x00",
                *revs,
            ],
        )
        commits = []
        for record in out.split(nonce)[1:]:
            sha, subject, body, rest = record.split("\x00", 3)
            names = [line for line in rest.splitlines() if line.strip()]
            commits.append((sha, subject.strip(), body.strip(), names))
        commits.reverse()
        return commits

    def _diff(self, repo: GithubRepoConfig, sha: str, name: str) -> str:
        return self._out(
            repo,
            [
                "show",
                "--no-show-signature",
                "--no-ext-diff",
                "--no-textconv",
                "--format=",
                sha,
                "--",
                name,
            ],
        )

    # -- envelopes -------------------------------------------------------------------------------

    def _envelope(
        self, repo: GithubRepoConfig, sha: str, subject: str, body: str, names: list[str]
    ) -> SourceEnvelope:
        parts = [subject]
        if body:
            parts.append(body)
        if names:
            parts.append("changed paths:\n" + "\n".join(names))
        if scan("\n\n".join(parts)):
            self.secret_hits += 1
        patterns = [_glob_regex(p) for p in repo.include]
        for name in names:
            pure = PurePosixPath(name)
            if name.startswith('"') or is_denied(pure):  # quoted odd names and the deny list
                continue
            if any(p.match(name) for p in patterns):
                diff = self._diff(repo, sha, name).strip("\n")
                if scan(diff):
                    self.secret_hits += 1
                parts.append(f"diff {name}:\n{diff}")
        text = "\n\n".join(parts)
        source_id = f"github:{repo.owner}/{repo.repo}@{sha}"
        return SourceEnvelope(
            source_id=source_id,
            source_type="github",
            acl_scopes=list(repo.acl_scopes),
            path=source_id,
            text=text,
            sha256=_sha256(text),
            fetched_at=self.clock.now(),
            domain=repo.domain,
        )


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()


# =================================================================================================
# github_api
# =================================================================================================

API_HOST = "api.github.com"
#: A hostile or broken ``Link`` chain stops here instead of looping forever.
MAX_PAGES = 1000
#: Cursor = newest ``updated_at`` seen minus this overlap (D-304).
CURSOR_OVERLAP = timedelta(minutes=5)
_PER_PAGE = "100"
_ISSUE_URL = re.compile(r"/issues/([0-9]+)$")
_PULL_URL = re.compile(r"/pulls/([0-9]+)$")
#: ``(kind, endpoint suffix)``: each is one paginated sequence per repository (R318).
_ENDPOINTS = (
    ("issues", "/issues"),
    ("comments", "/issues/comments"),
    ("reviews", "/pulls/comments"),
)


class _Remote(BaseModel):
    """Parsed remote data. ``hide_input_in_errors`` keeps any value out of a validation error."""

    model_config = ConfigDict(extra="ignore", frozen=True, hide_input_in_errors=True)


class _Issue(_Remote):
    number: int
    title: str
    body: str | None = None
    updated_at: AwareDatetime


class _IssueComment(_Remote):
    id: int
    issue_url: str
    body: str | None = None
    updated_at: AwareDatetime


class _ReviewComment(_Remote):
    id: int
    pull_request_url: str
    body: str | None = None
    updated_at: AwareDatetime


def _iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class GithubApiConnector(SourceConnector):
    """Issues, pull requests, issue comments and PR review comments of each configured repository.

    Needs the ``[github]`` extra (``gidgethub``); only ``gidgethub.sansio`` is used.
    """

    def __init__(
        self,
        instance_root: object,
        config: GithubConfig,
        store: StateStore,
        transport: HttpTransport,
        clock: Clock | None = None,
        *,
        sleeper: Callable[[float], None] = time.sleep,
        max_tries: int = 5,
    ) -> None:
        """Bind to the config, the cursor store and a transport.

        Args:
            instance_root: The instance root (kept for symmetry with the other connectors).
            config: The ``github:`` section; its token is read from ``config.token_env`` per scan.
            store: Read for cursors and ETags; they move through Stage A's commit.
            transport: The HAKF transport; it is wrapped here with ``with_backoff``.
            clock: Time source for envelopes and ``Retry-After`` dates.
            sleeper: Injected so tests spend no real time.
            max_tries: Attempts per request before ``ConnectorError``.

        Raises:
            MissingExtra: ``gidgethub`` is not installed.
        """
        super().__init__()
        try:
            from gidgethub import sansio
        except ImportError:
            raise MissingExtra("github") from None
        self._sansio = sansio
        self.instance_root = instance_root
        self.config = config
        self.store = store
        self.clock = clock or SystemClock()
        self._transport = with_backoff(
            transport, self.clock, sleeper, max_tries, connector_id=API_CONNECTOR_ID
        )
        self.secret_hits = 0
        #: The last ``X-RateLimit-Remaining`` seen (``gidgethub.sansio.RateLimit``), or ``None``.
        self.rate_remaining: int | None = None

    @property
    def connector_id(self) -> str:
        """The id under which the cursors and chunks are stored."""
        return API_CONNECTOR_ID

    def scan(self) -> Iterator[SourceEnvelope]:
        """Yield an envelope per issue, PR, issue comment and review comment seen this run."""
        self.cursor_updates = {}
        self.secret_hits = 0
        if not self.config.repos:
            return
        token = read_token(self.config.token_env)  # never cached: read on every scan (D-307)
        for repo in self.config.repos:
            for kind, suffix in _ENDPOINTS:
                yield from self._endpoint(repo, kind, suffix, token)

    # -- one paginated sequence -----------------------------------------------------------------

    def _endpoint(
        self, repo: GithubRepoConfig, kind: str, suffix: str, token: Any
    ) -> Iterator[SourceEnvelope]:
        path = f"/repos/{repo.owner}/{repo.repo}{suffix}"
        cursor_key = f"api:{repo.owner}/{repo.repo}:{kind}"
        etag_key = f"etag:{repo.owner}/{repo.repo}:{kind}"
        since = self.store.get_cursor(API_CONNECTOR_ID, cursor_key)
        params = {"per_page": _PER_PAGE}
        if kind == "issues":
            params["state"] = "all"
        if since:
            params["since"] = since
        # create_headers is called WITHOUT a token: only the transport adds the bearer (R309).
        headers = self._sansio.create_headers(f"hakf/{__version__}")
        etag = self._stored_etag(etag_key, since)
        if etag:
            headers = {**headers, "if-none-match": etag}
        newest: datetime | None = None
        url = f"https://{API_HOST}{path}"
        for page in range(MAX_PAGES):
            resp = self._transport.request("GET", url, headers=headers, params=params, auth=token)
            if resp.status == 304:  # nothing changed since the ETag
                return
            data, more = self._decipher(resp, path)
            if page == 0:
                self._remember_etag(etag_key, since, resp.headers.get("etag"))
            for item in self._parse(kind, data, path):
                newest = item.updated_at if newest is None else max(newest, item.updated_at)
                envelope = self._envelope(repo, kind, item, path)
                if envelope is not None:
                    yield envelope
            if not more:
                break
            url, params = self._next(more, path)
            headers = {k: v for k, v in headers.items() if k != "if-none-match"}
        else:
            raise ConnectorError(API_CONNECTOR_ID, path)
        if newest is not None:
            self.cursor_updates[cursor_key] = _iso(newest - CURSOR_OVERLAP)

    def _decipher(self, resp: Any, path: str) -> tuple[Any, str | None]:
        """Decode one response with ``gidgethub.sansio``; any failure is ids only."""
        try:
            data, rate, more = self._sansio.decipher_response(resp.status, resp.headers, resp.body)
        except Exception:  # noqa: BLE001 - gidgethub errors carry the server's message: drop it
            raise ConnectorError(API_CONNECTOR_ID, path, resp.status) from None
        if rate is not None:
            self.rate_remaining = rate.remaining
        return data, more

    @staticmethod
    def _next(more: str, path: str) -> tuple[str, dict[str, str]]:
        """Return the next page's URL and params; refuse any URL that is not this endpoint."""
        parts = urllib.parse.urlsplit(more)
        if (
            parts.scheme != "https"
            or parts.netloc != API_HOST
            or parts.path != path
            or parts.fragment
        ):
            raise ConnectorError(API_CONNECTOR_ID, path)
        query = dict(urllib.parse.parse_qsl(parts.query, keep_blank_values=True))
        return f"https://{API_HOST}{path}", query

    def _parse(self, kind: str, data: Any, path: str) -> list[Any]:
        model = {"issues": _Issue, "comments": _IssueComment, "reviews": _ReviewComment}[kind]
        if not isinstance(data, list):
            raise ConnectorError(API_CONNECTOR_ID, path)
        try:
            return [model.model_validate(entry) for entry in data]
        except ValidationError:
            raise ConnectorError(API_CONNECTOR_ID, path) from None

    # -- ETags ------------------------------------------------------------------------------------

    def _stored_etag(self, key: str, since: str | None) -> str | None:
        """Return the stored ETag when it was issued for this same ``since``, else ``None``."""
        raw = self.store.get_cursor(API_CONNECTOR_ID, key)
        if raw is None:
            return None
        try:
            saved = json.loads(raw)
        except ValueError:
            return None
        if isinstance(saved, dict) and saved.get("since") == (since or ""):
            etag = saved.get("etag")
            return etag if isinstance(etag, str) else None
        return None

    def _remember_etag(self, key: str, since: str | None, etag: str | None) -> None:
        if etag and not scan(etag):  # a header that looks like a secret is not stored
            self.cursor_updates[key] = json.dumps({"since": since or "", "etag": etag})

    # -- envelopes --------------------------------------------------------------------------------

    def _envelope(
        self, repo: GithubRepoConfig, kind: str, item: Any, path: str
    ) -> SourceEnvelope | None:
        base = f"github:{repo.owner}/{repo.repo}"
        if kind == "issues":
            source_id = f"{base}#{item.number}"
            text = item.title + (f"\n\n{item.body}" if item.body else "")
            hit = scan(item.title) or (item.body is not None and scan(item.body))
        else:
            pattern, url = (
                (_ISSUE_URL, item.issue_url)
                if kind == "comments"
                else (_PULL_URL, item.pull_request_url)
            )
            match = pattern.search(urllib.parse.urlsplit(url).path)
            if match is None:
                raise ConnectorError(API_CONNECTOR_ID, path)
            letter = "c" if kind == "comments" else "r"
            source_id = f"{base}#{match.group(1)}/{letter}{item.id}"
            text = item.body or ""
            hit = scan(text)
        if hit:
            self.secret_hits += 1  # counted; the envelope goes on and Stage A quarantines it
        return SourceEnvelope(
            source_id=source_id,
            source_type="github",
            acl_scopes=list(repo.acl_scopes),
            path=source_id,
            text=text,
            sha256=_sha256(text),
            fetched_at=self.clock.now(),
            domain=repo.domain,
        )
