# Go server SDK: gocent

Contents: Install · Client · Publish and retry · Broadcast · Presence and
history · Batch and commands · Tokens · Proxy handlers · Errors · Complete
example · Testing · Look up the rest offline · Traps

## Install

```
go get github.com/centrifugal/gocent/v4
```

Needs Go 1.27 (payloads are `encoding/json/jsontext.Value`, from
`encoding/json/v2`). Works with Centrifugo v6. No dependencies.

## Client

<!-- example: server-go-client lang=go sdk=gocent wrap=gocent -->
```go
client, err := gocent.New(gocent.Config{
	APIEndpoint: "http://localhost:8000/api", // base URL, not .../api/publish
	APIKey:      os.Getenv("CENTRIFUGO_API_KEY"), // sent as X-API-Key
})
if err != nil {
	log.Fatal(err) // wraps gocent.ErrInvalidConfig, names the field
}
defer client.Close(ctx) // refuses new calls (ErrClosed), waits for running ones
```

- Create once, share: safe for concurrent use.
- `RequestTimeout` (default 10 s) caps every call. A context deadline only
  shortens a call; to allow longer calls raise `RequestTimeout`.
- Payloads are raw JSON only: `jsontext.Value(`{"text":"hi"}`)` or the bytes
  from `json.Marshal(v)`. Send integers that may pass 2^53 as JSON strings
  (`json:",string"`).

## Publish and retry

Every method is `client.<Method>(ctx, gocent.<Method>Request{...})`.
A retry is safe only with an `IdempotencyKey`, the same on every attempt:

<!-- example: server-go-retry lang=go sdk=gocent wrap=gocent -->
```go
req := gocent.PublishRequest{
	Channel:        "orders:42",
	Data:           data,
	IdempotencyKey: "order-42-paid", // names the event, not only the entity
}
backoff := gocent.ExponentialBackoff(200*time.Millisecond, 5*time.Second)
for attempt := 1; ; attempt++ {
	_, err := client.Publish(ctx, req)
	if err == nil || !gocent.Retryable(err) || attempt == 3 {
		return err
	}
	if err := gocent.Wait(ctx, backoff(attempt)); err != nil {
		return err // ctx cancelled or out of time
	}
}
```

`PublishResult` has `Offset`, `Epoch` and `Position()` (a
`gocent.StreamPosition`).

## Broadcast

`Broadcast` returns a `BroadcastResult` with every channel's outcome whatever
the error. `res.Replied` true: Centrifugo answered, `res.Failed()` lists the
failed channels (`ChannelResult{Channel, Result, Err, Attempts}`) and the error
is a `*gocent.BroadcastFailedChannelsError` (fields `Failed`, `Total`, method
`RetryableChannels()`). `res.Replied` false: failed as a whole.

<!-- example: server-go-broadcast lang=go sdk=gocent wrap=gocent -->
```go
res, err := client.Broadcast(ctx, gocent.BroadcastRequest{
	Channels:       []string{"news:1", "news:2"},
	Data:           data,
	IdempotencyKey: "announce-7",
})
if !res.Replied {
	return err // failed as a whole; after a timeout it may still have happened
}
for _, ch := range res.Failed() { // the other channels got the publication
	log.Printf("not published into %s: %v", ch.Channel, ch.Err)
}
var be *gocent.BroadcastFailedChannelsError
if errors.As(err, &be) {
	log.Printf("may retry: %v", be.RetryableChannels()) // resend only these, same key
}
```

`BroadcastWithRetry` resends only to channels that may still succeed, with one
key (it makes one when the request has none: `res.IdempotencyKey`). A partial
error does not match its parts: test `errors.Is(ch.Err,
gocent.ErrUnknownChannel)` per channel.

## Presence and history

<!-- example: server-go-history lang=go sdk=gocent wrap=gocent -->
```go
p, err := client.Presence(ctx, gocent.PresenceRequest{Channel: "news"})
if err != nil {
	return err
}
log.Println(len(p.Presence)) // map[string]ClientInfo; PresenceStats gives NumClients, NumUsers
h, err := client.History(ctx, gocent.HistoryRequest{Channel: "news", Limit: 10})
if err != nil {
	return err
}
log.Println(len(h.Publications), h.Position()) // stream top; a later HistoryRequest{Since: pos} reads after it
for item, err := range client.HistoryAll(ctx, gocent.HistoryRequest{Channel: "news", Limit: 100}) {
	if err != nil {
		return err
	}
	log.Printf("%s at %d", item.Data, item.Offset) // item.Position() resumes from here
}
```

Not enabled on the namespace → code 108 (`ErrNotAvailable`). A `HistoryRequest`
with `Limit` 0 returns only the stream position.

## Batch and commands

`b := client.NewBatch(gocent.BatchOptions{})`, `b.Publish(req)` (returns a
`*Pending[T]`), `b.Send(ctx)` (`*gocent.BatchFailedCommandsError` when some
failed). For an outbox or Kafka consumer:
`cmd, err := gocent.NewCommand(gocent.PublishRequest{...})` gives `cmd.Method`
and `cmd.Payload` (JSON object) for the `method`/`payload` columns.

