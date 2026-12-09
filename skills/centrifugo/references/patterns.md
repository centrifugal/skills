# Building apps with Centrifugo: the idiomatic patterns

Read this before designing a feature. Each section gives the default, when to
deviate, and the traps. Exact option names and SDK calls are in the topic files.

Contents: The shape of every app · Channel design · Auth: connections ·
Auth: channel access · State sync (the core idiom) · Publishing · Client
publications and RPC · Presence and online status · Which subscription type ·
Designing for scale (horizontal) · Production checklist · Traps

## The shape of every app

1. **The backend is the source of truth.** Centrifugo delivers; it does not
   store app state beyond a short history.
2. **Clients get a connection token** from a backend endpoint through the
   SDK's token getter (or authenticate through the connect proxy).
3. **Clients subscribe** to the channels they need, on **one client per app or
   user session**.
4. **The backend publishes** through the server API with the server SDK,
   **after** its database commit.
5. **Clients reconcile.** They load state from the backend, apply publications
   on top, and reload when continuity is lost (`recovered: false`).

Centrifugo calls your backend only through proxies you enable.

## Channel design

- **One namespace per kind of channel:** `chat:<room>`, `orders:<id>`,
  `personal:#<user>`. Options (permissions, history, presence) are set per
  namespace, so kinds with different needs must not share one.
- **Channel = what one screen or entity needs.** Prefer `order:42` over a
  global `orders` channel filtered on the client. Channels are cheap: they
  exist while someone subscribes, or while history is kept.
- **Never send a user data they may not see and filter it on the client.**
  Anything delivered reaches the device. Tags filter saves bandwidth; it is
  not access control.
- **Per-user events** go to a user-limited channel such as `personal:#42`
  (namespace `allow_user_limited_channels`), or to the automatic personal
  channel (`client.subscribe_to_user_personal_channel`).
- **Names:** ASCII, case-sensitive, up to 255 characters. The namespace is the
  part before the first `:`.

## Auth: connections

| Situation | Use |
|---|---|
| Default | **Connection JWT** from a backend endpoint (for example `POST /centrifugo/connection_token`), given to the SDK's token getter. `sub` = user ID as a string, `exp` 10–60 min; the SDK refreshes before expiry. |
| The app already has cookie sessions and you want no token endpoint | **Connect proxy** with `http_headers: ["Cookie"]`. It costs one backend call per connection. Pair it with the refresh proxy if sessions expire. |
| Public, read-only data | Anonymous connections (`client.allow_anonymous_connect_without_token`) plus `allow_subscribe_for_anonymous` together with `allow_subscribe_for_client`. |

- Sign tokens with the server SDK's token helper. Never mint tokens in the
  client, and never put the HMAC secret or the API key in frontend code.
- To kick a user out at once: the server API `disconnect` method, then stop
  issuing that user tokens. Expiry alone acts only when the token expires.

## Auth: channel access

| Who may subscribe | Use | Cost |
|---|---|---|
| Any logged-in user (public rooms, feeds) | namespace `allow_subscribe_for_client: true` | none |
| Exactly the users named in the channel | user-limited channel `ns:#42` or `ns:#42,43` | none: no backend call, no token |
| Users your backend approves per entity (documents, projects, orders) | **subscription JWT** through the subscription's token getter; the backend checks access, then signs `{sub, channel, exp}` | one backend call per subscribe and per refresh |
| Access that changes often, or initial data must come with the subscribe | subscribe proxy | one backend call per subscribe |
| A fixed set of channels known at connect | server-side subscriptions: `channels` claim in the connection token, or `channels`/`subs` in the connect proxy result | none, but changes need a reconnect or the server API `subscribe`/`unsubscribe` |
| Many channels by pattern from one token (`docs:*`) | **PRO** channel capabilities (`caps` claim). With OSS: server-side subscriptions or subscription tokens | none |

- A subscription token for the wrong user or channel closes the **whole
  connection** (3500), not just the subscription.
- Do not mix server-side and client-side subscriptions to the same channel on
  one connection: the client-side subscribe fails with `105 already
  subscribed`.

## State sync (the core idiom)

The problem: the client loads state from the backend, then subscribes. A
publication can land between the two, or while the client is offline.

**Config** for the namespace: `history_size` covering your typical reconnect gap
(tens to hundreds of publications), `history_ttl` in minutes, and
`force_recovery: true`. Keep history short: it bridges reconnects, it is not a
store.

**Client, Centrifugo ≥ 6.8, every SDK:** give the subscription a state getter.
The SDK calls it on the first subscribe and whenever recovery fails. In it:
1. read the stream position first (the backend calls the server API `history`
   with `limit: 0`, which returns `offset` and `epoch`);
