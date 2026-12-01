# Sources: server-ruby.md

All paths in rubycent at tag v5.0.0 (working tree verified equal to the tag) unless noted.
Run results: examples executed with Ruby 3.4.12 against Centrifugo v6.10.4 built from tag.

| Fact | Source |
|---|---|
| Gem name `cent`, version 5.0.0, Ruby >= 3.4, dep `json >= 2.10` | cent.gemspec (`spec.name`, `required_ruby_version`, `add_dependency`); lib/cent/version.rb `VERSION` |
| Gemfile line `gem "cent", "~> 5.0"`; Centrifugo v6 support | README.md top table |
| `Cent::Client.new` keywords `api_endpoint`, `api_endpoint_func`, `api_key`, `bearer_token_func`, `http_options`, `http_client`, `request_timeout`, `headers`, `on_request`, `auto_batch`, `batch_context` | lib/cent/client.rb `Client#initialize` |
| `api_key: nil` = no key; `api_key` + `bearer_token_func` refused | lib/cent/client.rb `Client#initialize` |
| Endpoint ending in method name refused with hint | lib/cent/client.rb `Client.check_endpoint`; ran: InvalidConfigError message |
| `request_timeout` default 10 s, 0 refused; per-call `timeout:` | README "Timeouts"; client.rb `DEFAULT_REQUEST_TIMEOUT`, initialize check |
| Fork: new connections after fork | README "Rails"; client.rb `check_fork` |
| `close(timeout:)`, `ClosedError` | client.rb `Client#close`; README "Shutdown" |
| `publish` keywords incl. `idempotency_key`; returns `PublishResult(offset, epoch)` with `position` | lib/cent/generated/methods.rb `publish`; generated/types.rb `PublishResult`; pages.rb `position`; ran live |
| `data: nil` error hints `JSON::Fragment.new("null")` | ran: InvalidRequestError message |
| `JSON::Fragment` for raw JSON; String keys in replies | README "Payloads" |
| `Cent.exponential_backoff(base, limit)` returns callable; `Cent.retryable?` | lib/cent/retry.rb `exponential_backoff`; errors.rb `Cent.retryable?`; README "Retries" example |
| Idempotency key 5 min per channel; NATS ignores | README "Retries"; generated/methods.rb `broadcast` @param idempotency_key |
| `broadcast` raises `BroadcastFailedChannelsError` (`failed`, `total`, `result`, `retryable_channels`) | errors.rb `BroadcastFailedChannelsError`; ran live with `nope:x` → message "broadcast: 1 of 2 channels failed, 1 got the publication: nope:x: unknown channel (code 102)" |
| Partial error does not match `UnknownChannelError` | README "Broadcast and batch"; ran: `is_a?` false |
| `BroadcastResult(channels, idempotency_key, attempts, replied)`, `failed`, `replied?`; `ChannelResult(channel, result, error, attempts)` | lib/cent/broadcast.rb |
| `broadcast_with_retry(..., max_attempts: 2, attempt_timeout:, timeout:, &block)`; block gets `BroadcastAttempt(attempt, error, retry, result, idempotency_key)`, returns seconds or nil, raises to stop | generated/methods.rb `broadcast_with_retry`; broadcast.rb `BroadcastAttempt`; README "Broadcast and batch" |
| `presence` → `PresenceResult(presence: Hash{String => ClientInfo})`; `ClientInfo(user, client, conn_info, chan_info)`; `presence_stats` → `num_clients`, `num_users` | generated/types.rb; ran live |
| `history(channel:, limit:, since:, reverse:)`; `HistoryResult(publications, epoch, offset)`; `Publication(data, info, offset, tags)` | generated/methods.rb `history`; generated/types.rb |
| `history_all` needs limit >= 1, refuses reverse; yields `HistoryItem` with `position` | generated/methods.rb `history_all` doc; pages.rb `HistoryItem`; README "Pages and positions"; ran live |
| Stale epoch → `UnrecoverablePositionError` (112) | README "Pages and positions"; errors.rb |
| Presence/history disabled → code 108 not available | Centrifugo behaviour (ErrorNotAvailable); not run in this check |
| `new_batch(parallel:)`, `Pending#value`, `Batch#send`, `BatchSentError`; `send` with args = `Object#send` | client.rb `new_batch`; batch.rb `Pending`, `Batch#send` doc "Called with a method name, it is Object#send"; ran live |
| `Cent::Command.<method>` → `Command(method, payload)`, payload JSON text, `to_json`, `as_json` | lib/cent/command.rb; README "Commands for async consumers"; ran |
| `Cent::Token.connection(key, expires_at:, user:, ...)`, `Cent::Token.subscription(key, channel:, expires_at:, user:, ...)`; expires_at Time or `:never`; Integer refused | lib/cent/token.rb; ran: "expires_at must be a Time, not Integer"; tokens verified by `centrifugo checktoken` / `checksubtoken` |
| `Key.hmac/rsa/ecdsa/ed25519/from_pem`, `with_key_id` | token.rb `Key` |
| `Cent::Endpoints::JWKS`, `ConnectionToken`, `SubscriptionToken`, `SharedPollSignature`, `ForbiddenError` (403) | lib/cent/endpoints.rb; README "Tokens" |
| Proxy handler classes `ConnectHandler`, `RefreshHandler`, `SubscribeHandler`, `PublishHandler`, `RPCHandler`, `SubRefreshHandler`, `MapPublishHandler`, `MapRemoveHandler`, `SharedPollRefreshHandler`, `NotifyCacheEmptyHandler`, `NotifyChannelStateHandler` | lib/cent/proxy.rb |
| Handlers are Rack apps (`call(env)`) with core `handle(method, headers, body)`; `HTTPRequest(method, headers, query, path, raw)` | lib/cent/handler.rb; ran `handle` and `call` |
| `ProxyError.new(code, reason)` codes 400–1999; `Disconnect.new(code, reason)` 4000–4999, 4500–4999 no reconnect, reason ≤ 32 bytes; nil result → 500; `on_error` | proxy.rb module doc; README "Proxy"; ran: connect proxy called by Centrifugo v6.10.4, Disconnect closed WebSocket with 4501 "unauthorized" |
| Keep proxy endpoints internal; `static_headers` | README "Proxy" |
| Error classes and codes 100/102/104/107/108/111/112/113 | lib/cent/errors.rb; README "Errors"; ran: UnknownChannelError code 102, UnauthorizedError status 401 |
| `ApiError.for_code`, `BroadcastFailedChannelsError.new(failed, total, result)`, `Pending.resolved` | errors.rb; batch.rb; README "Testing" |
| `http_client:` callable `(url, headers, body, timeout) -> [status, headers, body]`; reply shapes | README "Testing", "HTTP, tracing and metrics"; ran fake transport |

## Review fixes 2026-12-01

| Fact | Source |
|---|---|
| Outbox payload: JSON text; ActiveRecord json/jsonb attribute needs `JSON.parse(cmd.payload)` (text would be stored as a JSON string); raw SQL takes the text | rubycent v5.0.0 README L733-744 |
| `Cent.retryable?`, `retryable_channels` | lib/cent/errors.rb L272, L364 |
