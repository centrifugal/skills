# Sources: engines-scaling.md

Centrifugo `centrifugo@v6.10.4` worktree; centrifuge lib `v0.40.2-0.20261130164511-7cc792c292fb`; docs at 95891eb1b. Redis/NATS/PostgreSQL not run; facts from source and docs.

Re-verified for `centrifugo@v6.10.5` (2026-12-09): `git diff v6.10.4 v6.10.5` changes only `client.rate_limit` (new), `client.allowed_origins` enforcement on HTTP-based transports, the JWKS trailing-slash fix and configdoc doc tags; the centrifuge lib pin is unchanged. Docs at `7aadd0e6c`. Rows marked v6.10.5 were added then; the rest hold unchanged.

| Fact | Source |
|---|---|
| Engine types memory/redis; broker types memory/redis/nats/postgres (+ unreleased `redisnats` gated by `enable_unreleased_features`); presence manager memory/redis; map broker memory/redis/postgres; controller postgres | internal/app/engine.go `configureEngines`, `configureMapBroker`; internal/config/validate.go `knownBrokers`; internal/controllers/controllers.go |
| Broker replaces engine broker; presence from engine when only broker set | engine.go (engine created when `!Broker.Enabled || !PresenceManager.Enabled`) |
| Redis options and defaults (address, prefix, timeouts, startup_wait_timeout, presence_*, detect_lost_writes, pub_sub_queue_max_size, force_resp2, history_use_lists, IAM) | internal/configtypes/redis.go, engine.go `RedisBrokerCommon`, `RedisPresenceManagerCommon`; docs/server/engines.md |
| TLS keys | internal/configtypes/tls.go |
| Sentinel scheme, `sentinel_address`; cluster auto-detect, `redis+cluster://`, `cluster_address`; sharding by address array (Jump hash) | centrifuge redis_shard.go (`ClientModeCluster` detection, schemes, `RedisShardConfig` doc); internal/confighelpers/redis.go; docs "Redis sharding", "Redis Cluster support" |
| Cluster PUB/SUB copied to every node | docs/server/engines.md "Redis Cluster support" |
| Tested Redis-compatible services | docs/server/engines.md "Redis compatible storages" |
| NATS options, wildcards, raw mode, raw mode data check + log text | types.go `NatsBroker`, `RawModeConfig`; engine.go `rawModeDataCheck`; internal/natsbroker/broker.go (`skip raw mode message: data validation failed`) |
| NATS: no history/recovery/cache; ignores idempotency key | engine.go `Broker.Nats` doc; docs/server/server_api.md PublishRequest |
| PostgreSQL broker options/defaults, schema init, notify_dsn, partitions | engine.go `PostgresStreamBroker`, `PostgresMapBrokerOutbox`; app/engine.go `createPostgresStreamBroker` |
| SQL functions, defaults 100 / 1 minute, always tracks positions, per-node polling, PgBouncer note | docs/server/engines.md "PostgreSQL broker" sections |
| PG broker does not implement Controller → no cross-node control without a controller | centrifuge node.go `SetBroker` (controller from broker only if it implements Controller), `publishControl` (nil controller → local only); internal/pgstreambroker has no `PublishControl` |
| Controller use_notify default false in code | engine.go `PostgresController.UseNotify` (no default tag); controllers.go passes value through |
| node.name default `hostname_port` | run (`info` → `...local_19000`) |
| client.channel_limit 128, queue_max_size 1048576, connection limits | types.go `Client` |
| 3008 slow on queue overflow | centrifuge writer.go (`DisconnectSlow`) |
| Consumer types, sections, options and defaults (incl. `wait_time_time`) | types.go `Consumer`, `*ConsumerConfig`, `*PublicationDataModeConfig` |
| Consumer name regex, unknown type error | validate.go (`consumerNamePattern`); docs/server/consumers.md |
| Command format, string payload, only state-changing methods, batch unsupported, retry 100/111, ordering per consumer | docs/server/consumers.md "How consumers work", per-consumer ordering notes; internal/api/consuming.go log texts |
| Outbox table DDL and insert | docs/server/consumers.md "PostgreSQL outbox consumer" |
| Env override format | docs/server/consumers.md "Configure via env vars" |
| Consumer metrics | internal metrics (`messages_processed_total`, `errors_total`); docs/server/observability.md |
