# Map subscriptions

Centrifugo v6.10.x OSS. **Experimental** since v6.8.0: options, client API and
server API may change between releases. Client side: only centrifuge-js (5.8.0)
supports it.

A map channel is a key-value collection kept by Centrifugo's map broker. A
subscriber gets a full snapshot, then catches up after disconnects, then gets
per-key updates. The app never handles offsets.

## Contents

- Subscription types and modes
- Map broker
- Namespace configuration
- Permissions and keys
- Server API
- Client SDK (centrifuge-js)
- Traps

## Subscription types and modes

`subscription_type` is a namespace option; one type per namespace. A client must
subscribe with the matching SDK method, otherwise `103 permission denied`
(info log `subscription type not allowed for namespace`).

| `subscription_type` | Keys | SDK method |
|---|---|---|
| `stream` (default) | – | `newSubscription` |
| `map` | Set by your backend or by clients | `newMapSubscription` |
| `map_clients` | One per connection, managed by the server | `newMapClientsSubscription` |
| `map_users` | One per user ID, managed by the server; removed only by `key_ttl` after the user's last connection left | `newMapUsersSubscription` |

`map.mode` is required for map types:

| Mode | Keys expire (`map.key_ttl`) | Change stream | Reconnect |
|---|---|---|---|
| `ephemeral` | Yes, `key_ttl` required | No | Full snapshot again |
| `recoverable` | Yes, `key_ttl` required | Yes | Catch-up from stream, snapshot if too far behind |
| `persistent` | No, `key_ttl` must not be set | Yes | Catch-up from stream, snapshot if too far behind |

`map_clients` and `map_users` accept only `ephemeral` or `recoverable`.

## Map broker

Top-level `map_broker`, separate from `engine`/`broker`:

| `map_broker.type` | Notes |
|---|---|
| `memory` (default) | Single node; state lost on restart, even in `persistent` mode. |
| `redis` | Same connection options as the Redis engine (`map_broker.redis.address`, ...). Redis Cluster does not start in OSS (`redis cluster requires sharded PUB/SUB`): use standalone/Sentinel. For `recoverable`/`persistent` set Redis `maxmemory-policy noeviction`. |
| `postgres` | PostgreSQL 16+, `map_broker.postgres.dsn` required; schema created on start. Your SQL transactions can call `cf_map_publish(...)` / `cf_map_remove(...)` to change state atomically with business data. |

Other map broker options: `centrifugo configdoc -m -s map_broker`.

PRO: per-namespace map brokers, PostgreSQL cache layer, read replicas and broker fan-out — see `pro-performance.md`.

## Namespace configuration

```json
{
  "map_broker": { "type": "memory" },
  "channel": {
    "namespaces": [
      {
        "name": "cursors",
        "subscription_type": "map",
        "map": {
          "mode": "ephemeral",
          "key_ttl": "60s",
          "client_key": "client_id",
          "remove_client_on_unsubscribe": true,
          "allow_publish_for_subscriber": true
        },
        "publication_data_format": "json_object",
        "allow_subscribe_for_client": true
      },
      {
        "name": "scoreboard",
        "subscription_type": "map",
        "map": { "mode": "persistent" },
        "allow_subscribe_for_client": true
      }
    ]
  }
}
```

`map.*` options:

| Option | Default | Notes |
|---|---|---|
| `mode` | – | Required, see above. |
| `key_ttl` | – | Required for `ephemeral`/`recoverable`; forbidden for `persistent`. |
| `stream_size`, `stream_ttl` | `100`, `1m` (stream modes) | Must be 0 in `ephemeral`. |
| `client_key` | `""` | `"client_id"` or `"user_id"`: the server overrides the client's key on client publish/remove. `user_id` rejects anonymous clients with `103`. Cannot be combined with `publish_proxy_enabled`/`remove_proxy_enabled`. |
| `remove_client_on_unsubscribe` | `false` | Removes the key equal to the client ID when it unsubscribes/disconnects. Map types only. |

Namespace-level options that also apply: `allow_subscribe_for_client`,
`allow_subscribe_for_anonymous`, `allow_tags_filter`, `allowed_delta_types`,
`publication_data_format` (use `"json_object"` when clients publish),
`map_clients_presence_channel_prefix` / `map_users_presence_channel_prefix`.

Presence prefixes: with `"map_clients_presence_channel_prefix": "clients:"` on
namespace `game`, a subscription to `game:abc` writes the client's entry into
`clients:game:abc`. The prefix must resolve to a namespace with
`subscription_type: "map_clients"` (or `map_users` for the users prefix), checked at
config load. Works for any subscription type of the source namespace.

## Permissions and keys

| Action | Allowed by |
|---|---|
| Subscribe | Same as streams: `allow_subscribe_for_client`, subscription token, subscribe proxy |
| Client publish (`sub.publish(key, data)`) | `map.allow_publish_for_subscriber` / `_for_client` / `_for_anonymous`, or `map.publish_proxy_enabled` (+ `map.publish_proxy_name`) |
| Client remove (`sub.remove(key)`) | `map.allow_remove_for_subscriber` / `_for_client` / `_for_anonymous`, or `map.remove_proxy_enabled` (+ `map.remove_proxy_name`) |
| Backend publish/remove | Server API, always |

