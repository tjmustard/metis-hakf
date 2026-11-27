"""The one injectable HTTP seam for live connectors (R308, R309, D-301, D-307).

``UrllibTransport`` is the only socket-opening implementation and the only place a ``Secret`` is
unwrapped. ``FixtureTransport`` serves canned files for tests. ``with_backoff`` wraps either with
``Retry-After`` handling on an injected clock. ``ConnectorError`` carries the connector id, the URL
path and the status, never a header, a body or a query value.
"""

import http.client
import json
import logging
import math
import re
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Protocol

from hakf import __version__
from hakf.connectors.secrets import Secret
from hakf.core.clock import Clock

_QUIET_LOGGERS = ("urllib3", "http.client", "slack_sdk")
_BACKOFF_START = 1.0
_BACKOFF_CAP = 60.0
MAX_RETRY_AFTER_S = 300
_DELTA_SECONDS = re.compile(r"-?[0-9]+")  # ASCII only: str.isdigit() accepts '\xb2'


def _path_of(what: str) -> str:
    """Return ``what`` as a bare URL path: no scheme, host, query string or fragment."""
    parsed = urllib.parse.urlsplit(what)
    return parsed.path or "/"


class ConnectorError(Exception):
    """A connector or transport failure. The message holds ids only (R308)."""

    def __init__(self, connector_id: str, what: str, status: int | None = None) -> None:
        """Build the message from the connector id, the URL path of ``what`` and the status."""
        path = _path_of(what)
        suffix = f" (status {status})" if status is not None else ""
        super().__init__(f"{connector_id}: {path}{suffix}")
        self.connector_id = connector_id
        self.path = path
        self.status = status


@dataclass(frozen=True)
class HttpResponse:
    """A response: status, lower-cased headers and the raw body. ``repr`` shows its length only."""

    status: int
    headers: Mapping[str, str]
    body: bytes = field(repr=False)

    def __repr__(self) -> str:
        """Show the status and the body length, never headers or content."""
        return f"HttpResponse(status={self.status}, body_len={len(self.body)})"


class HttpTransport(Protocol):
    """The seam every live connector talks through."""

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str] | None,
        params: Mapping[str, str] | None,
        auth: Secret | None,
    ) -> HttpResponse:
        """Send one request and return the response, whatever its status."""
        ...


def quiet_http_loggers() -> None:
    """Silence HTTP debug logging, which can echo request headers (R308)."""
    for name in _QUIET_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)
    http.client.HTTPConnection.debuglevel = 0


def _has_authorization(headers: Mapping[str, str] | None) -> bool:
    return any(k.lower() == "authorization" for k in (headers or {}))


class UrllibTransport:
    """Stdlib HTTPS transport: TLS verification on; the bearer is added here and nowhere else."""

    def __init__(
        self,
        timeout: float = 30,
        opener: Any = None,
        *,
        connector_id: str = "http",
    ) -> None:
        """Configure the transport.

        Args:
            timeout: Per-request timeout in seconds.
            opener: Anything with ``open(request, timeout=...)``; tests inject a fake so no socket
                opens. The default is a stock ``urllib`` opener (certificate verification on).
            connector_id: Named in a ``ConnectorError``.
        """
        quiet_http_loggers()
        self._timeout = timeout
        self._opener = opener if opener is not None else urllib.request.build_opener()
        self._connector_id = connector_id

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        params: Mapping[str, str] | None = None,
        auth: Secret | None = None,
    ) -> HttpResponse:
        """Send the request. A non-2xx status is returned, not raised; a network failure raises."""
        if _has_authorization(headers):
            raise ConnectorError(self._connector_id, url)
        full = url
        if params:
            full = f"{url}?{urllib.parse.urlencode(sorted(params.items()))}"
        req = urllib.request.Request(full, method=method.upper())
        for key, value in (headers or {}).items():
            req.add_header(key, value)
        req.add_header("User-Agent", f"hakf/{__version__}")
        if auth is not None:
            # Unredirected: urllib must not forward the bearer to another host on a redirect.
            bearer = f"Bearer {auth.reveal()}"
            if not (bearer.isascii() and bearer.isprintable()):
                # A CR/LF or non-latin-1 character makes http.client echo the whole value.
                raise ConnectorError(self._connector_id, url) from None
            req.add_unredirected_header("Authorization", bearer)
        try:
            raw = self._opener.open(req, timeout=self._timeout)
        except urllib.error.HTTPError as exc:
            raw = exc
        except (urllib.error.URLError, OSError, http.client.HTTPException, ValueError):
            # ValueError: http.client reports an illegal header value with the value in the text.
            # `from None`: the original may name a host or echo a header; keep only ids.
            raise ConnectorError(self._connector_id, url) from None
        try:
            status = getattr(raw, "status", None) or raw.getcode()
            body = raw.read()
            hdrs = {k.lower(): v for k, v in raw.headers.items()}
        finally:
            close = getattr(raw, "close", None)
            if close is not None:
                close()
        return HttpResponse(int(status), hdrs, body)