2. then load the data;
3. return the position. The SDK subscribes from it and replays anything newer.

```javascript
const sub = client.newSubscription(`order:${id}`, {
  getState: async () => {
    // your backend: position = history(channel, limit 0) FIRST, then the data
    const { position, order } = await api(`/orders/${id}/with-position`);
    render(order);
    return position;                  // { offset, epoch }
  },
});
sub.on('publication', (ctx) => applyUpdate(ctx.data, ctx.offset)); // idempotent
sub.subscribe();
```

**Without a state getter** (Centrifugo before 6.8, or simpler cases):
subscribe with recovery, and in the `subscribed` event:
- load state on the first subscribe;
- reload when `wasRecovering && !recovered`.

The client ignores publications already contained in the loaded state, using
an offset or version in the payload.

- Make updates idempotent. A replay can overlap data you already loaded:
  deduplicate by `offset` or an ID in the payload.
- `recovered: false` is normal (history expired, a Redis restart, a long
  offline period). The fix is a reload from the backend, never a bigger
  history.

## Publishing

- **From the backend, with the server SDK.** Not from browsers, and not with raw
  HTTP when an SDK exists.
- **After commit.** Use the framework's after-commit hook, or write commands to
  the PostgreSQL outbox table in the same transaction (async consumer) when
  publish must be atomic with the write.
- **Retries:** use the same `idempotency_key` on every attempt, named after the
  event (`order-42-paid`). Keys are remembered about 5 minutes per channel.
- **Ordering:**
  - Centrifugo keeps order per channel for publications it receives in order.
  - Publish a stream (LLM tokens, progress) sequentially, one awaited call
    after another.
  - Never publish one channel's events from parallel workers if order matters.
- **Payload:** send what the UI needs to update itself (the changed fields with
  an ID and a version), or a small "changed, refetch" hint for large objects.
  Keep it small, and never put secrets in it.
- **Fan-out:** for the same message to many channels (per-user notifications),
  use one `broadcast`. Handle its partial failures with the SDK's
  broadcast-with-retry, which resends only the failed channels.

## Client publications and RPC

- **Ephemeral, high-rate, low-value data** (typing indicators, cursors) may go
  client → channel: `allow_publish_for_subscriber`. Add a **publish proxy** to
  validate it; the publish proxy replaces all `allow_publish_*` checks.
- **Anything that changes state** (send a message, place an order): the client
  calls the backend over HTTP, or over the same connection with an RPC proxy.
  The backend validates, stores, and then publishes.

## Presence and online status

- `presence: true` per namespace gives `presence` and `presence_stats`. Clients
  also need `allow_presence_for_subscriber` to call them.
- **"Is user X online":** presence of their personal channel, read from the
  backend (server API `presence_stats`). Avoid a global "online users" channel
  with everyone in it.
- **Join/leave** (`join_leave` with `force_push_join_leave`) sends a message to
  every subscriber on each join or leave. Fine in small rooms; avoid it in
  channels with thousands of subscribers and use `presence_stats` polling there.

## Which subscription type

| Data | Use |
|---|---|
| Events and messages (chat, notifications, order updates) | stream channel with history and recovery (the default) |
| The latest value is all that matters (price, status, score) | stream channel in cache recovery mode (`history_size: 1`, `history_ttl`, `force_recovery: true`, `force_recovery_mode: "cache"`, and `auto_cache_recover: true` so subscribers get the latest value without asking) |
| A keyed collection kept in sync (leaderboard, presence-like lists, cursors) | map subscription (experimental, centrifuge-js only); Centrifugo keeps the state and sends a snapshot plus updates |
| Values of many items each client watches a different subset of (likes on visible posts, prices in a list) | shared poll (experimental, centrifuge-js only); Centrifugo polls your backend for the tracked keys |
| Large, frequently changing JSON documents | stream plus `delta: "fossil"` compression (needs history or positioning) |

## Designing for scale (horizontal)

Design so that capacity grows by adding Centrifugo nodes and nothing else
changes.

- **Nodes are interchangeable.** Same config and secrets on every node, any
  load balancer, no sticky sessions. Clients and backend API calls may land on
  any node.
- **The backend never needs to know where a user is connected.** Publish to a
  channel, or call `disconnect`/`subscribe` by user, through any node; the
  shared broker delivers it cluster-wide. Do not keep "user → node" maps in your
  app.
