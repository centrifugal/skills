Centrifugo PRO only. Options that lower CPU, bandwidth and broker load. Each
is opt-in unless stated; all are config only, no API or SDK change unless
stated.

Contents: Publication grouping · Connection write batching · Channel
batching · Bandwidth · Broker load and scaling · Map subscriptions and shared
poll · Traps

OSS alternative for the whole file: the same features without these options,
more nodes, `websocket.compression`, delta compression with history.

## Publication grouping

On by default for Redis and Memory engines: single publications under load
and the publications of one `broadcast` or `batch` go to the broker together,
lowering broker load. A single publication may wait up to
`publication_grouping_max_delay` (default `250us`) for others.

| Namespace option | Effect |
|---|---|
| `publication_grouping_disabled: true` | every publication sent alone; a sequential `batch` keeps its write order across channels |
| `publication_grouping_max_delay: "250us"` | single publications wait up to this for others (more CPU saved, more latency); Redis/Memory only; not with `..._disabled` |

Order within one channel is kept. Order across channels in one sequential
`batch` is not; set `publication_grouping_disabled` where it matters.
Publications sent to the broker together fail together.

## Connection write batching

For connections receiving many messages each (not for wide fan-out of rare
messages): `client.write_delay` (`10ms`–`100ms`, collect messages before
writing), `client.max_messages_in_frame` (default 16), `client.write_with_timer`
(requires `write_delay`). For many mostly idle connections:
`websocket.process_commands_off_read_loop: true` (less memory per idle
WebSocket). Other options: `centrifugo configdoc -m -s client`.

## Channel batching

Namespace options, per channel:

| Option | Meaning |
|---|---|
| `batch_max_size` | flush after N messages |
| `batch_max_delay` | flush after this duration |
| `batch_flush_latest: true` | send only the newest publication of a batch (per key for map subscriptions); join/leave kept; needs one of the above |

`batch_flush_latest` cannot be combined with `allowed_delta_types` (the
server does not start). Use it when each message carries the full state.

## Bandwidth

| Feature | Config | Client requirement |
|---|---|---|
| Delta compression without history | namespace `keep_latest_publication: true` + `allowed_delta_types: ["fossil"]`; publish with `delta: true` or `delta_publish` | client subscribes with `delta: 'fossil'` |
| Channel compaction (beta) | namespace `allow_channel_compaction: true` | SDKs that support it negotiate it (`centrifuge-js` ≥ 5.5.0); others keep names |
| Client publish debouncing | namespace `client_publish_debounce_interval: "50ms"` | `centrifuge-js` only; first publish immediate, later ones keep only the newest per channel/key; pending ones dropped on disconnect |

Debouncing is for ephemeral data (cursors, typing). Do not use it for data
that must arrive.

## Broker load and scaling

| Option | Use when |
|---|---|
| `singleflight.enabled: true` | many clients of one channel call history/presence or recover at once (mass reconnect); no gain with the Memory engine |
| namespace `shared_position_sync: true` | many subscribers of one channel per node with positioning/recovery |
| namespace `gap_repair: true` | channels with history and positioning/recovery: a node that missed PUB/SUB messages fills them from history instead of resubscribing every subscriber |
| `engine.redis.replica_client` (`subscribe_on_replica`, `presence_read_from_replica`) | read and PUB/SUB load on Redis replicas (Sentinel or Cluster) |
| `engine.redis.sharded_pub_sub_partitions` | Redis Cluster sharded PUB/SUB (Redis 7+); changes key names, history is lost on switch |
| `engine.redis.use_precomputed_partition_tags: true` (since v6.8.3) | spread sharded PUB/SUB partitions evenly over all Redis Cluster nodes; partitions must then be 16, 32, …, 4096; changes key names |
| `engine.redis.group_sharded_pub_sub_by_node: true` (experimental, since v6.8.0) | many Centrifugo nodes on a Redis Cluster: each Centrifugo node keeps one PUB/SUB connection per Redis node instead of one per partition, so Redis connection counts stay low as you add nodes; follows cluster topology changes by itself. Also under `map_broker.redis` |
| top-level `controller` (`redis` or `nats`) | node-to-node traffic off the broker |

Brokers and presence managers per namespace:

```json
{
  "brokers": [
    {"enabled": true, "name": "fast", "type": "redis", "redis": {"address": "redis-2:6379"}},
    {"enabled": true, "name": "wild", "type": "nats", "nats": {"url": "nats://localhost:4222"}}
  ],
  "presence_managers": [
    {"enabled": true, "name": "pres", "type": "redis", "redis": {"address": "redis-3:6379"}}
  ],
  "channel": {"namespaces": [
    {"name": "rates", "broker_name": "wild", "presence_manager_name": "pres"}
  ]}
}
```

Broker types `redis`, `nats`, `postgres` with the same options as the OSS
engine sections; namespaces without `broker_name` use the default engine.
Other options: `centrifugo configdoc -m -s engine` (and `-s brokers`).

## Map subscriptions and shared poll

Experimental, `centrifuge-js` only. PRO adds:

- `map_broker.cache.enabled: true`: in-memory map state cache per node.
- Named map brokers: top-level `map_brokers` (each with `name`, `type` and
  backend options) and namespace `map.broker_name`, to put a busy map
  namespace on its own Redis or PostgreSQL.
- Full-state delta channel: map namespace `map.full_state_channel_prefix:
  "fullstate:"`; needs the cache and a stream namespace for the prefix with
  `allowed_delta_types: ["fossil"]`; clients subscribe to `fullstate:<map
  channel>` with `delta: 'fossil'`. Suits small collections redrawn every
  frame (cursors, positions).
- `keep_latest_data: true` in a namespace's `shared_poll` object: new clients
  tracking with version 0 get cached data at once (versioned mode).
- Shared poll notification fast path: your app publishes
  `{"items": [{"channel": "post_votes:feed1", "key": "post_123"}]}` to a
  Redis or NATS channel (default `shared_poll_notify`), enabled with
  `{"shared_poll": {"notification": {"enabled": true, "type": "redis",
  "redis": {"address": "localhost:6379"}}}}`; Centrifugo polls the backend for
  those keys at once.

Other options: `centrifugo configdoc -m -s map_broker` / `-s shared_poll`.

## Traps

- Wrong: `client.write_delay` to save CPU on a broadcast to many clients
  with few messages each. Right: it helps only when each connection gets
  many messages.
- Wrong: `client.write_with_timer` alone. Right: requires `write_delay`.
- Wrong: `batch_flush_latest` together with delta compression. Right: not
  allowed; pick one.
- Wrong: expecting `batch` publications to different channels to stay in
  order. Right: set `publication_grouping_disabled` in those namespaces.
- Wrong: enabling sharded PUB/SUB or precomputed tags on a live system and
  expecting history to survive. Right: key names change; data is lost.
- Wrong: `keep_latest_publication` without `allowed_delta_types`. Right: it
  exists to serve deltas; set both and publish with `delta`.
- Wrong: client publish debouncing for chat messages. Right: only for data
  that may be dropped.
- Wrong: `singleflight` with the Memory engine. Right: no effect there.
