# Server SDKs: what they all share

A server SDK calls the server API from a backend, signs tokens and answers
the proxy. It does not receive publications: a backend process which must
subscribe uses a client SDK (centrifuge-go, centrifuge-python, ...).

Contents: Packages · The client · Calling methods and payloads · Errors and
retries · Idempotency keys · Broadcast and batch: partial failures · Commands
for async consumers · Tokens and token endpoints · Proxy handlers · Testing
application code · Names per language · Traps

## Packages

| Language | SDK | Install | Requires |
|---|---|---|---|
| Go | gocent v4.0.0 | `go get github.com/centrifugal/gocent/v4` | Go 1.27 |
| Python | pycent 6.0.0 | `pip install "cent>=6,<7"` | Python 3.11 |
| JS / TS | jscent 1.0.0 | `npm install jscent` | Node.js 22, Deno, Bun, edge |
| PHP | phpcent v7.0.0 | `composer require centrifugal/phpcent:^7.0` | PHP 8.3 |
| Ruby | rubycent 5.0.0 | `gem "cent", "~> 5.0"` | Ruby 3.4 |
| Rust | rustcent 0.2.1 | `cargo add cent` | Rust 1.85 |
| .NET | csharpcent 0.3.0 | `dotnet add package Centrifugal.Cent` | .NET 8 |

All work with Centrifugo v6. Map and shared poll methods need Centrifugo
v6.8.0+. Methods documented "Centrifugo PRO only" return HTTP 404 from an OSS
server (in a batch: error code 104).

## The client

- One client per process, created at startup and shared (safe for
  concurrent use, keeps a connection pool).
- `api_endpoint` is the API base URL, `http://centrifugo:8000/api`; an
  endpoint ending in a method name is refused.
- `api_key` is sent as `X-API-Key` (Centrifugo option `http_api.key`).
- `request_timeout` bounds every call, 10 s by default, and cannot be
  disabled; set a larger value for slow calls. A per-call timeout replaces
  it for that call. A deadline or cancellation (Go `context`, JS
  `AbortSignal`, Python `asyncio.timeout`) can only shorten it.
- `close` stops new calls (they fail with `Closed`) and waits for calls in
  flight. Call it on shutdown.
- Python and Rust have blocking and async clients with the same methods.
  An async Python client belongs to one event loop. After a fork (Gunicorn
  `--preload`, Puma, Celery) the SDK starts its own connections in the child.
- Other client options (`auto_batch`, `on_request`, PRO `bearer_token_func`
  instead of `api_key`): the installed SDK sources (see the language file).

## Calling methods and payloads

- One client method per server API method, spelled the language's way
  (API `rpc` is absent). Requests in the language's idiom: Go struct,
  Python/Ruby keyword arguments, PHP named arguments, JS plain object
  (unknown keys refused), Rust builder, C# request object. Field names are
  the wire names in the language's case: `idempotency_key`,
  `idempotencyKey`, `IdempotencyKey`.
- Required fields are checked before sending: an empty `channel` fails with
  `InvalidRequest`, nothing sent. `publish` and `broadcast` need `data` or
  `b64data`.
- Payloads (`data`, `info`, `meta`) are JSON values. Dynamic languages take
  native values; Go and Rust take raw JSON only (Go `jsontext.Value`, Rust
  `Box<RawValue>`). Every SDK has a raw JSON type for JSON you already hold.
- A plain string is published as a JSON string: `data="hi"` sends `"hi"`.
  Binary goes base64-encoded in `b64data`. In Python, Ruby and PHP,
  `None`/`nil`/`null` means "not set"; JSON `null` is the raw JSON type
  holding `null`.
- Integers that may exceed 2^53 (64-bit IDs) lose precision in browsers:
  send them as JSON strings.
- Results holding `offset` and `epoch` (publish, history) expose a stream
  position for history `since`: a property in JS (`position`), C#
  (`Position`), Ruby (`position`); a method elsewhere (Go `Position()`,
  Python/PHP/Rust `position()`).
- `history_all` iterates page by page with each item's position; it needs
  `limit >= 1` and refuses `reverse`. Code 112: the epoch changed, the
  stream was reset; read from the start.

## Errors and retries

