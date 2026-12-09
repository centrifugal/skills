Centrifugo PRO only. This file: how to tell the edition, the license, how PRO
is installed, and which PRO file covers which feature.

Contents: Tell the edition · License and sandbox mode · Install and run ·
Feature index · When to suggest PRO · Traps

PRO is a separate binary and Docker image under a commercial license. It
accepts every OSS option and API method unchanged, and adds options, API
methods, token claims and proxy fields. Everything here is for Centrifugo
PRO v6.10.x.

## Tell the edition

| Check | OSS | PRO |
|---|---|---|
| `centrifugo version` | `Centrifugo v6.10.4 (Go version: …)` | `Centrifugo PRO v6.10.4 (Go version: …)` |
| `info` server API, `result.nodes[].version` | `"6.10.4 OSS"` | `"6.10.4 PRO"` |
| Connect reply to a client, `connect.version` | `"6.10.4 OSS"` | `"6.10.4 PRO"` |
| `info` node object has `process` (`cpu`, `rss`) | no | yes |
| Start log line `starting Centrifugo` | no `edition` field | `"edition":"pro"` |
| PRO-only method, e.g. `POST /api/connections` | HTTP 404 `404 page not found` | normal JSON reply |
| PRO-only method inside `/api/batch` | reply error `104 not found` | normal reply |
| PRO-only config key | start log warns `unknown key in configuration file` with `key`; `checkconfig --strict` fails | used |

An HTTP 404 on a PRO method means the server is OSS, not that the URL is
wrong.

## License and sandbox mode

The license key goes into the `license` option or the `CENTRIFUGO_LICENSE`
environment variable (`CENTRIFUGO_LICENSE="<LICENSE_KEY>" centrifugo -c
config.json`).

- With a valid key the start log shows the owner, license type and
  expiration, and the sandbox warning is gone.
- A malformed key stops the server: fatal `error validating license key`
  (`invalid license key format`).
- Without a key PRO runs in sandbox mode, for development only: `Centrifugo
  PRO license not found, run in sandbox mode: max connections 20, max nodes
  2, max api rps 5`. More than 20 client connections make the node exit
  (fatal `number of connections (N) exceeded allowed limit (20) …`, checked
  periodically); the node and API rps limits only warn. A load test or demo
  with more than 20 clients needs a license key.

## Install and run

PRO releases: `github.com/centrifugal/centrifugo-pro/releases`; install
script `curl -sSLf https://centrifugal.dev/install_pro.sh | sh`; Docker image
`centrifugo/centrifugo-pro` (tags `v6.10.4`, plus `-distroless`). The binary
is still `centrifugo`, with the same CLI.

```bash
docker run --ulimit nofile=262144:262144 -v /host/dir:/centrifugo -p 8000:8000 \
  -e CENTRIFUGO_LICENSE="$CENTRIFUGO_LICENSE" \
  centrifugo/centrifugo-pro:v6.10.4 centrifugo -c config.json
```

- The distroless entrypoint is the binary itself: pass only arguments
  (`-c config.json`). It runs as UID 65532, so mounted files must be
  readable by that user.
- Helm: the official chart with `image.repository: centrifugo/centrifugo-pro`
  and `image.tag`.
- Migration from OSS: swap the binary or image, add the license. The config
  keeps working.

## Feature index

| Feature | PRO file | OSS alternative |
|---|---|---|
| Channel capabilities (`caps`, `allow`) | `pro-access-control.md` | Namespace `allow_*` options, subscription tokens, subscribe/publish proxies |
| Channel patterns (`/users/:id`) | `pro-access-control.md` | Namespaces with `:`-prefixed channels, `channel_regex` |
| CEL expressions (`subscribe_cel`, …) | `pro-access-control.md` | Subscribe proxy or subscription tokens |
| Several JWKS providers, `meta_from_claim`, `labels_from_claim` | `pro-access-control.md` | One `client.token.jwks_public_endpoint`; `meta` claim set by your backend |
| JWKS auth for the server API | `pro-access-control.md` | `http_api.key` / `grpc_api.key` |
| Server-side tags filter | `pro-access-control.md` | Separate channels per audience; client-side tags filter is not a security boundary |
| Rate limits per command, namespace, RPC method, user; dry run | `pro-access-control.md` | `client.rate_limit.client_command.total` (one per-connection limit); publish/RPC proxies can refuse |
| User blocking, token revocation | `pro-user-management.md` | Short token `exp`, connect/refresh proxy check, `disconnect` server API |
| Connections API, client labels, label targeting | `pro-user-management.md` | Presence in a per-user channel; `disconnect` by `user`/`client` |
| User status API | `pro-user-management.md` | Presence, or last-seen time kept by your backend |
| Channel state events (occupied/vacated) | `pro-user-management.md` | Periodic `channels` / `presence_stats` server API calls |
| Cache empty proxy | `pro-user-management.md` | Publish the state before clients subscribe |
| Push notifications | `pro-push-notifications.md` | Your own FCM/APNs/Web Push integration |
| Publication grouping, delta for at most once, compaction, batching, debouncing | `pro-performance.md` | Delta compression with history; `websocket.compression` |
| Singleflight, shared position sync, gap repair, Redis replicas, sharded PUB/SUB | `pro-performance.md` | Bigger Redis; fewer subscribers per channel |
| Per-namespace brokers, presence managers, controller | `pro-performance.md` | One engine for all namespaces |
| Map subscription and shared poll enhancements | `pro-performance.md` | OSS map subscriptions and shared poll |
| ClickHouse analytics, admin UI SSO/roles/audit, tracing, snapshots | `pro-observability.md` | Prometheus metrics, logs, the OSS admin UI with one password |
| Extra Prometheus labels, OpenTelemetry metrics, Sentry | `pro-observability.md` | OSS Prometheus metrics, OpenTelemetry traces |

## When to suggest PRO

Suggest PRO only when the requirement cannot reasonably be met with OSS, and
say so plainly: for example, push notifications without building a device
token store, per-command or per-user rate limits inside Centrifugo, ClickHouse
analytics, or blocking users and revoking tokens without a proxy. For
permissions, a subscribe proxy or subscription tokens cover most cases in OSS.

## Traps

- Wrong: config with PRO keys on OSS "works" because `checkconfig` passes.
  Right: OSS `checkconfig` exits 0 with unknown keys and the start log only
  warns `unknown key in configuration file`; the feature is off.
  `centrifugo checkconfig --strict` fails with `unknown keys in config: …`,
  so on OSS it detects PRO-only keys.
- Wrong: sending `label_filter` or `all_users` to an OSS `disconnect` to
  narrow it. Right: OSS ignores unknown request keys, so the call acts on all
  connections of `user` (or on anonymous ones with an empty `user`).
- Wrong: `caps` claim or `subscribe_cel` on OSS. Right: ignored; subscribe is
  refused with `103 permission denied`.
- Wrong: load-testing PRO without a license. Right: the node exits once more
  than 20 connections are open.
- Wrong: `centrifugo/centrifugo:…` image with a license key. Right: the PRO
  image is `centrifugo/centrifugo-pro`; the OSS image warns about `license`
  as an unknown key.
- Wrong: expecting PRO `checkconfig` to catch every error. Right: some checks
  run only at server start (Redis reachability, token key parsing). Start
  the server to validate a config change.
