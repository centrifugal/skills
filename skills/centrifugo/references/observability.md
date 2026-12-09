# Observability: metrics, health, logs, admin UI, tracing

Centrifugo v6.10.x OSS.

## Contents

- Where the endpoints listen
- Prometheus metrics
- Health endpoint
- Logs
- Admin web UI
- Server API introspection
- OpenTelemetry, Graphite, pprof, Swagger
- Traps

## Where the endpoints listen

Internal endpoints (`/api`, admin UI, `/metrics`, `/health`, `/swagger`,
`/debug/pprof`) share `http_server.port` (`8000`) with client connections unless
`http_server.internal_port` is set; then they move to that port (and
`http_server.internal_address`). `http_api.external: true` / `admin.external: true`
keep the API / admin UI on the external port. Never expose internal endpoints
to the internet.

## Prometheus metrics

```json
{ "prometheus": { "enabled": true } }
```

`GET /metrics`. Other options: `centrifugo configdoc -m -s prometheus`.

Metrics to watch (labels in braces; the full list is in `/metrics` itself):

| Metric | Use |
|---|---|
| `centrifugo_node_num_clients`, `centrifugo_node_num_users`, `centrifugo_node_num_subscriptions`, `centrifugo_node_num_channels` | Per-node gauges |
| `centrifugo_node_num_nodes` | Cluster size seen by the node; less than expected = broker/controller problem |
| `centrifugo_client_connections_accepted{transport,accept_protocol,client_name,client_version}` | Connection rate; `client_name`/`client_version` show SDK versions |
| `centrifugo_client_num_reply_errors{method,code,channel_namespace}` | Client command errors by code (`103` permission, `102` unknown channel, `109` token expired) |
| `centrifugo_client_num_server_disconnects{code}` | Server-initiated disconnects (`3008` slow, `3012` no pong, `3013` rate limit, `3500` invalid token) |
| `centrifugo_client_num_server_unsubscribes{code,channel_namespace}` | `2500` = insufficient state (message loss detected) |
| `centrifugo_client_recover{recovered,has_recovered_publications,channel_namespace}` | Recovery success ratio |
| `centrifugo_api_command_duration_seconds_histogram{method,protocol}` | Server API latency |
| `centrifugo_api_command_errors_total{method,error,protocol}` | Server API errors |
| `centrifugo_proxy_duration_seconds_histogram{protocol,type,name}`, `centrifugo_proxy_errors{protocol,type,name}`, `centrifugo_proxy_inflight_requests` | Connect/subscribe/publish/RPC proxy health |
| `centrifugo_node_pub_sub_lag_seconds{channel_namespace}` | Broker delivery lag |
| `centrifugo_broker_redis_pub_sub_errors{broker_name,error}`, `centrifugo_broker_redis_pub_sub_dropped_messages{broker_name,channel_type}` | Redis PUB/SUB trouble; drops mean at-most-once loss |
| `centrifugo_consumers_messages_processed_total{consumer_name}`, `centrifugo_consumers_errors_total{consumer_name}` | Async consumers |

In OSS the `channel_namespace` label is always empty. Metrics appear after the
first event of their kind. Prefer the `_histogram` variants of
`*_duration_seconds`. Grafana dashboard: grafana.com ID `13039`.

## Health endpoint

```json
{ "health": { "enabled": true } }
```

`GET /health` → `200` with body `{}`. It only says the process serves HTTP: it
does not check Redis, PostgreSQL or proxies. Use it for liveness/readiness
probes; watch broker health with metrics and logs. While Centrifugo waits for
Redis on start (`startup_wait_timeout`) it does not listen, so probes fail.

## Logs

```json
{ "log": { "level": "info", "file": "" } }
```

- `log.level`: `none`, `trace`, `debug`, `info` (default), `warn`, `error`. An unknown
  value logs `unknown log level <value>, defaulting to INFO`. Env:
  `CENTRIFUGO_LOG_LEVEL=debug`; flag: `--log.level=debug`.
- Output: with a terminal attached, human-readable colored lines on stdout;
  otherwise (Docker, Kubernetes, systemd) one JSON object per line on stderr,
  with `channel`, `client`, `user` as fields. `log.file` writes JSON lines to a
  file instead.
- `info` shows client mistakes (`client command error` with `code`, permission
  denials, origin rejections, invalid tokens). `debug` adds connection lifecycle
  and every HTTP request (`http request` with path and status). `trace` logs
  every protocol frame; never in production.
- Config typos are logged at start: warn `unknown key in configuration file`,
  `unknown var in environment`.

## Admin web UI

```json
{ "admin": { "enabled": true, "password": "<strong>", "secret": "<strong random>" } }
```

Served at `/` of the internal port (`admin.handler_prefix` to move it). Shows
nodes, counts, version; runs server API commands. `admin.insecure: true` drops authentication (local
development only). A login attempt with password or secret unset fails and logs
`admin_password and admin_secret must be set in configuration` (error).

PRO: real-time connection tracing, analytics, SSO for admin UI — see `pro-observability.md`.

## Server API introspection

`info` (nodes with counts and version), `channels` (`{"pattern": "chat:*"}`:
active channels with `num_clients`), `presence_stats` and `history` with
`limit` answer most "what is the server doing" questions. `info` counts are refreshed by each node every ~3 s; right after start or a
connect they may still be 0. `channels` lists only channels with subscribers
right now; `pattern` is a glob (`chat:*`), an exact string without `*` matches
only that channel.

## OpenTelemetry, Graphite, pprof, Swagger

- OpenTelemetry traces of server API requests: `opentelemetry.enabled: true` +
  `opentelemetry.api: true`; exporter from standard env
  (`OTEL_EXPORTER_OTLP_ENDPOINT`, `OTEL_EXPORTER_OTLP_PROTOCOL`). No tracing of
  client connections or publications in OSS. Other options: `centrifugo
  configdoc -m -s opentelemetry`.
- Graphite: `graphite.enabled` (`centrifugo configdoc -m -s graphite`).
- pprof: `debug.enabled: true` → `/debug/pprof/`; Swagger UI:
  `swagger.enabled: true` → `/swagger`; both on the internal port.

## Traps

- Wrong: v5 keys `log_level`, `log_file`, `prometheus: true` → Right: `log.level`, `log.file`, `prometheus.enabled`.
- Wrong: use `/health` to detect Redis outages → Right: it is always `{}`; alert on `centrifugo_broker_redis_pub_sub_errors`, `centrifugo_api_command_errors_total`, and error logs.
- Wrong: scrape `/metrics` on the public port after setting `internal_port` → Right: scrape the internal port.
- Wrong: `log.level: debug` permanently in production → Right: `info`; switch to `debug` while investigating. SIGHUP does not reload `log.level` (only channel options and token settings); restart, or run with `--watch-config-file` (restarts in-process on file change, closing client connections).
- Wrong: grep stdout in containers → Right: JSON logs go to stderr when no terminal is attached.
- Wrong: expect `channel_namespace` label values in OSS → Right: empty in OSS.
- Wrong: `admin.enabled` without `admin.password` and `admin.secret` → Right: set both (or `admin.insecure` only locally).
- Wrong: read `info` immediately after a client connects in a test → Right: wait ~3 s or use `channels`/`presence`.
