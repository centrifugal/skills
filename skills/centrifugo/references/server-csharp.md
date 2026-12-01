# .NET server SDK: csharpcent (`Centrifugal.Cent`)

Contents: Install · Client · Publish and retry · Broadcast · Presence and history ·
Batch and commands · Tokens · Proxy and token endpoints · Errors · Complete example ·
Look up the rest offline · Traps

## Install

```sh
dotnet add package Centrifugal.Cent               # client, tokens, JWKS, commands, handler core
dotnet add package Centrifugal.Cent.AspNetCore    # AddCentClient, MapCentrifugo
```

csharpcent 0.3.x needs .NET 8 or newer. Namespaces: `Centrifugal.Cent` (client, requests, results, `EndpointHandlers`),
`Centrifugal.Cent.Tokens`, `Centrifugal.Cent.Proxy`. Proxy types share names with API types
(`PublishRequest`, `SubscribeResult`), so alias them: `using Proxy = Centrifugal.Cent.Proxy;`.

## Client

<!-- example: server-csharp-client lang=csharp sdk=csharpcent wrap=csharpcent-bare -->
```csharp
await using var client = new CentClient(new CentClientOptions
{
    ApiEndpoint = "http://localhost:8000/api",   // the base URL, not .../api/publish
    ApiKey = apiKey,                             // sent as X-API-Key
    RequestTimeout = TimeSpan.FromSeconds(5),    // default 10 s; cannot be turned off
});
```

- Create one client per process and share it. It is safe for concurrent use.
- ASP.NET Core: `builder.Services.AddCentClient(builder.Configuration.GetSection("Centrifugo"))`
  reads `ApiEndpoint`, `ApiKey`, `RequestTimeout` ("00:00:05") and `AutoBatch`. The overload
  `AddCentClient(o => { ... })` sets options in code. Inject `CentClient`. The client is closed
  when the application stops.
- `client.WithTimeout(TimeSpan.FromSeconds(30))` returns a view with another timeout; a
  `CancellationToken` only shortens a call.
- Each API method is `<Method>Async(<Method>Request, ct)`. Short forms:
  `PublishAsync(channel, data, ct)` and `BroadcastAsync(channels, data, ct)`.
- Payloads (`Data`, `Info`) take any object (serialized with camelCase names), a
  `JsonElement`/`JsonNode`, or `RawJson.Parse(text)`. A string is sent as a JSON string.
  Replies give payloads as `JsonElement?`; read one with `.Decode<T>()`.

## Publish and retry

Retry only with the same `IdempotencyKey`:

<!-- example: server-csharp-retry lang=csharp sdk=csharpcent deps=Microsoft.Extensions.Logging.Abstractions wrap=csharpcent -->
```csharp
var delay = Retry.ExponentialBackoff(TimeSpan.FromMilliseconds(100), TimeSpan.FromSeconds(5));
var request = new PublishRequest { Channel = "orders:42", Data = order, IdempotencyKey = "order-42-paid" };
for (var attempt = 1; ; attempt++)
{
    try { await client.PublishAsync(request, ct); break; }
    catch (CentException e) when (attempt < 3 && Retry.IsRetryable(e)) { await Task.Delay(delay(attempt), ct); }
}
```

`PublishResult` has `Offset`, `Epoch` and `Position`, a `StreamPosition`. Pass `Position` to
`HistoryRequest.Since` to read the publications that came after it.

## Broadcast

`BroadcastAsync` throws `BroadcastFailedChannelsException` when only some channels failed.
The exception holds `Failed` and `Result`. `Result.Channels` lists every channel in request order,
each with its `Channel`, `Result` or `Error`, and `Attempts`.

<!-- example: server-csharp-broadcast lang=csharp sdk=csharpcent deps=Microsoft.Extensions.Logging.Abstractions wrap=csharpcent -->
```csharp
try
{
    await client.BroadcastAsync(new BroadcastRequest { Channels = channels, Data = data, IdempotencyKey = key }, ct);
}
catch (BroadcastFailedChannelsException e)
{
    logger.LogWarning("broadcast failed in {Channels}", e.Failed.Select(c => c.Channel));
    var retry = e.Result.RetryableChannels(); // only these, with the same key
}
```

