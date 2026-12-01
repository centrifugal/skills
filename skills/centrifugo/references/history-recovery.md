# History, recovery, positioning, delta, tags filter

Centrifugo v6.10.x OSS. Applies to `stream` subscriptions (the default
`subscription_type`). Map and shared poll channels have their own sync model.

## Contents

- Delivery guarantees
- History options
- Stream position (offset, epoch)
- Recovery: options, what the server does, what the app does
- Positioning
- Cache recovery mode and `auto_cache_recover`
- History API
- Idempotent and versioned publish
- Delta compression (fossil)
- Tags filter
- Broker support
- Traps

## Delivery guarantees

| Setup | Guarantee |
|---|---|
| No history (default) | At most once. A publication sent while a client is disconnected is lost. Broker PUB/SUB may drop messages under load without anyone noticing. |
| History + positioning | Still at most once, but loss is detected: the client is told to resubscribe/reconnect. |
| History + recovery | On resubscribe the client gets the missed publications if they are still in history, or `recovered: false`. Never a partial recovery. |
| Join/leave pushes | Always at most once. |

History is a bounded cache, not a durable log. Your database stays the source
of truth; on `recovered: false` the app reloads state from its backend.

## History options

Namespace options (under `channel.namespaces[]`, or `channel.without_namespace`):

| Option | Default | Notes |
|---|---|---|
| `history_size` | `0` | Max publications kept per channel. |
| `history_ttl` | `0` | Duration, e.g. `"300s"`. Both size and ttl must be > 0, setting only one fails config validation: `both history size and history ttl required for history`. |
| `history_meta_ttl` | `0` → `channel.history_meta_ttl` (`720h`) | How long the stream epoch/offset survive. `history_ttl` greater than it fails validation. |
| `history_max_publication_limit` | `0` → `client.history_max_publication_limit` (`300`) | Cap per client history call. |
| `recovery_max_publication_limit` | `0` → `client.recovery_max_publication_limit` (`300`) | A client that missed more than this is not recovered (`recovered: false`). |

Publish with `"skip_history": true` to send a publication without saving it.
Other history options: `centrifugo configdoc -m -s channel`.

## Stream position (offset, epoch)

With history on, each publication gets an `offset` (uint64, +1 per publication)
and the stream has an `epoch` (string). A new epoch means the stream was lost and
recreated (memory engine restart, stream meta expired after `history_meta_ttl`,
Redis lost writes detected with `detect_lost_writes`); old offsets are then meaningless. The publish result
returns `{"offset": N, "epoch": "..."}`.

## Recovery

Enable for a namespace:

```json
{
  "channel": {
    "namespaces": [
      {
        "name": "chat",
        "history_size": 100,
        "history_ttl": "300s",
        "force_recovery": true,
        "allow_subscribe_for_client": true
      }
    ]
  }
}
```

| Option | Effect |
|---|---|
| `force_recovery` | Every subscription in the namespace is recoverable. Requires history, else config error `both history size and history ttl required for recovery`. |
| `allow_recovery` | A client may ask for recovery (`recoverable: true` in centrifuge-js). Not checked against history at config load. |
| `allow_history_for_subscriber` / `allow_history_for_client` | Also let a client enable recovery and positioning on its own request. |
| `force_recovery_mode` | `"stream"` (default) or `"cache"`. |

A recoverable subscription is also positioned (the reply carries
`recoverable: true, positioned: true`).

What happens on resubscribe (bidirectional SDK sends last `offset` + `epoch`):

| Situation | Subscribe reply |
|---|---|
| Same epoch, all missed publications still in history, count ≤ recovery limit | `recovered: true`, missed publications in order (may be zero) |
| Epoch changed, gap fell out of history, or too many missed | `recovered: false`, no publications, current position |
| Namespace not recoverable (no `force_recovery`, no `allow_recovery`, no history permission) | Plain subscription. `was_recovering: true`, no `recoverable`, no `recovered`. Nothing is logged. |
| `allow_recovery` but no history configured | `recoverable: true` with a fresh epoch, never recovers. Nothing is logged. |

In the JSON protocol false fields are omitted: a reply without `recovered` means
`recovered: false`.

### What the app must do (centrifuge-js)

