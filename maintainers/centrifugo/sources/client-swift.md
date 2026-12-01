# Sources: client-swift.md

All facts read at centrifuge-swift tag `0.11.0` (git worktree of
the tag). Paths below are under `Sources/SwiftCentrifuge/`
unless stated.

| Fact | Source |
|---|---|
| SPM URL, `swift-tools-version:6.0`, Xcode 16, product `SwiftCentrifuge`, SwiftProtobuf dependency | Package.swift; README "Installation", "Requirements" |
| CocoaPods `SwiftCentrifuge`, iOS 12 | SwiftCentrifuge.podspec; README |
| Pre-1.0 versioning note | README intro |
| `CentrifugeClient(endpoint:config:delegate:)`, delegate `weak` | Client.swift L229, L287 |
| `URL(string:)!` force unwrap | Client.swift L302 |
| Config fields, order and defaults (seconds) | Client.swift `CentrifugeClientConfig.init` L65-101 and property docs |
| `headers` added to the upgrade `URLRequest` | Client.swift L302-305 |
| `useNativeWebSocket` (URLSessionWebSocketTask, iOS 13+) vs Starscream; `tlsChallengeHandler` ignored by Starscream | Client.swift L306-317, L761-773; property docs |
| Client methods | Client.swift L324-560 (`public func`) |
| No async methods, no `close`, `setData`, `ready` | `grep "public func"` over Sources (only completion APIs) |
| `CentrifugeClientState` cases | Client.swift L218-222 |
| Delegate protocols, method signatures, default empty implementations, event struct fields | Delegate.swift L301-372 and structs L11-260 |
| `CentrifugeError` cases | Client.swift L12-28 |
| `CentrifugeSubscriptionConfig` init order and defaults; `DeltaType.fossil` | Subscription.swift L16-83 |
| `newSubscription` throws `.duplicateSub`, `.configurationError` (delta + filter) | Client.swift L385-401 |
| Subscription methods, `setTagsFilter` throws | Subscription.swift L149-245 |
| Subscription holds client weakly | Subscription.swift `private weak var centrifuge` |
| Filter helpers | Filter.swift L52-97 |
| Token getter typealiases and call-exactly-once/no-timeout contract | Client.swift L30-40; Subscription.swift L11-13 |
| `.unauthorized` stops; other errors `.tokenError` + retry; empty sub token → unauthorized | Client.swift L797-822, L1288-1320; Subscription.swift L453-495, L608-640 |
| Result types | Types.swift |
| `replyError(code:message:temporary:)` for server errors | Client.swift L27 |
| `StreamPosition` (in `CentrifugeSubscribedEvent.streamPosition`) has internal `offset`/`epoch`; `CentrifugeStreamPosition` public | Helpers.swift L28-36; Types.swift L80-88; confirmed by compile error "'offset' is inaccessible due to 'internal' protection level" |
| Threading contract (inline on private serial queue, not main, don't block, re-entrant calls safe, ordered) | Delegate.swift doc comment L263-300 |
| Protobuf subprotocol set by SDK (no `cf_protocol` query needed) | WebSocket/StarscreamWebSocket.swift L21; WebSocket/NativeWebSocket.swift L33 |
| Background: disconnect/connect | README "Usage in background"; Example/SwiftCentrifuge/ViewController.swift L46-47, L81-87 |
| History `limit` default 0 → top position only | Subscription.swift L237; docs server/history_and_recovery.md |

Compile check: a scratch SPM package
(macOS 13, depends on the tag worktree by path), Swift 6.2.3. Both
standalone blocks (view model + SwiftUI view, async wrapper) extracted
verbatim from client-swift.md; the init/subscription snippets and the
delegate signature list compiled inside a stub; token getter typealiases
checked for type identity against the SDK's. `swift build` succeeds in
Swift 5 and Swift 6 language modes (Swift 6: one warning — capturing the
SDK's non-`Sendable` completion in `URLSession`'s `@Sendable` closure;
unavoidable with the SDK's typealias).

Not compiled: the SPM manifest fragment in Install. Not run against a live
server. iOS-only APIs (`UIApplication` notifications) mentioned in prose
only; the example uses SwiftUI `scenePhase`, which builds on macOS.
