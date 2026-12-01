Centrifugo PRO only. Push notification API: device token storage, topics,
and sending through FCM, APNs, HMS and Web Push (VAPID).

Contents: Model · Configuration · Device registration flow · Device and topic
methods · send_push_notification · Templating, localization, time and rate
limits · Client side · Traps

OSS alternative: call FCM/APNs/Web Push from your backend and keep device
tokens in your database. Centrifugo OSS has no push API.

## Model

- Devices (provider token + platform + optional user, timezone, locale,
  topics, meta) are stored in PostgreSQL (`database` section).
- Sends are queued (Redis Streams by default, or PostgreSQL) and sent by
  Centrifugo workers. `send_push_notification` returns once queued.
- Topics are Centrifugo's own (permission-checked by your backend), for all
  providers, including APNs and Web Push.
- Notifications are written in each provider's native format
  (`fcm.message`, `apns.payload`, …), passed through as is.
- Without `database` only raw tokens, FCM/HMS topics and conditions can be
  sent; device and topic methods return `108 not available`.

## Configuration

```json
{
  "database": {"enabled": true, "postgresql": {"dsn": "postgresql://postgres:pass@127.0.0.1:5432/postgres"}},
  "push_notifications": {
    "enabled": true,
    "enabled_providers": ["fcm", "apns", "webpush"],
    "queue": {"redis": {"address": "localhost:6379"}},
    "fcm": {"credentials_file": "/path/to/service-account.json"},
    "apns": {"endpoint": "production", "bundle_id": "com.example.app", "auth_type": "token",
             "token_key_file": "/path/to/AuthKey.p8", "token_key_id": "ABCDE12345", "token_team_id": "TEAM123456"},
    "webpush": {"vapid_public_key": "<base64url>", "vapid_private_key": "<base64url>",
                "subject": "mailto:ops@example.com"}
  }
}
```

| Option | Notes |
|---|---|
| `enabled_providers` | `fcm`, `hms`, `apns`, `webpush` |
| `queue` | Redis (default; `reuse_from_engine` allowed) or `"type": "postgresql"` |
| `apns` | `endpoint` `development` (default) / `production`; `bundle_id`; `auth_type` `token` (`token_key_file`, `token_key_id`, `token_team_id`) or `cert` (`cert_p12_file`, `cert_p12_password`) |
| `dry_run` | log instead of sending (development) |

Other options (HMS, batch sizes, queue concurrency, replicas, device
expiry): `centrifugo configdoc -m -s push_notifications`. VAPID keys: `npx
web-push generate-vapid-keys`.

## Device registration flow

`device_register` needs the API key, so your backend calls it:

1. App gets a push token from the provider SDK (or a `PushSubscription` in
   the browser) and sends it, plus the device `id` saved earlier if any, to
   your backend.
2. Backend calls `device_register`: no `id` → new device; with `id` → that
   device is updated.
3. Backend returns `id`; the app stores it (not in backed-up storage: iOS
   Keychain `…ThisDeviceOnly`, Android `getNoBackupFilesDir()`).
4. Repeat on every app start and on token change, always with the saved `id`.
5. Logout: `device_remove`, or re-register with empty `user`.

Rejected `id` (`107` or `113`): drop it and register without `id`. On
transient errors keep it and retry.

```bash
curl -H "X-API-Key: $KEY" -d '{
  "id": "<saved id or omit>",
  "provider": "fcm", "platform": "android", "token": "<fcm token>",
  "user": "42", "timezone": "Europe/Nicosia", "locale": "en-US"
}' http://localhost:8000/api/device_register
# {"result": {"id": "<device id>"}}
```

`device_register` writes the whole device: omitted `user`, `timezone`,
`locale`, `topics`, `meta` are cleared, and topics are rebuilt as `topics` ∪
the user's topics.

## Device and topic methods

| Method | Request | Notes |
|---|---|---|
| `device_register` | `id`, `provider`*, `token`*, `platform`* (`ios`/`android`/`web`), `user`, `timezone` (IANA), `locale` (`ll-CC`), `topics`, `meta` (string map) | result `id` |
| `device_update` | `ids` or `users`; `user_update`, `timezone_update`, `locale_update`, `meta_update`, `topics_update` (`op` `add`/`remove`/`set`, `topics`) | partial update; `user_update` does not resync user topics |
| `device_remove` | `ids` or `users` | |
| `device_topic_update` | `device_id`, `op`, `topics`, `user` (ownership guard) | topics of one device |
| `device_list`, `device_topic_list`, `user_topic_list` | `filter`, `cursor`, `limit`, `include_*` flags | paginated listings (`items`, `next_cursor`) |
| `user_topic_update` | `user` (`""` = every user, applied at next register), `op`, `topics` | applied to the user's devices at once |

