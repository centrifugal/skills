# Channels, namespaces and permissions

Contents
- Channel names
- Namespaces and option lookup
- Channel options (grouped)
- Decision order per client operation
- Server-side subscriptions and personal channel
- Example
- Traps

## Channel names

- A channel is an exact string. `chat:1`, `$chat:1` and `1` are three different channels; publish to exactly the string clients subscribed to.
- ASCII only (unless the namespace has `channel_regex`, then the regex alone decides), at most 255 characters.
- `:` ends the namespace (part before the first `:`, after stripping `$`).
- `#` makes a user-limited channel: `dialog:#42,43` → only users `42` and `43` may subscribe (`,` separates IDs). Needs `allow_user_limited_channels`.
- `$` prefix: subscribing requires a subscription token.
- `/`, `*`, `&` are reserved (PRO channel patterns).
- Channels need no creation: they exist while they have subscribers; history lives for `history_ttl`.

## Namespaces and option lookup

- Channel without `:` → options from `channel.without_namespace`.
- Channel with `:` → options from the `channel.namespaces` entry with that name. Not configured → every client operation and server API call fails with `102: unknown channel`.
- Namespace `name` must match `^[-a-zA-Z0-9_.]{2,}$` and be unique.
- `channel_regex` and the ASCII check apply to client operations only; the server API checks only that the namespace exists.

## Channel options (grouped)

All options go inside `channel.without_namespace` or a `channel.namespaces[]` entry. All default to `false`/`0`/`""` unless noted.

Permissions (each `_anonymous` flag also requires the matching `_client`/`_subscriber` flag to be on):

| Option | Effect |
|---|---|
| `allow_subscribe_for_client` | Any connection with non-empty user ID may subscribe. |
| `allow_subscribe_for_anonymous` | Extends the above to anonymous connections. |
| `allow_publish_for_client` | Any authenticated connection may publish (without subscribing). |
| `allow_publish_for_subscriber` | Connections subscribed to the channel may publish. |
| `allow_publish_for_anonymous` | Extends the two above to anonymous connections. |
| `allow_history_for_client` / `allow_history_for_subscriber` / `allow_history_for_anonymous` | Client history calls; same pattern. |
| `allow_presence_for_client` / `allow_presence_for_subscriber` / `allow_presence_for_anonymous` | Client presence and presence stats calls; same pattern. |
| `allow_user_limited_channels` | Enables `#` semantics. Off: `#` is an ordinary character. |
| `channel_regex` | Go regexp the part after `ns:` must match (whole name for `without_namespace`). In JSON escape backslashes: `"^\\d+$"`. |

History, recovery, positioning:

| Option | Default | Effect |
|---|---|---|
| `history_size` | 0 | Publications kept per channel. Needs `history_ttl`. |
| `history_ttl` | 0 | Retention, whole seconds (`"300s"`). Needs `history_size`; ≤ history meta TTL. |
| `recovery_max_publication_limit` | 0 → `client.recovery_max_publication_limit` (300) | More missed publications than this → `recovered: false`. Since v6.10.3. |
| `force_recovery` | | All subscriptions recover missed publications on resubscribe. Needs history. |
| `allow_recovery` | | Client may ask for recovery without history permission. |
| `force_recovery_mode` | `stream` | `stream` (replay missed) or `cache` (latest publication only). |
| `auto_cache_recover` | | Deliver the latest publication on every (re)subscribe, including server-side subscriptions. Needs `force_recovery` + `force_recovery_mode: "cache"`. |
| `force_positioning` | | Detect PUB/SUB loss; on loss a client-side subscription is unsubscribed with `2500` and resubscribes (server-side subscriptions: disconnect `3010`). Needs history. |
| `allow_positioning` | | Client may ask for positioning without history permission. |

Presence and join/leave:

| Option | Effect |
|---|---|
| `presence` | Track subscribers. Required for presence calls (else `108: not available`) and for `single_connection`. |
| `join_leave` | Emit join/leave events. |
| `force_push_join_leave` | Push join/leave to all subscribers without them asking. |

