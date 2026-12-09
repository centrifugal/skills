# Error, unsubscribe and disconnect codes

Centrifugo v6.10.x OSS (centrifuge library at the version pinned by v6.10.4).
"SDK" behaviour below is centrifuge-js 5.8.0; other official SDKs follow the same
rules.

## Contents

- How SDKs react (rules)
- Client protocol error codes (100–113)
- Unsubscribe codes
- Disconnect codes: reconnecting (3000–3499)
- Disconnect codes: terminal (3500–3999)
- Custom code ranges
- centrifuge-js local codes
- Server API error codes
- Traps

## How SDKs react

| Where | Code | SDK action |
|---|---|---|
| Connect reply error | `< 100`, `temporary: true` (100, 111), or `109` | Emits `error`, reconnects with backoff (`109`: gets a new token via `getToken` first) |
| Connect reply error | any other (`101`, `103`, `107`, ...) | Goes to `disconnected` with that code, no reconnect |
| Subscribe reply error | `< 100`, `temporary: true`, or `109` | Emits `error`, resubscribes with backoff (`109`: new token via the subscription `getToken`; without `getToken` → `unsubscribed`) |
| Subscribe reply error | any other (`102`, `103`, `105`, `106`, `107`, `112`, ...) | Goes to `unsubscribed` with that code, no retry |
| Unsubscribe push | `< 2500` | `unsubscribed`, no resubscribe |
| Unsubscribe push | `≥ 2500` | Resubscribes |
| Disconnect | 3000–3499, 4000–4499, ≥ 5000 | Reconnects |
| Disconnect | 3500–3999, 4500–4999 | Terminal: `disconnected`, no reconnect until the app calls `connect()` |

## Client protocol error codes

Returned in replies to client commands (`{"id":2,"error":{"code":103,"message":"permission denied"}}`).
The server logs each at info level as `client command error` with `code`.

