# Sources: proxies.md

Centrifugo source: `centrifugo@v6.10.4` (worktree of the tag; binary built from it, runs on ports 18000+ on 2026-12-01). centrifuge lib: `github.com/centrifugal/centrifuge@v0.40.2-0.20261130164511-7cc792c292fb` (go.mod of the tag). Docs: `centrifugal.dev/docs` at 95891eb1b. "run" = observed with the v6.10.4 binary.

Re-verified for `centrifugo@v6.10.5` (2026-12-09): `git diff v6.10.4 v6.10.5` changes only `client.rate_limit` (new), `client.allowed_origins` enforcement on HTTP-based transports, the JWKS trailing-slash fix and configdoc doc tags; the centrifuge lib pin is unchanged. Docs at `7aadd0e6c`. Rows marked v6.10.5 were added then; the rest hold unchanged.

| Fact | Source |
|---|---|
| HTTP vs gRPC by endpoint prefix | internal/proxy/proxy.go `isHttpEndpoint`; grpc.go `grpc://` |
| proto, Buf registry, per-release labels | internal/proxyproto/proxy.proto; docs/server/proxy.md "GRPC proxy" |
| No unsubscribe/disconnect hooks | docs/server/proxy.md tip |
| Kinds, config locations, enable switches | configdoc (`client.proxy.connect.enabled` exists; `channel.proxy.*` has no `enabled`); validate.go; docs/server/proxy.md |
| sub_refresh delay up to ~1 min | docs/server/proxy.md "Sub refresh proxy" caution |
| subscribe_stream gRPC only, experimental | internal/proxy/subscribe_stream_grpc.go (only gRPC impl); docs/server/proxy_streams.md caution |
| Map/shared poll proxies | configdoc `channel.proxy.map_publish`, `map_remove`, `shared_poll_refresh`; namespace.go `map.*` |
| Proxy object fields/defaults | configdoc `proxies[].*`, `client.proxy.connect.*`; docs/server/proxy.md tables |
| emulated_headers since v6.9.0; transport header wins | docs/server/proxy.md "HTTP headers emulation" |
| static_headers lowest priority, `${CENTRIFUGO_VAR_}` | docs proxy.md "Static HTTP headers"; proxy/http.go `requestHeaders`; run (`X-Static` header received) |
| Content-Type forced | proxy/http.go `headers.Set("Content-Type", "application/json")` |
| Named proxy name regexp, `default` reserved | validate.go; run (`proxy name default is reserved`) |
| RPC namespace errors 104/108 | internal/proxy/rpc_handler.go; handler.go Setup (no OnRPC without proxies); run (no RPC proxy → 108) |
| Reload rejects new proxy | app/proxy.go `checkProxiesBuilt`; run |
| Request/result fields | proxyproto/proxy.proto messages; proxy/*_handler.go |
| Observed exchange | run (Express backend logged request bodies) |
| PRO-only fields | proxy.proto comments ("Centrifugo PRO only") |
| Error codes 400–1999, disconnect 4000–4999, reason length | docs/server/proxy.md "Return custom error/disconnect" |
| Empty response allows subscribe/publish/rpc | docs proxy.md caution; run (`{}` subscribe allowed; `{"result":{}}` publish kept original data) |
| Connect `{}` → 3501, `{"result":{}}` → anonymous | proxy/connect_handler.go (result nil → Credentials nil); run (3501; publication info `"user":""`) |
| Refresh errors not delivered; retried | docs proxy.md notes, "Unexpected error handling" |
| Non-200 → 100 temporary; uni → 3004; transforms | proxy/http.go `statusCodeError`, `transformHTTPStatusError`; docs proxy.md; run (500 → `{"code":100,"temporary":true}` on subscribe and connect) |
| Disconnect 4501 closes WebSocket | run |
| Cookie auth + allowed_origins (any website can connect as the user) | docs proxy.md connect proxy danger block; centrifugo@v6.10.5 internal/app/origin.go `*` warning text |
| Express example | run against v6.10.4 (express 5.3.0) — same handlers as in the file, session lookup stubbed |

## Review fixes 2026-12-01

| Fact | Source |
|---|---|
| Disconnect reason ≤ 32 bytes (documented limit, kept on purpose; see DECISIONS.md D9 and codes.md sources) | centrifuge module v0.40.2-0.20261130164511-7cc792c292fb (pinned by centrifugo v6.10.4) internal/websocket/conn.go L33, L435; handler_websocket.go L747 |
| PRO pointers: cache empty / channel state / labels → pro-user-management.md | see pro-user-management.md sources |
