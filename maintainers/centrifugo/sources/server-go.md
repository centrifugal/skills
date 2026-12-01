# Sources: server-go.md

All gocent paths at `gocent@v4.0.0` (working tree verified equal to the tag).
Examples compiled (`go vet`) and run against Centrifugo built from
`centrifugo@v6.10.4` on 2026-12-01.

| Fact | Source |
|---|---|
| Module path `github.com/centrifugal/gocent/v4`, Go 1.27 | `go.mod`; `README.md` version table |
| No dependencies; Centrifugo v6 | `README.md` intro and table |
| `gocent.New(gocent.Config{...})`, `Config` fields `APIEndpoint`, `APIEndpointFunc`, `APIKey`, `BearerTokenFunc`, `HTTPClient`, `RequestTimeout`, `Header`, `AutoBatch`, `OnRequest`, `BatchContext` | `client.go`: `Config`, `New` |
| `RequestTimeout` default 10 s, context only shortens | `client.go`: `Config.RequestTimeout` doc; `README.md` "Timeouts" |
| `DefaultHTTPClient()` | `client.go` |
| `AutoBatch{MaxInFlight, MaxBatchSize}` | `client.go`: `AutoBatch` |
| `Close(ctx)`, `ErrClosed` | `client.go`: `Client.Close`, `ErrClosed`; run: call after close matched `ErrClosed` |
| Endpoint ending in method refused with `ErrInvalidConfig` | run: `New` with `.../api/publish` |
| Payloads `jsontext.Value`; integers > 2^53 as strings | `api_gen.go` field types; `README.md` |
| `PublishRequest` fields incl. `IdempotencyKey`; `PublishResult{Offset, Epoch}`, `Position()` | `api_gen.go`; `pages.go` |
| Idempotency: same key returns same offset | run: two publishes with key `k1` both offset 1 |
| Key memory 5 min per channel; NATS ignores keys | `README.md` "Retries"; spec.md §5 |
| `Retryable`, `ExponentialBackoff(base, limit)`, `Wait(ctx, d)` | `retry.go`: `Retryable`; `broadcast_retry.go`: `ExponentialBackoff`, `Wait` |
| Retry loop shape | `README.md` "Retries" |
| `BroadcastResult{Channels, IdempotencyKey, Attempts, Replied}`, `Failed()`, `ChannelResult{Channel, Result, Err, Attempts}` | `broadcast.go` |
| `BroadcastFailedChannelsError{Failed, Total}`, `RetryableChannels()`; does not match parts | `broadcast.go`; run: `errors.Is(err, ErrUnknownChannel)` false, per-channel true |
| `BroadcastWithRetry(ctx, req, BroadcastRetryOptions{})`, default 2 attempts, `MaxAttempts`, `AttemptTimeout`, `OnAttemptErr` | `broadcast_retry.go`: `BroadcastRetryOptions`, `defaultMaxAttempts` |
| `Presence` → `Presence map[string]ClientInfo`; `PresenceStats` → `NumClients`, `NumUsers`; `History` with `Limit`, `Since StreamPosition`, `Reverse` | `api_gen.go` |
| History without history on namespace → 108 `ErrNotAvailable` | run against a config without history |
| `HistoryAll` iter.Seq2, `HistoryItem.Position()`, refuses `Limit < 1` and reverse | `pages.go`; run: 2 items with Limit 1 |
| `NewBatch(BatchOptions{Parallel})`, `Send`, `*Pending[T].Result()`, `ErrBatchSent`, `ErrBatchNotSent`, `BatchFailedCommandsError` | `batch.go`; run: 1 of 3 commands failed |
| `NewCommand(req)` → `Command{Method, Payload}`; payload is JSON object; validates | `command.go`; run: invalid publish wraps `ErrInvalidRequest` |
| `token.HMAC/RSA/ECDSA/Ed25519`, `WithKeyID` | `token/key.go` |
| `token.Connection`, `token.Subscription`, claim fields `ExpiresAt`, `NoExpiry`, `ConnectionExpiresAt`, `ConnectionNoExpiry`, `SubscriptionExpiresAt`, `SubscriptionNoExpiry`, `Channel` | `token/token.go`; run: missing expiry refused; token connected via uni_http_stream |
| `token.Handlers{OnError}`, `Connection`, `Subscription`, `JWKS`, `ErrForbidden` → 403 | `token/handlers.go`, `token/jwks.go`; run: 200 with user, 403 without |
| `token.APITokenSource{Key, Claims}`, `APIClaims`, `.Token` as `BearerTokenFunc` | `token/api.go`; `README.md` "Authentication" |
| `proxy.Handlers{OnError, MaxRequestBytes}` and method list | `proxy/handler.go` |
| `proxy.Error{Code, Message, Temporary}` 400–1999; `proxy.Disconnect{Code, Reason}` 4000–4999, 4500+ no reconnect, reason ≤ 32 bytes | `proxy/proxy_gen.go` |
| Connect proxy answer works | run: `client.proxy.connect` with `http_headers: ["X-User-Id"]` → connect ok; Disconnect 4501 delivered |
| Error sentinels and codes | `errors.go` vars |
| `ErrUnauthorized` on 401 | `errors.go`; run with wrong key |
| `HTTPError{StatusCode, Body, Header}` | `errors.go` |
| Any timeout matches `context.DeadlineExceeded` | `client.go`: `Config.HTTPClient` doc |
| 404 on PRO method means OSS | `README.md` "More"; spec.md §4.1 |
| Testing with httptest, `NewBatchResult`, `NewPending` | `README.md` "Testing"; `batch.go` |
| v3 used `Addr`, `Key` | `MIGRATING.md` |
| Client SDK for receiving: centrifuge-go | `README.md` intro |

## Review fixes 2026-12-01

| Fact | Source |
|---|---|
| Broadcast partial handling (`res.Replied`, `res.Failed()`, `*BroadcastFailedChannelsError.RetryableChannels()`) | gocent v4.0.0 README L175-200 |
| `HistoryRequest.Since` is `StreamPosition` (value); `HistoryItem` embeds `Publication` (`Data`, `Offset`) | api_gen.go L359, L366-374; pages.go L45-53 |
| All snippets + complete example `go vet` clean against v4.0.0 tag archive | local build at the tag (scratch project, not kept) |
