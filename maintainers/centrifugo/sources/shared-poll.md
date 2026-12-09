# Sources: shared-poll.md

Shared poll is in OSS v6.10.4 (namespace `subscription_type: "shared_poll"`). Centrifugo `centrifugo@v6.10.4` worktree; centrifuge lib `v0.40.2-0.20261130164511-7cc792c292fb`; centrifuge-js `5.8.0`; docs at 95891eb1b. Not run end to end (no backend written); facts from source and docs.

Re-verified for `centrifugo@v6.10.5` (2026-12-09): `git diff v6.10.4 v6.10.5` changes only `client.rate_limit` (new), `client.allowed_origins` enforcement on HTTP-based transports, the JWKS trailing-slash fix and configdoc doc tags; the centrifuge lib pin is unchanged. Docs at `7aadd0e6c`. Rows marked v6.10.5 were added then; the rest hold unchanged.

| Fact | Source |
|---|---|
| Experimental since v6.8.0, only centrifuge-js | docs/server/shared_poll.md caution |
| Top-level `shared_poll` options | internal/configtypes/types.go `SharedPoll` |
| hmac_secret_key required; proxy name lookup; mode values; publish_enabled needs versioned | internal/config/validate.go (quoted errors) |
| Namespace options | internal/configtypes/namespace.go `SharedPollConfig` |
| Defaults: refresh_interval 10s, batch 1000, max keys 5000, concurrency 64 | centrifuge shared_poll.go (`interval = 10 * time.Second`, `batchSize = 1000`, `concurrencyLimit = 64`); keyed.go `defaultMaxTrackedPerConnection = 5000` |
| channel_shutdown_delay 1s, track_expired_extra_delay 25s | docs/server/shared_poll.md namespace options table |
| Signature format and HMAC payload, NUL separators, key order, 5 s grace | internal/client/track_signature.go `verify`, `gracePeriodSeconds = 5`; docs "Authorization with HMAC signatures" |
| Signature log lines | internal/client/handler.go (`invalid track signature`, `track signature expired`) |
| Refresh proxy request/response fields, epoch, prev_data, removed | internal/proxyproto/proxy.proto `SharedPollRefreshRequest`, `SharedPollRefreshItem`, `SharedPollRefreshResult`, `SharedPollRefreshResultItem` |
| Error skips the cycle; warn `shared poll refresh error`; error `error proxying shared poll refresh` | docs "Error response"; centrifuge shared_poll.go log; internal/proxy/shared_poll_refresh_handler.go |
| Default proxy `channel.proxy.shared_poll_refresh` | validate.go; docs "Proxy configuration" |
| shared_poll_publish fields, version ≥ 1, stale dropped, 108 without publish_enabled | docs "Direct publish"; internal/api/api.go warn `shared_poll publish_enabled is not enabled for channel in Centrifugo configuration` |
| SDK `newSharedPollSubscription`, options `getSignature`, `delta`; `track`, `untrack`, `trackedKeys`; `update` event fields; `UnauthorizedError` export | centrifuge-js@5.8.0 src/centrifuge.ts, src/subscription.ts, src/types.ts `SharedPollSubscriptionOptions`, `SharedPollUpdateContext`, src/index.ts |
| Revocation by returning fewer keys; reconnect replay | docs "Key revocation", "Reconnect resilience"; types.ts `SharedPollSignatureResult` doc |
