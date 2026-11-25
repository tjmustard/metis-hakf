# Slack fixtures

Synthetic only: no real workspace content, no token. Every ts is `T0 - n seconds` for
`T0 = 2026-11-25T12:00:00Z`.

- `events.json`: Socket Mode `events_api` envelopes by name (a new root and reply, an edit, a
  delete, a join, a bot message, another channel, a reaction, two malformed ones).
- `thread_basic.json`: one thread as `conversations.replies` would return it (a root, three
  replies and a bot message).
