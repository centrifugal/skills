# Swift client SDK: centrifuge-swift 0.11.0

Contents: Install · Client and config · Client delegate · Subscriptions ·
Tokens · Calls · Threading · Background · Example · async/await · Look up the
rest offline · Traps

## Install

Swift Package Manager (the primary install path), Xcode 16+ (manifest is
`swift-tools-version:6.0`):

```swift
.package(url: "https://github.com/centrifugal/centrifuge-swift.git", from: "0.11.0"),
// target dependency:
.product(name: "SwiftCentrifuge", package: "centrifuge-swift"),
```

CocoaPods: `pod 'SwiftCentrifuge'`. iOS 12+, depends on SwiftProtobuf,
`import SwiftCentrifuge`. Pre-1.0: minor releases may break the API.
Protobuf protocol only: payloads are `Data` (encode JSON yourself).

## Client and config

```swift
let client = CentrifugeClient(endpoint: "wss://rt.example.com/connection/websocket",
                              config: config, delegate: delegate)  // delegate is weak
```

`CentrifugeClientConfig(...)` init parameters (all defaulted; pass in this
order; others such as reconnect delays and TLS options: `Client.swift`):

| Field | Default | Meaning |
|---|---|---|
| `timeout` | `5.0` | seconds: connect handshake and command replies |
| `headers` | `[:]` | real HTTP headers on the WebSocket upgrade request |
| `name` / `version` | `"swift"` / `""` | client name, app version |
| `token` | `""` | initial connection token |
| `data` | `nil` | `Data?` sent with connect |
| `debug` | `false` | debug logging |
| `useNativeWebSocket` | `false` | `URLSessionWebSocketTask` (iOS 13+) instead of bundled Starscream |
| `tokenGetter` | `nil` | `CentrifugeConnectionTokenGetter` |

Client methods: `connect()`, `disconnect()`, `setToken(token:)`,
`newSubscription(channel:delegate:config:) throws`,
`getSubscription(channel:)`, `removeSubscription(_:)`, `getSubscriptions()`,
`publish(channel:data:completion:)`,
`rpc(method:data:completion:)`, `presence(channel:completion:)`,
`presenceStats(channel:completion:)`,
`history(channel:limit:since:reverse:completion:)`. Property `state:
CentrifugeClientState` (`.disconnected`, `.connecting`, `.connected`).
No `close()`, no `setData`, no `ready()`.

## Client delegate

`CentrifugeClientDelegate: AnyObject`; every method has an empty default
implementation, implement only what you need:

```swift
func onConnecting(_ client: CentrifugeClient, _ event: CentrifugeConnectingEvent)     // code, reason
func onConnected(_ client: CentrifugeClient, _ event: CentrifugeConnectedEvent)       // client, data
func onDisconnected(_ client: CentrifugeClient, _ event: CentrifugeDisconnectedEvent) // code, reason
func onError(_ client: CentrifugeClient, _ event: CentrifugeErrorEvent)               // error
// server-side subscriptions: onSubscribed, onSubscribing, onUnsubscribed, onPublication,
// onJoin, onLeave with CentrifugeServer<Name>Event (e.g. CentrifugeServerPublicationEvent)
```

No `onState`/`onRefresh` callback. `event.error` is `CentrifugeError`:
`.unauthorized`, `.timeout`, `.duplicateSub`, `.clientDisconnected`,
`.subscriptionUnsubscribed`, `.replyError(code:message:temporary:)` (server
errors), `.configurationError(message:)`, and `(error:)` wrappers such as
`.transportError`, `.tokenError`, `.subscriptionTokenError`.

## Subscriptions

```swift
let sub = try client.newSubscription(channel: "chat:room-42", delegate: subDelegate,
                                     config: CentrifugeSubscriptionConfig(recoverable: true))
sub.subscribe()
```

`CentrifugeSubscriptionConfig` init parameters, in order: `minResubscribeDelay`
(0.5 s), `maxResubscribeDelay` (20 s), `token` (`""`), `data` (`Data?`),
`since` (`CentrifugeStreamPosition?`), `positioned`, `recoverable`,
`joinLeave` (all `false`), `tokenGetter`, `delta` (`DeltaType?`, only
`.fossil`), `tagsFilter` (`CentrifugeFilterNode?`), `stateGetter`
(`CentrifugeSubscriptionStateGetter`, Centrifugo ≥ 6.8).

`newSubscription` throws `CentrifugeError.duplicateSub` for a channel already
in the registry and `.configurationError` for `delta` + `tagsFilter`.

