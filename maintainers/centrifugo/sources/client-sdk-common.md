# Sources: client-sdk-common.md

SDK facts read at tags: centrifuge-js `5.8.0`, centrifuge-swift `0.11.0`,
centrifuge-dart `v0.21.0` (scratch worktrees), plus spot checks with
`git grep`/`git show` at centrifuge-java `0.8.1`, centrifuge-go `v0.13.0`,
centrifuge-python `0.7.0`, centrifuge-rust `v0.1.3`, centrifuge-csharp
`v0.1.1`. Docs: centrifugal.dev `main` @ 95891eb1b
(`docs/transports/client_api.md`, `client_sdk.md`, `docs/server/*`).
Server behaviour: centrifugo `v6.10.4` worktree and its pinned centrifuge
module (`v0.40.2-0.20261130164511-7cc792c292fb`, Go module cache).

Re-verified for `centrifugo@v6.10.5` (2026-12-09): `git diff v6.10.4 v6.10.5` changes only `client.rate_limit` (new), `client.allowed_origins` enforcement on HTTP-based transports, the JWKS trailing-slash fix and configdoc doc tags; the centrifuge lib pin is unchanged. Docs at `7aadd0e6c`. Rows marked v6.10.5 were added then; the rest hold unchanged.

| Fact | Source |
|---|---|
| Install names: npm `centrifuge`; pub `centrifuge`; SPM URL + product `SwiftCentrifuge`, pod `SwiftCentrifuge`; Maven `io.github.centrifugal:centrifuge-java`; Go module path; `pip install centrifuge-python`; crate `centrifuge-client` imported as `centrifuge`; NuGet `Centrifugal.Centrifuge` | js package.json; dart pubspec.yaml; swift Package.swift, SwiftCentrifuge.podspec, README; java README "Installation"; go go.mod; python pyproject.toml `name`, README; rust README lines 23-27; csharp README line 64 |
| Wire formats (Dart/Swift/Java Protobuf only; Go JSON/Protobuf; Rust Protobuf default) | docs client_sdk.md "Protobuf and JSON formats"; go client.go `NewJsonClient`/`NewProtobufClient`; swift WebSocket/*.swift `centrifuge-protobuf` subprotocol |
| Client states and transitions, `closed` only where resources need release | docs client_api.md "Client connection states" |
| closed per SDK: Java `ClientState.CLOSED`; Go `StateClosed`, `Close()`; Rust `State::Closed`; Dart `close()` + `ClientClosedError`, `State` has 3 values; C# `Dispose`/`DisposeAsync`; Python `ClientState` 3 values | java ClientState.java; go client.go L28, L262; rust crates/centrifuge-client/src/calls.rs L131; dart client.dart L16, L56; csharp Client.cs L2200-2221; python client.py L264 |
| Client-side connecting/disconnected/subscribing/unsubscribed codes | js src/codes.ts; swift Codes.swift; dart codes.dart (identical numbers) |
| Backoff defaults 500 ms / 20 s; `maxServerPingDelay` 10 s | js centrifuge.ts `defaults` L64-86; swift Client.swift `CentrifugeClientConfig.init`; dart client_config.dart |
| Reconnect for 3000-3499, 4000-4499; terminal otherwise | docs client_api.md "Disconnect codes"; swift Codes.swift `interpretCloseCode` |
| getToken called when token empty, on refresh (TTL), after 109 | js centrifuge.ts `_startReconnecting` L1441-1442, `_refresh`, refresh timer `ttlMilliseconds(result.ttl)` L2176; README "Connection Token" |
| `""` from connection getToken: initial → connect with empty token; refresh → `_failUnauthorized` | js centrifuge.ts L1468 (`token == null` check only) and L2083 (`!token`); swift Client.swift startAttempt (no empty check) and refresh L1301; dart client.dart L663-687 and L1007 (comment "an empty token on the initial connect still means connect as anonymous"); java Client.java ~L936 (only `null` rejected) |
| `client.allow_anonymous_connect_without_token` | docs server/configuration.md L797 |
| Unauthorized signals per SDK | js `UnauthorizedError` (centrifuge.ts L117, L1496); dart error.dart L112, client.dart L641; swift Client.swift `CentrifugeError.unauthorized` L811; java TokenCallback.java `Done(Throwable, String)`, UnauthorizedException.java, Client.java L928; go errors.go L25, client.go L1353; python exceptions.py, client.py L894; rust crates/centrifuge-client/src/error.rs L87-92; csharp Exceptions.cs L38, ClientOptions.cs L22 |
| Missing getToken on expiry → configuration error + unauthorized | js centrifuge.ts `_getToken` L2038-2054; swift Client.swift L789-795; dart client.dart L652-661 |
| Duplicate subscription errors | js centrifuge.ts L252-256; dart client.dart L469-475; swift Client.swift L388 `.duplicateSub`; java DuplicateSubscriptionException.java; go errors.go L22; python exceptions.py L12; rust error.rs L27; csharp Exceptions.cs L95 |
| Temporary vs permanent subscribe errors; permanent → unsubscribed with server code | js subscription.ts `_subscribeError` L1322-1360 |
| Unsubscribe codes ≥ 2500 resubscribe | docs client_api.md "Unsubscribe codes" |
| `unsubscribe()` keeps position; removed subscription can't subscribe again | docs client_api.md "Subscription recovery state"; js subscription.ts `subscribe` L234-240; swift Client.swift `removeSubscription` doc; dart subscription.dart `remove()` L197-206 |
| 105 when channel already subscribed (incl. server-side) | centrifuge module client.go `ErrorAlreadySubscribed` checks on `c.channels` L4612-4630; docs server/codes.md 105 |
| getToken set → token fetched for any channel | js subscription.ts `_usesToken` L463, `_canSubscribeWithoutGettingToken` L741; swift Subscription.swift `continueResubscribe` L608; dart subscription.dart L594 |
| Subscription `""` token → unauthorized | js subscription.ts L863, L1519; swift Subscription.swift L617; dart subscription.dart L483, L600; docs client_api.md "Subscription token" |
| Recovery/positioning options need `allow_recovery`/`allow_positioning`/history permission or `force_*`; join/leave needs `join_leave` + presence permission or `force_push_join_leave` | docs server/channels.md L198-212, L324-354 |
| `wasRecovering`/`recovered` meaning and app action | docs client_api.md "Subscription recovery state"; docs server/history_and_recovery.md L103-112 |
| getState semantics | docs client_api.md "Subscription getState"; js types.ts `SubscriptionOptions.getState` JSDoc; swift Subscription.swift `stateGetter` doc; dart subscription_config.dart; matrix row verified by grep in java/go/python/rust/csharp |
| `since: {}` cache recovery (JS) | docs server/cache_recovery.md L42-46; js subscription.ts `_setOptions` |
| Publication context fields | docs client_api.md "Listen to channel publications"; js types.ts `PublicationContext`; swift Delegate.swift `CentrifugePublicationEvent`; dart events.dart `PublicationEvent` |
| Server-side subscription events and client-level methods | docs client_api.md "Server-side subscriptions" |
| RPC needs `rpc.proxy` + `rpc.without_namespace.proxy_enabled`; else 104 | docs server/proxy.md "Client RPC proxy"; centrifugo v6.10.4 internal/client/handler.go L708, internal/proxy/rpc_handler.go L72 |
| `send` goes nowhere in Centrifugo | centrifugo v6.10.4: no `OnMessage` handler registered (grep); dart client.dart comment on `send` |
| History `limit` 0 / -1 / reverse + since semantics | docs server/history_and_recovery.md "History iteration API" |
| delta needs `allowed_delta_types`; tags filter needs `allow_tags_filter`; ops list | docs server/channels.md L476-478, L558-562; js types.ts `FilterComparisonOperator`; delta+filter error: js subscription.ts `_setOptions`, swift Client.swift L389, dart subscription_config.dart assert |
| Error code list | docs server/codes.md |
| 3014 / 2502 state invalidated | js codes.ts comments; swift Codes.swift; docs server/codes.md L197-204, L320-327 |
| Feature matrix | docs client_sdk.md tables; spot check counts (`git grep -c`): getState/tags filter/delta present in java, go, python, rust, csharp at tags; batching/map/shared poll only in js (js centrifuge.ts); headers emulation: dart client_config.dart doc, docs server/proxy.md L209 |
| Real upgrade headers: Swift `URLRequest` headers; Dart VM | swift Client.swift L302-305; dart client_config.dart `headers` doc |
| Emulated headers forwarded only via `emulated_headers` | docs server/proxy.md L136, L205-230; centrifugo v6.10.4 internal/app/proxy.go |
| Throwing handler → disconnect code 2, no reconnect (JS, Dart) | js centrifuge.ts `_handlerFailed` L1810; js README "Errors in callbacks"; dart README "Errors in event listeners" |
| Mobile background advice | docs client_api.md "SDK common best practices"; swift README, dart README "Usage in background" |

Not verified: `ready()` availability outside JS/Dart.

## Review fixes 2026-12-01

| Fact | Source |
|---|---|
| Handler exception → error then disconnected code 2, no reconnect: JS, Dart, Python, Java, C# (sync), Rust (panic) | js centrifuge.ts `_handlerFailed`; dart client.dart L1293-1306; python 0.7.0 client.py L633-654; java 0.8.1 Client.java `reportUncaught` L240, `handleDispatchError` L256-260; csharp v0.1.1 Client.cs `HandlerFailed` L2150-2165, README L171 (async void crash); rust v0.1.3 dispatch.rs `catch_unwind`, centrifuge-client-core machine/mod.rs L1277-1282 (`BAD_PROTOCOL`, "handler panicked") |
| Go: no `recover()` in non-test sources → handler panic crashes the process | centrifuge-go v0.13.0 `git grep "recover()"` (none) |
| Blocking SDK call in handler: Go/Python/Java timeout, Rust `Error::WouldDeadlock`, C# `.Result`/`.Wait()` deadlock | go client-go.md Concurrency (previously verified); python OperationTimeoutError trap; java Threads section; rust README L131, error.rs L44; csharp README L132-141 |
| Reconnect/resubscribe defaults per SDK | js centrifuge.ts L80-81, subscription.ts L172-173; dart client_config.dart L20-21, subscription_config.dart L16-17; swift Client.swift L69-70, Subscription.swift L36-37; java Options.java L125,L138, SubscriptionOptions.java L47,L57; go config.go L56-59, subscription.go L60-63 (200 ms / 20 s); python client.py L316-317, L2416-2417 (0.1/20, 0.1/10); rust config.rs L393-398; csharp ClientOptions.cs L47,L53 (200 ms/20 s), SubscriptionOptions.cs L31,L37 (500 ms/20 s) |
| `since` option: js, dart (subscription_config.dart L29), swift, java (`setSince`), rust (`.since`), csharp (`Since`); absent in go (only `WithHistorySince`) and python (only history `since`) | grep at tags |
| Real upgrade headers: go `Config.Header`; java `Options.setHeaders` (Client.java L593-602 OkHttp headers); python `headers` → `additional_headers` (client.py L879); rust `http_headers` (client.rs L774-781, not in browser); C# `Headers` emulated only (ClientOptions.cs L83-86) | at tags |
| Fallbacks: rust `TransportEndpoint::http_stream` only (config.rs L33); C# HttpStreamTransport / BrowserHttpStreamTransport only (no SSE) | at tags |
| Auto batching rust and C# | rust README L97; csharp README L16, L530-559 |
| Per-SDK names table (getters, state getter, subscribed flags, remove, setToken) | java SubscribedEvent.java (`wasRecovering()`, `getRecovered()`), SubscriptionOptions.java `setStateGetter` L150; python client.py `remove_subscription` L551, `set_token` L1063, contexts.py `was_recovering`; rust client.rs `set_token` L227, `remove_subscription` L446, `get_token` L747, subscription.rs `get_token` L424, `get_state` L480, events.rs L106-109; csharp Client.cs `RemoveSubscription` L468, `SetToken` L491, ClientOptions/SubscriptionOptions `GetToken`/`GetState`, EventArgs.cs `WasRecovering`/`Recovered`; dart client.dart `setToken` L278, `removeSubscription` L486, subscription_config.dart `getState`; swift Client.swift `setToken(token:)` L365, `removeSubscription` L423 |
| Subscription token: invalid → 103; valid but other channel/user/client → disconnect 3500 (also on sub refresh) | centrifugo v6.10.4 internal/client/handler.go L866-883 (subscribe), L745-759 (sub refresh); centrifuge module v0.40.2-0.20261130164511-7cc792c292fb (pinned by centrifugo v6.10.4) disconnect.go `DisconnectInvalidToken` 3500 |
| RPC: unknown RPC namespace → 104; no RPC proxy → 108 | centrifugo v6.10.4 internal/proxy/rpc_handler.go L65-80; internal/client/handler.go L154-158, L264, L708; centrifuge module v0.40.2-0.20261130164511-7cc792c292fb (pinned by centrifugo v6.10.4) client.go `handleRPC` L3812-3813 |
| Logout/user switch steps | composed from verified SDK semantics (setToken "" → getToken on next connect; removeSubscription) |
