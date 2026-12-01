# Sources: server-python.md

All pycent paths at tag v6.0.0 (working tree verified equal to the tag).
Run-checked: snippets executed with Python 3.14, `pip install` of a pycent checkout at the tag with the `crypto` extra
(cent 6.0.0), against Centrifugo built from centrifugo@v6.10.4 on port 21010
(config: api key, HMAC secret, namespace `news` with history+presence, connect proxy).

| Fact | Source |
|---|---|
| PyPI package `cent`, extra `cent[crypto]`, Python 3.11+, httpx2 only dependency | pycent@v6.0.0:README.md (install block, version table); pyproject.toml; PyPI shows 6.0.0 |
| `cent.Client(api_endpoint, *, api_key, request_timeout, http_client, ...)` | pycent@v6.0.0:cent/_client.py `Client.__init__` |
| `AsyncClient`, one per event loop, `InvalidConfigError` on second loop | cent/_client.py `AsyncClient`; README "Create the client once" |
| `request_timeout` default 10 s, per-call `timeout=`, `CentTimeoutError` is `TimeoutError` | README "Timeouts"; cent/_errors.py `CentTimeoutError(CentError, TimeoutError)`; run: `info(timeout=1e-6)` |
| Endpoint ending in `/publish` refused | run: `InvalidConfigError` "ends with the method 'publish'" |
| `close()` / `aclose()`, context managers | cent/_client.py `Client.close`, `__enter__`, `AsyncClient.aclose`, `__aenter__` |
| Keyword-only methods | cent/_api.py `publish(self, *, channel, ...)`; run: positional call → TypeError |
| `data=None` unset; `RawJSON("null")` for JSON null | run: InvalidRequestError message "pass data=cent.RawJSON('null')" |
| `str` data published as JSON string | README "Payloads"; run: `data=json.dumps(...)` stored as string |
| `publish(..., idempotency_key)`, `PublishResult.offset/epoch/position()` | cent/_api.py `publish`; run: duplicate key returns same offset |
| `retryable`, `exponential_backoff(base, limit)` | cent/_errors.py `retryable`; cent/_retry.py `exponential_backoff`; README "Retries" loop |
| Key 5 min per channel, NATS ignores keys | cent/_api.py `publish` docstring `idempotency_key` |
| `BroadcastFailedChannelsError.failed/total/result/retryable_channels()` | cent/_errors.py `BroadcastFailedChannelsError`; run: `nope:x` → 102 |
| `BroadcastResult.failed` is a property; `ChannelResult.channel/result/error/attempts` | cent/_broadcast.py |
| Partial error not an `ApiError` of parts | cent/_errors.py docstring of `BroadcastFailedChannelsError` |
| `broadcast_with_retry(max_attempts=2 default, attempt_timeout, on_attempt_error, timeout)`, `res.idempotency_key` | cent/_api.py `broadcast_with_retry`; README "Retrying"; run: key `pycent-...` |
| `presence` → `PresenceResult.presence: dict[str, ClientInfo]`; `presence_stats` → `num_clients`, `num_users` | cent/_api.py `PresenceResult`, `PresenceStatsResult` |
| `history(channel, limit, since, reverse)`; no limit = position only | cent/_api.py `history` docstring; run: 0 publications |
| `history_all` yields `HistoryItem` with `position()`; refuses limit < 1, reverse | cent/_api.py `history_all`; run: InvalidRequestError |
| Presence/history disabled → code 108 | centrifugo@v6.10.4:internal/api/api.go lines 620-622, 718 `ErrorNotAvailable` |
| `UnrecoverablePositionError` 112 | cent/_errors.py |
| `new_batch(parallel=False)`, `Pending.result()`, `BatchFailedCommandsError` | cent/_client.py `new_batch`; cent/_errors.py; run |
| `cent.command.publish` → `method`, `payload` (str JSON text), `to_json()` | cent/_command.py `Command`; run: payload object inside to_json |
| `token.Key.hmac/from_pem/with_key_id`, `token.connection`, `token.subscription`, `ConnectionClaims`, `SubscriptionClaims`, `NEVER` | cent/token.py; run: token accepted by Centrifugo WebSocket connect |
| int expiry → TypeError; naive datetime → InvalidRequestError | run |
| RSA 2048+, crypto extra for asymmetric keys | README "Tokens", "Key rotation with JWKS" |
| `endpoints.JWKS`, `ConnectionToken`, `SubscriptionToken`, `Forbidden` | cent/endpoints.py |
| Proxy handler class names, `(func, *, on_error, max_body)` | cent/proxy/__init__.py `_ProxyHandler`, handler classes |
| `OnError = Callable[[HTTPRequest, Exception], None]` | cent/proxy/__init__.py line 102 |
| `ProxyError(code, message, temporary)`, `Disconnect(code, reason)`, code ranges, 32-byte reason | cent/proxy/__init__.py; README "Proxy" |
| Wrong return type → 500 | cent/proxy/__init__.py `_ProxyHandler._end` |
| `HTTPRequest.headers` case-insensitive | cent/_http.py `HTTPRequest` |
| `.asgi`, `.wsgi` (blocking only), `handle`, `ahandle`, trailing slash when mounted | cent/_http.py `Handler`; README "HTTP handlers" |
| uvicorn needs `--interface asgi3` for `handler.asgi` alone | run: uvicorn auto-detect treated it as ASGI2 → TypeError; with asgi3, connect proxy accepted (cookie) and Disconnect 4501 closed the socket |
| Error classes and codes 100,102,104,107,108,111,112,113 | cent/_errors.py `CODE` constants |
| `UnauthorizedError` subclass of `HTTPError` | cent/_errors.py; run: bad key → 401 |
| PRO method 404 hint | run: `device_list()` → HTTPError 404 "Centrifugo PRO method" |
| Fake transport with `httpx2.MockTransport`; `ApiError.from_wire`; `ChannelResult`; error constructor | README "Testing"; run: fake.py |
| `httpx.Client` refused | README "HTTP client, tracing and metrics" |
| Unknown namespace → 102 | run: `user:1`, `orders:42` without namespace → UnknownChannelError |

## Review fixes 2026-12-01

| Fact | Source |
|---|---|
| Token endpoints take GET and POST; channel from JSON body or `?channel=` | pycent v6.0.0 cent/endpoints.py L76-130 |
| FastAPI integration via `ahandle(method, headers, body, query=, raw=)` | README L415-465 |
| FastAPI snippet executed (TestClient: 403 without user, 200 with, 403 for other channel) with cent 6.0.0 | local build at the tag (scratch project, not kept) |
