# centrifuge-go (Go client SDK)

Exact API of `github.com/centrifugal/centrifuge-go` v0.13.0.

Contents: Install · Client and Config · Events · Subscriptions · Calls and
results · Errors · Tokens · Concurrency · Example · Look up the rest offline ·
Traps

## Install

```bash
go get github.com/centrifugal/centrifuge-go@v0.13.0
```

Package name `centrifuge`. Needs Go ≥ 1.26 (`go.mod` of v0.13.0).

## Client and Config

```go
client := centrifuge.NewJsonClient(url, centrifuge.Config{...})     // JSON protocol
client := centrifuge.NewProtobufClient(url, centrifuge.Config{...}) // Protobuf (subprotocol centrifuge-protobuf)
```

Both return `*Client` (no error). URL: `ws://host:8000/connection/websocket`
(WebSocket is the only transport).

`centrifuge.Config` fields (zero value = default):

| Field | Type | Default / meaning |
|---|---|---|
| `Token` | `string` | connection token |
| `GetToken` | `func(ConnectionTokenEvent) (string, error)` | fetch/refresh connection token |
| `Data` | `[]byte` | connect data; must be valid JSON for a JSON client |
| `Header` | `http.Header` | real HTTP headers on the WebSocket upgrade |
| `ReadTimeout` | `time.Duration` | 5s; also the call timeout and wait-for-subscribed timeout |
| `LogLevel` / `LogHandler` | `LogLevel` / `func(LogEntry)` | `LogLevelNone` (default), `LogLevelDebug`, ... |

Other fields (TLS, proxy, dial, reconnect delays, compression): `Config` in
the module sources.

Client methods:

| Method | Notes |
|---|---|
| `Connect() error` | starts connecting; returns before connected; `ErrClientClosed` after `Close` |
| `Disconnect() error` | to `disconnected`, can `Connect()` again |
| `Close()` | final: subscriptions get unsubscribed code 2, client unusable |
| `State() State` | `StateDisconnected`, `StateConnecting`, `StateConnected`, `StateClosed` |
| `SetToken(token string)` | e.g. `""` on logout |
| `NewSubscription(ch string, cfg ...SubscriptionConfig) (*Subscription, error)` | `ErrDuplicateSubscription` if registered |
| `GetSubscription(ch) (*Subscription, bool)` | registry |
| `RemoveSubscription(sub) error` | errors unless `sub` is unsubscribed first |
| `Publish(ctx, ch, data) (PublishResult, error)` | without subscribing |
| `History(ctx, ch, opts ...HistoryOption) (HistoryResult, error)` | |
| `Presence(ctx, ch) (PresenceResult, error)` / `PresenceStats(ctx, ch) (PresenceStatsResult, error)` | |
| `RPC(ctx, method string, data []byte) (RPCResult, error)` | needs RPC proxy on server |

## Events

Register with methods (one handler per event; registering again replaces it):

| Client method | Handler argument |
|---|---|
| `OnConnecting` | `ConnectingEvent{Code uint32, Reason string}` |
| `OnConnected` | `ConnectedEvent{ClientID, Version string, Data []byte}` |
| `OnDisconnected` | `DisconnectedEvent{Code uint32, Reason string}` |
| `OnError` | `ErrorEvent{Error error}` |
| `OnSubscribing`, `OnSubscribed`, `OnUnsubscribed`, `OnPublication`, `OnJoin`, `OnLeave` | `Server<Name>Event` with `Channel` (e.g. `ServerPublicationEvent{Channel, Publication}`): **server-side subscriptions only** |

| Subscription method | Handler argument |
|---|---|
| `OnSubscribing` | `SubscribingEvent{Code, Reason}` |
| `OnSubscribed` | `SubscribedEvent{Positioned, Recoverable bool, StreamPosition *StreamPosition, WasRecovering, Recovered bool, Data []byte}` |
| `OnUnsubscribed` | `UnsubscribedEvent{Code, Reason}` |
| `OnError` | `SubscriptionErrorEvent{Error error}` |
| `OnPublication` | `PublicationEvent{Publication}` -> `e.Offset`, `e.Data`, `e.Info *ClientInfo`, `e.Tags map[string]string` |
| `OnJoin` / `OnLeave` | `JoinEvent{ClientInfo}` / `LeaveEvent{ClientInfo}` -> `e.Client`, `e.User`, `e.ConnInfo`, `e.ChanInfo` |

## Subscriptions

`centrifuge.SubscriptionConfig` fields:

