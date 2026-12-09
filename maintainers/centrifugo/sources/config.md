# Sources: config.md

Centrifugo source: `centrifugo@v6.10.4` (worktree of the tag; binary built from it, runs on ports 18000+ on 2026-12-01). centrifuge lib: `github.com/centrifugal/centrifuge@v0.40.2-0.20261130164511-7cc792c292fb` (go.mod of the tag). Docs: `centrifugal.dev/docs` at 95891eb1b. "run" = observed with the v6.10.4 binary.

Re-verified for `centrifugo@v6.10.5` (2026-12-09): `git diff v6.10.4 v6.10.5` changes only `client.rate_limit` (new), `client.allowed_origins` enforcement on HTTP-based transports, the JWKS trailing-slash fix and configdoc doc tags; the centrifuge lib pin is unchanged. Docs at `7aadd0e6c`. Rows marked v6.10.5 were added then; the rest hold unchanged.

| Fact | Source |
|---|---|
| Precedence flags > env > file | internal/config/config.go `GetConfig` (viper file, then `envconfig.ProcessWithoutNestedKeys` skipping set flags); docs/server/configuration.md "Configuration sources" |
| Format by extension json/yaml/toml; default `config.json` | config.go `v.SetConfigFile`; internal/cli/*.go `-c` default; run `genconfig -c c.yaml` |
| Missing file → WARN `config file not found, continue using environment and flag options`; checkconfig exits 1 | internal/app/app.go (cfgMeta.FileNotFound); internal/cli/checkconfig.go |
| `.env` auto-loaded, log message | internal/app/app.go ~280 (`godotenv.Load`, "environment variables have been loaded from .env file") |
| WARN `unknown key in configuration file` / `unknown var in environment` | internal/app/log.go; run (`unknown_top`, `CENTRIFUGO_BOGUS`) |
| Second-precision durations | internal/config/validate.go `validateSecondPrecisionDuration`; run (`300ms` message) |
| Env rules (upper case, arrays space-separated, maps JSON, arrays of objects JSON, empty = unset) | docs/server/configuration.md "OS environment variables", "Configuration types"; run (`CENTRIFUGO_CLIENT_ALLOWED_ORIGINS` split, whole `CENTRIFUGO_CHANNEL_NAMESPACES` replaced file array) |
| Per-name env `CENTRIFUGO_CHANNEL_NAMESPACES_<NAME>_*`, `PROXIES_`, `RPC_NAMESPACES_`, `CONSUMERS_`; `.`/`-`→`_`; only for items in file | config.go loops over `conf.Channel.Namespaces` etc.; internal/configtypes/namespace.go `NameForEnv`; run (`my-chat` → `MY_CHAT_PRESENCE`) |
| `${CENTRIFUGO_VAR_X}` expansion in map values | docs/server/configuration.md MapStringString/StringKeyValues; config.go `isCustomEnvVar`; run (static header `X-Static` = env value) |
| genconfig output shape, refuses to overwrite | run `genconfig`; internal/tools/config.go "output config file already exists" |
| Option paths/defaults in table | `centrifugo configdoc -m`, `defaultconfig -d`, `defaultenv` at v6.10.4 |
| Empty `allowed_origins` rejects Origin requests (all transports, v6.10.5), log text; `Sec-Fetch-Site: same-origin` allowed; `*` WARN | centrifugo@v6.10.5 internal/app/origin.go `getCheckOrigin`, `getAllowedOriginsCheck`; internal/middleware/cors.go `NewCORS`; v6.10.4 run (HTTP 403 with Origin http://evil.com) |
| Empty `http_api.key` → 401 + ERROR `API key is empty` | internal/middleware/auth.go `APIKeyAuth.Middleware` |
| gRPC API unauthenticated without key | internal/app/grpc.go (`if cfg.GrpcAPI.Key != ""`); internal/api/grpc.go comment |
| Internal port gets api/admin/prometheus/swagger/debug/health; `http_api.external`, `admin.external` | internal/app/mux.go (addrToHandlerFlags); run (`serving api, health endpoints on :18002`, websocket on :18001) |
| `/health` returns 200 `{}` | run |
| Admin needs password and secret; `admin.insecure` | internal/admin/handlers.go (`admin_password and admin_secret must be set`) |
| node.name default `<hostname>_<port>` | run (`info` result name `...local_18000`) |
| TLS fields accept raw PEM/base64/path; tls_external; internal_tls; autocert fields | docs/server/configuration.md "TLS config object"; configdoc `http_server.*` |
| Validation messages table | run `checkconfig` with each config (messages copied); internal/config/validate.go |
| Token key errors only at start (`key must be PEM encoded`, audience+audience_regex) | run: checkconfig exit 0, server fatal; internal/jwtverify/token_verifier_jwt.go `VerifierConfig.Validate` |
| CLI commands and flags | internal/cli/*.go `Flags()`; internal/config/config.go `DefineFlags`; `centrifugo --help` |
| gentoken default TTL 604800, -1, HS256 only error | internal/cli/gentoken.go; run (error text) |
| checksubtoken requires namespace | run (`102: unknown channel`) |
| SIGHUP scope; http_api.key not reloaded; new-proxy reload rejected with message | docs/server/configuration.md "Signal handling"; internal/app/lifecycle.go `reload`, `reloadConfig`, app/proxy.go `checkProxiesBuilt`; run (old key works after HUP, namespace added, error text) |
| `--watch-config-file` | `centrifugo --help`; docs/server/configuration.md "Restart on config file change"; misc/release/notes.md |
| shutdown timeout log/exit | docs/server/configuration.md "Signal handling" |
| v5→v6 renames | centrifugal.dev src/components/converterv6.jsx mapping (corrected against configdoc where the converter is wrong, see doc-mismatches.md) |
| v6.10.5: `client.rate_limit` shape (`action`, `client_command.enabled`, `client_command.total.{enabled,action,buckets[].{interval,rate}}`), default `reject` | centrifugo@v6.10.5 internal/configtypes/ratelimit.go `RateLimit`, `BucketContainer`; `configdoc -m -s client` |
| v6.10.5: limit applies only with both `enabled`; all commands except `connect` count; `unsubscribe`/untrack never rejected, disconnect with `disconnect`; reject → `ErrorTooManyRequests` (111), disconnect → `DisconnectTooManyRequests` (3013) | centrifugo@v6.10.5 internal/clientratelimit/limiter.go `New`, `OnCommandRead`, `neverRejected` |
| v6.10.5: bucket validation 1s–1h, rate > 0; `total.enabled` without buckets fails | centrifugo@v6.10.5 internal/config/validate_ratelimit.go `validateBucketContainer`, `validateRateLimit` |
| v6.10.5: sizing advice (short + long bucket, 5–10×, reconnect loop), 3013 metric, connection-rate pairing, PRO extends it unchanged | docs `server/configuration.md` `client.rate_limit` at 7aadd0e6c |
| v6.10.5: trap empty allowed_origins blocks cross-origin SSE/HTTP-stream | v6.10.5 release notes "Behavior change"; cors.go |