- Centrifugo error (`code`, `message`, `temporary`): Centrifugo refused or
  failed the request. Match by code, never by message: 100 internal
  (temporary), 102 unknown channel, 104 not found, 107 bad request, 108 not
  available, 111 too many requests (temporary), 112 unrecoverable position,
  113 conflict. Centrifugo adds codes: never switch exhaustively over them.
- HTTP error (`status_code`, `body`): did not reach the API method (proxy,
  401 = the SDK's `Unauthorized`, 404, 5xx). Decode error: usually a wrong
  endpoint. `InvalidRequest`: not sent. `Closed`: call after `close`.

`retryable(err)` is true for a temporary Centrifugo error or code 100,
network failures, timeouts, HTTP 429 and 5xx, and a partial broadcast or
batch error with a retryable part (so a broadcast never goes in a generic
retry loop: use `broadcast_with_retry`). False otherwise (401 included).

A single-call retry is the application's loop: the same `idempotency_key`,
stop when `retryable(err)` is false, wait `exponential_backoff(base, limit)`
between attempts. Inside a web request bound the loop by the request's
deadline; move long retries to a background job with the same key.

## Idempotency keys

- One key per publication or broadcast (not per channel), the same on every
  retry of it. Centrifugo keeps keys per channel for 5 minutes; a second
  publication with a used key is dropped and gets the first one's result.
- The memory, Redis and PostgreSQL brokers honour keys; the NATS broker
  ignores them, so a retry there publishes again.

## Broadcast and batch: partial failures

A call returns an error unless it did everything asked: after a `broadcast`
error some channels may still have got the publication.

- The result holds one entry per requested channel, in order: the channel,
  its publish result or error, and attempts.
- Partial failure: `BroadcastFailedChannelsError` with `failed` (the failed
  channels and their errors) and `total`. In exception languages the
  exception carries the full result as `result`.
- A partial error never matches its parts' errors: one unknown channel does
  not make the broadcast match `UnknownChannel`. Inspect `failed`.
- Never retry a failed broadcast as a whole: it republishes into channels
  that already got it (twice on NATS). Retry `retryable_channels()` only,
  with the same key, or call `broadcast_with_retry`.
- `broadcast_with_retry` resends only to channels which may still succeed,
  uses one key on every attempt (generates one when you pass none and
  returns it), defaults to `max_attempts` 2 with backoff from 100 ms to 5 s,
  and bounds each attempt by `attempt_timeout`.
- Batch: `new_batch()` collects commands (each returns a pending handle);
  `send()` sends them once in one `/api/batch` request, sequentially unless
  `parallel`. Partial failure: `BatchFailedCommandsError` with `failed`
  (index, method, error).

## Commands for async consumers

A command (names table) is an API call written down instead of sent:
method plus payload, validated like a call. Its whole-command JSON is
`{"method": "publish", "payload": {...}}`, payload as an object. For the
PostgreSQL outbox, put the method in the `method` column and the payload
JSON text into a `jsonb` column; never JSON-encode the payload text a
second time (a JSON string payload is a bad request, dropped). In Python,
JS, PHP and Ruby the command's `payload` attribute is already JSON text.
Order is kept only within a partition: derive the partition from the
channel the same way in every writer.

## Tokens and token endpoints

- Token helpers sign HS256, RS256 (RSA 2048+), ES256/384/512 or EdDSA;
  Centrifugo verifies with the matching `client.token.*` key option.
- Expiry is required and explicit: a time, or an explicit "never" value.
  The connection or subscription expiry (`expire_at`) defaults to `exp`.
- `user` becomes `sub`; empty means anonymous. A subscription token's user
  must be the connection's user, and it needs `channel`.
- Connection `channels` and `subs` are exclusive (Centrifugo ignores
  `channels` when `subs` is set). `meta` is hidden from other clients but
  readable by the token's owner.
- `jwks(keys)` builds the public key set (keys need IDs, no HMAC) for
  `client.token.jwks_public_endpoint`.
- Token endpoints for client SDK `getToken` callbacks: the SDKs build
  handlers answering `{"token": "..."}`. Returning the SDK's `Forbidden`
  error answers 403, which client SDKs report as `UnauthorizedError` and
  stop retrying; other errors answer 500 and client SDKs retry.

## Proxy handlers

One handler per proxy type (connect, refresh, subscribe, publish, rpc, sub
refresh, ...), built from a function that takes the decoded request and
returns a result, a `ProxyError`, or a `Disconnect`.

- `ProxyError` codes are in [400, 1999]; `Disconnect` codes in [4000,
  4999], where [4500, 4999] tells the client not to reconnect. A disconnect
  reason is short ASCII, at most 123 bytes (WebSocket close frame limit).
- The function's arguments differ in order: (HTTP request, proxy request) in
  Go, Python, Rust; (proxy request, HTTP request) in JS, PHP, Ruby, C#.
- Any other exception answers HTTP 500, and Centrifugo returns a temporary
  error to the client (refresh proxies retry a minute later).
- Handlers accept `POST` only and need no web framework; each SDK adapts
  them to its common frameworks.
- Proxy endpoints must be reachable only by Centrifugo: whoever can call
  them can claim any user. Use a private network, and a secret header set
  with the proxy's `http.static_headers` and checked before the handler.
  Do not list that header in `http_headers` or `emulated_headers`.

## Testing application code

Tests do not need Centrifugo: inject a fake HTTP transport answering with
Centrifugo's reply shapes: `{"result": {...}}` or `{"error": {"code": 102,
"message": "unknown channel"}}`; broadcast `{"result": {"responses":
[{"result": {...}}, {"error": {...}}]}}` (one per channel, in order); batch
`{"replies": [{"publish": {...}}, {"error": {...}}]}`. Partial-failure errors
and results have public constructors.

## Names per language

| Concept | Go | Python | JS/TS | PHP | Ruby | Rust | C# |
|---|---|---|---|---|---|---|---|
| Client | `gocent.New(gocent.Config{APIEndpoint, APIKey})` | `cent.Client(url, api_key=)`; `cent.AsyncClient` | `new Client({ apiEndpoint, apiKey })` | `new Client($url, apiKey: )` | `Cent::Client.new(api_endpoint:, api_key:)` | `Client::new(Config::new(url).api_key(k))?`; `cent::blocking::Client` | `new CentClient(new CentClientOptions { ApiEndpoint, ApiKey })`; DI `AddCentClient` |
| Per-call timeout | none (context only shortens) | `timeout=` | `{ timeout, signal }` | `timeout:` | `timeout:` | `.with_timeout(d)` | `client.WithTimeout(ts)` |
| Publish | `Publish(ctx, PublishRequest{})` | `publish(channel=, data=)` | `publish({ channel, data })` | `publish(channel:, data:)` | `publish(channel:, data:)` | `publish(PublishRequest::new(ch).data(..))` | `PublishAsync(..)` |
| Idempotency field | `IdempotencyKey` | `idempotency_key` | `idempotencyKey` | `idempotencyKey` | `idempotency_key` | `.idempotency_key(..)` | `IdempotencyKey` |
| Broadcast retry | `BroadcastWithRetry` | `broadcast_with_retry` | `broadcastWithRetry` | `broadcastWithRetry` | `broadcast_with_retry` | `broadcast_with_retry` | `BroadcastWithRetryAsync` |
| Retryable | `gocent.Retryable(err)` | `cent.retryable(e)` | `retryable(e)` | `Retry::retryable($e)` | `Cent.retryable?(e)` | `cent::retryable(&e)` | `Retry.IsRetryable(e)` |
| Backoff | `gocent.ExponentialBackoff` + `gocent.Wait` | `cent.exponential_backoff` | `exponentialBackoff` + `wait` | `Retry::exponentialBackoff` | `Cent.exponential_backoff` | `exponential_backoff` + `cent::wait` | `Retry.ExponentialBackoff` |
| Centrifugo error | `*gocent.Error` `.Code`; `errors.Is(err, gocent.ErrUnknownChannel)` | `cent.ApiError` `.code`; `UnknownChannelError` | `ApiError` `.code`; `UnknownChannelError` | `ApiException` `getCode()`; `UnknownChannelException` | `Cent::ApiError` `.code`; `UnknownChannelError` | `Error::Api`; `e.api_code()` | `CentApiException.Code`; `ErrorCodes.*` |
| HTTP 401 | `gocent.ErrUnauthorized` | `UnauthorizedError` | `UnauthorizedError` | `UnauthorizedException` | `UnauthorizedError` | `e.is_unauthorized()` | `CentUnauthorizedException` |
| Partial broadcast | `*BroadcastFailedChannelsError` `.Failed`, `.RetryableChannels()` | `BroadcastFailedChannelsError` `.failed`, `.result`, `.retryable_channels()` | same names, camelCase: `.retryableChannels()` | `BroadcastFailedChannelsException` `->failed`, `->retryableChannels()` | `BroadcastFailedChannelsError` `.failed`, `.retryable_channels` | `Error::BroadcastFailedChannels`; `e.failed()`, `e.retryable_channels()` | `BroadcastFailedChannelsException` `.Failed`, `.Result.RetryableChannels()` |
| Batch | `NewBatch(BatchOptions{})`, `Send(ctx)` | `new_batch()`, `send()` | `newBatch()`, `send()` | `newBatch()`, `send()` | `new_batch`, `send` | `new_batch(..)`, `send().await` | `NewBatch()`, `SendAsync()` |
| Command | `gocent.NewCommand(req)` | `cent.command.publish(..)` | `command.publish({..})` | `Command::publish(..)` | `Cent::Command.publish(..)` | `Command::publish(req)?` | `Command.Publish(req)` |
| Tokens | `token.Connection`, `token.Subscription` | `cent.token.connection`, `.subscription` | `token.connection`, `token.subscription` (`jscent/token`) | `Token::connection`, `Token::subscription` | `Cent::Token.connection`, `.subscription` | `token::connection`, `token::subscription` | `Token.Connection`, `Token.Subscription` |
| Never expire | `NoExpiry: true` | `token.NEVER` | `token.NEVER` | `Expiry::Never` | `:never` | `Expiry::Never` | `Expiry.Never` |
| Proxy handlers | package `proxy`, `proxy.Handlers{}.Connect(fn)` | `cent.proxy.ConnectHandler(fn)` | `ConnectHandler` (`jscent/proxy`) | `Proxy\ConnectHandler` | `Cent::Proxy::ConnectHandler` | `proxy::Handlers::new().connect(fn)` | `ProxyHandlers().Connect`, `app.MapCentrifugo` |
| History iterator | `HistoryAll` | `history_all` | `historyAll` | `historyAll` | `history_all` | `history_all` (pager) | `HistoryAllAsync` |

## Traps

- Wrong: raw `fetch`/`requests` calls to `/api/publish` → Right: the
  language's server SDK (timeouts, error codes, partial failures).
- Wrong: endpoint `http://host:8000/api/publish` → Right: base URL `http://host:8000/api`.
- Wrong: a new client per request → Right: one shared client per process
  (per event loop for Python async, per tokio runtime for Rust async).
