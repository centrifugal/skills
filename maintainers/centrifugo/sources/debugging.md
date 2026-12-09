# Sources: debugging.md

Every quoted log message was grepped in `centrifugo@v6.10.4` (internal/**, non-test) or the pinned centrifuge lib `v0.40.2-0.20261130164511-7cc792c292fb` (`newLogEntry`/`newErrorLogEntry`), with the level from the call. Many were also observed by running the v6.10.4 binary on port 19000 (2026-12-01). Docs at 95891eb1b.

Re-verified for `centrifugo@v6.10.5` (2026-12-09): `git diff v6.10.4 v6.10.5` changes only `client.rate_limit` (new), `client.allowed_origins` enforcement on HTTP-based transports, the JWKS trailing-slash fix and configdoc doc tags; the centrifuge lib pin is unchanged. Docs at `7aadd0e6c`. Rows marked v6.10.5 were added then; the rest hold unchanged.

| Fact | Source |
|---|---|
| Startup line `serving ... endpoints on :PORT`, `error validating config` (fatal) | run; internal/app |
| Namespace name regexp error text | internal/config/validate.go; run (namespace `m`) |
| `checkconfig --strict` output `unknown keys in config: ...`; plain checkconfig ignores unknown keys | run (`bad.json`) |
| `unknown key in configuration file` at start | internal/app/log.go; run |
| `checktoken`/`checksubtoken` commands | `centrifugo --help` of the built binary |
| `waiting for Redis on startup` (info) | centrifuge redis_shard.go |
| Origin log texts and 403 | internal/app/origin.go; run |
| `http request` (debug) with status | internal/middleware/log.go; run |
| `invalid connection token` (info) with error texts | internal/client/handler.go; run (`signature is not valid`, `token format is not valid`) |
| `client credentials not found` → 3501 | centrifuge client.go; run |
| `anonymous connection tokens disallowed` (debug) → 3507 | handler.go |
| `error verifying connection token` (error) `102: unknown channel` for token `channels` with unknown namespace | run (token with `channels: ["nope:1"]`) |
| `limit of connections for user reached` (info) | centrifuge client.go |
| `node connection limit reached` (warn) | internal/middleware/connlimit.go |
| Subscribe log lines and codes | handler.go OnSubscribe; centrifuge client.go (`client already subscribed on channel`, `maximum limit of channels per client reached`, `tags filter not allowed`, `channel too long`); run for 102/103/107/3500 cases |
| `client command error` (info) with code and redacted command | centrifuge client.go `writeEncodedCommandReply`; run |
| `bad publish request` (warn) `data required`; non-map / non-stream namespace warns; history/presence not enabled warns | internal/api/api.go; run |
| `API request body too large` → 413; `API key is empty` → 401 | internal/api/handler.go; internal/middleware/auth.go |
| Client publish logs | handler.go OnPublish |
| `inappropriate protocol publication` (warn) → 3506 | centrifuge hub.go |
| Consumer log lines (error) | internal/api/consuming.go |
| Insufficient state debug lines | centrifuge client.go |
| Redis PUB/SUB log lines and levels | centrifuge redis_pubsub_shared.go, redis_shard.go, broker_redis.go |
| `error proxying connect` / `subscribe` (error); unknown channel in connect result (warn) → 102 | internal/proxy/connect_handler.go, subscribe_handler.go |
| Proxy timeout default 1s | internal/configtypes/types.go `ProxyCommon.Timeout` |
| Silent recovery / join-leave / delta cases | run (see sources/history-recovery.md, presence.md) |
| info refresh ~3 s | centrifuge config.go `nodeInfoPublishInterval` |
| Event handler exception → code 2 | centrifuge-js@5.8.0 src/centrifuge.ts `_handlerFailed` |
| SIGHUP scope | internal/app/lifecycle.go `reload` |
| v6.10.5: 403 on any transport for disallowed origin; rate limit 111/3013 row, 3013 metric | centrifugo@v6.10.5 internal/middleware/cors.go; internal/clientratelimit/limiter.go; docs `server/configuration.md` `client.rate_limit` |
