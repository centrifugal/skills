Centrifugo PRO only. Server API methods and backend hooks for working with
users and connections: connections listing, client labels and targeting,
user status, blocking and revocation, channel state events, cache empty
events. Connection `labels` (top-level map) are added to publish, subscribe,
RPC, refresh, sub_refresh and map proxy requests.

Contents: Connections API · Client labels and targeting · User status API ·
Blocking and revocation · Channel state events · Cache empty events · Traps

All methods are server API methods (`POST /api/<method>` with `X-API-Key`,
or GRPC). On OSS they return HTTP 404.

## Connections API

`connections` lists active connections across the cluster without presence.

Request: at least one of `user`, `expression` (CEL, e.g. `user == "42"`),
`label_filter` (FilterNode); `{}` → `107 bad request`.

```json
{"result": {"connections": {
  "7f914f8d-…": {
    "app_name": "web", "transport": "websocket", "protocol": "json", "user": "42",
    "state": {"connection_token": {"uid": "tok-1", "issued_at": 1796104168},
              "meta": {"roles": ["admin"]}},
    "connected_at_ms": 1796104173214, "ping_pong_latency_ms": -1,
    "labels": {"tier": "pro"}
  }}}}
```

- Keys of `connections` are client IDs; use them with `disconnect`
  (`client` field) to end one session ("log out this device").
- `connection_token.uid` is the `jti` to pass to `revoke_token`;
  `issued_at` is `iat`.
- Filter by `user` when you can: `label_filter`/`expression` scans every
  connection.

OSS alternative: presence in a per-user channel (`presence` server API).

## Client labels and targeting

Labels are a string map per connection set at connect: `labels` claim,
`labels_from_claim`, or `labels` in the connect proxy result. Immutable until
reconnect.

`subscribe`, `unsubscribe`, `disconnect`, `refresh` accept two more fields:

| `user` | `all_users` | Target |
|---|---|---|
| `"alice"` | any | Alice's connections |
| `""` | `false` | anonymous connections only |
| `""` | `true` | every connection in the cluster |

`label_filter`, `client` and `session` narrow further. FilterNode operators:
`eq neq in nin ex nex sw ew ct gt gte lt lte`, logic `and or not`.

Example `disconnect` body: `{"all_users": true, "label_filter": {"key":
"tier", "cmp": "eq", "val": "pro"}, "disconnect": {"code": 4000, "reason":
"maintenance"}}`.

OSS alternative: track the targets in your backend and call the method per
`user`.

## User status API

Last activity per user, kept in Redis.

`{"user_status": {"enabled": true, "redis": {"reuse_from_engine": true}}}`.
Other options: `centrifugo configdoc -m -s user_status`.

Client side: call RPC `update_user_status` with `{}` on real user activity,
debounced (`await centrifuge.rpc('update_user_status', {})`). Empty data is rejected; anonymous connections are ignored.

| Server API method | Request | Result |
|---|---|---|
| `update_user_status` | `users` (string array) | `{}` |
| `get_user_status` | `users` | `statuses`: `[{"user", "active", "online"}]`, same order |
| `delete_user_status` | `users` | `{}` |

`active` is the last `update_user_status` (Unix s). `online` is refreshed by
Centrifugo while the user is connected. Both absent → unknown user status.
`online` recent but `active` old means "away".

OSS alternative: presence for "connected now"; last-seen kept by your
backend.

## Blocking and revocation

| Method | Request | Effect |
|---|---|---|
| `block_user` | `user`, `expire_at` (Unix s) | disconnects now (`3503 force disconnect`), refuses connects |
| `unblock_user` | `user` | allows again |
| `revoke_token` | `uid` = token `jti`, `expire_at` | holders disconnected (`3014 state invalidated`) |
| `invalidate_user_tokens` | `user`, `issued_before` (default now), `expire_at`, `channel` | tokens with older `iat` revoked |

- Tokens need `jti` (revoke) and `iat` (invalidate).
- Revocation takes effect on the next periodic check (tens of seconds), not instantly; call `disconnect`
  with a reconnect code when it must be immediate.
- Connecting with a revoked token → `3005 connection expired`: SDKs fetch a
  new token. Refreshing with it counts as expired.
