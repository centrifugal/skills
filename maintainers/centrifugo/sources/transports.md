# Sources: transports.md

Centrifugo `centrifugo@v6.10.4` (worktree, binary run on port 19000, 2026-12-01). centrifuge lib `v0.40.2-0.20261130164511-7cc792c292fb`. centrifuge-js `5.8.0`. Docs at 95891eb1b. "run" = curl / Node WebSocket against the binary.

Re-verified for `centrifugo@v6.10.5` (2026-12-09): `git diff v6.10.4 v6.10.5` changes only `client.rate_limit` (new), `client.allowed_origins` enforcement on HTTP-based transports, the JWKS trailing-slash fix and configdoc doc tags; the centrifuge lib pin is unchanged. Docs at `7aadd0e6c`. Rows marked v6.10.5 were added then; the rest hold unchanged.

| Fact | Source |
|---|---|
| Transport sections, enable flags, handler_prefix defaults | internal/configtypes/types.go `WebSocket`, `SSE`, `HTTPStream`, `WebTransport`, `UniWebSocket`, `UniSSE`, `UniHTTPStream`, `UniGRPC`, `Emulation` |
| Endpoint registration, emulation auto-enabled, webtransport needs http3 (fatal text), internal vs external port routing | internal/app/mux.go (`can not enable webtransport without experimental HTTP/3`, handler flags) |
| Disabled transport / wrong path → 404; uni_http_stream GET → 405 | run (`/connection`, `/connection/uni_websocket` disabled, `/connection/sse` disabled, `/emulation` → 404; `/connection/uni_http_stream` GET → 405) |
| uni_sse GET with `cf_connect`, POST body; uni_http_stream POST only; uni_websocket `cf_connect` | internal/unisse/handler.go, unihttpstream/handler.go (`MethodPost`), uniws/handler.go (`connectUrlParam`); run (uni_sse, uni_http_stream connect pushes) |
| uni_websocket extra messages → bad request since v6.10.4 | docs/transports/uni_websocket.md "Ping" |
| ConnectRequest fields, push types, `{}` pings | docs/transports/uni_client_protocol.md; run |
| Failed uni connect → disconnect push 3500 / 3501 | run (`{"disconnect":{"code":3500,"reason":"invalid token"}}`, no params → 3501) |
| uni_grpc port 11000, `Consume` RPC | types.go `UniGRPC`; internal/unigrpc/unistream/unistream.proto |
| connect_code_to_http_response fields | types.go `ConnectCodeToHTTPResponse*` |
| centrifuge-js transport names, Protobuf import `centrifuge/build/protobuf` | centrifuge-js@5.8.0 src/types.ts `TransportName`; README.md "Protobuf support" |
| Emulation in js, rust, C# only; Dart/Swift/Java Protobuf-only | docs/transports/client_sdk.md feature matrix and "Protobuf and JSON formats" |
| `cf_ws_frame_ping_pong=true` | centrifuge handler_websocket.go; docs/transports/websocket.md |
| Origin check: empty list rejects requests with Origin, allows without; patterns; `*` warning; log texts | internal/app/origin.go; internal/origin tests (`*.example.com` without scheme); run (evil.com → 403 + info log; no Origin → 101) |
| HTTP transports: CORS headers only when allowed | internal/middleware/cors.go; mux.go (connChain, emulation chain) |
| ping 25s, pong 8s, ping > pong | types.go `PingPong`; docs/transports/overview.md |
| stale_close_delay 10s | types.go `Client.StaleCloseDelay` |
| websocket.message_size_limit 65536 | types.go `WebSocket.MessageSizeLimit` |
| Proxy requirements, no sticky sessions, fd note | docs/server/load_balancing.md "What a proxy must get right", "Bidirectional emulation and load balancing" |
| SockJS removed in v6 | docs/transports/sockjs.md |

## Review fixes 2026-12-01

| Fact | Source |
|---|---|
| Rust and C# fallback is HTTP-streaming only | centrifuge-rust v0.1.3 config.rs L33; centrifuge-csharp v0.1.1 Transports/ |
| v6.10.5: 403 for disallowed Origin (incl. `null`) on all connection endpoints incl. HTTP-based ones and `/emulation` | centrifugo@v6.10.5 internal/middleware/cors.go `Middleware`; internal/app/mux.go `NewCORS(checkOrigin, …)` for emulation and conn chains |
| v6.10.5: `Sec-Fetch-Site: same-origin` always allowed | centrifugo@v6.10.5 internal/app/origin.go `getCheckOrigin` |
| v6.10.5: cross-site navigate/no-cors requests → 403 unless `["*"]` | centrifugo@v6.10.5 internal/middleware/cors.go `isCrossSiteResourceRequest`; mux.go `!allowsAnyOrigin(cfg)` |
| v6.10.5: `*` warn text | centrifugo@v6.10.5 internal/app/origin.go `warnAllowedOriginsOnce` |
| Wildcard trusts every matching subdomain | docs `server/configuration.md` `client.allowed_origins` at 7aadd0e6c |