Payload and delivery:

| Option | Effect |
|---|---|
| `publication_data_format` | `""` (reject empty data only), `json`, `json_object`, `binary` (empty allowed). Checked on server API and client publish; violation → `107: bad request`. Inherits `channel.publication_data_format`. |
| `allowed_delta_types` | `["fossil"]` lets subscribers negotiate delta compression. Only `fossil` is valid. |
| `allow_tags_filter` | Clients may pass a tags filter on subscribe. |

Proxies (endpoint objects live in `channel.proxy.*` or `proxies[]`):

| Option | Effect |
|---|---|
| `subscribe_proxy_enabled` / `subscribe_proxy_name` (`default`) | Backend authorizes subscribes. |
| `publish_proxy_enabled` / `publish_proxy_name` (`default`) | Backend authorizes/modifies client publishes. |
| `sub_refresh_proxy_enabled` / `sub_refresh_proxy_name` (`default`) | Backend prolongs expiring subscriptions. |

Subscription type: `subscription_type` = `stream` (default), `map`, `map_clients`, `map_users`, `shared_poll` (map and shared poll are experimental since v6.8.0, configured under `map.*` / `shared_poll.*`). A client must subscribe with the namespace's type, otherwise `103`. Client and server API `publish` work only in `stream` namespaces.

Other namespace options (`history_meta_ttl`, `history_max_publication_limit`, `delta_publish`, subscribe stream proxy, ...): `centrifugo configdoc -m -s channel` (namespace options are listed under `channel.without_namespace`).

PRO: `subscribe_cel`, `publish_cel`, `history_cel`, `presence_cel`, capabilities and other namespace options — see `pro-access-control.md`.

## Decision order per client operation

First matching step decides. The server API bypasses all of these.

Subscribe (default result `103: permission denied`). Pre-checks: namespace exists (`102`), name valid for namespace (`107`), subscription type matches (`103`).
1. Channel starts with `$` and no token → `103`.
2. Token present → token alone decides: valid → accepted; expired → `109: token expired`; bad signature/claims → `103`; token for another channel, user or client → disconnect `3500 invalid token`.
3. User-limited channel (`allow_user_limited_channels` and `#` in name) and the connection's user ID in the list → accepted. Anonymous never. For user-limited channels steps 4–6 are skipped.
4. `subscribe_proxy_enabled` → the proxy decides.
5. `subscribe_stream_proxy_enabled` → the stream proxy decides.
6. `allow_subscribe_for_client` (+ `allow_subscribe_for_anonymous` for user `""`).
7. `client.insecure`.

Publish (default `103`). Pre-checks: namespace, name, `stream` type (`103`), `publication_data_format` (`107`).
1. `publish_proxy_enabled` → the proxy alone decides; `allow_publish_*` are ignored.
2. Subscribe stream namespace → only into an open bidirectional stream, else `108`.
3. `allow_publish_for_client` (+ `_anonymous`).
4. `allow_publish_for_subscriber` and the client is subscribed (+ `_anonymous`).
5. `client.insecure`.

History (default `103`): history not configured → `108` first; then `allow_history_for_client` → `allow_history_for_subscriber` (must be subscribed) → `client.insecure`.

Presence / presence stats (default `103`): `presence` off → `108` first; then `allow_presence_for_client` → `allow_presence_for_subscriber` → `client.insecure`.

Requested options on subscribe (applied however the subscription was authorized):
- Recovery / positioning asked by the client are granted when `allow_recovery` / `allow_positioning` is on, or the client may read history (`allow_history_for_client`, `allow_history_for_subscriber`, `client.insecure`). Otherwise the subscription succeeds without them. Never for subscribe stream proxy subscriptions.
- Join/leave asked by the client is pushed when `join_leave` emits and the client may read presence. With `force_push_join_leave` (plus `join_leave`) every subscriber gets them without asking.
- Subscription token, subscribe proxy, connect proxy `subs`, connection JWT `subs` and server API `subscribe` can override `presence`, `join_leave`, `force_push_join_leave`, `force_recovery`, `force_positioning` per subscription: `"override": {"presence": {"value": false}}`.