- `channel` set: only that channel's subscription tokens; subscriptions are
  unsubscribed and resubscribe gets a token expired error. Unset: connection
  tokens only.
- Keep `expire_at` ≈ token lifetime.

Default storage is process memory (lost on restart). Persist each part:
`user_block`, `token_revoke`, `user_tokens_invalidate`, each
`{"storage_type": "redis", "redis": {"address": "…"}}` (one shard, no
`reuse_from_engine`) or `{"storage_type": "database"}` (uses
`database.postgresql`).

OSS alternative: short token `exp`, user checks in connect/refresh proxies,
`disconnect` server API.

## Channel state events

Webhook when a channel gets its first subscriber (`occupied`) or loses its
last (`vacated`). Preview status. Needs presence kept in Redis (Redis engine
or a Redis presence manager) and `presence: true`.

```json
{
  "engine": {"type": "redis", "redis": {"address": "localhost:6379"}},
  "channel": {
    "proxy": {"state": {"endpoint": "http://backend:3000/centrifugo/channel_events"}},
    "namespaces": [{"name": "chat", "presence": true, "state_proxy_enabled": true}]
  }
}
```

Namespace `state_events` (optional) limits which events are sent, for example
`["vacated"]`. Without it both `occupied` and `vacated` are sent.

Request body (batched): `{"events": [{"channel": "chat:room1", "type":
"occupied", "time_ms": 1796104573218, "version": 1796104573218000}]}`.

Reply `{"result": {}}`. A failed request or an `error` object is retried
with backoff. GRPC endpoints: `grpc://` prefix, `NotifyChannelState` rpc.

Tuning (`vacated_event_delay` 5s, `num_partitions` — fix before production,
never change on a live system): `engine.redis.channel_state`, see
`centrifugo configdoc -m -s engine`.

Backend rules:

- Idempotent handler: duplicates happen.
- Order by `version` per channel: store the last version, skip events with a
  version not above it. `version` 0 (older nodes): apply without comparing.
- Events can be lost (queue overflow, Redis eviction, resharding). Sync
  periodically with `presence_stats` / `channels`.

OSS alternative: poll `channels` or `presence_stats` from the backend.

## Cache empty events

For namespaces using cache recovery mode: when a client subscribes and the
channel has no latest publication, Centrifugo calls your backend so it can
publish the current state.

```json
{
  "channel": {
    "proxy": {"cache_empty": {"endpoint": "http://backend:3000/centrifugo/cache_empty", "timeout": "1s"}},
    "namespaces": [{"name": "cache", "history_size": 1, "history_ttl": "300s",
      "force_recovery": true, "force_recovery_mode": "cache",
      "cache_empty_proxy_enabled": true}]
  }
}
```

- Request: `{"channel": "cache:x"}`. Reply `{"result": {}}`, or
  `{"result": {"populated": true}}` after publishing, so Centrifugo retries
  the recovery once.
- A failed call disconnects the client with `3004` (it reconnects).

OSS alternative: publish the state before clients subscribe, or let the
client load it from your API on an empty recovery.

## Traps

- Wrong: revocation APIs with tokens lacking `jti`/`iat`. Right: issue both.
- Wrong: expecting revocation to drop connections instantly. Right: it takes
  effect on the next periodic check; add `disconnect` when it must be immediate.
- Wrong: `{}` to `connections` to list everything. Right: rejected; use a
  `label_filter` or `expression` that matches what you need.
- Wrong: `disconnect` with only `label_filter` and empty `user`. Right: that
  targets anonymous connections only; add `"all_users": true`.
- Wrong: calling `update_user_status` on every mouse move. Right: debounce
  on the client.
- Wrong: relying on `vacated` to free resources exactly once. Right: handle
  duplicates, order by `version`, and reconcile periodically.
- Wrong: `state_proxy_enabled` with the memory engine. Right: needs Redis
  presence; the memory engine only logs a warning.
- Wrong: changing `num_partitions` on a running system. Right: choose it
  once; changing it loses `vacated` events.
- Wrong: cache empty proxy that publishes but returns `{}`. Right: return
  `"populated": true` so the waiting subscriber gets the state.