<!-- example: recovery-js lang=js sdk=centrifuge-js -->
```javascript
// npm install centrifuge
import { Centrifuge } from 'centrifuge';

const client = new Centrifuge('wss://example.com/connection/websocket', { getToken });
const sub = client.newSubscription('chat:42');

sub.on('publication', (ctx) => applyMessage(ctx.data, ctx.offset)); // replayed ones arrive here too
sub.on('subscribed', (ctx) => {
  // ctx.recoverable, ctx.positioned, ctx.wasRecovering, ctx.recovered, ctx.streamPosition
  if (ctx.wasRecovering && !ctx.recovered) {
    reloadFromBackend(); // your code: continuity lost, load full state from your API
  }
});
sub.subscribe();
client.connect();
```

- First subscribe: `wasRecovering: false`. Load initial state from your backend.
- `since: { offset, epoch }` in `newSubscription` options starts recovery from a
  known position on the first subscribe; `since: {}` asks for recovery without a
  position (used for cache mode).
- `getState: async () => ({ offset, epoch })` (Centrifugo ≥ 6.8.0): the SDK calls
  it on first subscribe and when recovery fails. With `getState` the server
  answers an unrecoverable position with error `112` instead of
  `recovered: false`, and the SDK calls `getState` again.
- All missed publications come in one subscribe reply: keep history short.

## Positioning

`force_positioning` (or `allow_positioning` + client `positioned: true`) makes
Centrifugo check that a live subscriber has not missed publications from the
broker. Requires history.

On detected loss: a client-side subscription gets unsubscribe code `2500`
(`insufficient state`) and the SDK resubscribes, recovering if recovery is on; a
server-side subscription gets disconnect code `3010` and the client reconnects.

## Cache recovery mode

