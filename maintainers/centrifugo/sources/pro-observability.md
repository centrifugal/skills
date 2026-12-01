# Sources: pro-observability.md

Docs at `centrifugal.dev` main `95891eb1b`; PRO v6.10.4 binary as in
`pro-overview.md` sources.

| Fact | Source |
|---|---|
| ClickHouse config, native TCP, options and defaults, `export_users`/`export_channels`, `grpc_metadata` lowercase | docs `pro/analytics.md` "Configuration", "Per-export tuning options" |
| Table columns | docs `pro/analytics.md` `SHOW CREATE TABLE` blocks and "Migration" |
| Query example | docs `pro/analytics.md` "Query examples" (error 111 publish) |
| Analytics metrics | docs `pro/analytics.md` "Exposed metrics"; `pro/observability_enhancements.md` |
| Admin UI features: inspector, snapshots (beta, PostgreSQL + ClickHouse, `snapshots.ttl` 14 DAY), analytics views, config viewer, instance name, more data | docs `pro/admin_ui.md`; `configdoc` `clickhouse_analytics.snapshots.ttl` default `14 DAY`, `admin.instance_name` |
| OIDC options, PKCE vs server-side, `admin.secret` ≥ 32, roles, `default_role` | docs `pro/admin_ui.md` "SSO", "Roles"; run: full config checkconfig exit 0 |
| Audit log format and rules | docs `pro/admin_ui.md` "Audit log"; `configdoc` `admin.audit.log` |
| Tracing endpoint, `admin.api_key`, `Authorization: token` | docs `pro/tracing.md`; run: PRO `/admin/trace` with key → 200 streaming, wrong key → 401; OSS → 404 |
| Prometheus options | docs `pro/observability_enhancements.md`; `configdoc` `prometheus.additional_client_names`, `channel_namespace_resolution`, `expose_transport_accept_protocol`, `client_labels` |
| OpenTelemetry metrics, env vars, detectors, ADC, native histograms | docs `pro/observability_enhancements.md` "OpenTelemetry metrics export"; `configdoc` `opentelemetry.metrics`, `opentelemetry.resource_detectors` |
| `info` `process: {cpu, rss}` | docs `pro/process_stats.md`; run: `{'cpu': 0.2, 'rss': 97484800}` |
| License metric alert | docs `pro/observability_enhancements.md` "License" |
| Sentry options | docs `pro/observability_enhancements.md` "Sentry integration" |
