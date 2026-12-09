# Debugging

Centrifugo v6.10.x OSS. Log messages below are quoted exactly; in JSON logs they
are the `message` field, with `channel`, `client`, `user`, `error`, `code` as
separate fields.

## Contents

- First steps
- Raise the log level
- Inspect live state with the server API
- Symptom → log line → fix (startup, connect, subscribe, publish/API, delivery, brokers, proxies)
- Silent failures (nothing is logged)
- Traps

## First steps

1. Read the first ~30 log lines after start: config file used, engine, enabled
   endpoints (`serving websocket, api, admin, prometheus, health, uni_sse ... endpoints on :8000`),
   warnings.
2. `centrifugo checkconfig --strict -c config.json` fails on unknown keys
   (`unknown keys in config: ...`); plain `checkconfig` only validates values.
3. `centrifugo checktoken -c config.json <JWT>` / `checksubtoken` verify a token
   with the server's key settings and print the user/channel.
4. Reproduce with a raw WebSocket:
   `wscat -c 'ws://localhost:8000/connection/websocket?cf_ws_frame_ping_pong=true'`, then
   `{"id":1,"connect":{"token":"<JWT>"}}`, `{"id":2,"subscribe":{"channel":"chat:1"}}`.
   Replies show the exact error code.
5. Publish from the server API and watch the subscriber; `info`, `channels`,
   `presence` show what the server sees.

## Raise the log level

`log.level` in config, `CENTRIFUGO_LOG_LEVEL=debug`, or `--log.level=debug`;
restart (SIGHUP does not change it). `info` already shows rejected client
commands (`client command error` with `code`); `debug` adds connection and
subscription lifecycle lines and `http request` (path, status) for every HTTP
request. `trace` dumps every protocol frame (development only). Without a
terminal logs are JSON on stderr.

## Inspect live state with the server API

`POST /api/info` with `{}` (nodes, versions, counts refreshed every ~3 s),
`/api/channels` with `{"pattern": "chat:*"}` (channels with subscribers now),
`/api/presence` (needs `presence: true`), `/api/history` with `limit` and
`reverse: true`, and a probe `/api/publish`.

Server API errors come with HTTP 200 and `{"error": {...}}`; a wrong or missing
API key gives HTTP 401 with an empty body (and error log `API key is empty` when
`http_api.key` is not set at all).

## Symptom → log line → fix

### Startup

| Symptom | Log line (level) | Fix |
|---|---|---|
| Process exits at start | `error validating config` (fatal) with `error`, e.g. `namespace m: invalid namespace name – m (must match ^[-a-zA-Z0-9_.]{2,}$ regular expression)`, `both history size and history ttl required for history`, `auto_cache_recover requires force_recovery and force_recovery_mode set to cache`, `map.key_ttl is required when map.mode is "ephemeral"` | Fix the named option. Namespace names: 2+ chars of `[-a-zA-Z0-9_.]`. |
| Option seems ignored | `unknown key in configuration file` (warn, `key`), `unknown var in environment` (warn) | v6 paths are nested: `client.allowed_origins`, `channel.namespaces`, `http_api.key`, `log.level`. |
| Redis not ready at start | `waiting for Redis on startup` (info) | With `startup_wait_timeout` it retries; without, Centrifugo exits on the first failure. |

### Connect

