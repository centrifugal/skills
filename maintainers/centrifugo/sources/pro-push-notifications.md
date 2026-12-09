# Sources: pro-push-notifications.md

Docs at `centrifugal.dev` main `95891eb1b` (`pro/push_notifications.md`);
PRO v6.10.4 binary as in `pro-overview.md` sources. Runtime: PRO with
`webpush` provider, `dry_run`, Redis queue, no `database`.

Re-verified for PRO v6.10.5 (2026-12-09) against the v6.10.5 release notes, the PRO binary's `configdoc -m` / `checkconfig` and docs at `7aadd0e6c`. Rows marked v6.10.5 were added then; the rest hold unchanged.

| Fact | Source |
|---|---|
| Providers `fcm hms apns webpush`, PostgreSQL storage, Redis/PostgreSQL queue | docs "Configuration", "Configuration reference"; `configdoc` `push_notifications.*` |
| Without `database`: device API off, filter sends refused | run: log `storage for push notification devices not configured, device API is disabled`; `device_register` → `108`; `recipient.filter` → `108` |
| Raw token send works without database, result `uid` | run: `webpush_tokens` send → `{"result":{"uid":…}}`, dry-run log `sending to tokens` |
| `limit_strategy` with raw tokens → `107` | run; docs "Push rate limits" tip |
| `update_push_status` without analytics → `108` | run |
| `Authorization: apikey <KEY>` accepted | run: `device_register` with that header → 108 (not 401) |
| Option defaults (`consumer_concurrency` 64/16, `max_stream_length`, batch sizes, APNs endpoint) | docs "Configuration reference" |
| `fcm.tokens_batch_size` > 500 refused | run: checkconfig `must not exceed 500` |
| Registration flow, full-state `device_register`, `107`/`113` on stored id, backup advice | docs "Device lifecycle and best practices" |
| Method fields (device_*, user_topic_*, send, cancel, update_push_status) | docs "API description" |
| Templating, `[[…]]` literals, localizations, time/rate limits, `distributed_rate_limit.enabled` | docs "Templating", "Localizations", "PushLimitStrategy"; `configdoc` `distributed_rate_limit.*` |
| Metrics names | docs "Exposed metrics" |
| Dead-token cleanup codes | docs "Device lifecycle" item 5 |
| Web Push subscription as JSON string `token`; endpoint rules; iOS Home Screen 16.4+ | docs "Web Push (VAPID)" |
| VAPID key generation `npx web-push generate-vapid-keys` | docs "Web Push (VAPID)" |
| Browser snippet (`serviceWorker.register`, `pushManager.subscribe`, `push` event) | standard Push API; payload delivery per docs `WebPushPushNotification.payload` (`event.data.json()`) |
