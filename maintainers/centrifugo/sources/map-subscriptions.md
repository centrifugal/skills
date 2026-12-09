# Sources: map-subscriptions.md

Centrifugo `centrifugo@v6.10.4` (worktree, binary run on port 19000, 2026-12-01). centrifuge lib `v0.40.2-0.20261130164511-7cc792c292fb`. centrifuge-js `5.8.0` (worktree of the tag, built with rollup, used against the binary). Docs at 95891eb1b.

Re-verified for `centrifugo@v6.10.5` (2026-12-09): `git diff v6.10.4 v6.10.5` changes only `client.rate_limit` (new), `client.allowed_origins` enforcement on HTTP-based transports, the JWKS trailing-slash fix and configdoc doc tags; the centrifuge lib pin is unchanged. Docs at `7aadd0e6c`. Rows marked v6.10.5 were added then; the rest hold unchanged.

| Fact | Source |
|---|---|
| Experimental since v6.8.0; only centrifuge-js | docs/server/map_subscriptions.md caution block |
| `subscription_type` values | internal/config/validate.go (`stream`, `map`, `map_clients`, `map_users`, `shared_poll`) |
| Wrong SDK method → 103 + info `subscription type not allowed for namespace` | internal/client/handler.go OnSubscribe; run (stream subscribe on `mp:` → centrifuge-js `unsubscribed` code 103) |
| Mode rules (key_ttl required/forbidden, presence types not persistent, stream options zero in ephemeral, meta_ttl ≥ stream_ttl, remove_client_on_unsubscribe only map types, client_key values and proxy conflict, presence prefix target type) | validate.go `validateChannelOptions`, `validatePresenceChannelPrefix` |
| stream_size 100, stream_ttl 1m auto-derived | centrifuge map_broker.go (option resolution) |
| Page sizes 100/100/1000 | centrifuge client_map.go `defaultMapPageSize`, `defaultMapMinPageSize`, `defaultMapMaxPageSize` |
| subscribe_catch_up_timeout 5s | docs/server/map_subscriptions.md "Pagination and catch-up tuning" |
| map_users removal by TTL only | validate.go comment; docs |
| Map broker types memory/redis/postgres | internal/app/engine.go `configureMapBroker`; validate.go `knownMapBrokers` |
| Redis map broker options and defaults | internal/configtypes/engine.go `RedisMapBrokerCommon` |
| Redis Cluster fails in OSS | centrifuge map_broker_redis.go (`redis cluster requires sharded PUB/SUB (set NumShardedPubSubPartitions > 0)`) |
| noeviction advice; HSCAN page sizes | docs/server/map_subscriptions.md |
| PostgreSQL map broker options/defaults | engine.go `PostgresMapBroker`; docs (PG 16, functions `cf_map_publish`, `_strict`, `cf_map_remove`) |
| v6.10.4 schema change | docs/server/map_subscriptions.md caution "Schema change in v6.10.4" |
| Server API methods and fields (incl. key_mode, version_epoch; stream_data/score unused) | internal/apiproto/api.pb.go `MapPublishRequest`, `MapReadStateRequest`, `MapReadStreamRequest`, `MapRemoveRequest`; docs for result fields; run (`map_publish`, `map_read_state`, `map_stats`) |
| Non-map namespace → 107 + warn log; publish on map ns → 107 | internal/api/api.go; run |
| SDK methods newMapSubscription/newMapClientsSubscription/newMapUsersSubscription, mapPublish, mapRemove, getMapSubscription, removeMapSubscription | centrifuge-js@5.8.0 src/centrifuge.ts |
| MapSubscriptionOptions (`pageSize`, `unrecoverableStrategy`, `delta`, `tagsFilter`, token/getToken/data) | centrifuge-js@5.8.0 src/types.ts `MapSubscriptionOptions` |
| Events `sync` (entries), `update` (key, data, removed); sub.publish(key,data), sub.remove(key) | src/types.ts `MapSubscriptionEvents`, `MapSyncContext`, `MapUpdateContext`; src/subscription.ts; run (sync/update/client publish/remove observed) |
| Permissions `map.allow_publish_*`, `map.allow_remove_*`, proxies | namespace.go `MapConfig`; handler.go OnMapPublish/OnMapRemove log lines |
| client_key user_id anonymous → 103 | handler.go (`map publish rejected: client_key=user_id but client is anonymous`) |
| Publish proxy result fields | docs/server/map_subscriptions.md "MapPublishResult" |
