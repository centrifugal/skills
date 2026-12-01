# Engines, brokers, scaling, async consumers

Centrifugo v6.10.x OSS.

## Contents

- Components (engine, broker, presence manager, map broker, controller)
- What each backend supports
- Memory
- Redis (standalone, Sentinel, Cluster, sharding)
- NATS broker
- PostgreSQL broker and controller
- Scaling notes
- Async consumers
- Traps

## Components

| Component | Config | Does |
|---|---|---|
| Engine | `engine.type`: `memory` (default) or `redis` | Broker + presence manager in one |
| Broker | `broker.enabled: true`, `broker.type`: `memory`, `redis`, `nats`, `postgres` | PUB/SUB between nodes, history, idempotency cache. Replaces the engine's broker. |
| Presence manager | `presence_manager.enabled: true`, `presence_manager.type`: `memory`, `redis` | Presence. Replaces the engine's presence manager. |
| Map broker | `map_broker.type`: `memory` (default), `redis`, `postgres` | State of map subscriptions only |
| Controller | `controller.enabled: true`, `controller.type: "postgres"` | Node discovery and cluster commands without Redis/NATS (experimental) |

Example: NATS for PUB/SUB, Redis for presence.

```json
{
  "broker": { "enabled": true, "type": "nats", "nats": { "url": "nats://nats:4222" } },
  "presence_manager": { "enabled": true, "type": "redis", "redis": { "address": "redis://redis:6379" } }
}
```

## What each backend supports

| Backend | Multi-node | History / recovery / positioning / cache / delta | Presence | Idempotent publish |
|---|---|---|---|---|
| Memory | No (each node isolated) | Yes, lost on restart | Yes, per node | Yes |
| Redis | Yes | Yes (Redis Streams) | Yes | Yes |
| NATS broker | Yes | No (at most once only) | Not provided: the engine's (memory, per node) is used unless `presence_manager` is set | No (ignored) |
| PostgreSQL broker | Yes (each node polls) | Yes | Not provided, as for NATS | Yes |

## Memory

Default; nothing to configure. One node only: a publication through the API of
node A never reaches clients on node B. Fine for development and single-node
production where losing history on restart is acceptable.

## Redis

```json
{
  "engine": {
    "type": "redis",
    "redis": {
      "address": "redis://user:password@redis:6379/0",
      "prefix": "centrifugo"
    }
  }
}
```

Options live under `engine.redis` (same set under `broker.redis`,
`presence_manager.redis`, `map_broker.redis`):

| Option | Default | Notes |
|---|---|---|
| `address` | `redis://127.0.0.1:6379` | String or array. `host:port`, `redis://`, `rediss://` (TLS), `unix://`. |
| `prefix` | `centrifugo` | Separate Centrifugo installations sharing one Redis. |
| `tls` | – | TLS object: `enabled`, `server_ca_pem`, `cert_pem`, `key_pem` (client cert), `server_name`, `insecure_skip_verify`. |
| `detect_lost_writes` | `false` | Since v6.10.4: after a failover/restart that may have lost writes, streams start a new epoch so clients resync (`recovered: false`) instead of silently skipping publications. Enable on every node. |
| `force_resp2` | `false` | For Redis-compatible servers with RESP3 problems (DragonflyDB). |

Other options (timeouts, presence tuning, PUB/SUB queue size, cloud IAM auth): `centrifugo configdoc -m -s engine`.

Topologies:

| Topology | Config |
|---|---|
| Standalone | `"address": "redis://host:6379"` |
| Sentinel | `"address": "redis+sentinel://host:26379?sentinel_master_name=mymaster&addr=host2:26379"`, or `sentinel_address: [...]` + `sentinel_master_name` |
| Cluster | Any cluster node address: cluster mode is detected (`?addr=` for more seeds), or `redis+cluster://`, or `cluster_address: [...]`. All PUB/SUB traffic is copied to every cluster node, so a cluster does not scale PUB/SUB linearly. |
| Client-side sharding | `"address": ["redis://r1:6379", "redis://r2:6379"]` — channels spread over independent Redis instances (or clusters) by consistent hashing. Changing the list moves channels. |

Tested Redis-compatible: Valkey, AWS ElastiCache (incl. Serverless), Google
Memorystore.

PRO: Redis Cluster sharded PUB/SUB, Redis replicas, per-namespace engines — see `pro-performance.md`.

## NATS broker

```json
{ "broker": { "enabled": true, "type": "nats", "nats": { "url": "nats://localhost:4222", "prefix": "centrifugo" } } }
```

At most once PUB/SUB only: namespaces using history, recovery, positioning,
cache mode or delta need another broker. Wildcard subscriptions and raw mode
(channels mapped to NATS subjects without Centrifugo framing): `centrifugo
configdoc -m -s broker`. Centrifugo does not consume JetStream as a broker
(see the `nats_jetstream` consumer).

## PostgreSQL broker and controller

Experimental. PostgreSQL 16+.

```json
{
  "broker": {
    "enabled": true,
    "type": "postgres",
    "postgres": { "dsn": "postgres://user:pass@pg:5432/app?sslmode=disable", "use_notify": true }
  },
  "presence_manager": { "enabled": true, "type": "redis" }
}
```