- Wrong: retrying `publish` without a key, a new key per attempt, or a key
  naming only the entity → Right: one `idempotency_key` per publication,
  the same on every attempt, naming the event (`order-{id}-paid`).
- Wrong: `broadcast` inside the generic publish retry loop (`retryable()` is
  true for a partial failure) → Right: `broadcast_with_retry`, or retry only
  `retryable_channels()` with the same key (names table).
- Wrong: unbounded retries inside an HTTP handler → Right: deadline-bounded
  attempts; long retries in a job with the same key.
- Wrong: treating a broadcast error as "nothing was published", or matching
  it with `UnknownChannelError` → Right: read `failed`; other channels got it.
- Wrong: matching errors by message text → Right: by code or error class.
- Wrong: publishing `json.dumps(obj)` as `data`, or `None` for JSON null →
  Right: pass the object; the raw JSON type for pre-encoded JSON and `null`.
- Wrong: `history(channel)` with no `limit` expecting publications → Right:
  set `limit`, or `history_all` to page.
- Wrong: presence/history on a namespace without them → Right: enable
  `presence` / `history_size` + `history_ttl` (else 108).
- Wrong: treating a 404 from a PRO-only method as a wrong path → Right: the
  server is Centrifugo OSS.
- Wrong: token without expiry, or an integer expiry → Right: a time value,
  or the explicit "never" constant.
- Wrong: proxy endpoint on a public route → Right: private network plus a
  secret `static_headers` header checked first.
- Wrong: `centrifugo checktoken` on a subscription token → Right: `centrifugo checksubtoken`.
- Wrong: expecting a server SDK to receive publications → Right: a client SDK.
