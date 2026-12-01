# Client SDKs: shared behaviour

Contents: SDKs and packages · Per-SDK names · Client states · Reconnect and
ping · Connection token · Subscription states · Subscription token · Recovery
and positioning · Publications · Server-side subscriptions · Calls · Event
handlers · Logout and user switch · Delta and tags filter · Error codes ·
Feature matrix · Traps

All official bidirectional client SDKs implement one spec; semantics below
hold for all unless stated. Names differ by language (table below).

## SDKs and packages

| SDK | Install | Wire format |
|---|---|---|
| centrifuge-js 5.8.0 | `npm install centrifuge` | JSON; Protobuf via `centrifuge/build/protobuf` |
| centrifuge-dart 0.21.0 | pub `centrifuge` | Protobuf |
| centrifuge-swift 0.11.0 | SPM `https://github.com/centrifugal/centrifuge-swift.git`, product `SwiftCentrifuge`; pod `SwiftCentrifuge` | Protobuf |
| centrifuge-java 0.8.1 | Maven `io.github.centrifugal:centrifuge-java` | Protobuf |
| centrifuge-go v0.13.0 | `github.com/centrifugal/centrifuge-go` (`NewJsonClient` / `NewProtobufClient`) | JSON or Protobuf |
| centrifuge-python 0.7.0 | `pip install centrifuge-python` (import `centrifuge`) | JSON or Protobuf |
| centrifuge-rust v0.1.3 | crate `centrifuge-client` (import `centrifuge`) | Protobuf default, JSON option |
| centrifuge-csharp v0.1.1 | NuGet `Centrifugal.Centrifuge` | Protobuf |

Protobuf-only SDKs still carry JSON: payloads are bytes, so encode JSON as
UTF-8 and decode on receipt. JSON and Protobuf clients can share a channel
only if publications are JSON.

## Per-SDK names

| SDK | Conn. / sub. token getter | State getter | `subscribed` flags | Remove subscription | Unauthorized signal |
|---|---|---|---|---|---|
| js | `getToken` / `getToken` | `getState` | `ctx.wasRecovering`, `ctx.recovered` | `client.removeSubscription(sub)` | `throw new UnauthorizedError(msg)` |
| dart | `getToken` (`ClientConfig` / `SubscriptionConfig`) | `getState` | `e.wasRecovering`, `e.recovered` | `await client.removeSubscription(sub)` | `throw UnauthorizedException()` |
| swift | `tokenGetter` (`CentrifugeConnectionTokenGetter` / `CentrifugeSubscriptionTokenGetter`) | `stateGetter` | `event.wasRecovering`, `event.recovered` | `client.removeSubscription(sub)` | `completion(.failure(CentrifugeError.unauthorized))` |
| java | `setTokenGetter` (`ConnectionTokenGetter` / `SubscriptionTokenGetter`) | `setStateGetter` | `event.wasRecovering()`, `event.getRecovered()` | `client.removeSubscription(sub)` | `cb.Done(new UnauthorizedException(), null)` |
| go | `Config.GetToken` / `SubscriptionConfig.GetToken` | `GetState` | `e.WasRecovering`, `e.Recovered` | `sub.Unsubscribe()` then `client.RemoveSubscription(sub)` | `return "", centrifuge.ErrUnauthorized` |
| python | `get_token=` / `get_token=` | `get_state=` | `ctx.was_recovering`, `ctx.recovered` | `client.remove_subscription(sub)` | `raise UnauthorizedError` |
| rust | `.get_token(…)` / `.get_token(…)` | `.get_state(…)` | `e.was_recovering`, `e.recovered` | `client.remove_subscription(&sub)?` | `Err(TokenError::Unauthorized)` |
| c# | `GetToken` / `GetToken` | `GetState` | `e.WasRecovering`, `e.Recovered` | `client.RemoveSubscription(sub)` | `throw new CentrifugeUnauthorizedException()` |