| Symptom | Log line (level) | Fix |
|---|---|---|
| Browser: connection fails with HTTP 403 (any transport) | `request Origin is not authorized due to empty allowed_origins` or `request Origin is not authorized` (info, `origin`, `allowed_origins`) | Add the exact page origin to `client.allowed_origins`. |
| HTTP 404 on the connection URL | `http request` with `status: 404` (debug only) | Path is `/connection/websocket`; uni/SSE/HTTP-stream endpoints exist only when enabled. |
| Disconnect `3500 invalid token` | `invalid connection token` (info, `error`: `invalid token: signature is not valid`, `invalid token: token format is not valid`, ...) | Same key/algorithm as `client.token.hmac_secret_key` / `rsa_public_key` / JWKS; JWT must be `header.payload.signature`. |
| Connect error `109 token expired` | `client command error` (info, `code: 109`) | `exp` in the past or in milliseconds; issue fresh tokens via `getToken`. |
| Disconnect `3501 bad request` right after connect | `client credentials not found` (info) | No token sent and no connect proxy / `client.allow_anonymous_connect_without_token`. |
| Connect error `102 unknown channel` | `error verifying connection token` (error, `error`: `102: unknown channel`) | The token `channels` claim lists a channel whose namespace is not configured. |
| Disconnect `3504 connection limit` | `limit of connections for user reached` (info) | `client.user_connection_limit`. |
| New connections refused | `node connection limit reached` (warn) | `client.connection_limit` / `client.connection_rate_limit`. |
| Commands fail with `111`, or disconnects `3013` (reconnect loop right after connect) | Metric `centrifugo_client_num_server_disconnects{code="3013"}` | `client.rate_limit` too tight: the short bucket must exceed the connect burst (subscribes). |

### Subscribe

| Symptom (reply) | Log line (level) | Fix |
|---|---|---|
| `102 unknown channel` | `subscribe unknown channel` (info) | Namespace prefix not configured, or a typo in the channel. |
| `103 permission denied` | `attempt to subscribe without sufficient permission` (info) | `allow_subscribe_for_client` (or `_for_anonymous`), a subscription token, or a subscribe proxy. |
| `103` on `$`-prefixed channel | `attempt to subscribe on private channel without token` (warn) | Pass a subscription token. |
| `103` | `subscription type not allowed for namespace` (info) | Use the SDK method matching `subscription_type` (`newMapSubscription`, ...). |
| `103` | `invalid subscription token` (info) | Wrong key/claims in the subscription token. |
| Whole connection closed `3500` | `token channel mismatch`, `token user mismatch`, `token client mismatch` (info) | Subscription token `channel` must equal the channel exactly; `sub` must equal the connection user. |
| `107 bad request` | `invalid channel name`, `channel too long` (info) | Check `channel_regex`, `channel.max_length` (255). |
| `107` | `tags filter not allowed` (info) | `allow_tags_filter: true`. |
| `105 already subscribed` | `client already subscribed on channel` (info) | One subscription per channel per connection; reuse it (`getSubscription`). |
| `106 limit exceeded` | `maximum limit of channels per client reached` (info) | `client.channel_limit` (128). |
| Subscribe proxy failing (`100`) | `error proxying subscribe` (error) | Backend endpoint, timeout, response format. |

### Publish and server API

| Symptom | Log line (level) | Fix |
|---|---|---|
| API `107`, `"error":"data required"` | `bad publish request` (warn) | Send non-empty `data` (or `b64data`), or `publication_data_format: "binary"`. |
| API `107` on a map / stream channel | `publish called on non-stream namespace`, `map_publish called on non-map namespace` (warn) | Use `map_publish` for map namespaces, `publish` for stream ones. |
| API `108` on history / presence | `history is not enabled for channel in Centrifugo configuration (history_size and history_ttl must both be > 0)`, `presence is not enabled for channel in Centrifugo configuration` (warn) | Enable in the namespace. |
| Client publish `103` | `attempt to publish without sufficient permission` (info) | `allow_publish_for_subscriber` / `_for_client`, or a publish proxy. |
| Client publish `107` | `publish data validation failed` (info) | Data does not match `publication_data_format`. |
| JSON clients disconnected `3506` | `inappropriate protocol publication` (warn) | Binary data published to a channel with JSON-protocol subscribers. |
| Consumer drops messages | `non retryable error during consuming, skip message`, `skip malformed consumed message` (error) | Message must be a valid command JSON; channel/namespace must exist. |

### Delivery and brokers