`BroadcastWithRetryAsync(request, new BroadcastRetryOptions { MaxAttempts = 3, AttemptTimeout = ... }, ct)`
retries only the channels that can still succeed, with one key (generated when the request has
none: `result.IdempotencyKey`). Default `MaxAttempts` = 2. If channels still fail after the last
attempt, it throws `BroadcastFailedChannelsException`.

## Presence and history

<!-- example: server-csharp-history lang=csharp sdk=csharpcent deps=Microsoft.Extensions.Logging.Abstractions wrap=csharpcent -->
```csharp
var presence = await client.PresenceAsync(new PresenceRequest { Channel = "chat:1" }, ct);
foreach (var (clientId, info) in presence.Presence) Console.WriteLine($"{info.User} {clientId}");
var stats = await client.PresenceStatsAsync(new PresenceStatsRequest { Channel = "chat:1" }, ct); // NumClients, NumUsers
var page = await client.HistoryAsync(new HistoryRequest { Channel = "chat:1", Limit = 10 }, ct);
StreamPosition? last = null; // pass as HistoryRequest.Since to resume later
await foreach (var item in client.HistoryAllAsync(new HistoryRequest { Channel = "chat:1", Limit = 100 }, ct))
{
    Console.WriteLine(item.Publication.Data); // your code
    last = item.Position;
}
```

Not enabled on the namespace → `CentApiException` with code 108 (`ErrorCodes.NotAvailable`).
Code 112 (`UnrecoverablePosition`): the stream epoch changed; read again from the start.

## Batch and commands

<!-- example: server-csharp-batch lang=csharp sdk=csharpcent deps=Microsoft.Extensions.Logging.Abstractions wrap=csharpcent -->
```csharp
var batch = client.NewBatch();                  // NewBatch(parallel: true) runs commands concurrently
var pub = batch.Publish(new PublishRequest { Channel = "news", Data = data });
var prs = batch.Presence(new PresenceRequest { Channel = "news" });
await batch.SendAsync(ct);                       // BatchFailedCommandsException if some failed
Console.WriteLine(pub.Result.Offset);
```

For outbox and Kafka consumers, `Command.Publish(request)` validates the request and returns
`{method, payload}`. Use `command.ToJson()` for a whole message. Use `command.Method` plus
`command.Payload` (a `JsonElement`, stored in a `jsonb` column) for an outbox table.

## Tokens

<!-- example: server-csharp-tokens lang=csharp sdk=csharpcent wrap=csharpcent-bare -->
```csharp
using Centrifugal.Cent.Tokens;
var key = SigningKey.Hmac(secret);   // = client.token.hmac_secret_key; also Rsa, ECDsa, FromPem, Ed25519
var conn = Token.Connection(key, new ConnectionClaims { User = "42", Expiry = Expiry.After(TimeSpan.FromHours(1)) });
var sub = Token.Subscription(key, new SubscriptionClaims { User = "42", Channel = "private:42", Expiry = Expiry.At(end) });
```

`Expiry` is required: `Expiry.After(span)`, `Expiry.At(time)`, or `Expiry.Never`.
Anyone holding the token can decode `Meta`. For JWKS, create asymmetric keys with a `keyId`
(`SigningKey.ECDsa(ecdsa, keyId: "2026-10")`).

## Proxy and token endpoints

```csharp
using Proxy = Centrifugal.Cent.Proxy;
var proxy = new Proxy.ProxyHandlers();
app.MapCentrifugo("/centrifugo/connect", proxy.Connect((request, context) =>
{
    var user = context.Request.GetHttpContext().Request.Cookies["session_user"]
        ?? throw new Proxy.ProxyDisconnectException(4501, "unauthorized");
    return Task.FromResult(new Proxy.ConnectResult { User = user });
}));
app.MapCentrifugo("/centrifugo/connection_token", new EndpointHandlers().ConnectionToken(context =>
{
    var user = context.Request.GetHttpContext().User.Identity?.Name ?? throw new EndpointForbiddenException();
    return Task.FromResult(Token.Connection(key, new ConnectionClaims { User = user, Expiry = Expiry.After(TimeSpan.FromMinutes(15)) }));
}));
```

