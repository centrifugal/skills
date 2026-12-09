# Sources: pro-access-control.md

Docs at `centrifugal.dev` main `95891eb1b`; PRO/OSS v6.10.4 binaries as in
`pro-overview.md` sources. Option paths cross-checked with the PRO binary's
`configdoc -m` (diffed against OSS `configdoc -m`). Snippets parsed and run
through the PRO binary's `checkconfig` (all exit 0).

Re-verified for PRO v6.10.5 (2026-12-09) against the v6.10.5 release notes, the PRO binary's `configdoc -m` / `checkconfig` and docs at `7aadd0e6c`. Rows marked v6.10.5 were added then; the rest hold unchanged.

| Fact | Source |
|---|---|
| Permission order per op, PRO steps | docs `server/channel_permissions.md` (publish/history/presence models, Capabilities) |
| `caps` fields, `match` values, ops `sub pub prs hst`, union semantics, regex not anchored | docs `pro/capabilities.md`; run: WebSocket with caps exact + regex: `news:a` ok, `news:b` 103, `hist:12` sub + history ok |
| Subscription `allow` claim | docs `pro/capabilities.md`; run: sub token `allow: ["pub","hst"]` → history ok |
| Caps lifetime/refresh rules, `hst`/`prs` removal behaviour | docs `pro/capabilities.md` "Expiration", "Revoking" |
| `channel.patterns`, `pattern`, `102 unknown channel`, rules | docs `pro/channel_patterns.md`; run: `/users/43` ok with CEL, `/users/44` 103, `/nope/1` 102 |
| Same-shape patterns fail `checkconfig` and start (v6.10.5) | run: v6.10.4 start log `/users/:id conflicts with already registered pattern /users/:u`; v6.10.5 `checkconfig` exit 1 with the same message |
| CEL options, variables, evaluated last, not with proxies | docs `pro/cel_expressions.md`; run: `admin:x` with `'admin' in meta.roles` ok, `tiers:x` with labels guard ok |
| Bad CEL fails checkconfig | run: `subscribe_cel: "user =="` → exit 1 |
| `meta_from_claim`, `labels`, `labels_from_claim`, connect proxy `labels`, connection tokens only | docs `pro/client_authentication.md`; run: `client.subscription_token.meta_from_claim` → fatal `…not supported: subscription tokens do not have meta`; labels claim visible in `connections` |
| JWKS providers fields, validation, sub token config | docs `pro/client_authentication.md` "Multiple JWKS Providers" |
| With `jwks.enabled` other keys unused; no provider → warning | run: start with `jwks_public_endpoint` + empty providers → warn `client.token.jwks.enabled is set but no JWKS provider is enabled: all connection and subscription tokens will be rejected, other token verification options are not used when jwks is enabled` |
| Server API JWKS options, bearer precedence, 503, use=sig | docs `pro/server_api_enhancements.md` "JWKS authentication"; `configdoc` `http_api.jwks.*`, `grpc_api.jwks.*` |
| Server tags filter sources, operators, history 103, delta, refresh | docs `pro/server_tags_filter.md` |
| Rate limit layers, commands, default/total/overrides, dry_run, 1s–1h | docs `pro/rate_limiting.md`; run: `interval: 2h` → `bucket interval can't be greater than 1 hour`; `unsubscribe` in `redis_user_command` → validation error |
| `111 too many requests` `temporary: true`; `client_error` → close `3509 too many errors` | run: WebSocket, publish bucket 1/10s, 6 publishes |
| Metric `centrifugo_rate_limit_client_over_limit_count{layer,command,namespace,dry_run}` | docs `pro/rate_limiting.md` "Metrics" |
| No server API rate limit documented | docs `pro/rate_limiting.md` (client commands only) |
| `block_user`/`unblock_user`, `revoke_token`, `invalidate_user_tokens` fields | docs `pro/access_revoke.md`; run: all return `{"result":{}}` |
| Block → `3503 force disconnect` live and on connect | run: uni_http_stream user 45 |
| Revoke/invalidate → `3014 state invalidated` after ~17 s | run: `revoke_token` tok-4 at 07:50:03, disconnect by 07:50:20; `invalidate_user_tokens` user 44 |
| Reconnect with revoked token → `3005 connection expired` | run |
| `channel` arg behaviour | docs `pro/access_revoke.md` InvalidateUserTokensRequest |
| Persistence `storage_type` redis/database, one shard, no `reuse_from_engine` | docs `pro/access_revoke.md` "Persistence configuration"; run: start logs `user block enabled` `storage_type: memory` by default |
| v6.10.5: OSS base `client_command.total` + `action`; OSS config works unchanged | docs `pro/rate_limiting.md` intro at 7aadd0e6c; OSS `configdoc -m -s client` |
| v6.10.5: `action` reject/disconnect, 111/3013, precedence (`client.rate_limit.action`, per-limit, overrides use the top-level action), per-user layers disconnect only the sender, dry run never disconnects, `client_error` no action | docs `pro/rate_limiting.md` "Reject or disconnect"; PRO `configdoc -m -s client` (`…action` on every limit of `client_command`, `user_command`, `redis_user_command`) |
| v6.10.5: metric label `action` | docs `pro/rate_limiting.md` "Metrics"; PRO v6.10.5 release notes |
| v6.10.5: same-shape pattern conflict fails `checkconfig` | run: PRO v6.10.5 `checkconfig` exit 1 `error validating channel patterns: /users/:name conflicts with already registered pattern /users/:id` |
