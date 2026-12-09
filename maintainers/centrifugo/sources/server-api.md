# Sources: server-api.md

Centrifugo source: `centrifugo@v6.10.4` (worktree of the tag; binary built from it, runs on ports 18000+ on 2026-12-01). centrifuge lib: `github.com/centrifugal/centrifuge@v0.40.2-0.20261130164511-7cc792c292fb` (go.mod of the tag). Docs: `centrifugal.dev/docs` at 95891eb1b. "run" = observed with the v6.10.4 binary.

Re-verified for `centrifugo@v6.10.5` (2026-12-09): `git diff v6.10.4 v6.10.5` changes only `client.rate_limit` (new), `client.allowed_origins` enforcement on HTTP-based transports, the JWKS trailing-slash fix and configdoc doc tags; the centrifuge lib pin is unchanged. Docs at `7aadd0e6c`. Rows marked v6.10.5 were added then; the rest hold unchanged.

| Fact | Source |
|---|---|
| `/api/<method>` routes list | internal/api/handler.go `Routes` |
| Legacy `POST /api` with method/params still served | internal/app/mux.go (`apiHandler.OldRoute()`); internal/api/handler_legacy.go; run |
| Auth header/Authorization apikey/query; 401 empty | internal/middleware/auth.go; run (all three accepted; no key → 401) |
| 405 non-POST, 404 unknown path, 413 body too large, 400 bad JSON / empty body | middleware.Post (run 405), run (404, 400 "Bad Request" for empty info body); api/handler.go `handleReadDataError`, `handleUnmarshalError` |
| Keys case-insensitive, unknown ignored | docs/server/server_api.md "HTTP API"; run (`Channel` accepted, `idempotencyKey` ignored → new offset) |
| max_request_body_size 33554432 | configdoc |
| Error codes, temporary flags, HTTP/gRPC mapping | internal/apiproto/errors.go `MapErrorToHTTPCode`, `MapErrorToGRPCCode`; api.go `toAPIErr` |
| 113 not used in OSS | grep api.go (only in mapping) |
| Transport error mode, header `X-Centrifugo-Error-Mode` | api/handler.go `useTransportErrorMode`; configdoc `http_api.error_mode`; run (404 + bare error body) |
| Server API skips permissions; namespace must exist | api.go methods (ChannelOptions found check only) |
| Method request/result fields | internal/apiproto/api.proto messages |
| publish errors: missing data 107, json format 107, map ns 107 | api.go Publish; config/format.go; run |
| history limit 0 / -1, 112 for bad since | api.proto `HistoryRequest.limit` comment; run (limit 0 → empty publications; bad epoch → 112) |
| history/presence off → 108 | api.go History/Presence; run (presence on sp:1 → 108 in batch) |
| disconnect default force-no-reconnect; custom code | api.go Disconnect; run (close 4000 "bye") |
| subscribe push data, unsubscribe push | run (client received subscribe push with data, unsubscribe code 2000) |
| presence/presence_stats/channels/info/history shapes | run (outputs copied) |
| OSS rpc → 104 | api.go RPC (no extensions in OSS); run |
| batch sequential/parallel, unknown command 104 | api.go `Batch`, `processCmd`; docs server_api.md "batch"; run |
| broadcast per-channel responses | api.go Broadcast; run (outputs copied) |
| idempotency 5 min, brokers, NATS ignores | api.proto `PublishRequest.idempotency_key` comment; docs server_api.md; run (same offset returned) |
| gRPC service/package, RPC names, metadata auth, no auth without key | api.proto; internal/api/grpc.go `GRPCKeyAuth`, `authorize`; app/grpc.go |
| gRPC options | configdoc `grpc_api.*` |
| Buf apiproto, Connect unsupported | docs/server/server_api.md "Integration with Buf schema registry" |
| Map/shared poll methods, fields, 107 on wrong namespace | api.proto; api.go MapPublish/SharedPollPublish; run (map_stats on stream ns → 107) |
| Map experimental since v6.8.0 | docs/server/map_subscriptions.md, shared_poll.md |
| PRO-only methods/fields | api.proto comments ("Centrifugo PRO only") |
| Server SDK benefits | docs/server/server_api.md "HTTP API libraries" |

## Review fixes 2026-12-01

| Fact | Source |
|---|---|
| `map_publish` has `stream_data`, `b64stream_data`, `score` ("currently not used by the server API") | centrifugo v6.10.4 internal/apiproto/api.proto L1782-1820 |