- **Everything shared lives in a shared backend, never in node memory.** With
  more than one node:
  - the engine (broker for PUB/SUB, history, idempotency keys) is Redis;
  - presence is in Redis (with a NATS or PostgreSQL broker, add a Redis
    presence manager);
  - the map broker is Redis or PostgreSQL.

  The memory engine and memory map broker are single-node: on several nodes,
  publications, history and presence silently stay on the node that got them.
- **Grow the shared layer separately.** When Redis saturates, shard it across
  several instances, or move PUB/SUB to NATS and keep presence in Redis. Nodes
  stay unchanged.
- **Scale the backend endpoints Centrifugo calls like any web service.** Proxy
  and token endpoints sit behind a load balancer and stay stateless.
  - Prefer JWTs to proxies for the high-volume paths, so connection growth does
    not translate one-to-one into backend calls.
  - Make proxies fast and idempotent.
- **Feed Centrifugo in parallel without losing order where it matters.**
  - Async consumers (outbox, Kafka) spread work by partition across nodes.
  - Choose the partition by entity, for example a hash of the order ID: each
    entity's events stay in order and different entities run in parallel.
- **Deploys roll node by node.** Clients of a stopping node reconnect elsewhere
  with jitter. With history and recovery on Redis they resume without
  refetching state, so rolling restarts do not hit your API. Let health checks
  gate traffic.
- **Keep per-connection and per-channel cost flat as you grow:**
  - narrow channels (one per entity or user);
  - small payloads;
  - fast-changing values published at a steady pace, with cache mode for late
    joiners;
  - per-user channels plus `broadcast` instead of one channel everyone
    filters;
  - no join/leave on huge channels.
- **Watch per node, alert on the cluster:**
  - connections and subscriptions per node (is the load balanced);
  - server disconnects by code (`3008` slow clients);
  - broker errors;
  - proxy latency.

  engines-scaling.md and observability.md have the options and metric names.
- PRO: Redis Cluster sharded PUB/SUB (optionally node-grouped, so Redis connection counts stay flat as Centrifugo nodes grow), Redis replicas, per-namespace engines,
  and options that cut broker load for large channels: see `pro-performance.md`.

## Production checklist

- Two or more nodes → Redis engine. A NATS broker gives PUB/SUB only: no history,
  recovery or idempotency.
- `client.allowed_origins` lists your web origins exactly. No `"*"` in
  production; no `client.insecure`.
- Public clients: `client.rate_limit` with `action: disconnect` and a
  per-IP connection limit in front of Centrifugo.
- Secrets (`client.token.hmac_secret_key`, `http_api.key`) come from env vars
  (`CENTRIFUGO_CLIENT_TOKEN_HMAC_SECRET_KEY`, `CENTRIFUGO_HTTP_API_KEY`), not
  from committed files.
- Server API, admin, metrics and health on the internal port
  (`http_server.internal_port`), not exposed publicly. Admin is off unless
  needed and then protected.
- Connection tokens expire, and the client has a token getter.
- The load balancer passes WebSocket upgrades, and its idle timeout is above
  the ping interval (25 s).
- `prometheus.enabled` and `health.enabled` are on, with alerts on
  disconnects and errors.

## Traps

- Wrong: one big channel, filtered on the client → Right: a channel per entity
  or user; filtering is not access control.
- Wrong: load state, then subscribe, and hope → Right: a state getter, or
  recovery with a reload on `recovered: false`.
- Wrong: publish inside the DB transaction → Right: after commit, or the
  outbox.
- Wrong: client publishes state changes with `allow_publish_for_client` →
  Right: the client calls the backend (HTTP or RPC proxy), the backend
  publishes.
- Wrong: parallel publishes of a token stream → Right: sequential awaited
  publishes.
- Wrong: a new client (connection) per component or screen → Right: one client,
  many subscriptions.
- Wrong: huge `history_size` so offline clients catch up → Right: small
  history, and a reload from the backend.
- Wrong: join/leave on a channel with thousands of users → Right: periodic
  `presence_stats`.
- Wrong: publish every tick of a fast-changing value to a large channel →
  Right: publish the latest state at a steady pace; late joiners use cache mode.
- Wrong: several nodes on the memory engine (or memory map broker) → Right:
  Redis (or NATS plus Redis presence); memory state stays on one node.
- Wrong: the backend tracks which node a user is on → Right: publish to the
  channel or call the API by user through any node.
- Wrong: a connect proxy on every connection by default at large scale →
  Right: JWT, with proxies only where their decision is needed.
- Wrong: the API key or HMAC secret in frontend code or mobile apps → Right:
  backend only; clients get short-lived tokens.