- Your SQL transaction can publish atomically with business writes:
  `SELECT * FROM cf_stream_publish(p_channel := 'orders:42', p_data := '{"status":"paid"}'::jsonb);`
  Called without `p_history_size`/`p_history_ttl` it uses 100 / 1 minute.
- `use_notify` needs a direct connection (not PgBouncer transaction pooling, not
  RDS Proxy); set `notify_dsn` to a direct URL when `dsn` goes through a pooler.
- `partition_retention_days` (`7`) must cover your longest `history_ttl`.
- The PostgreSQL broker does not carry node-to-node commands (node discovery,
  server API `unsubscribe`/`disconnect` across nodes, emulation forwarding): with
  several nodes also enable `controller` with `type: "postgres"` and its own
  `postgres.dsn`, and set `controller.postgres.use_notify: true` explicitly (it
  defaults to `false`).

## Scaling notes

- Every node runs the same config; clients and API calls may go to any node.
  No sticky sessions.
- `client.channel_limit` (`128`) subscriptions per connection. A client that
  cannot read fast enough (`client.queue_max_size`, 1 MiB) is disconnected with
  `3008 slow`. Connection limits: `centrifugo configdoc -m -s client`.
- Raise the open files limit (`ulimit -n`) to well above the connection count.

## Async consumers

Centrifugo can read server API commands from queues instead of HTTP. Top-level
`consumers` array; each item: `name` (`^[a-zA-Z0-9_]{2,}$`, unique), `enabled: true`,
`type`, and a section named after the type.

| `type` | Key options (in the section named after the type) |
|---|---|
| `postgresql` | `dsn`, `outbox_table_name`, `num_partitions` (1), `partition_notification_channel` |
| `kafka` | `brokers`, `topics`, `consumer_group`, `sasl_mechanism`, `tls` |
| `nats_jetstream` | `url`, `stream_name` (pre-created), `subjects`, `durable_consumer_name` |
| `redis_stream` | Redis connection options, `streams`, `consumer_group` |
| `google_pub_sub` | `project_id`, `subscriptions` |
| `aws_sqs` | `queues` (URLs), `region`, `wait_time_time` (key spelled so) |
| `azure_service_bus` | `connection_string`, `queues` |

All options per type: `centrifugo configdoc -m -s consumers`.

Message format (JSON only): a whole command
`{"method": "publish", "payload": {"channel": "news", "data": {"text": "hi"}}}`, or the
method in a header/attribute/column (`centrifugo-method` header for Kafka/NATS,
`method_attribute`/`method_property` for Pub/Sub, SQS, Service Bus) with the
request JSON as the payload. PostgreSQL outbox table:

```sql
CREATE TABLE IF NOT EXISTS centrifugo_outbox (
  id BIGSERIAL PRIMARY KEY,
  method text NOT NULL,
  payload JSONB NOT NULL,
  partition INTEGER NOT NULL default 0,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL
);
INSERT INTO centrifugo_outbox (method, payload, partition)
VALUES ('publish', '{"channel": "updates", "data": {"text": "Hello"}}', 0);
```

```json
{
  "consumers": [
    {
      "name": "outbox",
      "enabled": true,
      "type": "postgresql",
      "postgresql": { "dsn": "postgres://user:pass@pg:5432/app", "outbox_table_name": "centrifugo_outbox" }
    }
  ]
}
```

- Only state-changing methods run (`publish`, `broadcast`, `unsubscribe`,
  `disconnect`, ...); read methods are skipped, `batch` is not supported.
- Errors `100` and `111` are retried; others are logged at error level and the
  message is acknowledged. Use `idempotency_key` against duplicates on retries.
- Ordering: Kafka keeps order per partition; PostgreSQL per outbox partition;
  Redis Stream / JetStream only with one consuming instance; SQS with FIFO queues.
- Publication data mode (`publication_data_mode.enabled: true`, all types except
  PostgreSQL): the payload is the publication data and channels come from the
  `centrifugo-channels` header/attribute (comma-separated); also
  `centrifugo-idempotency-key`.

## Traps

- Wrong: several nodes with the default memory engine → Right: `engine.type: "redis"` (or another shared broker + presence manager).
- Wrong: NATS broker for channels with `force_recovery` → Right: Redis or PostgreSQL broker for those (all channels share one broker in OSS).
- Wrong: NATS or PostgreSQL broker on several nodes and expect shared presence → Right: add `presence_manager` with `type: "redis"`.
- Wrong: `"address": "redis-sentinel:26379"` → Right: `redis+sentinel://host:26379?sentinel_master_name=mymaster`.
- Wrong: two Centrifugo setups on one Redis with the same `prefix` → Right: distinct `prefix` per setup.
- Wrong: Redis with eviction (`allkeys-lru`) holding history → Right: `noeviction` and capacity planning.
- Wrong: `wait_time` for SQS → Right: the key is `wait_time_time`.
- Wrong: consumers inserting `history`/`presence` commands → Right: only state-changing methods are processed.
- Wrong: PostgreSQL broker behind PgBouncer with `use_notify` and no `notify_dsn` → Right: direct `notify_dsn`.
- Wrong: assume the PostgreSQL controller listens for NOTIFY by default → Right: set `controller.postgres.use_notify: true`.
