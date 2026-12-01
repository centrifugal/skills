# Ruby server SDK: rubycent (gem `cent`)

Contents: Install · Client · Publish and retry · Broadcast · Presence and history ·
Batch · Tokens · Proxy handlers · Errors · Complete example · Testing ·
Look up the rest offline · Traps

## Install

```ruby
gem "cent", "~> 5.0"   # Ruby 3.4+, Centrifugo v6; only dependency: json >= 2.10
```

`require "cent"`. Everything lives under `Cent::`.

## Client

<!-- example: server-ruby-client lang=ruby sdk=rubycent -->
```ruby
CENTRIFUGO = Cent::Client.new(
  api_endpoint: "http://localhost:8000/api",   # base URL, not /api/publish
  api_key: ENV["CENTRIFUGO_API_KEY"],          # sent as X-API-Key; nil = no key
  request_timeout: 5                           # seconds, default 10; 0 is refused
)
```

- Create once (initializer, constant) and share: thread-safe. After a fork (Puma
  `preload_app!`) it opens its own connections.
- Request fields are keyword arguments, plus `timeout:` (seconds) for one call.
  Results are `Data` objects (`res.to_h`).
- `CENTRIFUGO.close(timeout: 5)` on shutdown.

## Publish and retry

```ruby
res = CENTRIFUGO.publish(channel: "chat:1", data: { text: "hi" }, idempotency_key: "msg-981")
res.offset; res.epoch; res.position   # Cent::StreamPosition
```

`data` takes Hash/Array/String/numbers/booleans; a String is a JSON string.
Already-encoded JSON: `JSON::Fragment.new(json_text)`; JSON null:
`JSON::Fragment.new("null")` (`data: nil` raises `Cent::InvalidRequestError`).
Replies give Hashes with String keys (`pub.data["text"]`).

Retry with the same key on every attempt:

<!-- example: server-ruby-retry lang=ruby sdk=rubycent -->
```ruby
backoff = Cent.exponential_backoff(0.2, 5.0)   # returns a lambda: backoff.(attempt)
attempt = 0
begin
  attempt += 1
  CENTRIFUGO.publish(channel: "orders:42", data:, idempotency_key: "order-42-paid")
rescue Cent::Error => e
  raise unless Cent.retryable?(e) && attempt < 3
  sleep(backoff.(attempt))
  retry
end
```

## Broadcast

<!-- example: server-ruby-broadcast lang=ruby sdk=rubycent -->
```ruby
begin
  res = CENTRIFUGO.broadcast(channels: ["user:1", "user:2"], data: { text: "hi" }, idempotency_key: key)
rescue Cent::BroadcastFailedChannelsError => e   # Centrifugo replied, some channels failed
  e.failed.each { |ch| logger.warn("#{ch.channel}: #{ch.error.message}") }   # Cent::ChannelResult
  e.total; e.retryable_channels; e.result.channels   # every channel's outcome
end
```

- Any other error: the whole request failed (after a timeout some channels may
  still have it).
- `broadcast_with_retry(channels:, data:, max_attempts: 2, attempt_timeout:, timeout:)`
  resends only to channels that may still succeed, with one `idempotency_key`
  (generated if omitted: `res.idempotency_key`); still raises
  `BroadcastFailedChannelsError` if channels stay failed.

## Presence and history

```ruby
CENTRIFUGO.presence(channel: "chat:1").presence         # Hash client_id => Cent::ClientInfo(user, client, conn_info, chan_info)
CENTRIFUGO.presence_stats(channel: "chat:1").num_users  # also num_clients
h = CENTRIFUGO.history(channel: "chat:1", limit: 50, reverse: true)
h.publications.each { |pub| pub.data; pub.offset }
CENTRIFUGO.history(channel: "chat:1", since: res.position, limit: 100)   # what came after a publish
CENTRIFUGO.history_all(channel: "chat:1", limit: 100) { |item| item.data; item.position }
```

Not enabled on the namespace → `Cent::NotAvailableError` (108). A stale epoch in
`since` raises `Cent::UnrecoverablePositionError` (112).

## Batch

`batch = CENTRIFUGO.new_batch`, `pub = batch.publish(...)`, `batch.send` (raises
`Cent::BatchFailedCommandsError` if some failed), `pub.value`. Outbox / Kafka commands:
`cmd = Cent::Command.publish(channel:, data:)` gives `cmd.method` and
`cmd.payload` (JSON text). Writing to the `jsonb` column with raw SQL: pass
`cmd.payload` as is. Through an ActiveRecord `json`/`jsonb` attribute: pass
`JSON.parse(cmd.payload)` (given text, it stores a JSON string, which
consumers drop).
`cmd.to_json` gives a whole `{"method","payload"}` message.

## Tokens

<!-- example: server-ruby-tokens lang=ruby sdk=rubycent -->
```ruby
KEY = Cent::Token::Key.hmac(ENV.fetch("CENTRIFUGO_TOKEN_SECRET"))  # = client.token.hmac_secret_key
Cent::Token.connection(KEY, user: "42", expires_at: Time.now + 3600)
Cent::Token.subscription(KEY, user: "42", channel: "private:42", expires_at: Time.now + 3600)
```

`expires_at:` is required: a `Time`, or `:never` (no `exp`). Other keys:
`Key.from_pem(pem)`, `Key.rsa(pkey)`, ...; `.with_key_id(kid)` for JWKS.
Ready Rack token endpoints: `Cent::Endpoints::ConnectionToken.new { |req| ... }` and
`Cent::Endpoints::SubscriptionToken`. Raise `Cent::Endpoints::ForbiddenError` from
them for a 403, which makes the client SDK stop asking.

