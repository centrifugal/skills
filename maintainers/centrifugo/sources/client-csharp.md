# Sources: references/client-csharp.md

Repo `centrifugal/centrifuge-csharp`, tag `v0.1.1` (commit cb435ce). NuGet
`Centrifugal.Centrifuge` versions include 0.1.1 (nuget flat container).
Sources: `src/Centrifugal.Centrifuge/`.

| Fact | Source |
|---|---|
| PackageId, target frameworks | `Centrifugal.Centrifuge.csproj` |
| Protobuf only, `ReadOnlyMemory<byte>` payloads | `README.md` ("Working with JSON Data"), `EventArgs.cs` |
| Constructors (endpoint or `CentrifugeTransportEndpoint[]`) | `Client.cs`, `TransportEndpoint.cs`, `Enums.cs` (`CentrifugeTransportType`) |
| `CentrifugeClientOptions` properties and defaults (Name "csharp", reconnect 200ms/20s, Timeout 5s, ping 10s) | `ClientOptions.cs` |
| `Headers` are emulated (connect request) | `ClientOptions.cs` doc; `Client.cs` (`request.Headers.Add` on connect request) |
| Proxy `emulated_headers` option | centrifugal.dev `docs/server/proxy.md` "HTTP headers emulation" |
| Client members, events, `DisposeAsync`/`Dispose` behaviour | `Client.cs` |
| Event args properties | `EventArgs.cs` |
| `CentrifugeSubscriptionOptions` properties (resubscribe 500ms/20s, `Delta` string, `GetState`) | `SubscriptionOptions.cs` |
| Subscription members, `Dispose` | `Subscription.cs` |
| `CentrifugeFilterNodeBuilder` methods | `FilterNodeBuilder.cs` |
| Exceptions; server errors via `CentrifugeException.FromReply` | `Exceptions.cs`; `Client.cs` |
| State enums, code constant classes | `Enums.cs` |
| History options and results | `HistoryOptions.cs`, `Results.cs` |
| Empty subscription token => unauthorized | `Subscription.cs` (`string.IsNullOrEmpty(token)` paths) |
| Event loop/threading rules, deadlocks, async void, TaskCompletionSource, exceptions -> code 2 | `README.md` "Event Handlers and Callbacks" |
| Batching | `README.md` "Command Batching", "Design Notes" |
| Blazor WASM `AddCentrifugeClient`, Unity install/threading/TLS/WebGL | `README.md`; `ServiceCollectionExtensions.cs` |
| MAUI listed as supported | `README.md` "Platform Support" |

Not from the SDK: `MainThread.BeginInvokeOnMainThread` (MAUI API) and the
mobile background advice (same OS behaviour as `centrifuge-java` README
"Usage in background").

Verification: example built (`dotnet build`, SDK 10.0.100, net10.0) with a
ProjectReference to the tag worktree, and run against Centrifugo v6.10.4
(connected over websocket, received publication; Ctrl+C -> DisposeAsync
emitted unsubscribed 2 and disconnected 0). Unity/MAUI/Blazor not exercised.

## Review fixes 2026-12-01

| Fact | Source |
|---|---|
| Sync throw → disconnect BadProtocol (2), no reconnect; async void throw after await crashes | csharp v0.1.1 Client.cs L2150-2165; README L171 |
| Example built against NuGet Centrifugal.Centrifuge 0.1.1 | local build at the tag (scratch project, not kept) |
