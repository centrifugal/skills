# Sources: pro-performance.md

Docs at `centrifugal.dev` main `95891eb1b`; PRO v6.10.4 `configdoc -m` and
`checkconfig` (snippets exit 0).

Re-verified for PRO v6.10.5 (2026-12-09) against the v6.10.5 release notes, the PRO binary's `configdoc -m` / `checkconfig` and docs at `7aadd0e6c`. Rows marked v6.10.5 were added then; the rest hold unchanged.

| Fact | Source |
|---|---|
| Built-in JSON/Protobuf speedups | docs `pro/performance.md` |
| Publication grouping, 250 µs, `publication_grouping_disabled`, `publication_grouping_max_delay`, order notes | docs `pro/server_api_enhancements.md` "Grouped publications"; `pro/performance.md` "Faster publishing" |
| `client.write_delay`, `max_messages_in_frame` (16, -1), `write_with_timer`, `queue_shrink_delay`, `reply_without_queue` | docs `pro/client_msg_batching.md`; `configdoc` (max_messages_in_frame "Default is 16") ; run: `write_with_timer` alone → `client.write_delay must be set when client.write_with_timer is enabled` |
| `batch_periodic_events`, `process_commands_off_read_loop`, `compression_prepared_message_cache_size` | docs `pro/performance.md` |
| `batch_max_size`, `batch_max_delay`, `batch_flush_latest`; not with `allowed_delta_types` | docs `pro/client_msg_batching.md`; run: checkconfig `batch_flush_latest can not be used together with allowed_delta_types` |
| `keep_latest_publication`, `allow_channel_compaction` (beta, centrifuge-js ≥ 5.5.0), `client_publish_debounce_interval` | docs `pro/bandwidth_optimizations.md` |
| `singleflight.enabled`, `shared_position_sync`, `gap_repair` | docs `pro/scalability.md` |
| Redis replica, sharded PUB/SUB, precomputed tags sizes, node-grouped | docs `pro/scalability.md`; run: partitions 100 with precomputed tags → fatal listing `[16 32 64 128 256 512 1024 2048 4096]`; `configdoc` PRO-only paths `engine.redis.subscribe_on_replica`, `presence_read_from_replica`, `sharded_pub_sub_partitions`, `group_sharded_pub_sub_by_node`, `use_precomputed_partition_tags` |
| Controller redis/nats | docs `pro/scalability.md` "Setting custom Controller"; `configdoc` `controller.redis`, `controller.nats` |
| `brokers`, `presence_managers`, `broker_name`, `presence_manager_name` | docs `pro/scalability.md`, `pro/namespace_engines.md` |
| Map cache options/defaults, full-state channel, replicas, broker fan-out, Redis Cluster, `map_brokers` | docs `pro/map_subscriptions.md`; `configdoc` `map_broker.cache.*`, `channel.namespaces[].map.full_state_*`, `map_brokers[]` |
| Shared poll `keep_latest_data`, `backpressure_max_interval`, notifications | docs `pro/shared_poll.md`; `configdoc` `channel.namespaces[].shared_poll.*`, `shared_poll.notification.*` (PRO-only vs OSS) |
| Skipped: shared poll relay (docs: in progress), dictionary compression (`draft: true`) | docs |

## Review fixes 2026-12-01

| Fact | Source |
|---|---|
| Internals removed; `write_with_timer` reduces memory | docs/pro/client_msg_batching.md L49-53 |
| `broker_fanout` reduces per-node outbox polling | docs/pro/map_subscriptions.md L204-216 |