Subscription: `channel`, `state` (`.unsubscribed`, `.subscribing`,
`.subscribed`), `subscribe()`, `unsubscribe()`, `publish(data:completion:)`,
`presence(completion:)`, `presenceStats(completion:)`,
`history(limit:since:reverse:completion:)` (`limit: Int32`, 0 = position
only), `setTagsFilter(_:) throws`. Tags filters:
`CentrifugeFilter.eq("k", "v")`, `.inList`, `.and([...])`, `.or([...])`,
`.not(node)`, ... (`Filter.swift`).

`CentrifugeSubscriptionDelegate: AnyObject` (all optional):
`onSubscribing(_ sub: CentrifugeSubscription, _ event: CentrifugeSubscribingEvent)`
(`code`, `reason`), `onSubscribed(_:_: CentrifugeSubscribedEvent)`
(`wasRecovering`, `recovered`, `positioned`, `recoverable`, `streamPosition`,
`data`), `onUnsubscribed(_:_: CentrifugeUnsubscribedEvent)` (`code`,
`reason`), `onError(_:_: CentrifugeSubscriptionErrorEvent)` (`error`),
`onPublication(_:_: CentrifugePublicationEvent)` (`data: Data`,
`offset: UInt64`, `tags: [String: String]`, `info: CentrifugeClientInfo?`),
`onJoin` / `onLeave` (`client`, `user`, `connInfo`, `chanInfo`).

## Tokens

Getters are completion-based; call `completion` exactly once on every path
(there is no timeout: a missing call hangs the attempt).

```swift
typealias CentrifugeConnectionTokenGetter =
    (CentrifugeConnectionTokenEvent, @escaping (Result<String, Error>) -> Void) -> Void
typealias CentrifugeSubscriptionTokenGetter =
    (CentrifugeSubscriptionTokenEvent /* .channel */, @escaping (Result<String, Error>) -> Void) -> Void
```

`.failure(CentrifugeError.unauthorized)` → code 1, no retry; other failures
→ `onError` (`.tokenError` / `.subscriptionTokenError`) and retry;
`.success("")` from a subscription getter → unsubscribed, code 1.

## Calls

Completions get `Result<…, Error>`: `CentrifugeRpcResult` (`data`),
`CentrifugePresenceResult` (`presence: [String: CentrifugeClientInfo]`),
`CentrifugePresenceStatsResult` (`numClients`, `numUsers`),
`CentrifugeHistoryResult` (`publications` with `offset`, `data`, `clientInfo`;
`offset`, `epoch`), `CentrifugePublishResult`.

## Threading

Delegate callbacks and getters run in order on the client's private serial
queue, not the main thread. Do not block in them (no `DispatchQueue.main.sync`,
no synchronous I/O): it stalls pings and events. Hop to the main actor for
UI. Calling SDK methods from a callback is safe.

## Background and foreground

`disconnect()` on background, `connect()` when active (SwiftUI
`scenePhase`); subscriptions resubscribe with recovery.

## Example (SwiftUI view model)