`$` and `#` restrict subscribing only. With `allow_history_for_client`, any authenticated client can read history of `$secret:1`; use `_for_subscriber` variants to tie history/presence/publish to subscribers.

## Server-side subscriptions and personal channel

A connection can be subscribed without client `subscribe` calls:
- Connection JWT `channels: ["news"]`, or `subs: {"news": {"data": {...}, "override": {...}}}` (when `subs` is present, `channels` is ignored).
- Connect proxy result `channels` / `subs`.
- Unidirectional connect request `channels`: subscribed only if the client could subscribe itself (not `$`, not proxy-authorized, `stream` type).
- Server API `subscribe` / `unsubscribe` for a connected user at any time.

Unknown namespace in token/proxy `channels`/`subs` fails the connect (`102`). Client SDKs deliver server-side publications through client-level `publication` events, not `Subscription` objects. Subscriptions from a token, the connect proxy or the server API skip `channel_regex` and permission flags.

Personal channel:

```json
{
  "client": {
    "subscribe_to_user_personal_channel": {
      "enabled": true,
      "personal_channel_namespace": "personal",
      "single_connection": false
    }
  },
  "channel": { "namespaces": [ { "name": "personal", "presence": true } ] }
}
```

Every connection with a non-empty user ID is subscribed to `personal:#<user>` (`#<user>` when the namespace option is empty). Publish to that exact string. `single_connection: true` disconnects the user's other connections with `3504 connection limit` and requires `presence` in that namespace; best-effort across nodes.

## Example

```json
{
  "channel": {
    "without_namespace": {},
    "namespaces": [
      { "name": "news", "allow_subscribe_for_client": true, "allow_subscribe_for_anonymous": true,
        "history_size": 50, "history_ttl": "600s", "force_recovery": true },
      { "name": "chat", "presence": true, "join_leave": true, "allow_publish_for_subscriber": true,
        "allow_history_for_subscriber": true, "allow_presence_for_subscriber": true,
        "history_size": 100, "history_ttl": "3600s", "force_recovery": true },
      { "name": "user", "allow_user_limited_channels": true, "channel_regex": "^#\\d+$" }
    ]
  }
}
```

`chat:*` has no subscribe permission flag, so clients need a subscription token (or add a subscribe proxy). `news:*` is public. `user:#42` is subscribable only by user `42`.

## Traps

- Wrong: subscribe to `chat:room1`, publish to `room1` → Right: publish to `chat:room1`.
- Wrong: using `chat:...` without a `chat` namespace → Right: add `{"name": "chat"}`; otherwise `102: unknown channel` everywhere.
- Wrong: expecting `channels` in a JWT to be a permission list → Right: it creates server-side subscriptions at connect.
- Wrong: `$private` prefix expected to protect history/publish → Right: use `_for_subscriber` options; `$` only gates subscribe.
- Wrong: `#` channel without `allow_user_limited_channels` → Right: enable it, else `#` has no meaning and `allow_subscribe_for_client` lets anyone in.
- Wrong: expecting the subscribe proxy to see token subscriptions or user-limited channels → Right: those never reach the proxy.
- Wrong: `allow_publish_for_client` plus `publish_proxy_enabled` and expecting either to pass → Right: with the proxy enabled only the proxy decides.
- Wrong: `"channel_regex": "^[\d+]$"` → Right: `"^\\d+$"` (valid JSON escape; matches the part after `ns:`).
- Wrong: `history_size` without `history_ttl`, or `force_recovery` without history → Right: set both; the server refuses to start otherwise.
- Wrong: `single_connection` without `presence` in the personal namespace → Right: enable `presence` there.
