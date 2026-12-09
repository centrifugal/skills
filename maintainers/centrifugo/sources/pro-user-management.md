# Sources: pro-user-management.md

Docs at `centrifugal.dev` main `95891eb1b`; PRO v6.10.4 binary as in
`pro-overview.md` sources.

Re-verified for PRO v6.10.5 (2026-12-09) against the v6.10.5 release notes, the PRO binary's `configdoc -m` / `checkconfig` and docs at `7aadd0e6c`. Rows marked v6.10.5 were added then; the rest hold unchanged.

| Fact | Source |
|---|---|
| `connections` request fields, `{}` rejected | docs `pro/connections.md`; run: `{}` → `107 bad request`; `user`, `expression` (`user == "44"`), `label_filter` all worked |
| ConnectionInfo fields incl. `connected_at_ms`, `ping_pong_latency_ms` -1, `labels`, `state.connection_token.{uid,issued_at}`, `meta` | docs `pro/connections.md`; run: response for jti/meta/labels token |
| `label_filter`, `all_users`, target table, older nodes during upgrade | docs `pro/server_api_enhancements.md` "Targeted ops by client labels"; run: `disconnect` all_users + `tier=pro` disconnected only the pro connection with code 4000 |
| Numeric-only `gt…lte` for labels | docs `pro/server_api_enhancements.md` |
| User status config, defaults (`expire_interval` 720h), `disable_for_client` | docs `pro/user_status.md`; `configdoc` `user_status.*` |
| `update_user_status`, `get_user_status`, `delete_user_status` shapes | run: statuses `[{"user","active","online"}]`, after delete only `user` |
| Client RPC `update_user_status` with `{}` | docs `pro/user_status.md` |
| Blocking/revocation summary | see `pro-access-control.md` sources |
| Channel state proxy config, payload, retries, GRPC | docs `pro/event_hooks.md`, `pro/channel_events.md`; run: Redis engine, received `{"events":[{"time_ms":…,"channel":"chat:room1","type":"occupied","version":…}]}` and `vacated` |
| `channel_state` options and defaults (`5s`, `100000`, `128`, `detect_lost_writes` false) | docs `pro/channel_events.md`; `configdoc` `engine.redis.channel_state.*` |
| `version` ordering rule, idempotency | docs `pro/channel_events.md` |
| Memory engine: starts, warning, no events | run: warn `channel state proxy is enabled but presence manager in use is not Redis…` |
| `centrifugo_channel_state_events_queue_dropped_checks_total` | docs `pro/observability_enhancements.md` |
| Cache empty proxy config, request, `populated`, 3004, `cache_empty_proxy_name` | docs `pro/channel_cache_empty.md`, `pro/event_hooks.md`; run: received `{"channel":"cache:x"}` on cache-mode subscribe |
| Labels in proxy requests | docs `pro/client_authentication.md` "Outgoing proxy requests always carry labels" |

## Review fixes 2026-12-01

| Fact | Source |
|---|---|
| Blocking/revocation table moved here (single copy); revocation applies on a periodic check; `expire_at` ≈ JWT lifetime recommended | docs/pro/access_revoke.md L7-137 |
| Connections listing slows with connections per node; prefer `user` | docs/pro/connections.md L188 |