| Field | Type | Notes |
|---|---|---|
| `Token` / `GetToken` | `string` / `func(SubscriptionTokenEvent) (string, error)` | `e.Channel` in the event |
| `Data` | `[]byte` | subscribe data |
| `Recoverable`, `Positioned`, `JoinLeave` | `bool` | requests; the namespace must allow them |
| `Delta` | `DeltaType` | `centrifuge.DeltaTypeFossil`; server needs `allowed_delta_types` |
| `TagsFilter` | `*FilterNode` | `centrifuge.FilterEq(k, v)`, `FilterIn(k, vals...)`, `FilterAnd(...)`, ... ; not with `Delta` |
| `GetState` | `func(SubscriptionGetStateEvent) (StreamPosition, error)` | Centrifugo >= 6.8 |

There is no `Since` field. To load state and position together, use
`GetState` (runs on its own goroutine; blocking I/O is fine there):

```go
GetState: func(e centrifuge.SubscriptionGetStateEvent) (centrifuge.StreamPosition, error) {
	pos, err := loadPosition(e.Channel) // your code: backend returns offset+epoch read BEFORE the data
	if err != nil {
		return centrifuge.StreamPosition{}, err // retried with backoff
	}
	loadState(e.Channel) // your code: render the state; publications after pos follow
	return centrifuge.StreamPosition{Offset: pos.Offset, Epoch: pos.Epoch}, nil
},
```

Or read `Offset`/`Epoch` with `sub.History(ctx)` (no limit) off-handler.

Subscription methods: `Subscribe() error`, `Unsubscribe() error`,
`State() SubState`, `SetTagsFilter(*FilterNode) error`, field `Channel`.

## Calls and results

```go
_, err := sub.Publish(ctx, []byte(`{"text":"hi"}`))           // PublishResult{} has no fields
h, err := sub.History(ctx, centrifuge.WithHistoryLimit(10), centrifuge.WithHistoryReverse(true))
// h.Publications []Publication, h.Offset uint64, h.Epoch string
p, err := sub.Presence(ctx)       // p.Clients map[string]ClientInfo
s, err := sub.PresenceStats(ctx)  // s.NumClients, s.NumUsers int
r, err := client.RPC(ctx, "method", []byte(`{}`)) // r.Data []byte
```

`WithHistorySince(*StreamPosition)` continues from a position. Without
`WithHistoryLimit(n > 0)` History returns only the stream position.
Subscription calls wait until the subscription is subscribed, up to
`ReadTimeout`, then fail with `ErrTimeout`.

## Errors

- Server error replies: `*centrifuge.Error{Code uint32, Message string, Temporary bool}`;
  use `var e *centrifuge.Error; errors.As(err, &e)`.
- Sentinels: `ErrTimeout`, `ErrClientDisconnected`, `ErrClientClosed`,
  `ErrSubscriptionUnsubscribed`, `ErrDuplicateSubscription`, `ErrUnauthorized`.
- `OnError` events wrap the cause in typed errors (`TransportError`,
  `ConnectError`, `SubscriptionSubscribeError`, ...); log them.

## Tokens

- `GetToken` returning `centrifuge.ErrUnauthorized` stops (`disconnected` /
  `unsubscribed` code 1); other errors retry with backoff. Connection
  `GetToken` returning `""` connects without a token. `client.SetToken("")`
  on logout. Refresh before `exp` is automatic with `GetToken`.

## Concurrency

Handlers run one at a time on one SDK goroutine, and the read loop waits for
each. Inside a handler: no blocking calls (`Publish`, `History`, `RPC`, ...;
they time out), short work only, and `recover` if it can panic (a panic
crashes the process). Methods are safe from any goroutine outside handlers.

## Example

Connect with a token getter, subscribe with a subscription token, handle
publications, shut down on Ctrl+C. Compiled and run against Centrifugo v6.10.4.

<!-- example: client-go lang=go sdk=centrifuge-go -->
```go
package main

import (
	"context"
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"net/url"
	"os"
	"os/signal"
	"time"

	"github.com/centrifugal/centrifuge-go"
)

const backend = "http://localhost:3000" // your app backend issuing tokens

func fetchToken(u string) (string, error) {
	resp, err := http.Get(u)
	if err != nil {
		return "", err // temporary: the SDK retries with backoff
	}
	defer resp.Body.Close()
	if resp.StatusCode == http.StatusUnauthorized || resp.StatusCode == http.StatusForbidden {
		return "", centrifuge.ErrUnauthorized // stop: disconnect / unsubscribe with code 1
	}
	if resp.StatusCode != http.StatusOK {
		return "", fmt.Errorf("token endpoint: %s", resp.Status)
	}
	var body struct {
		Token string `json:"token"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&body); err != nil {
		return "", err
	}
	return body.Token, nil
}

