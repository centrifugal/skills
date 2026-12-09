# Sources: codes.md

centrifuge lib `github.com/centrifugal/centrifuge@v0.40.2-0.20261130164511-7cc792c292fb` (pinned by centrifugo@v6.10.4 go.mod). Centrifugo `v6.10.4` worktree + binary run on port 19000. centrifuge-js `5.8.0`. Docs at 95891eb1b.

Re-verified for `centrifugo@v6.10.5` (2026-12-09): `git diff v6.10.4 v6.10.5` changes only `client.rate_limit` (new), `client.allowed_origins` enforcement on HTTP-based transports, the JWKS trailing-slash fix and configdoc doc tags; the centrifuge lib pin is unchanged. Docs at `7aadd0e6c`. Rows marked v6.10.5 were added then; the rest hold unchanged.

| Fact | Source |
|---|---|
| Client error codes, messages, temporary flags (100–113) | centrifuge errors.go |
| Disconnect codes and reasons, reconnect ranges, custom ranges, reason < 127 bytes | centrifuge disconnect.go (type doc and vars) |
| Unsubscribe codes 0,1,2000,2500,2501,2502 and ranges | centrifuge unsubscribe.go |
| Custom error range 400–1999 | centrifuge errors.go `Error` doc |
| SDK connect error handling (<100, temporary, 109 → retry) | centrifuge-js@5.8.0 src/centrifuge.ts `_connectError` |
| SDK subscribe error handling (incl. 109 without getToken → unsubscribed) | centrifuge-js@5.8.0 src/subscription.ts `_subscribeError` |
| SDK disconnect ranges | centrifuge-js@5.8.0 src/centrifuge.ts (`code >= 3500 && code < 4000 || code >= 4500 && code < 5000`), 1009 → messageSizeLimit |
| SDK local enums | centrifuge-js@5.8.0 src/codes.ts |
| Event handler exception → badProtocol, no reconnect | centrifuge-js@5.8.0 src/centrifuge.ts `_handlerFailed` |
| 3014 behaviour | centrifuge disconnect.go doc; centrifuge-js codes.ts comment |
| 106 on channel_limit at subscribe; 3505 at connect / server-side add | centrifuge client.go (`maximum limit of channels per client reached` → ErrorLimitExceeded; `DisconnectChannelLimit`) |
| 3504 user connection limit | centrifuge client.go (`limit of connections for user reached`) |
| 3507 anonymous tokens disallowed | internal/client/handler.go (`anonymous connection tokens disallowed` → DisconnectPermissionDenied) |
| 3501 for no credentials | centrifuge client.go `logDisconnectBadRequest("client credentials not found")`; run |
| 3500 for invalid token and sub token mismatches | handler.go OnConnecting / OnSubscribe; run |
| 109 for expired connect token | run |
| 3506 on JSON encode failure | centrifuge hub.go (`inappropriate protocol publication`) |
| 3008 slow, queue_max_size | centrifuge writer.go; internal/configtypes/types.go `Client.QueueMaxSize` |
| 104 method not found for RPC without proxy | internal/client/handler.go OnRPC; internal/proxy/rpc_handler.go |
| Server API codes and HTTP/gRPC mapping, 113 conflict | internal/apiproto/errors.go `MapErrorToHTTPCode`, `MapErrorToGRPCCode`; internal/api/api.go `toAPIErr` comment |
| Transport error mode header/options, body is error object | internal/api/handler.go (`X-Centrifugo-Error-Mode`); types.go `HttpAPI.ErrorMode`, `GrpcAPI.ErrorMode`; run (`{"code":102,...}` 404) |
| Unknown `/api/<method>` → plain 404 | run |
| Missing/wrong API key → 401 | internal/middleware/auth.go; run |

## Review fixes 2026-12-01

| Fact | Source |
|---|---|
| 104 = RPC method in unknown RPC namespace; 108 = no RPC proxy enabled | centrifugo v6.10.4 internal/proxy/rpc_handler.go L65-80; centrifuge module v0.40.2-0.20261130164511-7cc792c292fb (pinned by centrifugo v6.10.4) client.go L3812 |
| Disconnect reason ≤ 32 bytes: the limit docs/server/proxy.md and the server SDKs state, kept on purpose (DECISIONS.md D9). The hard limit is 123 bytes: close frame payload ≤ 125 (2-byte code + reason); longer → `WriteControl` returns `errInvalidControlFrame` and the conn is closed without the close frame | centrifuge module v0.40.2-0.20261130164511-7cc792c292fb (pinned by centrifugo v6.10.4) internal/websocket/conn.go L33, L435-436; handler_websocket.go L746-751 (disconnect.go comment says "less than 127", imprecise) |
| v6.10.5: 111 from `client.rate_limit` reject, 3013 from disconnect action | centrifugo@v6.10.5 internal/clientratelimit/limiter.go `OnCommandRead` |
