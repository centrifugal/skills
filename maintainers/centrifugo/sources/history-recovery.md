# Sources: history-recovery.md

Centrifugo `centrifugo@v6.10.4` (worktree of the tag; binary built from it and run on port 19000 on 2026-12-01). centrifuge lib `github.com/centrifugal/centrifuge@v0.40.2-0.20261130164511-7cc792c292fb` (go.mod of the tag, module cache). centrifuge-js `5.8.0` (worktree of the tag, built with rollup). Docs `centrifugal.dev/docs` at 95891eb1b. "run" = observed with the v6.10.4 binary using raw JSON protocol over WebSocket and the HTTP API.

Re-verified for `centrifugo@v6.10.5` (2026-12-09): `git diff v6.10.4 v6.10.5` changes only `client.rate_limit` (new), `client.allowed_origins` enforcement on HTTP-based transports, the JWKS trailing-slash fix and configdoc doc tags; the centrifuge lib pin is unchanged. Docs at `7aadd0e6c`. Rows marked v6.10.5 were added then; the rest hold unchanged.

| Fact | Source |
|---|---|
| Namespace option names/meanings (history_*, force/allow_recovery, force_recovery_mode, auto_cache_recover, force/allow_positioning, allowed_delta_types, delta_publish, allow_tags_filter) | internal/configtypes/namespace.go `ChannelOptions` tags |
| Defaults: client.history_max_publication_limit 300, client.recovery_max_publication_limit 300, channel.history_meta_ttl 720h, client.channel_position_check_delay 40s, channel_position_max_time_lag unset | internal/configtypes/types.go `Client`, `Channel` default tags |
| history_meta_ttl_initial: no global default (off), raised to 3× position check delay with warning, -1 disables | types.go `Channel.HistoryMetaTTLInitial` doc; internal/config/meta_ttl_initial.go `raise`; validate.go `validateInitialMetaTTL` |
| Validation errors quoted (history size/ttl, recovery, auto_cache_recover, history ttl > meta ttl, unknown delta type) | internal/config/validate.go `validateChannelOptions` |
| allow_recovery not validated against history; result recoverable:true and never recovered | validate.go (only ForceRecovery checked); run (`allowrec:1` reply `{"recoverable":true,"epoch":...,"positioned":true,"was_recovering":true}`) |
| Non-recoverable namespace + recover request → `was_recovering:true`, no `recoverable`, no log | centrifuge client.go `subscribeCmd` (EnableRecovery gate; `res.WasRecovering = req.Recover || ...`); client/subscribe_options.go `applyRequestedPositioningRecovery`; run (`norec:1` → `{"was_recovering":true}`; server log only debug `client subscribed to channel`) |
| History permission enables client-requested recovery/positioning | client/subscribe_options.go `applyRequestedPositioningRecovery` (`historyAllowed()`) |
| Recoverable implies positioned | centrifuge client.go (`res.Positioned = true` when EnablePositioning or EnableRecovery); run |
| Successful recovery reply shape; bad epoch → recovered omitted | run (`rec:1` recover ok; `rec:2` epoch `xyz`) |
| JSON omits false fields | run (replies without `recovered` key) |
| Recovery capped by recovery_max_publication_limit → not recovered | namespace.go doc of `RecoveryMaxPublicationLimit` |
| getState: Centrifugo ≥ 6.8.0, called on first subscribe and recovery failure, reject-unrecovered flag → error 112 | centrifuge-js@5.8.0 src/types.ts `SubscriptionOptions.getState` doc; src/subscription.ts (`subscriptionFlags.rejectUnrecovered`, code 112 handling); centrifuge client.go `subscriptionFlagRejectUnrecovered` |
| `since: {}` → recover request; on non-recoverable ns → wasRecovering true, recovered false | centrifuge-js@5.8.0 src/subscription.ts; run with built 5.8.0 (`norec:x` since {} → `{"wasRecovering":true,"recovered":false,"recoverable":false}`) |
| SubscribedContext fields | centrifuge-js@5.8.0 src/types.ts `SubscribedContext` |
| Positioning loss: client-side sub → unsubscribe 2500 (resubscribe), server-side → disconnect 3010 | centrifuge client.go `isAsyncUnsubscribe` (returns `!serverSide`), `handleInsufficientStateDisconnect`, `unsubscribeInsufficientState`; unsubscribe.go `UnsubscribeCodeInsufficient = 2500` |
| Cache mode, auto_cache_recover since v6.8.3, connect proxy `recover: true` in subs | docs/server/cache_recovery.md; run (`cache:1` plain subscribe returns latest pub with `recovered:true,was_recovering:true`) |
| History API: limit 0/omitted → position only; since other epoch → 112; since older than window → no error, from oldest kept | run (`rec:h` with history_size 10: no limit → `publications:[]`; epoch `bad` → 112; offset 0 → offsets 3,4) |
| Server API history not capped by history_max_publication_limit | internal/api/api.go `History` (WithLimit(cmd.Limit) only) |
| History off → 108 + warn log text | internal/api/api.go `History`; run |
| history_remove API | internal/apiproto api.pb.go `HistoryRemoveRequest` |
| Publish fields skip_history, tags, idempotency_key, delta, version, version_epoch | internal/apiproto/api.pb.go `PublishRequest` |
| Idempotency 5 min, NATS ignores; version needs history | docs/server/server_api.md PublishRequest table; run (same key twice → same `offset:1`) |
| Delta conditions | docs/server/delta_compression.md; validate.go (only fossil) |
| Delta: reply says `delta:true` without history/positioning but frames are full | centrifuge client.go (`res.Delta` set from AllowedDeltaTypes and no tags filter only); run (`dnp`, `dnh` namespaces: reply `delta:true`, pushes full) |
| Delta frames with JSON protocol: first full as JSON string, then `delta:true` | run (`delta:1`) |
| Delta off with tags filter | centrifuge client.go comment "Delta compression isn't used together with tags filters"; run (`delta:2` with `tf` → no `delta` in reply) |
| centrifuge-js throws on delta + tagsFilter; setTagsFilter applies on next subscribe | centrifuge-js@5.8.0 src/subscription.ts `setTagsFilter` |
| Tags filter without allow_tags_filter → 107 + info `tags filter not allowed` | centrifuge client.go; run (`rec:9` with `tf`) |
| Filter operators and node structure | docs/server/publication_filtering.md |
| Tags filter in other SDKs | git tags centrifuge-go v0.13.0, centrifuge-swift 0.11.0, centrifuge-dart v0.21.0, centrifuge-java 0.8.1 (`git grep -il tagsfilter`); docs/transports/client_sdk.md feature matrix |
| Broker support (memory lost on restart, Redis Streams, PG always tracks positions, NATS no history) | docs/server/engines.md; internal/configtypes/engine.go `Broker.Nats` doc ("does not support history, recovery or cache") |
| detect_lost_writes new epoch | docs/server/engines.md `engine.redis.detect_lost_writes` |
