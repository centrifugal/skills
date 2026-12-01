# Sources: client-dart.md

All facts read at centrifuge-dart tag `v0.21.0` (git worktree of
the tag). Paths below are under `lib/`.

| Fact | Source |
|---|---|
| pub name `centrifuge`, version 0.21.0, SDK `>=3.7.0 <4.0.0`, deps `fixnum`, `protobuf`, `web_socket_channel` | pubspec.yaml |
| Exports (`Client`, `createClient`, `State`, config, errors, events, `Filter`, `FilterNode`, `Subscription`, `SubscriptionState`) | centrifuge.dart |
| `createClient(String url, [ClientConfig?])` | src/client.dart L18 |
| `ClientConfig` fields and defaults (timeout 10 s) | src/client_config.dart |
| headers: native on dart:io, emulated on web; `tlsSkipVerify` ignored on web | src/client_config.dart docs; README note |
| `Client` streams and methods | src/client.dart L21-117 |
| `connect()` throws `ConfigurationError` for bad URL; browsers accept http(s) and relative | src/client.dart L41-46, L251-254 |
| `connect()` returns after starting the attempt (not on connected) | src/client.dart `connect`, `_connect` L632-646 |
| `close()` closes streams; later calls throw `ClientClosedError` | src/client.dart L52-56, L304-338 |
| `newSubscription` throws `Exception` for duplicates | src/client.dart L469-475 |
| `removeSubscription` → `remove()`; closed subscription can't subscribe | src/client.dart L486-496; src/subscription.dart L197-206, L156-158 |
| Streams are synchronous broadcast; listener exceptions stop the client | src/event_controller.dart doc; README "Errors in event listeners" |
| Event classes and fields | src/events.dart |
| `SubscriptionConfig` fields, defaults, assert on delta+tagsFilter, `DeltaType` | src/subscription_config.dart |
| `Subscription` API | src/subscription.dart L17-54 |
| `Filter` helpers | src/filter.dart L63-113 |
| `StreamPosition(Int64, String)` | src/events.dart L426-433 |
| `UnauthorizedException([message])` stops; other getToken errors → `RefreshError` event + reconnect | src/error.dart L112-115; src/client.dart L663-680 |
| Subscription getToken refresh errors → `SubscriptionRefreshError` | src/subscription.dart L439-475 |
| Empty token: connect anonymous / refresh unauthorized / subscription unauthorized | src/client.dart L663-687, L1007-1012; src/subscription.dart L483-489, L594-605 |
| Error types; server errors as `Error.custom(code, message, temporary)` | src/error.dart; src/transport.dart L146 |
| No `setData`, batching, HTTP fallback | src/client.dart interface (absent); docs client_sdk.md matrix |
| Background advice | README "Usage in background" |

Compile check: a scratch package
(path dependency on the tag worktree, `http`, `fixnum`, `lints`
recommended), Dart 3.13.6. The full example and the `createClient`
snippet extracted verbatim from client-dart.md: `dart analyze` → no issues.
Trap checks (`StreamPosition(5, …)`, `publish(Map)`) give
`argument_type_not_assignable` errors as stated.

Not compiled: the Flutter `WidgetsBindingObserver` snippet (no Flutter SDK
on the machine); it uses only long-standing Flutter APIs
(`WidgetsBinding.instance.addObserver`, `didChangeAppLifecycleState`,
`AppLifecycleState.paused/resumed`). Not run against a live server.

## Review fixes 2026-12-01

| Fact | Source |
|---|---|
| `http: ^1.1.0` for the example's token fetch; example `dart analyze` clean against v0.21.0 tag | local build at the tag (scratch project, not kept) |
