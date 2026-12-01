# Server API (HTTP and gRPC)

Contents: HTTP request rules · Responses and errors · Methods · batch,
broadcast, idempotency · gRPC API · Traps

The server API is for your backend only: publish, server-side subscribe/unsubscribe, disconnect, presence, history. In application code prefer an official server SDK (see the server SDK references); they handle retries with idempotency keys, timeouts, broadcast partial failures and token helpers. Use raw HTTP for scripts, curl debugging, or languages without an SDK.

## HTTP request rules

- `POST <api host>/api/<method>`, body is a JSON object. Path prefix `http_api.handler_prefix` (`/api`). Served on `http_server.internal_port` when set (on the main port with `http_api.external: true`).
- Auth with `http_api.key`, any of: header `X-API-Key: <key>`; header `Authorization: apikey <key>`; query `?api_key=<key>`. Wrong/missing key → HTTP 401 with empty body. Empty `http_api.key` (and not `http_api.insecure`) → every call 401.
- Body must be valid JSON for the method: an empty body or invalid JSON → HTTP 400 plain text `Bad Request`. Send `{}` for methods without parameters (`info`).
- Field names are snake_case and matched case-insensitively; unknown keys are silently ignored (`idempotencyKey` is dropped, `idempotency_key` works).
- Non-POST → 405; unknown method path → 404; body over 32 MiB → 413.
- `data` is any JSON value. Binary payloads over HTTP go in `b64data` (base64); over gRPC use `data` bytes.

```bash
curl -s -X POST http://localhost:8000/api/publish \
  -H "X-API-Key: $CENTRIFUGO_API_KEY" \
  -d '{"channel": "chat:room1", "data": {"text": "hello"}}'
# {"result":{"offset":3,"epoch":"uVwzUXNI"}}   (offset/epoch only when the namespace has history)
```

## Responses and errors

Default mode: HTTP 200 with either `{"result": {...}}` or `{"error": {"code": N, "message": "...", "temporary": true}}`. Always check `error` before using `result`.

| Code | Message | Typical cause | Transport mode HTTP / gRPC |
|---|---|---|---|
| 100 | internal server error | Broker/engine failure; `temporary: true` → retry with the same `idempotency_key` | 500 / Internal |
| 102 | unknown channel | Namespace not configured | 404 / NotFound |
| 104 | not found | Unknown method in `rpc` or batch command | 404 / NotFound |
| 107 | bad request | Missing `channel`/`data`, data violates `publication_data_format`, `publish` into a map namespace, bad base64 | 400 / InvalidArgument |
| 108 | not available | History or presence not enabled in the namespace; feature not configured | 400 / InvalidArgument |
| 111 | too many requests | Rate limit (`temporary: true`) | 429 / ResourceExhausted |
| 112 | unrecoverable position | `history` `since` outside retained stream or wrong epoch | 416 / OutOfRange |

Transport error mode: `http_api.error_mode: "transport"` (or per request header `X-Centrifugo-Error-Mode: transport`) returns the HTTP status above with body `{"code":102,"message":"unknown channel"}`. `grpc_api.error_mode: "transport"` does the same with gRPC status codes.

Server API calls skip channel permission flags, `channel_regex` and proxies; only the namespace must exist.

## Methods

Request fields marked * are required. Results are empty objects `{}` unless listed.

| Method | Request | Result |
|---|---|---|
| `publish` | `channel`*, `data`* (or `b64data`), `skip_history`, `tags` (map string→string), `idempotency_key`, `delta`, `version` (uint, >0; drops publications with version ≤ last seen; needs history), `version_epoch` | `offset`, `epoch` (with history) |
| `broadcast` | `channels`* (array), same fields as publish | `responses`: array of publish responses, one per channel, in order |
| `subscribe` | `user`*, `channel`*, `client`, `session`, `expire_at`, `info`/`b64info`, `data`/`b64data` (sent to client in subscribe push), `recover_since` (`{offset, epoch}`), `override` | |
| `unsubscribe` | `user`*, `channel`*, `client`, `session` | |
| `disconnect` | `user`*, `client`, `session`, `whitelist` (client IDs to keep), `disconnect` (`{code, reason}`; default terminal force disconnect) | |
| `refresh` | `user`*, `client`, `session`, `expired` (close as expired), `expire_at`, `info` | |
| `presence` | `channel`* | `presence`: map client ID → `{user, client, conn_info, chan_info}` |
| `presence_stats` | `channel`* | `num_clients`, `num_users` |
| `history` | `channel`*, `limit` (0 = only stream position, `-1` = all retained: costly on large histories, page with `limit` + `since` instead), `since` (`{offset, epoch}`), `reverse` | `publications` (`[{data, info, offset, tags}]`), `offset`, `epoch` |
| `history_remove` | `channel`* | |
| `channels` | `pattern` (glob, e.g. `chat:*`) | `channels`: map name → `{num_clients}` (active channels across nodes) |
| `info` | `{}` | `nodes`: `[{uid, name, version, num_clients, num_users, num_channels, num_subs, uptime, metrics}]` |
| `batch` | `commands`* (array of `{"<method>": {request}}`), `parallel` | `replies`: array of `{"<method>": result}` or `{"error": ...}` |

