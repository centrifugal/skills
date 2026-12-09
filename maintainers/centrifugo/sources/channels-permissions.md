# Sources: channels-permissions.md

Centrifugo source: `centrifugo@v6.10.4` (worktree of the tag; binary built from it, runs on ports 18000+ on 2026-12-01). centrifuge lib: `github.com/centrifugal/centrifuge@v0.40.2-0.20261130164511-7cc792c292fb` (go.mod of the tag). Docs: `centrifugal.dev/docs` at 95891eb1b. "run" = observed with the v6.10.4 binary.

Re-verified for `centrifugo@v6.10.5` (2026-12-09): `git diff v6.10.4 v6.10.5` changes only `client.rate_limit` (new), `client.allowed_origins` enforcement on HTTP-based transports, the JWKS trailing-slash fix and configdoc doc tags; the centrifuge lib pin is unchanged. Docs at `7aadd0e6c`. Rows marked v6.10.5 were added then; the rest hold unchanged.

| Fact | Source |
|---|---|
| Namespace lookup (strip private prefix, cut at first boundary; no boundary → without_namespace; unknown → 102) | internal/config/container.go `namespaceName`, `channelOptions`; run (`unknownns:1` → 102) |
| ASCII check skipped when `channel_regex` set; regex matches rest after namespace | container.go `ValidChannelName`; run (`priv:é` → 107) |
| Invalid name → 107 | internal/client/handler.go `validateChannelName` (ErrorBadRequest) |
| max_length 255 | configdoc; centrifuge node.go default |
| Special chars and defaults | configdoc `channel.*`; docs/server/channels.md "Channel name rules" (`/`, `*`, `&` reserved) |
| Namespace name regexp with dot | internal/config/validate.go `namePattern`; run (`a.b` OK, `c` rejected) |
| Option list and meanings | internal/configtypes/namespace.go doc tags; configdoc |
| Anonymous flags require `_client`/`_subscriber` flag | handler.go OnSubscribe/OnPublish/hasAccessToHistory/hasAccessToPresence; run (`allow_subscribe_for_anonymous` only → 103) |
| history_max/recovery_max_publication_limit since v6.10.3 | misc/release/notes.md; docs/server/channels.md |
| auto_cache_recover requirement | validate.go; client/subscribe_options.go |
| force_positioning loss → 3010 | centrifuge disconnect.go `DisconnectInsufficientState`; namespace.go doc tag |
| presence off → 108; history off → 108 | handler.go OnPresence/OnHistory |
| publication_data_format semantics, global inheritance, 107 | internal/config/format.go; container.go `buildNamespaceOptions`; run (`"str"` into json_object → 107) |
| allowed_delta_types only fossil | validate.go |
| subscribe stream exclusive with other channel proxies | validate.go |
| subscription_type values; experimental since v6.8.0; publish only stream (103 client, 107 API) | validate.go; handler.go `isSubscriptionTypeAllowed`; docs/server/map_subscriptions.md, shared_poll.md cautions; api.go Publish |
| Subscribe/publish/history/presence decision order | handler.go OnSubscribe, OnPublish, hasAccessToHistory, hasAccessToPresence; docs/server/channel_permissions.md; run (private without token 103, sub token OK, user-limited allowed/denied, expired sub token 109, mismatched sub token → close 3500, subscribe proxy error 403) |
| Requested recovery/positioning/join-leave rules | client/subscribe_options.go `applyRequestedPositioningRecovery`, `applyRequestedJoinLeave`; docs channel_permissions.md "Positioning/Recovery/Join-Leave permission model" |
| Override fields | jwtverify `SubscribeOptionOverride`; proxyproto; apiproto `SubscribeOptionOverride` |
| `$`/`#` only gate subscribe | handler.go (history/presence/publish checks ignore prefix); docs channels.md private prefix |
| subs ignores channels when present; unknown ns → 102 at connect | jwtverify `VerifyConnectToken`; run (`channels:["zz:1"]` → 102) |
| Uni connect channels rules | handler.go `OnClientConnecting` processClientChannels; docs/server/server_subs.md |
| Server-side subs skip regex/flags (token, proxy, API) | jwtverify, proxy/connect_handler.go, api.go Subscribe — no ValidChannelName / permission calls |
| Personal channel name, single_connection 3504, presence requirement | container.go `PersonalChannel`; handler.go OnClientConnecting; validate.go; docs/server/server_subs.md |
| Client SDK server-side publications via client-level `publication` | docs/server/server_subs.md |
| Choosing table | docs/server/channel_permissions.md "Choosing an approach" |
| Example config validates | `checkconfig --strict` on the example |
