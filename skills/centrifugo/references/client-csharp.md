# centrifuge-csharp (.NET, MAUI, Blazor, Unity)

Exact API of the `Centrifugal.Centrifuge` NuGet package 0.1.1.

Contents: Install · Client and options · Events · Subscriptions · Calls and
results · Errors · Tokens · Threading · Platforms · Example · Look up the rest
offline · Traps

## Install

```bash
dotnet add package Centrifugal.Centrifuge
```

Namespace `Centrifugal.Centrifuge`. Targets `netstandard2.1`, `net6.0`,
`net8.0`, `net9.0`, `net10.0`. The wire protocol is always Protobuf; payloads
are `ReadOnlyMemory<byte>` (send JSON as UTF-8 bytes,
`JsonSerializer.SerializeToUtf8Bytes(obj)`; read with
`JsonSerializer.Deserialize<T>(e.Data.Span)`).

## Client and options

```csharp
var client = new CentrifugeClient("wss://host/connection/websocket", options); // options may be null
var client = new CentrifugeClient(new[] {
    new CentrifugeTransportEndpoint(CentrifugeTransportType.WebSocket, "wss://host/connection/websocket"),
    new CentrifugeTransportEndpoint(CentrifugeTransportType.HttpStream, "https://host/connection/http_stream"),
}, options); // fallback in order
```

`CentrifugeClientOptions` properties:

| Property | Type | Default |
|---|---|---|
| `Token` | `string?` | connection token |
| `GetToken` | `Func<Task<string>>?` | fetch/refresh connection token |
| `Data` | `ReadOnlyMemory<byte>` | connect data |
| `Timeout` | `TimeSpan` | 5s (transport open, wait for connection, each reply) |
| `Logger` | `ILogger?` | debug logs |
| `Headers` | `Dictionary<string,string>?` | emulated: sent in the connect frame, not as HTTP headers (Centrifugo v6+); forwarded to a proxy only if listed in its `emulated_headers` |
| `EmulationEndpoint` | `string?` | HTTP-streaming command URL, default `/emulation` on the same host |

Others (reconnect delays, `Name`, `JSRuntime`): see the XML docs below.
Invalid options throw `CentrifugeConfigurationException` from the constructor.

`CentrifugeClient` (implements `IDisposable`, `IAsyncDisposable`):

| Member | Notes |
|---|---|
| `Connect()` / `Disconnect()` | `void`, return at once |
| `ReadyAsync(TimeSpan? timeout = null, CancellationToken ct = default)` | wait until connected |
| `State` | `CentrifugeClientState.Disconnected`, `Connecting`, `Connected` |
| `SetToken(string?)`, `SetData(ReadOnlyMemory<byte>)`, `SetHeaders(Dictionary<string,string>?)` | |
| `NewSubscription(channel, CentrifugeSubscriptionOptions? = null)` | throws `CentrifugeDuplicateSubscriptionException` |
| `GetSubscription(channel)` / `RemoveSubscription(sub)` | registry |
| `PublishAsync(channel, data, ct)` | `Task` |
| `HistoryAsync(channel, CentrifugeHistoryOptions? = null, ct)` | `Task<CentrifugeHistoryResult>` |
| `PresenceAsync(channel, ct)` / `PresenceStatsAsync(channel, ct)` | |
| `RpcAsync(method, data, ct)` | `Task<CentrifugeRpcResult>` (`.Data`) |
| `DisposeAsync()` / `Dispose()` | unsubscribe all (code 2), disconnect, close transport |

## Events

Standard .NET events, `EventHandler<TArgs>`:

| Client event | Args |
|---|---|
| `Connecting` | `CentrifugeConnectingEventArgs` (`Code`, `Reason`) |
| `Connected` | `CentrifugeConnectedEventArgs` (`ClientId`, `Transport`, `Data`) |
| `Disconnected` | `CentrifugeDisconnectedEventArgs` (`Code`, `Reason`) |
| `Error` | `CentrifugeErrorEventArgs` (`Type`, `Code`, `Message`, `Temporary`, `Exception`) |
| `StateChanged` | `CentrifugeStateEventArgs` (`OldState`, `NewState`) |
| `Publication`, `Join`, `Leave` | server-side subscriptions: `CentrifugePublicationEventArgs`, `CentrifugeJoinEventArgs`, `CentrifugeLeaveEventArgs` |
| `ServerSubscribing`, `ServerSubscribed`, `ServerUnsubscribed` | server-side subscriptions (`Channel`, ...) |

