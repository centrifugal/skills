Centrifugo PRO only. What PRO adds for operators: ClickHouse analytics,
admin UI features (tracing, inspector, snapshots, analytics pages, SSO,
roles, audit log), extra Prometheus labels, OpenTelemetry metrics, process
stats, Sentry.

Contents: ClickHouse analytics · Admin UI · Tracing · Prometheus,
OpenTelemetry, Sentry · Traps

OSS alternative for the whole file: OSS Prometheus metrics and Grafana
dashboard, OpenTelemetry traces, logs, the OSS admin UI (one password).

## ClickHouse analytics

Exports events to ClickHouse (native TCP only) every few seconds in batches.

```json
{
  "clickhouse_analytics": {
    "enabled": true,
    "clickhouse_dsn": ["tcp://user:pass@127.0.0.1:9000"],
    "clickhouse_database": "centrifugo",
    "clickhouse_cluster": "centrifugo_cluster",
    "export": {
      "connections": {"enabled": true, "http_headers": ["User-Agent", "Origin"]},
      "subscriptions": {"enabled": true},
      "operations": {"enabled": true},
      "publications": {"enabled": true},
      "notifications": {"enabled": true}
    }
  }
}
```

Tables (one per export; `<name>_distributed` in cluster mode):
`connections` and `subscriptions` (periodic snapshots), `operations` (one
row per client command: `client`, `user`, `op`, `channel`, `method`,
`error`, `disconnect`, `duration`, `time`), `publications`, `notifications`
(push sends). Omit `clickhouse_cluster` for a single ClickHouse instance.
`export.<type>.ttl` defaults to `7 DAY`. Other options (buffers, flush,
TLS, per-user/channel export filters): `centrifugo configdoc -m -s
clickhouse_analytics`.

By default the node does not start when ClickHouse is unreachable or the
schema check fails. `skip_ping_on_start: true` makes ClickHouse optional:
the node starts, schema setup is retried in the background (error log per
attempt), and events are dropped until ClickHouse is reachable.

Example: throttled publishes per user in the last hour.

```sql
SELECT user, count() AS n FROM centrifugo.operations_distributed
WHERE op = 'publish' AND error = 111 AND time > now() - INTERVAL 1 HOUR
GROUP BY user ORDER BY n DESC LIMIT 10;
```

Alert on growth of `centrifugo_clickhouse_analytics_drop_count`.

## Admin UI

Enable as in OSS (`admin.enabled`, `admin.password`, `admin.secret`). PRO
adds:

- Live tracing of a channel or user, an inspector for one channel or user
  (with block/revoke actions), config viewer, per-node CPU/RSS: no extra
  config.
- Analytics pages (trends, user and channel explorers): ClickHouse exports.
- `admin.api_key` authenticates admin endpoints (e.g. tracing with curl).

SSO with OIDC (PKCE by default; server-side flow when `client_secret` is
set):

```json
{
  "admin": {
    "enabled": true,
    "secret": "<at least 32 chars when client_secret is used>",
    "oidc": {
      "enabled": true,
      "display_name": "Keycloak",
      "issuer": "https://keycloak.example.com/realms/main",
      "client_id": "centrifugo-admin",
      "redirect_uri": "https://centrifugo.example.com",
      "extra_scopes": ["groups"],
      "access_cel": "claims.groups.exists(g, g.startsWith('centrifugo_'))",
      "roles": [{"role": "admin", "cel": "'centrifugo_admins' in claims.groups"}],
      "default_role": "viewer"
    },
    "audit": {"log": {"enabled": true}}
  }
}
```

- With `oidc.enabled` the password login is replaced by the IdP button.
- `access_cel` (required) decides who may log in; `claims` holds the access
  token claims.
- With `client_secret` (server-side flow): `redirect_uri` ends with
  `/admin/oidc/callback`, HTTPS, `admin.secret` ≥ 32 characters. Without it
  (PKCE) the IdP must issue JWT access tokens with `aud` = `client_id`.
- Roles `admin` and `viewer` (read only). Without `roles` every allowed user
  is `admin`; unmatched users get `default_role` (default `viewer`).
- Audit log: one `info` line per admin login and change with
  `"component":"admin_audit"`; server API calls are not logged.

## Tracing

```bash
curl -X POST http://localhost:8000/admin/trace \
  -H "X-API-Key: $ADMIN_API_KEY" \
  -d '{"type": "channel", "entity": "chat:index"}' -o trace.txt
```

`type` is `channel` or `user`, `entity` the channel or user ID. The response
streams frames until you stop it. Without `admin.api_key`, use `-H
"Authorization: token <admin token>"` (token from `POST /admin/auth` with
`password=…`). The message format is not stable. On OSS the endpoint returns
404.

## Prometheus, OpenTelemetry, Sentry

- `prometheus.client_labels: ["region", "tier"]` adds client labels as
  `app_region`, `app_tier` dimensions (few low-cardinality keys only);
  `prometheus.channel_namespace_resolution: true` adds a `namespace` label.
- OpenTelemetry metrics (OSS has traces only):

```json
{
  "prometheus": {"enabled": true, "native_histograms": true},
  "opentelemetry": {"enabled": true, "metrics": true}
}
```

  Endpoint, headers and protocol come from `OTEL_EXPORTER_OTLP_*`
  environment variables. Enable `prometheus.native_histograms`: otherwise
  Summary metrics are sent in a shape most OTel backends drop.
- `info` returns `process: {"cpu", "rss"}` per node. Alert on
  `centrifugo_license_expiration_timestamp_seconds - time() < 30*24*3600`.
- Sentry: `{"sentry": {"enabled": true, "dsn": "<project dsn>"}}`.

Other options: `centrifugo configdoc -m -s prometheus` / `-s opentelemetry`.

## Traps

- Wrong: ClickHouse DSN `http://…:8123`. Right: native TCP,
  `tcp://host:9000`.
- Wrong: raising `ttl` and expecting old data back. Right: TTL affects only
  data still stored; on existing tables also run `ALTER TABLE … MODIFY TTL`.
- Wrong: user IDs in `prometheus.client_labels`. Right: bounded values only.
- Wrong: OIDC with `client_secret` but short `admin.secret`. Right: ≥ 32
  characters and HTTPS.
- Wrong: `access_cel: "true"`. Right: restrict by group or other claim.
- Wrong: OTel metrics without native histograms. Right: enable
  `prometheus.native_histograms`.
- Wrong: expecting server API calls in the admin audit log. Right: only
  admin UI and admin API actions are logged.