| Symptom | Where to look | Fix |
|---|---|---|
| Subscriber gets nothing | `channels` API: is the channel listed with `num_clients`? Same exact string on both sides (case, namespace prefix, `$`, `#user` part) | Fix the channel string. |
| Only clients on one node get messages | `info` lists one node per process; `engine_type: memory` at start | Use `engine.type: "redis"` (or another shared broker) for several nodes. |
| Clients disconnected `3008 slow` | Metric `centrifugo_client_num_server_disconnects{code="3008"}`, no log line | Client cannot keep up; reduce volume or raise `client.queue_max_size`. |
| Gaps, `2500` unsubscribes | `centrifugo_client_num_server_unsubscribes{code="2500"}`; debug `client insufficient state (offset)` / `(epoch)` / `(lag)` | Broker drops or lag; check Redis, `centrifugo_broker_redis_pub_sub_dropped_messages`. |
| Redis PUB/SUB broken | `pub/sub connection error` (error), `no PUB/SUB message received since liveness probe was sent, restarting PUB/SUB connection` (warn), `redis: READONLY reply, the server was demoted; reconnecting` (warn) | Network/failover; Centrifugo reconnects. |
| After Redis failover, clients resync | `Redis reused stream offsets, writes were lost: stream reset` (warn) | Expected with `detect_lost_writes`; clients get `recovered: false`. |

### Proxies

| Symptom | Log line (level) | Fix |
|---|---|---|
| Connect fails with `100`, client retries | `error proxying connect` (error, `error`) | Backend reachable? `timeout` (default 1s) long enough? |
| Connect fails `102` with proxy `channels` | `unknown channel in connect result channels` / `... subs` (warn) | Channels returned by the proxy must belong to configured namespaces. |

## Silent failures

Nothing is logged for these; check the reply or client state.

| What happens | How to see it | Fix |
|---|---|---|
| Recovery requested (`since`, `recoverable: true`, `getState`) on a namespace without recovery | Subscribe reply has `was_recovering: true` and no `recoverable`; SDK `subscribed` ctx `recoverable: false, recovered: false` | `force_recovery` (or `allow_recovery`/history permission) + `history_size` + `history_ttl`. |
| `allow_recovery` without history | `recoverable: true` but `recovered` never true | Add `history_size` + `history_ttl`. |
| Client asked `joinLeave: true` without presence permission | No `join`/`leave` events | `allow_presence_for_subscriber`, or `force_push_join_leave`. |
| `join_leave` on but client did not ask and no `force_push_join_leave` | No events | Set `force_push_join_leave: true`. |
| Delta requested but not applied | Publications arrive without `delta: true` | `allowed_delta_types`, history, positioning/recovery, no tags filter, publish with `delta: true` or `delta_publish`. |
| Publishing to a channel nobody listens to | API returns success | Check `channels`; nothing is stored unless history is on. |
| `allowed_origins` is fine but SSE/HTTP-stream blocked in browser | Browser console CORS error | Origin must match exactly; `/emulation` must be proxied to Centrifugo. |
| An exception in a centrifuge-js event handler | Client goes to `disconnected` with code 2 (`badProtocol`), no reconnect | Catch errors inside handlers. |
| Unidirectional `EventSource` reconnect loop | Repeated `disconnect` push with `3500`, browser keeps reconnecting | Close the `EventSource` on 35xx codes; refresh the token. |

## Traps

- Wrong: debugging on `warn` level → Right: rejections are logged at `info`; lifecycle at `debug`.
- Wrong: `checkconfig` passes so config is right → Right: use `--strict`; also read `unknown key in configuration file` warnings at start.
- Wrong: assume no log line means no problem → Right: recovery, join/leave and delta negotiation fail silently; inspect replies and SDK contexts.
- Wrong: compare channels loosely → Right: channel names are exact, case-sensitive strings including the namespace prefix.
- Wrong: expect `info` counters to update instantly → Right: they refresh every ~3 s.
- Wrong: test multi-node delivery with the memory engine → Right: shared broker (Redis).
- Wrong: reconnect forever on 3500 → Right: fix token generation; the code is terminal.
- Wrong: use `client.insecure: true` to "fix" permission errors in production → Right: configure the namespace permissions or tokens.