Without a proxy or `client_key`, clients choose any key: they can overwrite other
users' entries. Use `client_key` or a publish proxy, which can override `key` and
`data`, add `tags`, set `key_mode`, `idempotency_key`, `version`.

## Server API

All `POST /api/<method>` with the API key, also over gRPC. Calling a map method on
a non-map namespace returns `107 bad request` (warn log
`map_publish called on non-map namespace`); `publish` on a map namespace returns
`107` (`publish called on non-stream namespace`).

| Method | Request | Result |
|---|---|---|
| `map_publish` | `channel`, `key`, `data` (or `b64data`); optional `key_mode` (`if_new`/`if_exists`), `idempotency_key`, `tags`, `version`, `version_epoch`, `delta` | `offset`, `epoch`, `suppressed`, `suppress_reason` (`idempotency`, `version`, `key_exists`, `key_not_found`) |
| `map_remove` | `channel`, `key`; optional `idempotency_key` | same fields |
| `map_read_state` | `channel`, `limit` (`-1` all, `0` only position), `cursor`, `key` (single entry), `revision_offset`/`revision_epoch` | `entries[]` (`key`, `data`, `tags`, `offset`, `time`), `offset`, `epoch`, `cursor` (empty on last page) |
| `map_read_stream` | `channel`, `since_offset`, `since_epoch`, `limit`, `reverse` | `entries[]` (with `removed` for removals), `offset`, `epoch`; `112` if the position is gone |
| `map_stats` | `channel` | `num_keys` |
| `map_clear` | `channel` | Clears state and stream |

```bash
curl -s -X POST http://localhost:8000/api/map_publish \
  -H "X-API-Key: $CENTRIFUGO_HTTP_API_KEY" \
  -d '{"channel": "scoreboard:main", "key": "player1", "data": {"score": 100}}'
# {"result":{"offset":1,"epoch":"vpUUpaIT"}}
```

## Client SDK (centrifuge-js)

<!-- example: map-js lang=js sdk=centrifuge-js -->
```javascript
// npm install centrifuge@^5.8.0
import { Centrifuge } from 'centrifuge';

const client = new Centrifuge('wss://example.com/connection/websocket', { getToken });
const sub = client.newMapSubscription('scoreboard:main', {
  // pageSize: 100, unrecoverableStrategy: 'from_scratch' | 'fatal', delta: 'fossil', tagsFilter
});

const entries = new Map();
sub.on('sync', (ctx) => {               // full snapshot: initial or after a resync
  entries.clear();
  for (const e of ctx.entries) entries.set(e.key, e.data);
  render(entries);
});
sub.on('update', (ctx) => {             // one key changed
  if (ctx.removed) entries.delete(ctx.key); else entries.set(ctx.key, ctx.data);
  render(entries);
});
sub.on('error', (ctx) => console.error(ctx.error));
sub.subscribe();
client.connect();

// Client writes (need map.allow_publish_* / map.allow_remove_* or a proxy):
await sub.publish('player1', { score: 101 }); // key may be '' when map.client_key is set
await sub.remove('player1');
```

- Replace the whole local state on every `sync`; it can fire again after a
  reconnect when catch-up was not possible.
- Also available: `client.mapPublish(channel, key, data)`, `client.mapRemove(channel, key)`,
  `client.getMapSubscription(channel)`, `client.removeMapSubscription(sub)`.
- Standard events `subscribing`, `subscribed`, `unsubscribed`, `error` work too.

## Traps

- Wrong: `newSubscription()` on a `map` namespace → Right: `newMapSubscription()` (else unsubscribed with `103`).
- Wrong: `map_clients` namespace with `newMapSubscription` → Right: `newMapClientsSubscription` / `newMapUsersSubscription`.
- Wrong: `publish` API to a map channel → Right: `map_publish` with a `key`.
- Wrong: `mode: "persistent"` with `key_ttl` → Right: no `key_ttl` in persistent mode; required in the other two.
- Wrong: `newMapSubscription(ch, { limit: 50 })` → Right: the option is `pageSize`.
- Wrong: Redis Cluster address for `map_broker` in OSS → Right: standalone/Sentinel Redis or PostgreSQL.
- Wrong: memory map broker with `persistent` mode for data you must keep → Right: Redis (noeviction) or PostgreSQL.
- Wrong: `allow_publish_for_subscriber` with free-form keys for per-user data → Right: `client_key: "user_id"` / `"client_id"` or a publish proxy.
- Wrong: `client_key` together with `map.publish_proxy_enabled` → Right: return `key` from the proxy.
- Wrong: map subscriptions from Swift/Kotlin/Dart/Go SDKs → Right: only centrifuge-js supports them.
- Wrong: patch local state on `sync` → Right: `sync` is a full snapshot; replace.
- Wrong: rely on map APIs staying unchanged across minor releases → Right: experimental; pin versions and re-read release notes.