## Tokens

Package `github.com/centrifugal/gocent/v4/token`:

```go
key := token.HMAC([]byte(secret)) // client.token.hmac_secret_key
conn, err := token.Connection(key, token.ConnectionClaims{User: "42", ExpiresAt: time.Now().Add(time.Hour)})
sub, err := token.Subscription(key, token.SubscriptionClaims{User: "42", Channel: "private:42", ExpiresAt: time.Now().Add(time.Hour)})
```

- Expiry is required: `ExpiresAt`, or `NoExpiry: true` explicitly.
- Other keys: `token.RSA`, `token.ECDSA`, `token.Ed25519`, `.WithKeyID(kid)`.
- `token.Handlers{OnError}` serves client SDK `getToken` endpoints:
  `h.Connection(func(r) (string, error))`, `h.Subscription(func(r, channel)
  (string, error))`. Return `token.ErrForbidden` for 403.

## Proxy handlers

Package `github.com/centrifugal/gocent/v4/proxy`: `proxy.Handlers{OnError}` has
`Connect`, `Refresh`, `Subscribe`, `Publish`, `RPC`, `SubRefresh`, ..., each
returning an `http.Handler`. The function gets `(r *http.Request, req
proxy.<Type>Request)` and returns a result, `&proxy.Error{Code, Message,
Temporary}` or `&proxy.Disconnect{Code, Reason}`. Any other error answers 500
and goes to `OnError`.

## Errors

| Check | Meaning |
|---|---|
| `errors.Is(err, gocent.ErrUnknownChannel)` (102), `ErrNotFound` (104), `ErrBadRequest` (107), `ErrNotAvailable` (108), `ErrTooManyRequests` (111), `ErrUnrecoverablePosition` (112), `ErrConflict` (113), `ErrInternal` (100) | Centrifugo `*gocent.Error{Code, Message, Temporary}` |
| `errors.Is(err, gocent.ErrUnauthorized)` | 401: wrong API key |
| `errors.AsType[*gocent.HTTPError](err)` | non-API HTTP status (`StatusCode`, `Body`) |
| `gocent.ErrInvalidRequest` / `ErrInvalidConfig` / `ErrClosed` | not sent |
| `errors.Is(err, context.DeadlineExceeded)` | any timeout |

## Complete example

<!-- example: server-go lang=go sdk=gocent -->
```go
package main

import (
	"context"
	"encoding/json/jsontext"
	"log"
	"os"

	"github.com/centrifugal/gocent/v4"
)

func main() {
	ctx := context.Background()
	client, err := gocent.New(gocent.Config{
		APIEndpoint: "http://localhost:8000/api",
		APIKey:      os.Getenv("CENTRIFUGO_API_KEY"),
	})
	if err != nil {
		log.Fatal(err)
	}
	defer client.Close(ctx)

	res, err := client.BroadcastWithRetry(ctx, gocent.BroadcastRequest{
		Channels:       []string{"news:1", "news:2"},
		Data:           jsontext.Value(`{"text":"hi"}`),
		IdempotencyKey: "announce-7",
	}, gocent.BroadcastRetryOptions{})
	if !res.Replied {
		log.Fatalf("broadcast failed: %v", err)
	}
	for _, ch := range res.Failed() {
		log.Printf("not published into %s: %v", ch.Channel, ch.Err)
	}
}
```

## Testing

Point `APIEndpoint` at an `httptest.Server` answering `/api/<method>` with
Centrifugo's reply shapes.

## Look up the rest offline

`go doc github.com/centrifugal/gocent/v4` (and `.../v4/token`, `.../v4/proxy`)
lists every method, request field and `Config` option; sources are in
`$(go env GOMODCACHE)/github.com/centrifugal/gocent/v4@v4.0.0`.

## Traps

- Wrong: `github.com/centrifugal/gocent/v3`, `gocent.Config{Addr: ...}` →
  Right: `/v4`, `APIEndpoint`.
- Wrong: `Data: map[string]any{...}` or non-JSON `[]byte` → Right:
  `jsontext.Value` of valid JSON (`json.Marshal` result).
- Wrong: `Broadcast` inside the generic publish retry loop
  (`gocent.Retryable` is true for a partial failure) → Right:
  `BroadcastWithRetry`, or resend only `be.RetryableChannels()` with the same key.
- Wrong: `errors.Is(err, gocent.ErrUnknownChannel)` after a broadcast →
  Right: check each `res.Failed()[i].Err`.
- Wrong: `if err != nil { return }` after `Broadcast` → Right: read
  `res.Replied` and `res.Failed()`; other channels got it.
- Wrong: `context.WithTimeout(ctx, time.Minute)` to allow a slow call →
  Right: raise `Config.RequestTimeout`.
- Wrong: `token.ConnectionClaims{User: "42"}` → Right: set `ExpiresAt` or
  `NoExpiry: true`.
- Wrong: `&proxy.Error{Code: 4001}` → Right: 400–1999; 4000–4999 is `proxy.Disconnect`.
- Wrong: gocent to receive publications → Right: a client SDK (centrifuge-go).
