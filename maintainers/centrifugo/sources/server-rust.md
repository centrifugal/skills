# Sources: server-rust.md

All rustcent paths at tag v0.2.1 (read from a git worktree of the tag).
Examples compiled and run against Centrifugo v6.10.4 (built from the centrifugo repo at tag
v6.10.4) on 2026-12-01: publish + retry, broadcast with an unknown-namespace channel,
broadcast_with_retry, presence, presence_stats, history, history_all, batch, Command,
connection/subscription tokens (connection token accepted by `centrifugo checktoken`),
blocking client, proxy handlers via `Handler::handle`, fake HttpClient, 401 handling.

| Fact | Source |
|---|---|
| Crate name `cent`, version 0.2.1 on crates.io | rustcent@v0.2.1:crates/cent/Cargo.toml `name`; Cargo.toml `version`; `cargo search cent` |
| Features `client`, `token` default; `blocking`, `tower` | rustcent@v0.2.1:crates/cent/Cargo.toml `[features]` |
| Rust 1.85+ | rustcent@v0.2.1:Cargo.toml `rust-version`; README version table |
| `Client::new(Config) -> Result<Self, Error>` | crates/cent/src/client.rs `Client::new` |
| `Config::new`, `api_key`, `bearer_token`, `http_client`, `request_timeout`, `header`, `auto_batch`, `on_request`; `AutoBatch::new` | src/client.rs `impl Config`, `AutoBatch::new` |
| `api_endpoint` ending in a method refused with InvalidConfig | run: `Config::new(".../api/publish")` → "ends with the method \"publish\"" |
| request_timeout default 10 s, zero refused; `with_timeout`, `with_deadline` (deadline only shortens) | README "Timeouts"; src/client.rs `with_timeout`, `with_deadline` |
| Client bound to the runtime of its first call | README "The blocking client" |
| `close(timeout)` | src/client.rs `close` |
| `blocking::Client` own tokio runtime, same methods | src/blocking.rs module doc, `Client::new` |
| `cent::json`, `RawValue::from_string`, payloads `Box<RawValue>` | src/lib.rs `pub use payload::{PayloadExt, json}`, `pub use serde_json::value::RawValue`; README "Payloads" |
| `PublishRequest::new`, `.data`, `.idempotency_key`; `PublishResult.offset/.epoch/position()` | src/generated/api.rs; src/pages.rs `position`; run output |
| `exponential_backoff`, `Backoff::delay`, `wait(deadline, d)`, `retryable`, `Error::is_retryable` | src/retry.rs; src/error.rs |
| Retry loop shape | README "Retries" |
| `BroadcastRequest::new`, `broadcast`, `Error::BroadcastFailedChannels`, `errors()`, `failed()`, `retryable_channels()`, `result()` | src/retry.rs `Client::broadcast`; src/broadcast.rs |
| `broadcast_with_retry`, `BroadcastRetryOptions::{max_attempts, attempt_timeout, on_attempt_error}`, default 2 attempts | src/retry.rs `DEFAULT_MAX_ATTEMPTS = 2`, `BroadcastRetryOptions` |
| `BroadcastAttempt` fields `attempt, error, retry, result, idempotency_key`; `Retry::{Default, After, Stop}`, `Retry::stop` | src/retry.rs |
| `Error::broadcast_result()` also inside `RetryStopped`; `ChannelResult.channel/.attempts/.error()` | src/error.rs `broadcast_result`; src/broadcast.rs |
| Partial error `api_code()` is None | src/error.rs `api_code` doc; run output |
| `presence` → `PresenceResult.presence: BTreeMap<String, ClientInfo>`; `ClientInfo.user/.client`; `PresenceStatsResult.num_clients/num_users`; `HistoryResult.publications/offset/epoch` | src/generated/api.rs |
| `history_all` → `Pager<HistoryItem>`, `next().await`, `HistoryItem::position`; limit < 1 refused | src/pages.rs; README "Pages"; run: "history_all needs a limit of 1 or more" |
| Code 108 without presence on namespace | run against v6.10.4: namespace without `presence` → code 108 |
| `new_batch(BatchOptions::default())`, `.parallel(true)`, `send()`, `Pending::result()`, `Error::BatchFailedCommands` | src/batch.rs |
| `Command::publish`, `method()`, `payload()`, `to_json()` | src/command.rs; run output |
| `token::connection`, `token::subscription`, `ConnectionClaims::new(user, expiry)`, `SubscriptionClaims::new(user, channel, expiry)`, `Key::hmac`, `Key::from_pem`, `Key::ed25519`, `with_key_id` | src/token/mod.rs, src/token/key.rs; examples/backend.rs |
| `Expiry::{At, Never}`, `Expiry::after` | src/token/mod.rs `enum Expiry` |
| `endpoints::jwks`, `endpoints::Handlers::{connection_token, subscription_token}`, `Forbidden` → 403 | src/endpoints.rs; README "Tokens" |
| `centrifugo checktoken` rejects a subscription token ("connection JWT can not contain channel claim") | run against v6.10.4 |
| `proxy::Handlers::{new, on_error, connect, subscribe, ...}`; function `(Parts, Request) -> Result<Result, Rejection>` | src/proxy.rs `proxy_handler!` macro |
| `proxy::Error::new` codes 400–1999; `proxy::Disconnect::new` 4000–4999, 4500+ no reconnect, reason ≤ 32 bytes; other errors 500 + on_error | src/proxy.rs `Error::new`, `Disconnect::new`, `Rejection` docs |
| `ConnectResult::new().user(..)` | src/generated/proxy.rs `impl ConnectResult` |
| `Handler::handle(http::Request<Bytes>)`; tower Service + axum `route_service` | src/handler.rs; examples/backend.rs |
| Proxy endpoints reachable by Centrifugo only; `static_headers` secret header | README "Proxy" |
| Error variants and `ApiError` constants | src/error.rs `enum Error`, `impl ApiError` consts |
| `is_unauthorized` (HTTP 401) | src/error.rs; run with wrong key |
| PRO-only 404 means OSS | gocent@v4.0.0:spec.md 4.1; centrifugal.dev static/llms.txt |
| Fake `HttpClient` closure; public constructors | README "Testing your code"; run output |
| centrifuge-rust is the client SDK | README intro |

## Review fixes 2026-12-01

| Fact | Source |
|---|---|
| `e.is_retryable()`, `BroadcastFailedChannelsError::retryable_channels()`, `errors()` | rustcent v0.2.1 error.rs L628; broadcast.rs L172, L187 |
| Tokens snippet (with `use std::time::Duration`) `cargo check`ed | local build at the tag (scratch project, not kept) |
