# Rust server SDK: rustcent (crate `cent`)

Contents: Install · Complete example · Client · Publish with retry · Broadcast ·
Presence and history · Batch and commands · Tokens · Proxy handlers · Errors ·
Look up the rest offline · Traps

## Install

```sh
cargo add cent                       # default features: client, token
cargo add cent -F blocking,tower     # blocking::Client; Handler as a tower::Service (axum)
cargo add serde_json tokio -F tokio/macros,tokio/rt-multi-thread
```

Rust 1.85+, Centrifugo v6. It calls the server API only; to subscribe, use the client SDK
centrifuge-rust.

## Complete example

<!-- example: server-rust lang=rust sdk=rustcent deps=serde_json@1,tokio@1+macros+rt-multi-thread -->
```rust
use std::time::Duration;
use cent::{ApiError, Client, Config, PublishRequest};

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    let client = Client::new(Config::new("http://localhost:8000/api") // base URL, not .../api/publish
        .api_key(std::env::var("CENTRIFUGO_API_KEY")?))?;             // sent as X-API-Key
    let req = PublishRequest::new("news:1")
        .data(cent::json(&serde_json::json!({"text": "hello"}))?)
        .idempotency_key("news-1-hello");
    match client.publish(req).await {
        Ok(res) => println!("offset {} epoch {}", res.offset, res.epoch), // res.position()
        Err(e) if e.api_code() == Some(ApiError::UNKNOWN_CHANNEL) => eprintln!("namespace not configured"),
        Err(e) => return Err(e.into()),
    }
    client.close(Duration::from_secs(5)).await?; // waits for calls in flight
    Ok(())
}
```

## Client

- Create once, clone freely. The async client binds to the tokio runtime of its first
  call: one per runtime.
- `Config` builder: `api_key`, `request_timeout` (default 10 s, zero refused).
- Per call: `client.with_timeout(d).publish(..)` replaces `request_timeout`;
  `client.with_deadline(instant)` bounds several calls.
- `cent::blocking::Client::new(config)` (feature `blocking`): same methods, no `.await`.
- Requests: `XRequest::new(required fields)` plus a builder method per optional field.
  Payloads are `Box<RawValue>`: `cent::json(&value)?` for serde values,
  `cent::RawValue::from_string(text)?` for JSON text you already have.

## Publish with retry

<!-- example: server-rust-retry lang=rust sdk=rustcent deps=serde_json@1 wrap=rustcent -->
```rust
use std::time::{Duration, Instant};

let request = PublishRequest::new("orders:42")
    .data(cent::json(&serde_json::json!({"status": "paid"}))?)
    .idempotency_key("order-42-paid");               // the same key on every attempt
let backoff = cent::exponential_backoff(Duration::from_millis(200), Duration::from_secs(5));
let deadline = Instant::now() + Duration::from_secs(10);
let c = client.with_deadline(deadline);
let mut attempt = 1;
let res = loop {
    match c.publish(request.clone()).await {
        Err(e) if e.is_retryable() && attempt < 3 => {
            cent::wait(deadline, backoff.delay(attempt)).await?;
            attempt += 1;
        }
        result => break result?,
    }
};
```

## Broadcast

`broadcast` returns `Err` unless every channel got the publication. Partial failure:
`Error::BroadcastFailedChannels(e)` with `e.failed()`, `e.errors()`, `e.retryable_channels()`,
`e.result()`. Any other error failed the request as a whole.

<!-- example: server-rust-broadcast lang=rust sdk=rustcent deps=serde_json@1 wrap=rustcent -->
```rust
use cent::{BroadcastRequest, BroadcastRetryOptions, Error};

let req = BroadcastRequest::new(["user:1", "user:2"])
    .data(cent::json(&serde_json::json!({"text": "hi"}))?)
    .idempotency_key("notice-7");
match client.broadcast(req.clone()).await {
    Ok(res) => println!("{} channels", res.channels.len()),
    Err(Error::BroadcastFailedChannels(e)) => {
        for (channel, err) in e.errors() { eprintln!("{channel}: {err}"); }
    }
    Err(e) => return Err(e.into()),
}
// Resends only to channels which may still succeed, one key for every attempt (default: 2 attempts).
let res = client.broadcast_with_retry(req, BroadcastRetryOptions::default()
    .max_attempts(4).attempt_timeout(Duration::from_secs(2))).await;
if let Err(e) = &res {
    if let Some(r) = e.broadcast_result() {           // also set inside Error::RetryStopped
        for ch in r.failed() { eprintln!("{} failed after {} attempts", ch.channel, ch.attempts); }
    }
}
```

## Presence and history

<!-- example: server-rust-history lang=rust sdk=rustcent deps=serde_json@1 wrap=rustcent -->
```rust
use cent::{HistoryRequest, PresenceRequest, PresenceStatsRequest};

let p = client.presence(PresenceRequest::new("chat:1")).await?;   // p.presence: BTreeMap<client id, ClientInfo>
let s = client.presence_stats(PresenceStatsRequest::new("chat:1")).await?; // s.num_clients, s.num_users
let h = client.history(HistoryRequest::new("chat:1").limit(10)).await?;    // h.publications, h.offset, h.epoch
let mut pages = client.history_all(HistoryRequest::new("chat:1").limit(100)); // limit >= 1, no reverse
while let Some(item) = pages.next().await {
    let item = item?;           // HistoryItem: derefs to Publication; item.position() to resume
    println!("{} {:?}", item.offset, item.data.as_ref().map(|d| d.get()));
}
```