## Proxy handlers

Each proxy type has a Rack app (`Cent::Proxy::ConnectHandler`, `SubscribeHandler`,
`PublishHandler`, `RPCHandler`, ...). The block gets the decoded request (`req.user`, `req.channel`, `req.data`...) and a
`Cent::HTTPRequest` (`http.headers`).

<!-- example: server-ruby-proxy lang=ruby sdk=rubycent -->
```ruby
CONNECT = Cent::Proxy::ConnectHandler.new(on_error: ->(_http, err) { logger.error(err) }) do |req, http|
  user = session_user(http.headers["cookie"])   # your code; Cookie listed in the proxy's http_headers
  raise Cent::Proxy::Disconnect.new(4501, "unauthorized") unless user
  { user: user.id.to_s }                         # or Cent::Proxy::ConnectResult.new(user:)
end
# Rails: mount CONNECT, at: "/centrifugo/connect"; other servers: CONNECT.handle("POST", headers, body)
```

- `ProxyError.new(code, message)` rejects the request; `Disconnect.new(code,
  reason)` closes the connection.
- A block returning nil, or raising anything else, answers 500. Always pass
  `on_error:`, otherwise the error is logged nowhere.

## Errors

All errors are `Cent::Error`. `Cent::ApiError` (`code`, `server_message`, `temporary?`)
has a subclass per code: `UnknownChannelError` 102, `NotFoundError` 104,
`BadRequestError` 107, `NotAvailableError` 108, `TooManyRequestsError` 111,
`UnrecoverablePositionError` 112, ... Others: `HTTPError` (`status_code`, `body`;
`UnauthorizedError` for 401), `DecodeError` (wrong endpoint), `InvalidRequestError`
(nothing sent), `NetworkError`, `TimeoutError`, `ClosedError`.

## Complete example

<!-- example: server-ruby lang=ruby sdk=rubycent -->
```ruby
require "cent"

client = Cent::Client.new(api_endpoint: ENV.fetch("CENTRIFUGO_API_ENDPOINT"), api_key: ENV.fetch("CENTRIFUGO_API_KEY"))
res = client.publish(channel: "news:orders", data: { order: 42, status: "paid" }, idempotency_key: "order-42-paid")
puts "offset #{res.offset} epoch #{res.epoch}"
begin
  client.broadcast_with_retry(channels: ["news:a", "news:b"], data: { text: "hi" })
rescue Cent::BroadcastFailedChannelsError => e
  e.failed.each { |ch| warn "#{ch.channel}: #{ch.error.message}" }
end
client.history(channel: "news:orders", limit: 10, reverse: true).publications.each { |pub| p pub.data }
puts Cent::Token.connection(Cent::Token::Key.hmac(ENV.fetch("CENTRIFUGO_TOKEN_SECRET")), user: "42", expires_at: Time.now + 3600)
client.close(timeout: 5)
```

## Testing

Pass `http_client:`, a callable `(url, headers, body, seconds_left) -> [status, headers, body]`:

<!-- example: server-ruby-testing lang=ruby sdk=rubycent -->
```ruby
fake = ->(url, _h, _b, _t) { [200, {}, JSON.generate({ result: { offset: 1, epoch: "e" } })] }   # url ends in /publish
client = Cent::Client.new(api_endpoint: "http://centrifugo.test/api", http_client: fake)
```

## Look up the rest offline

The gem's sources: `bundle info cent --path` (or `gem contents cent`). Every
method with its keyword arguments is in `lib/cent/generated/methods.rb`, result
types in `lib/cent/generated/types.rb`, proxy types in
`lib/cent/generated/proxy_types.rb`.

## Traps

- Wrong: `rescue Cent::UnknownChannelError` around `broadcast` → Right: rescue
  `Cent::BroadcastFailedChannelsError` and read `e.failed`; a partial error
  never matches its parts' classes, not even with one channel.
- Wrong: `broadcast` inside the generic `rescue ... retry` loop
  (`Cent.retryable?(e)` is true for a partial failure) → Right:
  `broadcast_with_retry`, or retry only `e.retryable_channels` with the same
  `idempotency_key`.
- Wrong: `Cent::Client.new("http://...")` / `Cent::Client.new(url, key)`
  (cent 4 style) → Right: keyword arguments `api_endpoint:`, `api_key:`.
- Wrong: `pub.data[:text]` → Right: `pub.data["text"]` (String keys).
- Wrong: `data: nil` for JSON null, or a String of pre-encoded JSON → Right:
  `JSON::Fragment.new("null")` / `JSON::Fragment.new(json_string)`; a String
  is published as a JSON string.
- Wrong: `Cent::Token.connection(KEY, user: "42")` → Right: add `expires_at:`
  (a `Time` or `:never`; integers are refused).
- Wrong: `batch.send(:publish, ...)` → Right: `batch.publish(...)` then
  `batch.send`; with arguments `send` is `Object#send`.
- Wrong: `Cent::UnauthorizedError` in a token endpoint → Right:
  `Cent::Endpoints::ForbiddenError` (the first means Centrifugo refused your API key).
- Wrong: proxy block returning nil to accept → Right: return `{}` or a result
  object; nil answers 500.
- Wrong: `cmd.payload` (a String) into an ActiveRecord `jsonb` attribute →
  Right: `JSON.parse(cmd.payload)`; with raw SQL pass the text as is.
