# Sources: observability.md

Centrifugo `centrifugo@v6.10.4` (worktree, binary run on port 19000, 2026-12-01). centrifuge lib `v0.40.2-0.20261130164511-7cc792c292fb`. Docs at 95891eb1b.

Re-verified for `centrifugo@v6.10.5` (2026-12-09): `git diff v6.10.4 v6.10.5` changes only `client.rate_limit` (new), `client.allowed_origins` enforcement on HTTP-based transports, the JWKS trailing-slash fix and configdoc doc tags; the centrifuge lib pin is unchanged. Docs at `7aadd0e6c`. Rows marked v6.10.5 were added then; the rest hold unchanged.

| Fact | Source |
|---|---|
| Internal vs external port for api/admin/prometheus/health/swagger/debug; `external` flags | internal/app/mux.go (`addrToHandlerFlags`) |
| Prometheus options | internal/configtypes/types.go `Prometheus` |
| Metric names and label sets | run (`GET /metrics` after traffic); centrifuge metrics.go (`num_server_disconnects` labels `code`; `num_server_unsubscribes` `code`, `channel_namespace`; `outgoing_close_count` `transport`, `code`); docs/server/observability.md "Exposed metrics" for proxy/consumer/redis labels |
| channel_namespace label empty in OSS | run (`channel_namespace=""` on all series) |
| Summaries vs `_histogram` | docs/server/observability.md (deprecated summaries) |
| Grafana dashboard 13039 | docs/server/monitoring.md |
| Health always `{}` 200, no dependency checks | internal/health/health.go `ServeHTTP`; run |
| Probes fail while waiting for Redis | docs/server/engines.md `startup_wait_timeout` |
| Log levels, unknown level warning, terminal → console stdout, else JSON stderr, log.file | internal/logging/logging.go `Setup`, `configureConsoleWriter`; run (JSON lines when redirected) |
| `--log.level`, `--watch-config-file` flags | `centrifugo --help` of the built binary |
| SIGHUP reloads only channel options and token verifiers | internal/app/lifecycle.go `reload` comment |
| `--watch-config-file` restarts in-process, closes connections | docs/server/configuration.md (line ~1378); internal/app/watch_config.go |
| 1024-entry log buffer, drops in bursts | internal/logging/logging.go `centrifugeLogHandlerBufferSize` |
| Debug lifecycle log lines | centrifuge client.go/handler_websocket.go log entries; internal/middleware/log.go `http request`; run (debug log) |
| unknown key warnings | internal/app/log.go; run (bad.json) |
| Admin options, `/` default, insecure | types.go `Admin`; docs/server/admin_web.md |
| Admin password/secret error on login | internal/admin/handlers.go `authHandler` |
| info fields incl. num_subs, uptime; ~3 s refresh | run; centrifuge config.go `nodeInfoPublishInterval = 3 * time.Second` |
| channels pattern glob, only active channels | run (`rec:*` vs `rec:`) |
| OpenTelemetry options `enabled`, `api`, `consuming`, `google_cloud_adc_auth`; env vars; default http/protobuf | types.go `OpenTelemetry`; docs/server/observability.md "Traces" |
| Graphite defaults | types.go `Graphite` |
| debug/swagger/usage_stats options | types.go `Debug`, `Swagger`, `UsageStats` |
| v6.10.5: `3013` in `centrifugo_client_num_server_disconnects` | docs `server/configuration.md` `client.rate_limit` ("Watch …{code=\"3013\"}") at 7aadd0e6c |
