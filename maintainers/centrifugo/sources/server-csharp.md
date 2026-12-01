# Sources: server-csharp.md

Repo `csharpcent` at tag `v0.3.0` (working tree verified equal to the tag) unless stated.
Paths are relative to `src/Centrifugal.Cent/` unless they start with another directory.
Examples were built against the NuGet packages `Centrifugal.Cent` 0.3.0 and
`Centrifugal.Cent.AspNetCore` 0.3.0, and run against Centrifugo v6.10.4 (built from tag) on
2026-12-01.

| Fact | Source |
|---|---|
| Package ids `Centrifugal.Cent`, `Centrifugal.Cent.AspNetCore`, version 0.3.0 | `Centrifugal.Cent.csproj` `PackageId`/`Version`; `../Centrifugal.Cent.AspNetCore/*.csproj`; NuGet flat container lists 0.1.0, 0.2.0, 0.3.0 |
| .NET 8+, TFMs net8.0/net10.0, AOT | csproj `TargetFrameworks`, `IsAotCompatible`; README version table |
| Centrifugo v6 support | README version table |
| Namespaces `Centrifugal.Cent`, `.Tokens`, `.Proxy`; `MapCentrifugo` in `Microsoft.AspNetCore.Builder`, `AddCentClient` in `Microsoft.Extensions.DependencyInjection` | `grep ^namespace` over `src/` |
| Proxy/API name clash, `using Proxy = ...` alias | README "Proxy"; `Generated/Proxy.g.cs` namespace |
| `CentClient`, `CentClientOptions` (`ApiEndpoint`, `ApiKey`, `RequestTimeout` default 10 s, `AutoBatch`, `HttpClient`, `OnRequest`, `BearerTokenFunc`) | `CentClientOptions.cs` |
| `AutoBatchOptions.MaxInFlight`, `MaxBatchSize` | `CentClientOptions.cs` |
| `AddCentClient(IConfiguration, ...)`, `AddCentClient(Action<CentClientOptions>)`; closed on app stop | `../Centrifugal.Cent.AspNetCore/ServiceCollectionExtensions.cs`; README |
| `WithTimeout`, `NewBatch(bool parallel = false)`, `CloseAsync` | `CentClient.cs:101,122,133` |
| Short forms `PublishAsync(channel, data, ct)`, `BroadcastAsync(channels, data, ct)` | `CentClient.cs:179,192` |
| Request fields `Channel` (required), `Data`, `IdempotencyKey`, `Channels` (required) etc. | `Generated/Api.g.cs` `PublishRequest`, `BroadcastRequest` |
| `PresenceResult.Presence` (dict of `ClientInfo` with `User`, `Client`), `PresenceStatsResult.NumClients/NumUsers`, `HistoryResult.Publications/Offset/Epoch`, `HistoryRequest.Limit/Since/Reverse` | `Generated/Api.g.cs` |
| `.Position` on results, `HistoryItem.Publication/Position`, `HistoryAllAsync` | `Pages.cs:15-75,125,171` |
| `HistoryAllAsync` refuses `Reverse` and `Limit` < 1 | README "Pages and stream positions" |
| Payload rules: camelCase (`JsonSerializerDefaults.Web`), string is a JSON string, `RawJson.Parse`, `Decode<T>()` | README "Payloads"; `Json/Payload.cs:39,130` |
| `Retry.IsRetryable`, `Retry.ExponentialBackoff(base, limit)` | `Exceptions.cs:294-365` |
| Idempotency key memory 5 min, NATS ignores keys | README "Retries"; spec 5 |
| Same key republish returns same offset (not published again) | ran: second publish with `order-42-paid` returned offset 1 again |
| `BroadcastFailedChannelsException.Failed/Result`, `BroadcastResult.Channels/RetryableChannels()/IdempotencyKey`, `ChannelResult.Channel/Result/Error/Attempts` | `Broadcast.cs:8-150` |
| Partial broadcast message text | ran: "broadcast: 1 of 3 channels failed, 2 got the publication: nope:x: centrifugo error 102: unknown channel" |
| `BroadcastWithRetryAsync`, `BroadcastRetryOptions.MaxAttempts` (default 2), `AttemptTimeout`, `OnAttemptError` (null = default backoff, throw stops → `CentRetryStoppedException`); throws `BroadcastFailedChannelsException` when channels still fail; generated key prefix `csharpcent-` | `Broadcast.cs:171-260`; ran (key `csharpcent-QJTC...`) |
| Batch: `batch.Publish(...)` returns `Pending<T>`, `SendAsync`, `BatchFailedCommandsException` | README "Broadcast and batch"; `Batch.cs:136`; ran |
| `Command.Publish(request)`, `Method`, `Payload` (`JsonElement`), `ToJson()` | `Command.cs:43-69`; `Generated/Methods.g.cs:895`; ran: `{"method":"publish","payload":{...}}` |
| Exceptions `CentException` (abstract base), `CentApiException.Code/ApiMessage/Temporary`, `CentHttpException`, `CentUnauthorizedException`, `CentTimeoutException`, `CentNetworkException`, `CentDecodeException`, `CentInvalidRequestException`, `CentInvalidConfigException`, `CentFunctionException`, `CentClosedException` | `Exceptions.cs:12-264` |
| `ErrorCodes` constants (100, 102, 104, 107, 108, 111, 112, 113) | `Exceptions.cs:63-90` |
| 401 → `CentUnauthorizedException`; empty channel → "publish: Channel is required" | ran |
| History in unknown namespace → `CentApiException` code 102 | ran |
| Code 108 when presence/history not enabled | spec 4.1; `ErrorCodes.NotAvailable` doc comment |
| `SigningKey.Hmac/Rsa/ECDsa/FromPem/Ed25519`, RSA < 2048 refused | `Tokens/SigningKey.cs`; README "Tokens"; CHANGELOG 0.3.0 |
| `Token.Connection`, `Token.Subscription`; `ConnectionClaims`/`SubscriptionClaims` fields; `Expiry.After/At/Never` required; `ConnectionExpiry`, `SubscriptionExpiry` | `Tokens/Token.cs:12-310` |
| Connection token verified by Centrifugo | ran `centrifugo checktoken`: "valid token for user 42"; `Expiry.Never` subscription token omits `exp` |
| `Jwks.Endpoint(keys)` refuses HMAC and keys without ID with `CentTokenException` | `Tokens/ApiTokens.cs:166-181`; ran: "an HMAC key in a JWKS: a secret is never published", "an ES256 key without an ID in a JWKS" |
| `ProxyHandlers` methods `Connect, Refresh, Subscribe, Publish, Rpc, SubRefresh, NotifyCacheEmpty, NotifyChannelState, MapPublish, MapRemove, SharedPollRefresh` | `Generated/Proxy.g.cs` / `Handlers/ProxyHandlers.cs` |
| Cache empty, channel state proxies PRO | spec 14 table ("cache empty (PRO)", "channel state (PRO)") |
| `ProxyErrorException(code, message, temporary)`, `ProxyDisconnectException(code, reason)`, ranges 400–1999 / 4000–4999, 4500+ no reconnect, reason ≤ 32 bytes, null → 500 | `Handlers/ProxyHandlers.cs:165-200`; README "Proxy" |
| `MapCentrifugo`, `GetHttpContext()` | `../Centrifugal.Cent.AspNetCore/CentrifugoEndpoints.cs:25,115` |
| Connect proxy with ASP.NET Core handler end to end; disconnect 4501 | ran: raw WebSocket connect got `subs` from `ConnectResult.Channels`; without header closed 4501 "unauthorized" |
| Headers reach proxy only when listed in `http_headers` | ran (header ignored until `client.proxy.connect.http_headers: ["X-User"]`); centrifugal.dev `docs/server/proxy.md` "Proxy HTTP headers" |
| `EndpointHandlers.ConnectionToken/SubscriptionToken/SharedPollSignature`, `EndpointForbiddenException` → 403 | `Handlers/EndpointHandlers.cs:29-184`; ran: 403 without user |
| Keep proxy internal, `static_headers` | README "Proxy"; spec 14 |
| Mocking: virtual methods, public constructors for results/exceptions; fake `HttpMessageHandler` reply shapes | README "Testing your code"; `Broadcast.cs` constructors |
| Resilience handler re-sends POSTs; `DisableForUnsafeHttpMethods` | README "HTTP client, tracing and metrics" |
| Integers past 2^53 as strings | README "Payloads"; spec 3.4 |

## Review fixes 2026-12-01

| Fact | Source |
|---|---|
| `HistoryRequest.Since` is `StreamPosition?`; `item.Position` property | csharpcent v0.3.0 Generated/Api.g.cs L783; Pages.cs |
| Presence/history and broadcast snippets built against Centrifugal.Cent 0.3.0 | local build at the tag (scratch project, not kept) |