| Subscription event | Args |
|---|---|
| `Subscribing` | `CentrifugeSubscribingEventArgs` (`Code`, `Reason`) |
| `Subscribed` | `CentrifugeSubscribedEventArgs` (`WasRecovering`, `Recovered`, `Recoverable`, `Positioned`, `StreamPosition`, `Data`) |
| `Unsubscribed` | `CentrifugeUnsubscribedEventArgs` (`Code`, `Reason`) |
| `Publication` | `CentrifugePublicationEventArgs` (`Channel`, `Data`, `Info`, `Offset` (`ulong?`), `Tags`) |
| `Join` / `Leave` | `Channel`, `Info` (`CentrifugeClientInfo`: `Client`, `User`, `ConnInfo`, `ChanInfo`) |
| `Error` | `CentrifugeErrorEventArgs` |
| `StateChanged` | `CentrifugeSubscriptionStateEventArgs` |

## Subscriptions

`CentrifugeSubscriptionOptions`: `Token`, `GetToken`
(`Func<string, Task<string>>?`, argument is the channel), `Data`,
`Recoverable`, `Positioned`, `JoinLeave` (`bool`), `Since`
(`CentrifugeStreamPosition?`, `new CentrifugeStreamPosition(offset, epoch)`),
`Delta` (`"fossil"`), `TagsFilter` (`CentrifugeFilterNodeBuilder.Eq/In/And/Or/Not/...`),
`GetState` (`Func<string, Task<CentrifugeStreamPosition>>?`, Centrifugo >= 6.8).

`CentrifugeSubscription` (`IDisposable`): `Channel`, `State`
(`CentrifugeSubscriptionState.Unsubscribed`, `Subscribing`, `Subscribed`),
`Subscribe()` / `Unsubscribe()` (`void`), `ReadyAsync(...)`,
`SetData(...)`, `SetTagsFilter(...)`, `PublishAsync(data, ct)`,
`HistoryAsync(options, ct)`, `PresenceAsync(ct)`, `PresenceStatsAsync(ct)`,
`Dispose()` (remove for good; same as `client.RemoveSubscription(sub)`).
Calls wait until subscribed, up to `Timeout`.

## Calls and results

- `CentrifugeHistoryOptions { Limit = 10, Since = pos, Reverse = true }`;
  `Limit` null/0 returns only the position. `CentrifugeHistoryResult`:
  `Publications` (`CentrifugePublicationEventArgs[]`), `Offset`, `Epoch`.
- `CentrifugePresenceResult.Clients` (`IReadOnlyDictionary<string, CentrifugeClientInfo>`),
  `CentrifugePresenceStatsResult.NumClients` / `NumUsers` (`uint`).

## Errors

`CentrifugeException` (`Code`, `Temporary`, `Message`) is the base for:
`CentrifugeUnauthorizedException`, `CentrifugeTimeoutException`,
`CentrifugeConfigurationException`, `CentrifugeDuplicateSubscriptionException`
(`Channel`), `CentrifugeGetStateException`. Server error replies arrive as
`CentrifugeException` with the server code (e.g. 103). A
`CentrifugeTimeoutException` on a call means the command may or may not have
reached the server.

## Tokens

- Throw `CentrifugeUnauthorizedException` from `GetToken` to stop (code 1);
  other exceptions are retried with backoff.
- A subscription `GetToken` returning an empty string means unauthorized.
- Refresh before `exp` is automatic when `GetToken` is set.

## Threading

- Handlers run synchronously, one at a time, in event order, on a
  thread-pool or transport thread, not the UI thread.
- Never block on SDK tasks in a handler (`.Wait()`, `.Result`,
  `.GetAwaiter().GetResult()`, `Dispatcher.Invoke`): deadlock. Use `async`
  handlers with `await` (body in `try/catch`), and post to the UI thread
  asynchronously.
- A `TaskCompletionSource` completed from a handler needs
  `TaskCreationOptions.RunContinuationsAsynchronously`.

## Platforms

- **MAUI / WPF / WinForms:** post UI updates to the UI thread; on mobile
  `Disconnect()` in background, `Connect()` on return.
- **Blazor WebAssembly:** call `builder.Services.AddCentrifugeClient();` in
  `Program.cs` (browser transports via JS interop). Blazor Server needs nothing.
- **Unity** (2021.2+, `netstandard2.1`): install with NuGetForUnity (or copy
  the package DLL and its dependencies). Handlers run off the main thread:
  enqueue into a `ConcurrentQueue` and drain in `Update()`. WebGL is not
  supported. Call `client.Dispose()` in `OnDestroy`.

## Example

Console app (`net10.0`), built and run against Centrifugo v6.10.4.