| Code | Message | Temporary | Usual cause → fix |
|---|---|---|---|
| 100 | `internal server error` | yes | Broker/proxy failure, timeout. Check server error logs; SDK retries. |
| 101 | `unauthorized` | no | Rejected by a proxy or app logic. Fix credentials. |
| 102 | `unknown channel` | no | Namespace in the channel name (`ns:` prefix) not configured. Add the namespace or fix the channel string. Log: `subscribe unknown channel`. |
| 103 | `permission denied` | no | No `allow_subscribe_*` / `allow_publish_*` / `allow_history_*` / `allow_presence_*`, private `$` channel without token, wrong subscription type for the namespace. |
| 104 | `method not found` | no | RPC method in an unknown RPC namespace (`ns:` prefix not in `rpc.namespaces`). |
| 105 | `already subscribed` | no | Second subscribe to the same channel on one connection (also when a server-side subscription to it exists). Reuse the existing subscription. |
| 106 | `limit exceeded` | no | Subscribing over `client.channel_limit` (`128`). |
| 107 | `bad request` | no | Malformed command, invalid/too long channel name, empty data, data failing `publication_data_format`, tags filter without `allow_tags_filter`, map method on a non-map channel. |
| 108 | `not available` | no | Feature off: presence without `presence: true`, history without `history_size`/`history_ttl`, `shared_poll_publish` without `publish_enabled`, RPC without an RPC proxy enabled (no `rpc.proxy`, or the method's namespace lacks `proxy_enabled`). |
| 109 | `token expired` | no | Connection or subscription JWT `exp` passed. Provide `getToken`; SDK refreshes. |
| 110 | `expired` | no | Connection/subscription expired and was not refreshed in time. |
| 111 | `too many requests` | yes | Rate limit hit (`client.rate_limit` with `action: reject`). Back off. |
| 112 | `unrecoverable position` | no | History/stream position is gone (epoch changed or out of window): reload state. |
| 113 | `concurrent pagination` | yes | Map subscription paging overlapped. SDK retries. |

## Unsubscribe codes

Sent in an unsubscribe push (bidirectional) or `unsubscribe` push (unidirectional).

| Code | Reason | Meaning → action |
|---|---|---|
| 0 | `client unsubscribed` | Local only (the client unsubscribed) |
| 1 | `client disconnected` | Local only |
| 2000 | `server unsubscribe` | Server API `unsubscribe`. No resubscribe. |
| 2500 | `insufficient state` | Message loss detected (positioning). SDK resubscribes and recovers if recovery is on. A rising rate means broker trouble or an overloaded node. |
| 2501 | `subscription expired` | Subscription token expired; SDK resubscribes with a new token. |
| 2502 | `state invalidated` | Cached subscription state is invalid (e.g. map state). SDK drops it and resubscribes. |

## Disconnect codes: reconnecting

| Code | Reason | Meaning → action |
|---|---|---|
| 3000 | `connection closed` | Closed without server advice (network). |
| 3001 | `shutdown` | Node stopping (deploy). Reconnects to another node. |
| 3004 | `internal server error` | Server-side failure during a command. Check error logs. |
| 3005 | `connection expired` | Connection token expired without refresh. Provide `getToken`. |
| 3006 | `subscription expired` | Subscription token expired without refresh. |
| 3008 | `slow` | Client did not read fast enough; queue over `client.queue_max_size` (1 MiB). Reduce traffic or check client CPU/network. |
| 3009 | `write error` | Socket write failed. |
| 3010 | `insufficient state` | Message loss detected on a server-side subscription; client recovers after reconnect. |
| 3011 | `force reconnect` | Server API `disconnect` asked for reconnect. |
| 3012 | `no pong` | No pong within `client.pong_timeout` (8s). Network or a blocked client event loop. |
| 3013 | `too many requests` | Command rate limit with `action: disconnect` (`client.rate_limit`). SDKs reconnect; raise the short bucket if it hits right after connect. |
| 3014 | `state invalidated` | SDK clears the connection token (calls `getToken`) and cached map state, then reconnects. |

## Disconnect codes: terminal

| Code | Reason | Meaning → fix |
|---|---|---|
| 3500 | `invalid token` | Bad signature/algorithm/claims, or a subscription token for another user/channel/client (the whole connection is closed). Fix token generation; check `client.token.*`. |
| 3501 | `bad request` | Protocol violation: connect without token and no other auth (`client credentials not found`), unknown delta type, extra messages on `uni_websocket`. |
| 3502 | `stale` | No connect command within `client.stale_close_delay` (10s) after opening. |
| 3503 | `force disconnect` | Server API `disconnect` without reconnect. |
| 3504 | `connection limit` | `client.user_connection_limit` reached for the user. |
| 3505 | `channel limit` | More server-side subscriptions than `client.channel_limit` at connect. |
| 3506 | `inappropriate protocol` | Publication data not valid JSON for a JSON-protocol client (e.g. binary `b64data`). Use `publication_data_format: "json"` or Protobuf clients. |
| 3507 | `permission denied` | Connect refused (e.g. anonymous token while `client.disallow_anonymous_connection_tokens`). |
| 3508 | `not available` | Feature not available (e.g. async `send` without a handler). |
| 3509 | `too many errors` | Too many errors in a row. |

WebSocket close code `1009` (message too big) means a frame over
`websocket.message_size_limit` (65536); centrifuge-js reports it as disconnected
code `3` (`messageSizeLimit`).

## Custom code ranges

- Errors returned by your proxies: use `400`–`1999` (0–399 reserved).
- Disconnects from proxies or server API: `4000`–`4499` (client reconnects),
  `4500`–`4999` (terminal). Reason: short ASCII, at most 123 bytes (WebSocket
  close frame limit; a longer reason loses the close code on WebSocket).
- Unsubscribe codes: `2000`–`2999`; `≥ 2500` resubscribes.

## centrifuge-js local codes

Codes the SDK generates itself (`ctx.code` in state events, `ctx.error.code` in `error`):

| Enum | Values |
|---|---|
| `errorCodes` | 1 timeout, 2 transportClosed, 3 clientDisconnected, 4 clientClosed, 5 clientConnectToken, 6 clientRefreshToken, 7 subscriptionUnsubscribed, 8 subscriptionSubscribeToken, 9 subscriptionRefreshToken, 10 transportWriteError, 11 connectionClosed, 12 badConfiguration, 13 subscriptionGetState, 14 sharedPollGetSignature |
| `connectingCodes` | 0 connectCalled, 1 transportClosed, 2 noPing, 3 subscribeTimeout, 4 unsubscribeError |
| `disconnectedCodes` | 0 disconnectCalled, 1 unauthorized (`getToken` threw `UnauthorizedError`), 2 badProtocol (also when your event handler throws), 3 messageSizeLimit |
| `subscribingCodes` | 0 subscribeCalled, 1 transportClosed |
| `unsubscribedCodes` | 0 unsubscribeCalled, 1 unauthorized, 2 clientClosed |

## Server API error codes

Server API responses carry `{"error": {"code": N, "message": "...", "temporary": true?}}`
with HTTP 200 by default. Always check `error` before `result`.

| Code | Message | Temporary | Meaning | HTTP status in transport error mode |
|---|---|---|---|---|
| 100 | `internal server error` | yes | Broker or other server failure; retry (with `idempotency_key` for publishes) | 500 |
| 102 | `unknown channel` | no | Namespace not configured | 404 |
| 104 | `not found` | no | Unknown method in a `{"method": ...}` command (legacy `POST /api`, consumers). An unknown `/api/<method>` path is a plain HTTP 404. | 404 |
| 107 | `bad request` | no | Malformed request, empty `channel`/`data`, wrong method for the namespace type | 400 |
| 108 | `not available` | no | Feature off for the channel (history, presence, map broker) | 400 |
| 111 | `too many requests` | yes | Rate limit; retry later | 429 |
| 112 | `unrecoverable position` | no | `since` epoch mismatch in `history`, gone map stream position | 416 |
| 113 | `conflict` | no | Conflicting state | 409 |

Transport error mode: header `X-Centrifugo-Error-Mode: transport` per request, or
`http_api.error_mode: "transport"` / `grpc_api.error_mode: "transport"`; the body is
then the error object itself (`{"code":102,"message":"unknown channel"}`). gRPC
codes: 100→Internal, 102/104→NotFound, 107/108→InvalidArgument,
111→ResourceExhausted, 112→OutOfRange, 113→AlreadyExists. Code `113` means
`conflict` in the server API but `concurrent pagination` in the client protocol.

API key problems are plain HTTP: missing or wrong key → `401`.

## Traps

- Wrong: treat HTTP 200 from `/api/publish` as success → Right: check the `error` field.
- Wrong: reconnect manually on 3500 → Right: it is terminal; fix the token, then call `connect()`.
- Wrong: expect a subscription token user mismatch to fail only that subscription → Right: it closes the whole connection with 3500.
- Wrong: return disconnect code 4100 from a proxy to block a user → Right: 4100 reconnects; use 4500–4999 for terminal.
- Wrong: proxy error code 103 for a custom business error → Right: custom errors use 400–1999.
- Wrong: retry publishes on `107` → Right: only `temporary: true` errors (100, 111) are worth retrying.
- Wrong: 102 means "channel has no subscribers" → Right: it means the namespace prefix is not configured; publishing to an empty channel succeeds.
- Wrong: let exceptions escape `on('publication')` handlers → Right: catch them; otherwise centrifuge-js disconnects with code 2 (`badProtocol`) and does not reconnect.
- Wrong: map server code 113 to "concurrent pagination" → Right: in the server API it is `conflict`.
