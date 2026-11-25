---
id: OPR.0.3.0.3
slice: 03-connector-transport
mission: release-0.3.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Add one injectable HTTP transport whose stdlib implementation alone opens sockets and unwraps the token, a fixture transport for tests, Retry-After backoff on an injected clock, an env-only Secret credential reader and an id-only ConnectorError."
depends_on: [OPR.0.3.0.2]
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: audit_failed
node_id: hakf_connectors
parent: null
hacf_touches: [src/hakf/connectors/http.py, src/hakf/connectors/secrets.py, src/hakf/connectors/__init__.py, tests/unit/test_transport.py, "tests/fixtures/connectors/**", spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: Connector HTTP transport and credentials

## Intent

Give every live connector one injectable HTTP seam whose only socket-opening implementation is a
stdlib transport that alone unwraps the token, plus a fixture transport for tests, `Retry-After`
backoff on an injected clock, an env-only credential reader whose value never prints, and a
connector error type that carries ids only.

Context the builder needs:
- **Authority:** mission `SPEC.md` §5.0 R308, R309; §5.1 D-301, D-307; §5.7; US-303 (transport
  part), US-310, US-311.
- **Ledger:** `hakf_connectors`. New files `src/hakf/connectors/http.py`,
  `src/hakf/connectors/secrets.py`, `tests/unit/test_transport.py`, `tests/fixtures/connectors/**`
  (the directory and a README naming the file-naming rule).
- **Code facts:** the clock protocol is `hakf.core.clock`; the socket guard is in
  `tests/conftest.py` (`test_offline_guard.py` pins it).

## 1. The Confidence Mandate

**Score: 9/10.** Stdlib only, fully seam-tested. Held back: the exact HTTP-date parsing of
`Retry-After` across formats; `email.utils.parsedate_to_datetime` is the reference, and an
unparseable value falls back to the exponential schedule.

## Mini-requirements

1. **`secrets.py`:** `Secret` (slots, `__repr__`/`__str__` → `***`, `__eq__` by identity only, no
   `__reduce__` pickling of the value, `reveal()` the one accessor); `read_token(env_name) -> Secret`
   reads `os.environ` only; missing or empty → `MissingCredential(env_name)` whose message names the
   variable only. No file is ever read.
2. **`http.py`:** `HttpResponse(status, headers, body)` (redacting `repr`: body length only);
   `HttpTransport` Protocol `request(method, url, *, headers, params, auth: Secret | None) ->
   HttpResponse`.
   - `UrllibTransport(timeout=30, opener=None)`: TLS verification on, `User-Agent: hakf/<version>`;
     the only place that calls `auth.reveal()`, adding `Authorization: Bearer …`; refuses a caller
     `headers` dict containing `Authorization` (`ConnectorError`). Tested against an injected fake
     opener, never a socket.
   - `FixtureTransport(root)`: maps `(method, path, sorted params)` to a file under
     `tests/fixtures/connectors/`; records calls with `auth` as `***`; raises if it ever sees an
     `Authorization` header; supports a status, headers and a body per file (a small JSON envelope).
   - `with_backoff(transport, clock, sleeper, max_tries=5)`: on 403/429 with `Retry-After` (seconds
     or HTTP-date) sleep that long; on 5xx or a rate-limit without it, exponential from 1 s capped at
     60 s; after 5 tries raise `ConnectorError`.
   - **Retry-After cap (R339, replan of this slice):** `MAX_RETRY_AFTER_S = 300`. A finite
     `Retry-After` (seconds, or an HTTP-date measured against the injected clock) above 300 s raises
     `ConnectorError` (id and path only, status kept) at once, without sleeping; the cursor does not
     move, so the next run resumes. A value of 0 or below, or an HTTP-date in the past, sleeps 0 s.
     Non-finite or unparseable values fall back to the exponential schedule. Worst case per request
     is therefore 4 × 300 s.
3. **`ConnectorError(connector_id, what, status=None)`**: its message holds the connector id, the URL
   path (no query string) and the status only, never headers, body or query values.
4. **Logging (R308):** `quiet_http_loggers()` sets `urllib3`, `http.client` and `slack_sdk` loggers
   to WARNING and `http.client.HTTPConnection.debuglevel = 0`; the transports call it once.
5. **Tests:** a planted env token (assembled at run time) is absent from every log, exception,
   `repr` and fixture-transport record (the slice 2 no-leak fixture); backoff honours both
   `Retry-After` forms in zero real time; `read_token` on a missing var names it; the
   `Authorization`-in-headers refusal.
   **R339 tests:** `Retry-After: 99999999` and an HTTP-date in year 9999 each raise `ConnectorError`
   with no `sleeper` call; `Retry-After: 300` sleeps 300 s (fake clock); `-5` and a past date sleep
   0 s.

## 3. Implementation Plan (Task List)

- [x] Task 1: failing tests for `Secret`/`read_token`.
- [x] Task 2: `secrets.py`.
- [x] Task 3: failing transport and backoff tests with a fake opener and fake clock.
- [x] Task 4: `http.py`, `ConnectorError`, `quiet_http_loggers`. Run the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** open a socket in any test; **DO NOT** add any dependency.
- **DO NOT** put a token in a URL, a query string, a log, an exception or a cache file.
- **DO NOT** read a token file (`~/.cache/huggingface/token` included).
- **DO NOT** unwrap a `Secret` outside `UrllibTransport` (slice 6 adds the one Socket Mode site).

## Proof contract

- [x] `Secret` never prints its value; `read_token` reads only the environment (tests).
- [x] Only `UrllibTransport` unwraps; `FixtureTransport` never sees `Authorization` (tests).
- [x] Backoff obeys `Retry-After` and the cap with a fake clock.
- [x] The no-leak fixture passes with a planted token.
- [ ] A `Retry-After` above 300 s raises `ConnectorError` without sleeping (R339 tests).
- [x] The oracle exits 0.

## Source material

- `missions/release-0.3.0/SPEC.md` §5.0 R308, R309; §5.1 D-301, D-307
- `src/hakf/core/clock.py`, `tests/conftest.py`

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- Slice 2 (the no-leak fixture). Slices 5, 6 and 10 build on the transport.
