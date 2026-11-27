**Context.** `gidgethub.sansio.create_headers` takes a raw token, and slack-sdk needs the app token (RT-309).

**Decision.** `read_token(env_name)` returns a `Secret` whose repr is `***`. `HttpTransport.request` takes `auth: Secret | None`; only `UrllibTransport` unwraps it into `Authorization`, and refuses a caller-supplied `Authorization` header. `create_headers` is called without a token. The one other unwrap site is `SocketModeClient(app_token=…)`. HTTP library loggers are held at WARNING.

**Consequences.** Two audited unwrap sites; fixtures and errors never see a token.
