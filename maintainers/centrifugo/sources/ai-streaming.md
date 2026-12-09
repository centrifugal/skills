# Sources: ai-streaming.md

Centrifugo source: `centrifugo@v6.10.4` (worktree of the tag). centrifuge-js: `centrifuge-js@5.8.0`. jscent: `jscent@1.0.0`. Docs: `centrifugal.dev/docs` at 95891eb1b.

Re-verified for `centrifugo@v6.10.5` (2026-12-09): `git diff v6.10.4 v6.10.5` changes only `client.rate_limit` (new), `client.allowed_origins` enforcement on HTTP-based transports, the JWKS trailing-slash fix and configdoc doc tags; the centrifuge lib pin is unchanged. Docs at `7aadd0e6c`. Rows marked v6.10.5 were added then; the rest hold unchanged.

| Fact | Source |
|---|---|
| Namespace options `history_size`, `history_ttl`, `history_meta_ttl`, `force_recovery`, `recovery_max_publication_limit`, `allow_user_limited_channels`, `presence`, `allowed_delta_types`, `delta_publish`, `subscription_type` | centrifugo@v6.10.4:internal/configtypes/namespace.go (`ChannelOptions` json tags) |
| Namespace `recovery_max_publication_limit` falls back to `client.recovery_max_publication_limit` when zero | centrifugo@v6.10.4:internal/configtypes/namespace.go comment on `RecoveryMaxPublicationLimit`; types.go `client.recovery_max_publication_limit` |
| Per-namespace limit since v6.10.3; default 300; `recovered: false` when more missed | docs/getting-started/ai-apps.md "Configuring a channel for a stream" |
| `history_meta_ttl` default 30 days (`720h`), must exceed `history_ttl`, metadata per channel stream | docs/server/channels.md#history_meta_ttl |
| User-limited channel `ns:name#<user>`, needs `allow_user_limited_channels` | docs/server/channels.md "user channel boundary (#)" ; verified by run (`ai:<uuid>#42`) |
| `rpc.proxy.endpoint`, `rpc.proxy.timeout`, `rpc.without_namespace.proxy_enabled` | centrifugo@v6.10.4:internal/configtypes/types.go `RPC`, `Proxy`; rpc_namespace.go `ProxyEnabled`; `centrifugo checkconfig` OK |
| WebSocket endpoint `/connection/websocket` | verified by run |
| Chunk every ~50 ms / ~20 publications/s; publish sequentially; per-response channel; store final response | docs/getting-started/ai-apps.md; static/llms.txt "publish chunks in order, one call after another" |
| Checkpoints + `getState`; read position before data; history `limit` 0 returns position | docs/getting-started/ai-apps.md "Loading a conversation"; centrifuge-js@5.8.0:src/types.ts `SubscriptionOptions.getState` doc comment ("Requires Centrifugo >= 6.8.0", called on first subscribe and on code 112) |
| Cancel from any device via publishing a cancel event the generator watches | docs/getting-started/ai-apps.md "Stopping generation from every device"; `github.com/centrifugal/examples@8b483d9`:v6/ai-sdk-chat/src/server.ts `CancelListener` |
| centrifuge-js: `new Centrifuge(url, { getToken })`, `connect`, `disconnect`, `newSubscription(channel, { since })`, `removeSubscription`, `rpc(method, data)`, `newMapSubscription` | centrifuge-js@5.8.0:src/centrifuge.ts; src/types.ts `SubscriptionOptions.since`, `getToken` |
| `since` sets recover flag (subscribes with recovery from that position) | centrifuge-js@5.8.0:src/subscription.ts `_setOptions` |
| `subscribed` ctx `wasRecovering`, `recovered`; publication ctx `data`, `offset` | centrifuge-js@5.8.0:src/types.ts `SubscribedContext`, `PublicationContext` |
| Client `delta: 'fossil'`; server `allowed_delta_types: ["fossil"]`, `delta_publish`; publish `delta` field | docs/server/delta_compression.md; centrifuge-js@5.8.0:src/types.ts `delta?: 'fossil'`; jscent@1.0.0:src/generated/api.ts `PublishRequest.delta` |
| Delta vs chunks trade-off (chunks default) | docs/getting-started/ai-apps.md last paragraph of "Configuring a channel" |
| Map subscriptions OSS, experimental, since v6.8.0, client side only centrifuge-js | docs/server/map_subscriptions.md caution block; centrifugo@v6.10.4 namespace.go `SubscriptionType` |
| jscent `Client({ apiEndpoint, apiKey })`, `publish({ channel, data, idempotencyKey })` returns `position`, `presenceStats` → `numUsers` | jscent@1.0.0:README.md "Example", "Pages and positions"; src/generated/api.ts `PresenceStatsResult` |
| jscent `retryable`, `exponentialBackoff`, `wait` exported from `jscent` | jscent@1.0.0:src/index.ts; src/retry.ts; src/errors.ts |
| Retry with the same idempotency key; NATS broker ignores keys | jscent@1.0.0:README.md "Retries" |
| jscent `autoBatch: { maxInFlight }` | jscent@1.0.0:src/client.ts `ClientOptions.autoBatch`, `AutoBatch.maxInFlight` |
| `jscent/token`: `Key.hmac`, `connection(key, { user, expiresAt })` (async) | jscent@1.0.0:src/token.ts; README "Tokens" |
| `jscent/proxy`: `RPCHandler`, `ProxyError(code, message)`, `.node` adapter; RPC request `method`, `data`, `user`; result `{ data }` | jscent@1.0.0:src/proxy/index.ts; src/generated/proxy.ts `RPCRequest`, `RPCResult`; README "HTTP handlers" |
| npm package `jscent` 1.0.0, `centrifuge` 5.8.0 | `npm view jscent version`, `npm view centrifuge@5.8.0 version` |
| No AI SDK transport package; `v6/ai-sdk-chat` example (useChat, ChatTransport, run-start/chunks/run-end/cancel, checkpoints, getState) | `github.com/centrifugal/examples@8b483d9`:v6/ai-sdk-chat/README.md; docs/getting-started/ai-apps.md "Examples" |
| Example run: reconnect mid-stream recovers full text; late join with `since` of `start` publication replays all; RPC cancel ends with `cancelled`; foreign run refused 403 | Run 2026-12-01: Centrifugo built from v6.10.4, jscent 1.0.0 packed from tag, centrifuge@5.8.0, Node 25 |