Set a connection token: `setToken` (JS, Dart, Java), `setToken(token:)`
(Swift), `SetToken` (Go, C#), `set_token` (Python, Rust).

## Client states

`disconnected` → `connect()` → `connecting` → `connected`.

- Lost connection or a reconnect-type disconnect: `connected` → `connecting`
  (event `connecting` with `code`, `reason`), then back to `connected`.
- Terminal condition (unauthorized, `disconnect()`, terminal server code):
  → `disconnected` (event `disconnected` with `code`, `reason`). No more
  reconnects until the app calls `connect()` again.
- `closed`: only where resources need release. Java (`CLOSED`), Go
  (`StateClosed`), Rust (`State::Closed`); Dart has `close()` (client unusable
  after); C# uses `Dispose`/`DisposeAsync`. JS and Swift: no close, just
  `disconnect()` and drop references.
- Client-side codes, same in all SDKs: `connecting` 0 connect called,
  1 transport closed, 2 no ping, 3 subscribe timeout, 4 unsubscribe error;
  `disconnected` 0 disconnect called, 1 unauthorized, 2 bad protocol,
  3 message size limit.
- The `error` event reports problems that do not change state (transport
  errors, token fetch failures). Log it; do not drive state from it.

## Reconnect and ping

- Reconnect: exponential backoff with full jitter (`minReconnectDelay` /
  `maxReconnectDelay`; the defaults are fine).
- The server sends pings; the SDK answers. If no ping arrives within the
  server ping interval + `maxServerPingDelay` (default 10 s) the SDK
  reconnects with connecting code 2. Do not add an app-level heartbeat.
- Server disconnect codes 3000–3499 and 4000–4499 reconnect; 3500–3999 and
  4500–4999 are terminal (→ `disconnected`).
- Mobile: disconnect when the app goes to background, `connect()` on
  foreground. The OS closes idle sockets without callbacks.

## Connection token

- `token` option: initial connection token. `getToken` callback: called
  before the first connect when `token` is empty, before the token expires
  (the SDK refreshes on the TTL from the connect reply), and after a 109
  token expired error. Not called on every reconnect.
- Callback outcome:
  - returns a token → used;
  - throws/fails with a generic error → `error` event, retried with backoff;
  - signals unauthorized (per-SDK signal in the names table) → client goes
    to `disconnected` with code 1, no retry. Map backend HTTP 401 and 403 to
    this signal.
  - returns `""`: on the initial connect → connects without a token
    (anonymous; needs `client.allow_anonymous_connect_without_token`); during
    refresh → disconnected, code 1.
- Token expired with no `getToken` → `error` event of type configuration, then
  disconnected (code 1). `setToken(t)` replaces the token for the next
  attempt. Tokens come from the app backend, never made in the client.

## Subscription states

`unsubscribed` → `subscribe()` → `subscribing` → `subscribed`.

- `newSubscription(channel, options)` adds to the client registry. A second
  call for the same channel fails with the SDK's duplicate-subscription error
  (per-SDK file). Use `getSubscription(channel)` first, or
  `removeSubscription(sub)` when done.
- `subscribe()` may be called before `connect()`; it subscribes once
  connected. On reconnect every subscription not `unsubscribed` resubscribes
  automatically; do not call `subscribe()` again in a `connected` handler.
- Temporary server errors (code 100, 111, any `temporary: true`, client-side
  timeouts) → `error` event and resubscribe with backoff. Other server
  errors → `unsubscribed` with `code` = the server error code (e.g. 103
  permission denied, 102 unknown channel).
- Server unsubscribe codes ≥ 2500 resubscribe; 2000–2499 → `unsubscribed`.
- Client-side codes: `subscribing` 0 subscribe called, 1 transport closed;
  `unsubscribed` 0 unsubscribe called, 1 unauthorized, 2 client closed.
- `unsubscribe()` keeps the event handlers and the stream position; a later
  `subscribe()` recovers from it. `removeSubscription(sub)` unsubscribes and
  frees the channel; the removed object cannot subscribe again.
- Requesting a server-side subscription channel again from the client fails
  with 105 already subscribed.

## Subscription token

- Option `token` and callback `getToken(ctx)` (ctx carries `channel`). When
  `getToken` is set the SDK fetches a token for this channel before
  subscribing whatever the channel name; set it only for channels that need a
  subscription token.
- Returning `""` → `unsubscribed` with code 1 (no permission). Unauthorized
  signal as for the connection token → same. Other errors → retried.
- Token with `exp`: refreshed via `getToken` before expiry; error 109 on
  subscribe → `getToken` and resubscribe. Without `getToken` → configuration
  error, `unsubscribed` code 1.
- A token that fails verification (bad signature, wrong key) → subscribe
  error 103. A valid token issued for another channel, another user (`sub`)
  or another client ID (`client` claim) → the server closes the whole
  connection with disconnect 3500 `invalid token` (terminal, no reconnect),
  also on subscription token refresh.

## Recovery and positioning

- Client options `recoverable: true`, `positioned: true`, `joinLeave: true`
  are requests; the server honours them only when the namespace allows it
  (`allow_recovery` / `allow_positioning`, or the client has history
  permission; join/leave needs `join_leave` plus presence permission) or
  forces it (`force_recovery`, `force_positioning`, `force_push_join_leave`).
- `subscribed` event fields: `wasRecovering` (the SDK asked to recover),
  `recovered` (gap filled, possibly with zero publications), `recoverable`,
  `positioned`, `streamPosition` (`offset`, `epoch`), `data` (from subscribe
  proxy). Recovered publications arrive as normal `publication` events right
  after `subscribed`.
- Without a state getter: load state when `wasRecovering` is false; reload
  it when `wasRecovering && !recovered`.
- `getState` callback (stream subscriptions, Centrifugo ≥ 6.8, all SDKs):
  called on the first subscribe and when recovery fails (112); the app reads
  the stream position first, then its data, returns the position; the SDK
  subscribes from it. Not called after successful recovery. Updates must be
  idempotent or deduplicated by `offset`.
- `since: {offset, epoch}`: recover from a known position on the first
  subscribe (not in Go and Python: use the state getter). In JS `since: {}`
  requests cache recovery (latest publication).

## Publications

`publication` context: `data` (JSON value in JS JSON mode, bytes elsewhere),
`offset` (set when the channel has history; JS `undefined`, Swift/Dart 0
otherwise), `tags` (string map from the server API `tags`), `info`
(`client`, `user`, `connInfo`, `chanInfo`; present only for client-side
publish). Join/leave events carry the same client info.

## Server-side subscriptions

Channels from the token `channels` claim, connect proxy `channels`, user
personal channel or server API `subscribe`. No `Subscription` object: listen
on the client for `subscribed`, `subscribing`, `unsubscribed`,
`publication`, `join`, `leave` (each with `channel`). The SDK keeps their
positions and recovers them on reconnect. Use the client-level
`publish(channel, …)`, `history(channel, …)`, `presence(channel)`,
`presenceStats(channel)` for them.

## Calls

All return a promise/future/completion and wait for `connected`
(subscription methods wait for `subscribed`) up to `timeout`. Handle errors:
state changes at any moment.

- `rpc(method, data)` → `{data}`. Needs the RPC proxy (`rpc.proxy.endpoint`
  plus `rpc.without_namespace.proxy_enabled` or an RPC namespace). Method in
  an unknown RPC namespace → 104 method not found; no RPC proxy enabled →
  108 not available.
- `publish(data)` on a subscription → empty result. Needs
  `allow_publish_for_subscriber` / `allow_publish_for_client` or a publish
  proxy.
- `history({limit, since, reverse})` → `{publications, offset, epoch}`.
  `limit: 0` → only the current top position; `limit: -1` → up to
  `client.history_max_publication_limit` (300); page large streams with
  `limit` + `since`. Needs history in the namespace and history permission;
  112 when `since` is no longer in the stream.
- `presence()` → map client ID → client info; `presenceStats()` →
  `numClients`, `numUsers`. Needs `presence: true` and presence permission;
  else 108 not available / 103.

## Event handlers

Handlers run one at a time on the SDK's event loop/thread. Return fast.

- An escaping exception → `error` event, then `disconnected` code 2
  (`exception in event handler`), no reconnect. C#: an `async void` handler
  that throws after its first `await` crashes the app.
- Start SDK calls from a handler in a goroutine / task / callback; do not wait
  for them inside it.

## Logout and user switch

1. `disconnect()` the client (keep the instance).
2. Remove every subscription of the old user (their tokens and channels
   belong to that user).
3. Set the connection token to `""` so the next connect calls the token
   getter (now returning the new user's token), or set the new token.
4. Create the new user's subscriptions, then `connect()`.

## Delta and tags filter

- `delta: 'fossil'`: server sends diffs against the previous publication. The
  namespace must list it in `allowed_delta_types`. Transparent to handlers.
- `tagsFilter`: server-side filter on publication `tags` (ops `eq`, `neq`,
  `in`, `nin`, `ex`, `nex`, `sw`, `ew`, `ct`, `lt`, `lte`, `gt`, `gte`;
  logical `and`, `or`, `not`). Namespace needs `allow_tags_filter`.
- `delta` and `tagsFilter` together → configuration error.

## Error codes

Server error codes seen by clients: 100 internal (temporary), 101
unauthorized, 102 unknown channel, 103 permission denied, 104 method not
found, 105 already subscribed, 106 limit exceeded, 107 bad request, 108 not
available, 109 token expired, 111 too many requests (temporary), 112
unrecoverable position. Disconnect 3014 / unsubscribe 2502 ("state
invalidated"): the SDK drops cached token/state and re-syncs by itself.

## Feature matrix (official SDKs at the versions above)

| Feature | js | dart | swift | go | java | python | rust | c# |
|---|---|---|---|---|---|---|---|---|
| connect, reconnect, token refresh, server-side subs, sub tokens, recovery, positioning, delta, tags filter, getState | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `since` subscription option | ✅ | ✅ | ✅ | – | ✅ | – | ✅ | ✅ |
| headers emulation (`headers` in connect frame) | ✅ | web only | – | – | – | – | ✅ | ✅ |
| real upgrade-request headers | – (browser) | VM/Flutter | ✅ | ✅ | ✅ | ✅ | ✅ (not wasm) | – (emulated only) |
| fallback transports (bidirectional emulation) | HTTP-stream, SSE | – | – | – | – | – | HTTP-stream | HTTP-stream |
| map subscriptions, shared poll (experimental) | ✅ | – | – | – | – | – | – | – |

Emulated headers reach proxy requests only for names listed in the proxy's
`emulated_headers`.

## Traps

- Wrong: create a new client per component/screen → Right: one client per
  app/user session, many subscriptions on it.
- Wrong: `newSubscription` on every render/reconnect → Right: create once;
  `getSubscription` or `removeSubscription` before re-creating.
- Wrong: re-subscribe in the `connected` handler → Right: the SDK does it.
- Wrong: connection `getToken` returns `""` on first connect to deny →
  Right: `""` there means anonymous; use the unauthorized signal.
- Wrong: throw a generic error when the backend answers 401/403 → Right: the
  SDK's unauthorized signal; generic errors retry forever.
- Wrong: assume `recoverable: true` works, ignore `wasRecovering &&
  !recovered` → Right: check `recoverable` in `subscribed` (namespace needs
  `allow_recovery` + history); reload state when not recovered.
- Wrong: reuse one subscription token getter result for any channel, or
  cache tokens across users → Right: a token per channel and user; a
  mismatch closes the whole connection with 3500.
- Wrong: on logout only `disconnect()` → Right: also remove the old user's
  subscriptions and clear/replace the token before `connect()`.
- Wrong: client `publish` as the main write path → Right: backend validates
  and publishes via server API (or use a publish proxy).