Without `presence` / `history_size`+`history_ttl` on the namespace, Centrifugo answers code 108.

## Batch and commands

<!-- example: server-rust-batch lang=rust sdk=rustcent deps=serde_json@1 wrap=rustcent -->
```rust
let mut batch = client.new_batch(cent::BatchOptions::default()); // .parallel(true): concurrent
let p = batch.publish(PublishRequest::new("news").data(cent::json(&1)?));
batch.send().await?;            // Error::BatchFailedCommands when some commands failed
let offset = p.result()?.offset;
let cmd = cent::Command::publish(PublishRequest::new("news").data(cent::json(&1)?))?;
// outbox: cmd.method(), cmd.payload() (a jsonb column); Kafka: cmd.to_json()
```

## Tokens

<!-- example: server-rust-tokens lang=rust sdk=rustcent deps=serde_json@1 wrap=rustcent -->
```rust
use std::time::Duration;
use cent::token::{self, ConnectionClaims, Key, SubscriptionClaims};
use cent::Expiry;

let key = Key::hmac(std::env::var("CENTRIFUGO_HMAC_SECRET")?)?; // client.token.hmac_secret_key
let conn = token::connection(&key, &ConnectionClaims::new("42", Expiry::after(Duration::from_secs(3600))))?;
let sub = token::subscription(&key, &SubscriptionClaims::new("42", "private:42", Expiry::after(Duration::from_secs(3600))))?;
```

Expiry is required: `Expiry::At(SystemTime)`, `Expiry::after(d)`, or `Expiry::Never` on purpose.
Asymmetric keys: `Key::from_pem`, `.with_key_id(id)` for JWKS. `cent::endpoints::Handlers::new()
.connection_token(..)` / `.subscription_token(..)` serve the client SDK token endpoints;
`Err(endpoints::Forbidden.into())` answers 403 and the client stops asking.

## Proxy handlers

`cent::proxy::Handlers` gives a `cent::Handler` per proxy type (`connect`, `refresh`,
`subscribe`, `publish`, `rpc`, `sub_refresh`, ...). The function takes
`(http::request::Parts, request)` and returns `Result<result, proxy::Rejection>`.

<!-- example: server-rust-proxy lang=rust sdk=rustcent deps=serde_json@1 wrap=rustcent -->
```rust
use cent::proxy::{self, Rejection};

let handlers = proxy::Handlers::new().on_error(|parts, err| eprintln!("{}: {err}", parts.uri.path()));
let connect = handlers.connect(|parts, _req| async move {
    let Some(user) = parts.headers.get("x-user").and_then(|v| v.to_str().ok()) else {
        return Err(Rejection::from(proxy::Disconnect::new(4501, "unauthorized")));
    };
    Ok(proxy::ConnectResult::new().user(user))
});
let subscribe = handlers.subscribe(|_, req| async move {
    if !req.channel.starts_with("public:") {
        return Err(Rejection::from(proxy::Error::new(403, "permission denied")));
    }
    Ok(proxy::SubscribeResult::new())
});
// feature "tower": axum::Router::new().route_service("/centrifugo/connect", connect)
// any framework: handler.handle(http::Request<Bytes>).await -> http::Response<Bytes>
```

Any other error (`?`) answers 500 and goes to `on_error`.

## Errors

`cent::Error` variants: `Api(ApiError { code, message, temporary })`, `Http`, `Decode`,
`InvalidRequest` (not sent), `BroadcastFailedChannels`, `BatchFailedCommands`, `Timeout`,
`Network`, ... Use `err.api_code() == Some(ApiError::NOT_AVAILABLE)` (constants
`UNKNOWN_CHANNEL`, `NOT_FOUND`, `BAD_REQUEST`, `NOT_AVAILABLE`, `TOO_MANY_REQUESTS`,
`UNRECOVERABLE_POSITION`, ...), `err.is_unauthorized()` (HTTP 401), `err.is_retryable()`.
`api_code()` is `None` for partial errors.

## Look up the rest offline

Crate sources: `~/.cargo/registry/src/*/cent-0.2.1/src` (or `cargo doc -p cent --open`).
Every method, request builder and `Config` option is there; tests can pass a fake
`Config::http_client`.

## Traps

- Wrong: `.data(serde_json::json!(..))` → Right: `.data(cent::json(&value)?)`;
  payloads are `Box<RawValue>`.
- Wrong: `cent::json(&json_string)` for JSON text (publishes a JSON string) →
  Right: `RawValue::from_string(text)?`.
- Wrong: `broadcast` inside the generic retry loop (`e.is_retryable()` is
  true for a partial failure) → Right: `broadcast_with_retry`, or resend only
  `e.retryable_channels()` with the same key.
- Wrong: `e.api_code() == Some(102)` on a broadcast error → Right: iterate `e.errors()`.
- Wrong: one `Client` used from several tokio runtimes → Right: one client
  per runtime, or `blocking::Client`.
- Wrong: `proxy::Error::new(4001, ..)` → Right: 4000–4999 belongs to `proxy::Disconnect`.
