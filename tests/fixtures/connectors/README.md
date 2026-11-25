# Connector transport fixtures

`FixtureTransport(root)` serves canned HTTP responses from this directory. No file here holds a
token, a header carrying a credential, or a real payload; they are synthetic.

## File-naming rule

One JSON file per request, named from the method, the URL path and the sorted query parameters:

```text
<METHOD>__<path>[__<k>=<v>&<k>=<v>].json
```

- `METHOD` is upper-case (`GET`, `POST`).
- `path` is the URL path without its leading slash, with every `/` replaced by `_` (so
  `/api/conversations.history` becomes `api_conversations.history`).
- Query parameters are sorted by key, joined with `&`, and percent-encoded; with none, the whole
  `__<...>` part is left out.
- Example: `GET /api/conversations.history?limit=2&channel=C1` reads
  `GET__api_conversations.history__channel=C1&limit=2.json`.

## Envelope

```json
{"status": 200, "headers": {"X-Page": "1"}, "body": {"ok": true}}
```

`status` defaults to 200 and `headers` to none. `body` is a string (served as is) or any JSON value
(served as its JSON text).
