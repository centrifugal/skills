# Sources: references/client-go.md

Repo `centrifugal/centrifuge-go`, tag `v0.13.0` (commit b8ee54f), read via a
detached worktree. Package published: proxy.golang.org `@latest` = v0.13.0.

| Fact | Source |
|---|---|
| Module path, `go 1.26.0` | `go.mod` |
| `NewJsonClient`, `NewProtobufClient` return `*Client` | `client.go` |
| Protobuf uses subprotocol `centrifuge-protobuf` | `transport_websocket.go` (`dialer.Subprotocols`) |
| `Config` fields and defaults (ReadTimeout 5s, WriteTimeout 1s, HandshakeTimeout 1s, MaxServerPingDelay 10s, Min/MaxReconnectDelay 200ms/20s, Name "go") | `config.go` comments; `client.go` `newClient` (ReadTimeout default) |
| `LogLevelNone/Trace/Debug`, `LogEntry{Level, Message, Fields}` | `log.go` |
| `Connect`, `Disconnect`, `Close`, `State`, `SetToken`, `NewSubscription`, `RemoveSubscription` (requires unsubscribed), `GetSubscription`, `Subscriptions`, `Send`, `RPC`, `Publish`, `History`, `Presence`, `PresenceStats` | `client.go` |
| `State*` constants incl. `StateClosed` | `client.go` |
| Client `On*` handler methods and event struct fields | `client_events.go` |
| Subscription `On*` methods and event structs | `subscription_events.go` |
| `SubscriptionConfig` fields, no `Since`; `GetState` doc; Min/MaxResubscribeDelay 200ms/20s | `subscription.go` `SubscriptionConfig` |
| `DeltaTypeFossil`; delta+tags filter rejected in `NewSubscription` | `subscription.go`, `client.go` `NewSubscription` |
| `Filter*` helpers | `filter.go` |
| `WithHistoryLimit/Since/Reverse`; no limit => position only | `subscription.go` `History` doc |
| Subscription calls wait for subscribed up to `ReadTimeout` -> `ErrTimeout` | `subscription.go` `onSubscribe` |
| `Publication{Offset, Data, Info, Tags}`, `ClientInfo`, `Error{Code, Message, Temporary}` | `protocol.go` |
| Server errors returned as `*Error` | `client.go` `errorFromProto` uses |
| Sentinel errors and wrapper error types incl. `DeltaError` | `errors.go` |
| `ErrUnauthorized` from GetToken stops; `""` from connection GetToken is valid | `errors.go`; `changelog.md` v0.10.0 entry |
| Handlers run serially on a dispatcher goroutine; reader waits for each handler | `client.go` `queueEvent`/`waitEvent`; `queue.go` |
| Blocking calls from handlers deadlock | `README.md` "Callbacks should not block" |
| Close emits unsubscribed code 2 "client closed" and disconnected 0 | observed in run (below) |
| Non-JSON payload with JSON client -> disconnect `3501 bad request` | observed: test program against Centrifugo v6.10.4 |

Verification: example compiled (`go vet`, `go build`, Go 1.27.3) in a scratch
module with `replace` to the tag worktree, then run against Centrifugo v6.10.4
(HMAC tokens from a local token endpoint, namespace `chat` with history):
connected, received own publication and an API publication, clean Close.

## Review fixes 2026-12-01

| Fact | Source |
|---|---|
| `GetState` runs on its own goroutine (blocking I/O allowed) | centrifuge-go v0.13.0 subscription.go L1087-1093 |
| `SubscriptionGetStateEvent{Channel}`, `StreamPosition{Offset, Epoch}` | client_events.go L15, client.go L2028 |
| No recover in handlers → panic crashes process | `git grep "recover()" v0.13.0` (none outside tests) |
| Example + GetState snippet compiled | go vet/build against v0.13.0 (scratch module, not kept) |