For channels where each publication is the full current state (prices, "now
playing", dashboards): only the latest publication is delivered on subscribe.

```json
{
  "name": "prices",
  "history_size": 1,
  "history_ttl": "1h",
  "force_recovery": true,
  "force_recovery_mode": "cache",
  "auto_cache_recover": true,
  "allow_subscribe_for_client": true
}
```

- Without `auto_cache_recover` the client must ask: `newSubscription(ch, { since: {} })`.
- `auto_cache_recover` (since v6.8.3) delivers the latest publication on every
  (re)subscribe without the client asking, also for server-side subscriptions of
  unidirectional clients. Requires `force_recovery` and `force_recovery_mode: "cache"`,
  else config error `auto_cache_recover requires force_recovery and force_recovery_mode set to cache`.
- A connect proxy can return `recover: true` per channel in its `subs` result instead.
- Empty history (expired or never published): `recovered: false`, no publication.
  The app must handle "no value yet".

## History API

Server API `POST /api/history`: `{"channel", "limit", "since": {"offset", "epoch"}, "reverse"}`.

| Request | Returns |
|---|---|
| `limit` omitted or `0` | Only `offset` and `epoch` (the stream top), no publications |
| `limit: -1` | All kept publications (client-side history calls are capped by `history_max_publication_limit`, the server API is not). Costly on large histories: page with `limit` + `since` instead |
| `limit: 10, reverse: true` | Last 10, newest first |
| `since` with another `epoch` | Error `112 unrecoverable position` |
| `since` older than what history keeps | Publications from the oldest kept one, no error: compare offsets yourself |
| Channel without history | Error `108 not available`, warn log `history is not enabled for channel in Centrifugo configuration (history_size and history_ttl must both be > 0)` |

`POST /api/history_remove` `{"channel"}` clears a channel's history.
Client-side `sub.history({ limit, since, reverse })` needs `allow_history_for_subscriber`
(or `_for_client`), else `103`.

## Idempotent and versioned publish

| Publish field | Behaviour |
|---|---|
| `idempotency_key` | Per channel. A repeat within ~5 minutes is not published again and returns the first result (same offset). Memory, Redis and PostgreSQL brokers; the NATS broker ignores it. Use it when retrying after error `100` (temporary). |
| `version` (uint64 > 0) + optional `version_epoch` | Publications with a version ≤ the last seen in the channel are dropped. Works only in channels with history. For "full state" channels. |

## Delta compression (fossil)

Sends only the diff between successive publications of a channel to a subscriber.

Server namespace:

```json
{
  "name": "doc",
  "history_size": 1,
  "history_ttl": "60s",
  "force_positioning": true,
  "allowed_delta_types": ["fossil"],
  "delta_publish": true,
  "allow_subscribe_for_client": true
}
```

Client: `client.newSubscription('doc:1', { delta: 'fossil' })`. All conditions are needed:
`allowed_delta_types: ["fossil"]`, history (Redis Streams, not
`history_use_lists`), positioning or recovery, no tags filter, and the publisher
marks publications with `"delta": true` per publish or `delta_publish: true` for
the namespace. If a condition fails the client silently gets full payloads.
Without history or positioning the subscribe reply still says `delta: true`, so
check the frames (deltas carry `delta: true` in the publication), not the reply. Unknown values in `allowed_delta_types` fail
config validation. Do not use `skip_history` in delta channels. History API
results are never deltas. Subscribers with and without delta can share a channel.

## Tags filter

Publications may carry `"tags": {"k": "v"}` (string map). A subscriber may pass a
filter so the server delivers only matching publications. Bandwidth
optimization only, not access control: anyone allowed to subscribe can subscribe
without a filter.

- Namespace option `allow_tags_filter: true`; otherwise the subscribe fails with
  `107 bad request` and info log `tags filter not allowed`.
- Official client SDKs at their latest tags support it (map subscriptions: only
  centrifuge-js). centrifuge-js: `newSubscription(ch, { tagsFilter })`; `sub.setTagsFilter(filter)`
  applies on the next subscribe (resubscribe to change it now).
- Leaf node `{key, cmp, val}` or `{key, cmp, vals}`; `cmp`: `eq`, `neq`, `in`, `nin`,
  `ex`, `nex`, `sw`, `ew`, `ct`, `gt`, `gte`, `lt`, `lte`. Branch node
  `{op: "and"|"or"|"not", nodes: [...]}`.
- Recovery returns only matching publications; cache mode returns the latest matching one.
- A filtered subscription never gets delta compression.

PRO: server-side tags filter set by the backend (for access control) — see `pro-access-control.md`.

## Broker support

| Broker | History / recovery / positioning / cache / delta |
|---|---|
| Memory (default) | Yes; lost on restart (new epoch → `recovered: false`). Single node. |
| Redis | Yes (Redis Streams). `detect_lost_writes` makes streams start a new epoch after a Redis failover/restart that may have lost writes. |
| PostgreSQL (`broker.type: "postgres"`, experimental) | Yes; positions are tracked for every publication even without history options. |
| NATS (`broker.type: "nats"`) | No: at-most-once PUB/SUB only. |

PRO: delta compression without history (at-most-once) — see `pro-performance.md`; cache empty proxy — see `pro-user-management.md`.

## Traps

- Wrong: set only `history_size` → Right: set `history_size` and `history_ttl` together.
- Wrong: `recoverable: true` on the client and assume messages are replayed → Right: enable `force_recovery` (or `allow_recovery` + history) on the namespace and check `ctx.recoverable` in `subscribed`.
- Wrong: `allow_recovery: true` without history → Right: recovery never succeeds; add `history_size` + `history_ttl`.
- Wrong: treat a missing `recovered` field in a raw JSON reply as unknown → Right: it means `false`.
- Wrong: on every `subscribed` event reload state → Right: reload only when `wasRecovering && !recovered` (and on first load).
- Wrong: `since: {}` on a namespace without recovery → Right: it reports `wasRecovering: true, recovered: false` every time; enable recovery or drop `since`.
- Wrong: large `history_size` to catch up clients after hours offline → Right: keep history small; reload from the backend on `recovered: false`.
- Wrong: expect history to survive a memory-engine restart → Right: use Redis or PostgreSQL broker, or tolerate `recovered: false`.
- Wrong: `history` API without `limit` to read messages → Right: pass `limit` (`0` or omitted returns only the position).
- Wrong: tags filter for authorization → Right: separate channels or channel permissions.
- Wrong: delta + tags filter on one subscription → Right: choose one; the server silently drops delta, centrifuge-js throws `cannot use delta and tagsFilter together`.
- Wrong: NATS broker with `force_recovery` → Right: Redis, PostgreSQL or memory broker.
- Wrong: `version` in a channel without history → Right: version checks need history.