func main() {
	client := centrifuge.NewJsonClient("ws://localhost:8000/connection/websocket", centrifuge.Config{
		GetToken: func(centrifuge.ConnectionTokenEvent) (string, error) {
			return fetchToken(backend + "/centrifugo/connection_token")
		},
	})
	defer client.Close()

	client.OnConnecting(func(e centrifuge.ConnectingEvent) { log.Printf("connecting: %d %s", e.Code, e.Reason) })
	client.OnConnected(func(e centrifuge.ConnectedEvent) { log.Printf("connected: %s", e.ClientID) })
	client.OnDisconnected(func(e centrifuge.DisconnectedEvent) { log.Printf("disconnected: %d %s", e.Code, e.Reason) })
	client.OnError(func(e centrifuge.ErrorEvent) { log.Printf("client error: %v", e.Error) })

	sub, err := client.NewSubscription("chat:index", centrifuge.SubscriptionConfig{
		Recoverable: true,
		GetToken: func(e centrifuge.SubscriptionTokenEvent) (string, error) {
			return fetchToken(backend + "/centrifugo/subscription_token?channel=" + url.QueryEscape(e.Channel))
		},
	})
	if err != nil {
		log.Fatal(err) // centrifuge.ErrDuplicateSubscription
	}
	sub.OnSubscribed(func(e centrifuge.SubscribedEvent) {
		if e.WasRecovering && !e.Recovered {
			log.Println("missed publications lost: reload state from the backend")
		}
	})
	sub.OnUnsubscribed(func(e centrifuge.UnsubscribedEvent) { log.Printf("unsubscribed: %d %s", e.Code, e.Reason) })
	sub.OnError(func(e centrifuge.SubscriptionErrorEvent) { log.Printf("subscription error: %v", e.Error) })
	sub.OnPublication(func(e centrifuge.PublicationEvent) {
		log.Printf("publication offset=%d data=%s", e.Offset, e.Data) // don't call sub.Publish etc. here
	})

	if err := sub.Subscribe(); err != nil {
		log.Fatal(err)
	}
	if err := client.Connect(); err != nil {
		log.Fatal(err)
	}

	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	_, err = sub.Publish(ctx, []byte(`{"text":"hello"}`)) // waits until subscribed
	cancel()
	if err != nil {
		log.Printf("publish: %v", err) // *centrifuge.Error for server errors, e.g. 103 permission denied
	}

	stop, cancelStop := signal.NotifyContext(context.Background(), os.Interrupt)
	defer cancelStop()
	<-stop.Done()
}
```

## Look up the rest offline

Module sources: `$(go env GOMODCACHE)/github.com/centrifugal/centrifuge-go@v0.13.0/`
(`config.go`, `client.go`, `subscription.go`, `*_events.go`, `errors.go`), or
`go doc github.com/centrifugal/centrifuge-go Config` inside the module.

## Traps

- Wrong: `centrifuge.NewClient(...)` → Right: `NewJsonClient` or
  `NewProtobufClient`; there is no `NewClient`.
- Wrong: `client.Connect()` then `client.Publish` assuming connected →
  Right: calls wait up to `ReadTimeout`; or wait for `OnConnected`.
- Wrong: `sub.Publish(...)` / `client.RPC(...)` inside `OnPublication` or any
  handler → Right: `go func() { ... }()`; inside a handler it times out.
- Wrong: `client.OnPublication` for a client-side subscription → Right:
  `sub.OnPublication`; the client-level one is for server-side subscriptions.
- Wrong: `SubscriptionConfig{Since: ...}` → Right: `GetState`.
- Wrong: `sub.History(ctx)` expecting publications → Right: add
  `centrifuge.WithHistoryLimit(n)`.
- Wrong: `client.NewSubscription` twice for one channel → Right:
  `client.GetSubscription(ch)` first (else `ErrDuplicateSubscription`).
- Wrong: `client.RemoveSubscription(sub)` while subscribed → Right:
  `sub.Unsubscribe()` first.
- Wrong: non-JSON bytes in `Data` / publish payload with `NewJsonClient` →
  Right: valid JSON, or `NewProtobufClient` for binary; else the server
  disconnects with `3501 bad request` (no reconnect).
- Wrong: `return "", errors.New("forbidden")` from `GetToken` on 401/403 →
  Right: `centrifuge.ErrUnauthorized`; other errors retry forever.
- Wrong: `Delta` and `TagsFilter` together → Right: one of them;
  `NewSubscription` returns an error.
- Wrong: `client.Disconnect()` at exit → Right: `client.Close()`.