`subscribe`, `unsubscribe`, `disconnect` and `refresh` act on users connected anywhere in the cluster; if the user has no connections, nothing happens and the result is still `{}`. `override` is `{"presence"|"join_leave"|"force_push_join_leave"|"force_recovery"|"force_positioning": {"value": bool}}`.

Verified examples (v6.10.4):

```text
POST /api/presence        {"channel":"chat:1"}
  {"result":{"presence":{"f6fc…":{"user":"42","client":"f6fc…","conn_info":{"name":"A"}}}}}
POST /api/history         {"channel":"chat:1","limit":10}
  {"result":{"publications":[{"data":{"t":1},"offset":1,"tags":{"k":"v"}}],"epoch":"ldqRJkBL","offset":1}}
POST /api/channels        {"pattern":"chat:*"}
  {"result":{"channels":{"chat:1":{"num_clients":1}}}}
POST /api/disconnect      {"user":"42","disconnect":{"code":4000,"reason":"bye"}}
  {"result":{}}                       (client WebSocket closed with 4000 "bye")
POST /api/subscribe       {"user":"42","channel":"chat:2","data":{"hello":1}}
  client receives {"push":{"channel":"chat:2","subscribe":{"data":{"hello":1}}}}
```

Also: `rpc` (OSS registers no server API RPC methods: `104`), and the experimental map methods (`map_publish`, `map_remove`, `map_read_state`, `map_read_stream`, `map_stats`, `map_clear`) and `shared_poll_publish`, valid only in namespaces of that `subscription_type` (else `107`). Full field lists: `internal/apiproto/api.proto` in the Centrifugo repo, or the server SDK's request types.

Custom disconnect codes: 4000–4499 reconnect, 4500–4999 terminal (same rules as proxy disconnects).

PRO: `connections`, user status, user blocking, token revocation, push notification methods, and `label_filter`/`all_users` fields — see `pro-overview.md`.

## batch, broadcast, idempotency

- `batch` runs commands sequentially (or concurrently with `"parallel": true`, no ordering). Each reply has its own `error`; the batch itself succeeds:

```json
{"commands": [
  {"publish": {"channel": "chat:1", "data": {"t": 1}}},
  {"presence_stats": {"channel": "chat:1"}},
  {"history": {"channel": "chat:1", "limit": 1, "reverse": true}}
]}
```

  → `{"replies":[{"publish":{"offset":1,"epoch":"…"}},{"presence_stats":{"num_clients":0,"num_users":0}},{"history":{…}}]}`. A command with no recognized method key gets `104`.
- `broadcast` returns partial results: the top-level `error` is set only for request-level problems (empty `channels`). Inspect every item:

```json
{"result":{"responses":[
  {"result":{"offset":1,"epoch":"uEiuSnNR"}},
  {"error":{"code":102,"message":"unknown channel"}},
  {"error":{"code":107,"message":"bad request"}}]}}
```

- `idempotency_key`: a repeated publish with the same key in the same channel within 5 minutes is not published again and returns the first result (verified: same `offset`). Supported by memory, Redis and PostgreSQL brokers; the NATS broker ignores it. Use it whenever you retry after `100`/timeouts.

## gRPC API

- Enable with `grpc_api.enabled: true`; port `grpc_api.port` (`10000`). TLS and other options: `centrifugo configdoc -m -s grpc_api`.
- Service `centrifugal.centrifugo.api.CentrifugoApi` from `internal/apiproto/api.proto` (also `buf.build/centrifugo/apiproto`). RPC names are the CamelCase method names (`Publish`, `Broadcast`, `PresenceStats`, `HistoryRemove`, ...). Same fields as HTTP.
- Auth: `grpc_api.key` set → every call needs metadata `authorization: apikey <key>`, otherwise `Unauthenticated`. Without `grpc_api.key` there is no auth.
- Errors are in the response `error` field unless `grpc_api.error_mode: "transport"`.
- Buf Connect HTTP protocol is not supported; use plain gRPC.

## Traps

- Wrong: `POST /api` with `{"method": "publish", "params": {...}}` (legacy format, still accepted) → Right: `POST /api/publish` with the request object as body.
- Wrong: `Authorization: Bearer <key>` or `Authorization: token <key>` → Right: `X-API-Key: <key>` or `Authorization: apikey <key>`.
- Wrong: treating HTTP 200 as success → Right: check the `error` field (or enable transport error mode).
- Wrong: `info` with an empty body → Right: send `{}`.
- Wrong: camelCase fields (`idempotencyKey`, `skipHistory`) → Right: snake_case; unknown keys are ignored silently.
- Wrong: assuming `broadcast` without top-level `error` delivered everywhere → Right: check each `responses[i].error`.
- Wrong: retrying a failed publish without `idempotency_key` → Right: set one, so a publish that did happen is not duplicated.
- Wrong: calling `history` on a namespace without `history_size`/`history_ttl` → Right: configure both; else `108`.
- Wrong: `history` with no `limit` and expecting publications → Right: `limit` 0 returns only `offset`/`epoch`; set `limit`.
- Wrong: `limit: -1` on a large history → Right: page with `limit` + `since` (one huge reply costs broker, memory and bandwidth).
- Wrong: exposing the API port publicly or calling it from browsers → Right: backend only, on `internal_port`, key kept secret.
- Wrong: `grpc_api.enabled` without `grpc_api.key` on a reachable network → Right: set the key.
- Wrong: `publish` into a map namespace → Right: `map_publish`.