<!-- example: client-csharp lang=csharp sdk=centrifuge-csharp -->
```csharp
using System;
using System.Net;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Centrifugal.Centrifuge;

const string Backend = "http://localhost:3000"; // your app backend issuing tokens
var http = new HttpClient();

async Task<string> FetchToken(string url)
{
    using var resp = await http.GetAsync(url);
    if (resp.StatusCode is HttpStatusCode.Unauthorized or HttpStatusCode.Forbidden)
        throw new CentrifugeUnauthorizedException(); // stop: no retries
    resp.EnsureSuccessStatusCode(); // other exceptions: the SDK retries with backoff
    using var doc = JsonDocument.Parse(await resp.Content.ReadAsStringAsync());
    return doc.RootElement.GetProperty("token").GetString()!;
}

await using var client = new CentrifugeClient("ws://localhost:8000/connection/websocket", new CentrifugeClientOptions
{
    GetToken = () => FetchToken($"{Backend}/centrifugo/connection_token"),
});
client.Connecting += (_, e) => Console.WriteLine($"connecting: {e.Code} {e.Reason}");
client.Connected += (_, e) => Console.WriteLine($"connected: {e.ClientId} over {e.Transport}");
client.Disconnected += (_, e) => Console.WriteLine($"disconnected: {e.Code} {e.Reason}");
client.Error += (_, e) => Console.WriteLine($"client error ({e.Type}): {e.Code} {e.Message}");

var sub = client.NewSubscription("chat:index", new CentrifugeSubscriptionOptions
{
    Recoverable = true,
    GetToken = channel => FetchToken($"{Backend}/centrifugo/subscription_token?channel={Uri.EscapeDataString(channel)}"),
}); // throws CentrifugeDuplicateSubscriptionException if the channel is registered
sub.Subscribed += (_, e) =>
{
    if (e.WasRecovering && !e.Recovered)
        Console.WriteLine("missed publications lost: reload state from the backend");
};
sub.Unsubscribed += (_, e) => Console.WriteLine($"unsubscribed: {e.Code} {e.Reason}");
sub.Error += (_, e) => Console.WriteLine($"subscription error ({e.Type}): {e.Code} {e.Message}");
sub.Publication += (_, e) =>
    Console.WriteLine($"publication offset={e.Offset} data={Encoding.UTF8.GetString(e.Data.Span)}");

sub.Subscribe(); // void: returns at once
client.Connect(); // void: returns at once

try
{
    await sub.PublishAsync(Encoding.UTF8.GetBytes("{\"text\":\"hello\"}")); // waits until subscribed
}
catch (CentrifugeException ex)
{
    Console.WriteLine($"publish failed: {ex.Code} {ex.Message} (temporary: {ex.Temporary})");
}

var stop = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
Console.CancelKeyPress += (_, e) => { e.Cancel = true; stop.TrySetResult(true); };
await stop.Task;
// DisposeAsync (await using) unsubscribes, disconnects and closes the transport.
```

## Look up the rest offline

The package ships compiled DLLs with XML docs, no sources:
`~/.nuget/packages/centrifugal.centrifuge/0.1.1/lib/<tfm>/Centrifugal.Centrifuge.xml`
lists every public member with its summary (grep for
`CentrifugeClientOptions.` or `CentrifugeSubscription.`).

## Traps

- Wrong: `Install-Package Centrifuge` / `using Centrifuge;` → Right: package
  and namespace `Centrifugal.Centrifuge`, types prefixed `Centrifuge*`
  (`CentrifugeClient`, not `Client`).
- Wrong: `await client.ConnectAsync()` / `await sub.SubscribeAsync()` →
  Right: `Connect()` / `Subscribe()` are `void`; `await client.ReadyAsync()` /
  `sub.ReadyAsync()`.
- Wrong: `client.PublishAsync(channel, "text")` → Right:
  `ReadOnlyMemory<byte>` data: `Encoding.UTF8.GetBytes(...)`.
- Wrong: `client.Publication` for a client-side subscription → Right:
  `sub.Publication`; the client event is for server-side subscriptions.
- Wrong: `client.Subscribed` → Right: `client.ServerSubscribed`
  (server-side) or `sub.Subscribed`.
- Wrong: touching UI controls or Unity objects in handlers → Right: marshal
  to the UI/main thread.
- Wrong: `Delta = DeltaType.Fossil` → Right: `Delta = "fossil"` (string).
- Wrong: `Headers` expecting HTTP upgrade headers → Right: they are emulated
  (connect frame); list them in the proxy's `emulated_headers` (e.g.
  `client.proxy.connect.emulated_headers`).
- Wrong: returning `""` from `GetToken` on 401/403 → Right: throw
  `CentrifugeUnauthorizedException`.
- Wrong: `new CentrifugeHistoryOptions()` expecting publications → Right: set `Limit`.
- Wrong: `Disconnect()` as final shutdown → Right: `await using var client =
  ...` or `DisposeAsync()` (also unsubscribes, closes the transport).
- Wrong: Blazor WASM without `AddCentrifugeClient()` → Right: call it;
  otherwise browser transports are unavailable.
