# Sources: presence.md

Centrifugo `centrifugo@v6.10.4` (worktree, binary run on port 19000, 2026-12-01). centrifuge lib `v0.40.2-0.20261130164511-7cc792c292fb`. centrifuge-js `5.8.0`. Docs at 95891eb1b. "run" = observed with raw JSON protocol and HTTP API.

Re-verified for `centrifugo@v6.10.5` (2026-12-09): `git diff v6.10.4 v6.10.5` changes only `client.rate_limit` (new), `client.allowed_origins` enforcement on HTTP-based transports, the JWKS trailing-slash fix and configdoc doc tags; the centrifuge lib pin is unchanged. Docs at `7aadd0e6c`. Rows marked v6.10.5 were added then; the rest hold unchanged.

| Fact | Source |
|---|---|
| Options `presence`, `join_leave`, `force_push_join_leave`, `allow_presence_for_*` | internal/configtypes/namespace.go |
| Permission logic incl. anonymous flag | internal/client/handler.go `hasAccessToPresence` |
| Presence off checked before permission → 108 | handler.go `OnPresence`; run (`jl:9`, `rec:1` → 108) |
| Server API presence/presence_stats response shapes (`presence`, `conn_info`, `num_clients`, `num_users`) | run (`pres:9` with token `info`); internal/apiproto api.pb.go `ClientInfo` |
| Server API warn log text | internal/api/api.go; run |
| `info`/`b64info` claims | internal/jwtverify/token_verifier_jwt.go `ConnectTokenClaims`, `SubscribeTokenClaims` |
| chan_info from subscribe proxy result `info` | docs/server/presence.md "Connection and channel custom info" |
| SDK `sub.presence()`, `sub.presenceStats()`, `client.presence(ch)`, results `clients`, `numClients`, `numUsers`, `connInfo`/`chanInfo` | centrifuge-js@5.8.0 src/subscription.ts, src/centrifuge.ts, src/types.ts `PresenceResult`, `PresenceStatsResult`, `ClientInfo` |
| `joinLeave` option, `join`/`leave` events on subscription and client (server-side subs) | centrifuge-js@5.8.0 src/types.ts `SubscriptionOptions`, `SubscriptionEvents`, `ClientEvents` |
| join_leave works without presence | run (namespace `jl` with join_leave only → join/leave pushes) |
| Client-requested join/leave needs presence permission; silently none otherwise | client/subscribe_options.go `applyRequestedJoinLeave`; run (`jl2` without presence permission → no pushes) |
| Subscriber receives its own join | run (`pres:1`, `jl:1`) |
| At most once | docs/server/presence.md "Implementation notes" |
| presence_update_interval 27s; presence_ttl 60s; presence_user_mapping; presence_hash_field_ttl Redis 7.4 | types.go `Client.PresenceUpdateInterval`; engine.go `RedisPresenceManagerCommon`; docs/server/engines.md |
| NATS: no join/leave for wildcards / raw mode | docs/server/engines.md "Nats broker" |
| map_clients/map_users experimental since v6.8.0 | docs/server/map_subscriptions.md |