<!-- example: client-swift lang=swift sdk=centrifuge-swift -->
```swift
import Foundation
import SwiftUI
import SwiftCentrifuge

struct TokenResponse: Decodable { let token: String }

func fetchToken(_ url: URL, body: [String: String] = [:],
                completion: @escaping (Result<String, Error>) -> Void) {
    var req = URLRequest(url: url)
    req.httpMethod = "POST"
    req.setValue("application/json", forHTTPHeaderField: "Content-Type")
    req.httpBody = try? JSONEncoder().encode(body)
    URLSession.shared.dataTask(with: req) { data, resp, err in
        if let err { completion(.failure(err)); return }                 // retried
        let status = (resp as? HTTPURLResponse)?.statusCode ?? 0
        if status == 401 || status == 403 { completion(.failure(CentrifugeError.unauthorized)); return }
        guard status == 200, let data,
              let t = try? JSONDecoder().decode(TokenResponse.self, from: data) else {
            completion(.failure(URLError(.badServerResponse))); return
        }
        completion(.success(t.token))
    }.resume()
}

@MainActor
final class ChatViewModel: ObservableObject {
    @Published var status = "disconnected"
    @Published var messages: [String] = []
    private let client: CentrifugeClient      // keep strong references:
    private var sub: CentrifugeSubscription?  // delegates are held weakly

    init(endpoint: String = "wss://rt.example.com/connection/websocket",
         api: URL = URL(string: "https://api.example.com")!) {
        let config = CentrifugeClientConfig(name: "ios-app", tokenGetter: { _, completion in
            fetchToken(api.appendingPathComponent("centrifugo/connection_token"), completion: completion)
        })
        client = CentrifugeClient(endpoint: endpoint, config: config)
        client.delegate = self
        do {
            sub = try client.newSubscription(channel: "chat:room-42", delegate: self,
                config: CentrifugeSubscriptionConfig(recoverable: true, tokenGetter: { event, completion in
                    fetchToken(api.appendingPathComponent("centrifugo/subscription_token"),
                               body: ["channel": event.channel], completion: completion)
                }))
        } catch {
            print("subscription error: \(error)")  // .duplicateSub or .configurationError
        }
        sub?.subscribe()
    }

    func start() { client.connect() }
    func stop() { client.disconnect() }

    func reload() {
        sub?.history(limit: 50, reverse: true) { result in
            switch result {
            case .success(let res):
                let texts = res.publications.reversed().map { String(decoding: $0.data, as: UTF8.self) }
                Task { @MainActor in self.messages = texts }
            case .failure(let err):
                print("history failed: \(err)")
            }
        }
    }
}

extension ChatViewModel: CentrifugeClientDelegate {
    nonisolated func onConnected(_ client: CentrifugeClient, _ event: CentrifugeConnectedEvent) {
        let text = "connected \(event.client)"
        Task { @MainActor in self.status = text }
    }
}

extension ChatViewModel: CentrifugeSubscriptionDelegate {
    nonisolated func onSubscribed(_ s: CentrifugeSubscription, _ event: CentrifugeSubscribedEvent) {
        if event.wasRecovering && !event.recovered { Task { @MainActor in self.reload() } }
    }
    nonisolated func onPublication(_ s: CentrifugeSubscription, _ event: CentrifugePublicationEvent) {
        let text = String(decoding: event.data, as: UTF8.self)
        Task { @MainActor in self.messages.append(text) }
    }
}

struct ChatView: View {
    @StateObject private var vm = ChatViewModel()
    @Environment(\.scenePhase) private var scenePhase

    var body: some View {
        List(vm.messages, id: \.self) { Text($0) }
            .navigationTitle(vm.status)
            .onAppear { vm.start() }
            .onChange(of: scenePhase) { phase in
                if phase == .background { vm.stop() }
                if phase == .active { vm.start() }
            }
    }
}
```

## async/await wrappers

The SDK has no `async` methods. Wrap what you need:

<!-- example: client-swift-async lang=swift sdk=centrifuge-swift -->
```swift
import Foundation
import SwiftCentrifuge

extension CentrifugeSubscription {
    func publishAsync(_ data: Data) async throws {
        try await withCheckedThrowingContinuation { (cont: CheckedContinuation<Void, Error>) in
            publish(data: data) { result in cont.resume(with: result.map { _ in () }) }
        }
    }
}
```

SDK structs are not `Sendable`: map them to `Data`/`String` before crossing actors.

## Look up the rest offline

Package sources: SPM `.build/checkouts/centrifuge-swift/Sources/SwiftCentrifuge/`;
Xcode `~/Library/Developer/Xcode/DerivedData/<App>-*/SourcePackages/checkouts/centrifuge-swift/`;
CocoaPods `Pods/SwiftCentrifuge/`. `Client.swift` (config, client),
`Subscription.swift`, `Delegate.swift` (events), `Types.swift`, `Filter.swift`.

## Traps

- Wrong: `CentrifugeClient(endpoint:config:delegate: MyDelegate())` →
  Right: keep the delegate in a stored property; `delegate` is `weak`, an
  inline instance is freed at once and no events arrive.
- Wrong: only storing the subscription → Right: also keep the client; a
  subscription holds its client weakly.
- Wrong: `event.streamPosition?.offset` → Right: not accessible (internal
  fields); use `sub.history(limit: 0)` for `offset`/`epoch`, or track
  `CentrifugePublicationEvent.offset`.
- Wrong: `since: StreamPosition(...)` → Right: `CentrifugeStreamPosition(offset:epoch:)`.
- Wrong: `client.subscriptions()` / `client.close()` / `sub.ready()` →
  Right: `getSubscriptions()`; `disconnect()`; wait for `onSubscribed`.
- Wrong: `try await sub.publish(...)` → Right: completion API or a wrapper.
- Wrong: milliseconds in config (`timeout: 5000`) → Right: seconds (`Double`).
- Wrong: UI updates or blocking calls in delegate methods/getters → Right:
  hop to the main actor; call `completion` once from your async work.
- Wrong: `?cf_protocol=protobuf` in the URL → Right: not needed; the SDK
  sets the `centrifuge-protobuf` WebSocket subprotocol.
- Wrong: a malformed `endpoint` string → Right: a valid URL; the initializer
  force-unwraps `URL(string:)` and crashes.