- `ProxyHandlers` has `Connect`, `Refresh`, `Subscribe`, `Publish`, `Rpc`, `SubRefresh`, ...
- To answer, return a result, throw `ProxyErrorException(code, message)`, or throw
  `ProxyDisconnectException(code, reason)`. Returning `null` or throwing anything else answers 500.
- `EndpointForbiddenException` answers 403 (the client SDK stops); any other exception answers
  500 (the client SDK retries).

## Errors

The base class is `CentException`:

| Exception | Meaning |
|---|---|
| `CentApiException` | Centrifugo refused the request (`Code`, `ApiMessage`). Check `Code` against `ErrorCodes` (102 `UnknownChannel`, 108 `NotAvailable`, 111 `TooManyRequests`, ...). Never match on the message. |
| `CentHttpException` | A status other than 200. `CentUnauthorizedException` is the 401 case. |
| `CentTimeoutException`, `CentNetworkException` | Deadline or connection failure. Retryable. |
| `CentInvalidRequestException`, `CentInvalidConfigException` | Not sent, for example "publish: Channel is required". |
| `BroadcastFailedChannelsException`, `BatchFailedCommandsException` | Some parts failed. Check each part. |

## Complete example

<!-- example: server-csharp lang=csharp sdk=csharpcent -->
```csharp
// dotnet new console && dotnet add package Centrifugal.Cent
using Centrifugal.Cent;

await using var client = new CentClient(new CentClientOptions
{
    ApiEndpoint = "http://localhost:8000/api",
    ApiKey = Environment.GetEnvironmentVariable("CENTRIFUGO_API_KEY"),
});
try
{
    var res = await client.PublishAsync(new PublishRequest
    {
        Channel = "news:1", Data = new { text = "hello" }, IdempotencyKey = "news-1-hello",
    });
    Console.WriteLine($"offset {res.Offset}");
    await client.BroadcastAsync(["news:1", "news:2"], new { text = "hi" });
}
catch (BroadcastFailedChannelsException e)
{
    foreach (var c in e.Failed) Console.Error.WriteLine($"{c.Channel}: {c.Error!.Message}");
}
catch (CentApiException e) when (e.Code == ErrorCodes.UnknownChannel)
{
    Console.Error.WriteLine("namespace 'news' is not configured");
}
```

## Look up the rest offline

The package ships XML docs for every method, request field and option:
`~/.nuget/packages/centrifugal.cent/0.3.0/lib/net8.0/Centrifugal.Cent.xml` (the IDE shows them too).
`CentClient` methods are virtual, so tests can mock them (NSubstitute, Moq).

## Traps

- Wrong: `BroadcastAsync` inside the generic retry loop (`Retry.IsRetryable(e)` is true for a partial failure), or calling it again after `BroadcastFailedChannelsException` → Right: `BroadcastWithRetryAsync`, or retry `e.Result.RetryableChannels()` with the same key.
- Wrong: `new CentClient(...)` per request → Right: one shared client, or `AddCentClient` and inject it.
- Wrong: `catch (CentApiException e) when (e.Message.Contains("unknown"))` → Right: `when (e.Code == ErrorCodes.UnknownChannel)`.
- Wrong: `Data = jsonString` to send JSON text → Right: `Data = RawJson.Parse(jsonString)`; a plain string is sent as a JSON string.
- Wrong: `ConnectionClaims` without `Expiry` → Right: `Expiry.After(...)`, or `Expiry.Never` deliberately (else it does not compile).
- Wrong: `using Centrifugal.Cent.Proxy;` next to `Centrifugal.Cent` (ambiguous `PublishRequest`) → Right: `using Proxy = Centrifugal.Cent.Proxy;`.
- Wrong: throwing `CentUnauthorizedException` from a token endpoint → Right: `EndpointForbiddenException` (403).
- Wrong: `AddStandardResilienceHandler()` with default retries (re-sends POSTs) → Right: `o.Retry.DisableForUnsafeHttpMethods()`.