Prefer user topics (`user_topic_update`): every device registered for the
user gets them. A topic send uses the device topic list.

## send_push_notification

```bash
curl -H "X-API-Key: $KEY" -d '{
  "uid": "8b9d7c3e-…",
  "recipient": {"filter": {"topics": ["news"]}},
  "notification": {
    "expire_at": 1798000000,
    "fcm": {"message": {"notification": {"title": "Hello", "body": "How are you?"}}},
    "apns": {"payload": {"aps": {"alert": {"title": "Hello", "body": "How are you?"}}}},
    "webpush": {"payload": {"title": "Hello", "body": "How are you?"}}
  }
}' http://localhost:8000/api/send_push_notification
# {"result": {"uid": "8b9d7c3e-…"}}
```

| Field | Meaning |
|---|---|
| `recipient` | exactly one of: `filter` (device filter: `ids`, `providers`, `platforms`, `users`, `topics`), `fcm_tokens`, `fcm_topic`, `fcm_condition`, `hms_tokens`, `hms_topic`, `hms_condition`, `apns_tokens`, `webpush_tokens` (each a `PushSubscription` JSON string) |
| `notification` | `expire_at` (Unix s; without it attempts stop 24 h after queueing), `fcm.message`, `hms.message`, `apns.headers` + `apns.payload`, `webpush.headers` (`TTL`, `Urgency`, `Topic`) + `webpush.payload` |
| `uid` | your unique ID (UUID v4); used by `cancel_push` |
| `send_at` | Unix s in the future: delayed send |
| `limit_strategy` | `rate_limit`, `time_limit` (below); needs `notification.expire_at` |
| `analytics_uid` | ID for delivery analytics (defaults to `uid`) |
| `use_templating`, `use_meta`, `localizations` | templating (below) |

- Each device gets the notification of its provider.
- Do not set `token`/`topic`/`condition` inside FCM or HMS messages.
- APNs `apns-push-type` defaults to `alert`.
- `cancel_push` with `uid` cancels a `send_at` push until it starts.

## Templating, localization, time and rate limits

Only with `recipient.filter` (devices from storage); with raw tokens, topics
or conditions `limit_strategy` → `107 bad request`.

- Templating: `"use_templating": true`; `{{.device.id}}`, `{{.device.user}}`,
  `{{.device.meta.<key>}}` (with `"use_meta": true`).
- Localization: `"localizations": {"fr": {"translations": {"greeting":
  "Bonjour"}}}` and `{{default [[Hello]] .l10n.greeting}}` in the payload;
  the device `locale` picks the language.
- `limit_strategy.time_limit` (`send_after_time`, `send_before_time` in the
  device timezone) and `limit_strategy.rate_limit` (per device or user;
  needs `distributed_rate_limit.enabled` with Redis). Both need
  `notification.expire_at`.

Dead tokens (FCM `UNREGISTERED`, APNs `410`, Web Push `404`/`410`) are
removed automatically. Metric to alert on:
`centrifugo_push_deferred_batch_count` (grows during provider outages).

## Client side

The app obtains the token; Centrifugo client SDKs are not involved.

| Platform | Token from | `provider` / `platform` |
|---|---|---|
| Android | Firebase Messaging SDK token (or HMS Push Kit) | `fcm` / `android` (or `hms`) |
| iOS | Firebase Messaging SDK token, or the APNs device token | `fcm` / `ios`, or `apns` / `ios` |
| Browser via Firebase | Firebase JS SDK `getToken` | `fcm` / `web` |
| Browser, native | `pushManager.subscribe`, serialized to a JSON string | `webpush` / `web` |

Web Push: the browser's `pushManager.subscribe({userVisibleOnly: true,
applicationServerKey: <vapid_public_key as Uint8Array>})` result, serialized
with `JSON.stringify(sub)`, is the `token` your backend passes to
`device_register` (`provider: "webpush"`, `platform: "web"`). The service
worker's `push` event gets `notification.webpush.payload` as
`event.data.json()`. iOS Safari supports Web Push only for Home Screen web
apps (16.4+).

## Traps

- Wrong: calling `device_register` from the app with the API key. Right:
  the backend calls it.
- Wrong: registering without the saved `id` after a token change. Right:
  pass `id`, or a duplicate device is created.
- Wrong: `device_register` with only the changed field. Right: send the full
  state; omitted fields are cleared.
- Wrong: `webpush` `token` as a nested object. Right: the whole
  `PushSubscription` serialized to one JSON string.
- Wrong: `device_update.user_update` to switch the logged-in user. Right:
  re-register with the new `user`.
- Wrong: no `expire_at`. Right: set it, or stale pushes go out up to 24 h
  later.
- Wrong: `limit_strategy` or templating with raw tokens. Right: only with
  `recipient.filter`.
