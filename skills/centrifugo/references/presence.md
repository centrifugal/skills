# Presence and join/leave

Centrifugo v6.10.x OSS. Presence = the set of connections currently subscribed
to a channel. Join/leave = pushes sent to subscribers when a connection
subscribes or unsubscribes.

## Contents

- Enable presence
- Read presence (server API, client SDK)
- Connection and channel info in presence
- Join/leave events
- Costs and limits
- Traps

## Enable presence

Per namespace (or `channel.without_namespace`):

```json
{
  "channel": {
    "namespaces": [
      {
        "name": "room",
        "presence": true,
        "join_leave": true,
        "force_push_join_leave": true,
        "allow_subscribe_for_client": true,
        "allow_presence_for_subscriber": true
      }
    ]
  }
}
```

| Option | Effect |
|---|---|
| `presence` | Keep presence for channels of the namespace. Required for the presence and presence stats calls. |
| `allow_presence_for_subscriber` | A client subscribed to the channel may call presence / presence stats. |
| `allow_presence_for_client` | Any authenticated client may call them, subscribed or not. |
| `allow_presence_for_anonymous` | Extends the two options above to anonymous connections (empty user ID). |
| `join_leave` | Emit join/leave messages in the channel. Does not need `presence: true`. |
| `force_push_join_leave` | Push join/leave to every subscriber without the client asking. |

## Read presence

Server API (backend):

```bash
curl -s -X POST http://localhost:8000/api/presence \
  -H "X-API-Key: $CENTRIFUGO_HTTP_API_KEY" -d '{"channel": "room:1"}'
# {"result":{"presence":{"<client-id>":{"user":"42","client":"<client-id>","conn_info":{...},"chan_info":{...}}}}}

curl -s -X POST http://localhost:8000/api/presence_stats \
  -H "X-API-Key: $CENTRIFUGO_HTTP_API_KEY" -d '{"channel": "room:1"}'
# {"result":{"num_clients":2,"num_users":2}}
```

Keys of `presence` are client (connection) IDs: one user with three tabs appears
three times. `presence_stats` gives both counts in one cheap call.

Client SDK (centrifuge-js):

```javascript
// npm install centrifuge
const sub = client.newSubscription('room:1');
sub.subscribe();
await sub.ready();

const { clients } = await sub.presence();          // Record<clientId, {client, user, connInfo?, chanInfo?}>
const { numClients, numUsers } = await sub.presenceStats();

// Server-side subscriptions (from token `channels`, connect proxy, personal channel):
const res = await client.presence('room:1');
```

Errors: `108 not available` when `presence` is off for the namespace (checked
first; the server API logs `presence is not enabled for channel in Centrifugo
configuration`), `103 permission denied` without an `allow_presence_*` option.

## Connection and channel info

| Field in presence / join / leave | Set by |
|---|---|
| `conn_info` (`connInfo` in centrifuge-js) | Connection token claim `info` (or `b64info`), or connect proxy result `info` |
| `chan_info` (`chanInfo`) | Subscription token claim `info` (or `b64info`), or subscribe proxy result `info` |

Every subscriber who may read presence or gets join/leave sees this data: put
only public fields there (display name, avatar), never emails or tokens.

## Join/leave events

```javascript
const sub = client.newSubscription('room:1', { joinLeave: true }); // ask, if not forced
sub.on('join', (ctx) => addUser(ctx.info.user, ctx.info.client, ctx.info.connInfo));
sub.on('leave', (ctx) => removeConnection(ctx.info.client));
sub.subscribe();

// Server-side subscriptions: client.on('join', ...) / client.on('leave', ...), ctx.channel tells which.
```

Who receives them:

| Namespace config | Subscriber receives join/leave |
|---|---|
| `join_leave: false` | Never |
| `join_leave: true`, `force_push_join_leave: true` | Always |
| `join_leave: true`, client sets `joinLeave: true` | Only if the client may read presence (`allow_presence_for_subscriber`/`_for_client`). Otherwise silently nothing, no error, no log. |

Behaviour to code for:

- A subscriber also receives its own join right after subscribing.
- One push per connection, not per user: a user with two tabs joins twice and
  leaves twice. Track by `info.client`, derive users yourself.
- Join/leave are at most once and not in history: they are not replayed on
  recovery, and a leave can be missed (network drop, node crash). To build an
  online list: call `presence()` after each `subscribed` event, then apply
  join/leave; refresh with `presence()` periodically or on reconnect.

## Costs and limits

- With Redis, presence entries of a crashed node's connections stay up to
  `engine.redis.presence_ttl` (`60s`).
- Memory engine: presence lives in one node's memory, lost on restart. For
  several nodes use Redis (`engine.type: "redis"`, or a Redis
  `presence_manager` next to another broker).
- Full `presence` on a channel with thousands of subscribers returns a large
  response; prefer `presence_stats` for counters. Join/leave on N subscribers
  costs N² pushes.

Alternative with snapshot + catch-up semantics: map subscription types
`map_clients` (one entry per connection) and `map_users` (one entry per user),
experimental since v6.8.0, centrifuge-js only.

PRO: per-user online status API — see `pro-user-management.md`.

## Traps

- Wrong: `join_leave: true` and expect events in the client → Right: also set `force_push_join_leave: true`, or `joinLeave: true` in the subscription plus `allow_presence_for_subscriber`.
- Wrong: call `sub.presence()` with only `allow_subscribe_for_client` → Right: add `presence: true` and `allow_presence_for_subscriber`.
- Wrong: count `Object.keys(presence)` as users → Right: keys are connections; use `presence_stats` `num_users` or dedupe by `user`.
- Wrong: rely on join/leave alone for an online list → Right: seed from `presence()` on every `subscribed`, then apply join/leave.
- Wrong: put private data in the token `info` claim → Right: it is visible to every channel member.
- Wrong: presence with the memory engine on several nodes → Right: Redis presence manager.
- Wrong: `join_leave` on a channel with tens of thousands of subscribers → Right: poll `presence_stats`.
- Wrong: `sub.presence('room:1')` → Right: `sub.presence()` takes no channel; `client.presence('room:1')` does.