def _fixture_name(method: str, url: str, params: Mapping[str, str] | None) -> str:
    path = _path_of(url).strip("/").replace("/", "_")
    name = f"{method.upper()}__{path}"
    if params:
        query = "&".join(
            f"{urllib.parse.quote(str(k), safe='')}={urllib.parse.quote(str(v), safe='')}"
            for k, v in sorted(params.items())
        )
        name += f"__{query}"
    return name + ".json"


class FixtureTransport:
    """Serves canned responses from files; the file-naming rule is in the fixtures README."""

    def __init__(self, root: Path | str, *, connector_id: str = "fixture") -> None:
        """Serve files under ``root``; ``calls`` records every request with ``auth`` masked."""
        quiet_http_loggers()
        self._root = Path(root)
        self._connector_id = connector_id
        self.calls: list[dict[str, Any]] = []

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        params: Mapping[str, str] | None = None,
        auth: Secret | None = None,
    ) -> HttpResponse:
        """Return the fixture for this request, or raise ``ConnectorError`` naming the path only."""
        if _has_authorization(headers):
            raise ConnectorError(self._connector_id, url)
        self.calls.append(
            {
                "method": method.upper(),
                "path": _path_of(url),
                "params": dict(sorted((params or {}).items())),
                "auth": None if auth is None else "***",
            }
        )
        file = self._root / _fixture_name(method, url, params)
        if not file.is_file():
            raise ConnectorError(self._connector_id, url)
        envelope = json.loads(file.read_text(encoding="utf-8"))
        body = envelope.get("body", "")
        data = body.encode("utf-8") if isinstance(body, str) else json.dumps(body).encode("utf-8")
        headers_out = {str(k).lower(): str(v) for k, v in envelope.get("headers", {}).items()}
        return HttpResponse(int(envelope.get("status", 200)), headers_out, data)


def _is_rate_limit(resp: HttpResponse) -> bool:
    if resp.status == 429:
        return True
    return resp.status == 403 and (
        "retry-after" in resp.headers or resp.headers.get("x-ratelimit-remaining") == "0"
    )


def _retry_after(value: str | None, clock: Clock) -> float | None:
    """Seconds from a ``Retry-After`` value (delta-seconds or HTTP-date); None if unusable."""
    if value is None:
        return None
    text = value.strip()
    if _DELTA_SECONDS.fullmatch(text):
        seconds = float(text)  # "9" * 400 gives inf
    else:
        try:
            when = parsedate_to_datetime(text)
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
            seconds = (when - clock.now()).total_seconds()
        except (TypeError, ValueError, OverflowError):
            return None
    return max(0.0, seconds) if math.isfinite(seconds) else None


class _BackoffTransport:
    def __init__(
        self,
        inner: HttpTransport,
        clock: Clock,
        sleeper: Callable[[float], None],
        max_tries: int,
        connector_id: str,
    ) -> None:
        self._inner = inner
        self._clock = clock
        self._sleeper = sleeper
        self._max_tries = max_tries
        self._connector_id = connector_id

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        params: Mapping[str, str] | None = None,
        auth: Secret | None = None,
    ) -> HttpResponse:
        """Retry rate limits and 5xx; return anything else. Raise after ``max_tries`` attempts."""
        delay = _BACKOFF_START
        last = 0
        for attempt in range(1, self._max_tries + 1):
            resp = self._inner.request(method, url, headers=headers, params=params, auth=auth)
            last = resp.status
            retry = resp.status >= 500 or _is_rate_limit(resp)
            if not retry:
                return resp
            if attempt == self._max_tries:
                break
            wait = None
            if _is_rate_limit(resp):
                wait = _retry_after(resp.headers.get("retry-after"), self._clock)
            if wait is not None and wait > MAX_RETRY_AFTER_S:
                # R339: not obeyed; the cursor stays, so the next run resumes.
                raise ConnectorError(self._connector_id, url, last)
            if wait is None:
                wait = delay
                delay = min(delay * 2, _BACKOFF_CAP)
            self._sleeper(wait)
        raise ConnectorError(self._connector_id, url, last)


def with_backoff(
    transport: HttpTransport,
    clock: Clock,
    sleeper: Callable[[float], None],
    max_tries: int = 5,
    *,
    connector_id: str = "http",
) -> HttpTransport:
    """Wrap ``transport`` with ``Retry-After`` and exponential backoff.

    A 429 (or a 403 that carries ``Retry-After`` or ``X-RateLimit-Remaining: 0``) sleeps the
    ``Retry-After`` value, in seconds or as an HTTP-date read against ``clock``. A 5xx, or a rate
    limit without a usable ``Retry-After``, sleeps 1 s doubling to a 60 s cap. A ``Retry-After``
    above ``MAX_RETRY_AFTER_S`` (300 s) raises ``ConnectorError`` at once without sleeping (R339).
    ``sleeper`` is injected so tests spend no real time.
    """
    return _BackoffTransport(transport, clock, sleeper, max_tries, connector_id)
