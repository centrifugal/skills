# centrifuge-rust (Rust client SDK)

Exact API of the `centrifuge-client` crate 0.1.3.

Contents: Install · Client builder · Events · Subscriptions · Calls and
results · Errors · Tokens · Concurrency · Platforms · Example · Look up the
rest offline · Traps

## Install

```toml
[dependencies]
centrifuge-client = "0.1"
tokio = { version = "1", features = ["macros", "rt-multi-thread", "signal"] }
```

The package is `centrifuge-client`; the library is imported as `centrifuge`
(`use centrifuge::Client;`). Tokio runtime, MSRV 1.85. Default features
include `json`, `http-stream`, `delta`, `serde`.

## Client builder

```rust
let client = Client::builder("wss://host/connection/websocket") /* options */ .build()?;
let client = Client::builder_with_transports([
    TransportEndpoint::websocket("wss://host/connection/websocket"),
    TransportEndpoint::http_stream("https://host/connection/http_stream"),
]).build()?;
```

`build()` returns `Result<Client, Error>` and must run inside a Tokio runtime
(or set `.runtime(handle)`). `ClientBuilder` methods:

| Method | Default / notes |
|---|---|
| `.token(impl Into<String>)` | connection token |
| `.get_token(\|ConnectionTokenContext\| async { Ok(Some(token)) })` | see Tokens |
| `.protocol(Protocol::Json)` | `Protocol::Protobuf` is the default |
| `.data(impl Into<Bytes>)` | connect data |
| `.http_headers(http::HeaderMap)` | real headers (native only) |
| `.emulated_headers(HashMap<String,String>)` | sent in the connect frame; reach a proxy only if listed in its `emulated_headers` |
| `.timeout(Duration)` | 5s |
| `.runtime(tokio::runtime::Handle)` | needed when `build()` runs outside a runtime (Tauri setup) |

Other builder methods (TLS, proxy, reconnect delays, event delivery):
`ClientBuilder` in the crate sources.

`Client` (cheap to clone):

| Method | Notes |
|---|---|
| `connect() -> Result<(), Error>` | returns at once; `Err(ClientClosed)` after close |
| `disconnect()` | subscriptions keep positions for the next `connect()` |
| `close() -> impl Future<Output = ()>` | final; subscriptions unsubscribed with code 2; await it |
| `state() -> State` | `State::Disconnected`, `Connecting`, `Connected`, `Closed` |
| `ready(Option<Duration>).await` | wait until connected |
| `set_token`, `set_data`, `set_http_headers`, `set_emulated_headers` | apply from the next connect |
| `new_subscription(channel) -> SubscriptionBuilder` | |
| `get_subscription(&str) -> Option<Subscription>`, `remove_subscription(&sub)` | registry |
| `publish(&str, data).await`, `history(&str, HistoryOptions).await`, `presence(&str).await`, `presence_stats(&str).await` | |
| `rpc(&str, data).await -> Result<RpcResult, Error>` | |
| `publish_json(&str, &T)`, `rpc_json::<Req, Resp>(..)` | feature `serde` |
| `downgrade() -> WeakClient` | for capturing in handlers |

## Events

Handlers on the builder or later on the handle; one handler per kind,
registering again replaces it. Signature `FnMut(&Client, Event)`:
`on_connecting(ConnectingEvent{code, reason})`,
`on_connected(ConnectedEvent{client_id, version, data: Option<Bytes>, transport})`,
`on_disconnected(DisconnectedEvent{code, reason})`,
`on_error(ErrorEvent{error: ClientError})`; for server-side subscriptions
`on_subscribed`, `on_publication` (`ServerPublicationEvent{channel,
publication}`), etc.

Subscription handlers, `FnMut(&Subscription, Event)`: `on_subscribing`,
`on_subscribed(SubscribedEvent{was_recovering, recovered, recoverable,
positioned, stream_position: Option<StreamPosition>, data})`,
`on_unsubscribed`, `on_error(SubscriptionErrorEvent{error})`,
`on_publication(PublicationEvent)`, `on_join(JoinEvent{info})`,
`on_leave(LeaveEvent{info})`.

`PublicationEvent` derefs to `Publication{data: Bytes, offset: u64, tags,
info: Option<ClientInfo>, ..}`, so `e.data` and `e.offset` work; `e.json::<T>()`
with feature `serde`.

## Subscriptions

`client.new_subscription("chat:index")` then: `.token(..)`,
`.get_token(|SubscriptionTokenContext| async { Ok(token) })` (`ctx.channel`),
`.data(..)`, `.recoverable(bool)`, `.positioned(bool)`, `.join_leave(bool)`,
`.since(StreamPosition::new(offset, epoch))`, `.delta(DeltaType::Fossil)`,
`.tags_filter(Filter::eq("k", "v"))` (also `in_`, `and`, `or`, `not`, ...),
`.get_state(|ctx| async { Ok(position) })` (Centrifugo >= 6.8), handlers,
then `.build()?`.

`Subscription` (cheap to clone): `subscribe()`, `unsubscribe()` (both return
at once), `ready(Option<Duration>).await`, `state() -> SubState`
(`Unsubscribed`, `Subscribing`, `Subscribed`), `channel()`, `set_data`,
`set_tags_filter(Option<FilterNode>)`, `publish(data).await`,
`publish_json(&T).await`, `history(HistoryOptions).await`,
`presence().await`, `presence_stats().await`. Dropping the last handle does
not unsubscribe.

## Calls and results

- `HistoryOptions::new()` asks for the position only; `.limit(n)`, `.all()`,
  `.since(pos)`, `.reverse(true)`. `HistoryResult{publications, offset, epoch}`.
- `PresenceResult{clients: HashMap<String, ClientInfo>}`,
  `PresenceStatsResult{num_clients, num_users}` (`u32`), `RpcResult{data}`.
- `publish` returns `Result<(), Error>`.
- Calls wait for the connection (and subscription) up to `timeout`.
- With `Protocol::Json`, payloads must be valid JSON (`Error::InvalidData`).

## Errors

`centrifuge::Error` (non-exhaustive): `Timeout`, `ClientDisconnected`,
`ClientClosed`, `SubscriptionUnsubscribed`, `DuplicateSubscription`,
`Server(ServerError{code, message, temporary})`, `InvalidData(String)`,
`Transport{status, message}`, `Configuration(String)`, `WouldDeadlock`.

## Tokens

- Connection getter returns `Result<Option<String>, TokenError>`:
  `Ok(Some(t))` uses `t`; `Ok(None)` connects without a token.
- Subscription getter returns `Result<String, TokenError>`; an empty string
  means unauthorized.
- `Err(TokenError::Unauthorized)` stops (code 1). `?` converts any
  `std::error::Error` into `TokenError::Other`, which is retried with backoff.
- Getters run as tasks on the runtime, never on the handler thread.

## Concurrency

- Handlers run one at a time on a thread of the client's own, so a slow
  handler never blocks the runtime, but the client processes nothing else
  meanwhile: a call that must wait for it (e.g. `ready()` while connecting)
  fails at once with `Error::WouldDeadlock`. Spawn work that waits.
- Handlers receive `&Client` / `&Subscription`; use those instead of capturing
  a handle (a captured `Client` creates a reference cycle; capture
  `client.downgrade()` if needed).

## Platforms

- Desktop/Tauri: build in `setup` with `.runtime(tauri::async_runtime::handle().inner().clone())`.
- Browser (wasm32): same API; no proxy/TLS/`http_headers` settings (error if
  set) — use `.emulated_headers(..)`; handlers run inline on the page thread.
- Android: call `centrifuge::android::init_with_env(&mut env, context)` before
  `build()`.

## Example

`cargo check`ed and run against Centrifugo v6.10.4. Extra dependencies:
`reqwest = { version = "0.12", features = ["json"] }`,
`serde = { version = "1", features = ["derive"] }`.

<!-- example: client-rust lang=rust sdk=centrifuge-rust deps=tokio@1+macros+rt-multi-thread+signal,reqwest@0.12+json,serde@1+derive -->
```rust
use centrifuge::{Client, Error, TokenError};
use serde::Deserialize;

const BACKEND: &str = "http://localhost:3000"; // your app backend issuing tokens

#[derive(Deserialize)]
struct TokenResponse {
    token: String,
}

async fn fetch_token(url: String) -> Result<String, TokenError> {
    let resp = reqwest::get(&url).await?; // `?`: any error -> TokenError::Other, retried with backoff
    let status = resp.status();
    if status == reqwest::StatusCode::UNAUTHORIZED || status == reqwest::StatusCode::FORBIDDEN {
        return Err(TokenError::Unauthorized); // stop: disconnected(1) / unsubscribed(1)
    }
    Ok(resp.error_for_status()?.json::<TokenResponse>().await?.token)
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let client = Client::builder("ws://localhost:8000/connection/websocket")
        .get_token(|_ctx| async move {
            Ok(Some(fetch_token(format!("{BACKEND}/centrifugo/connection_token")).await?))
        })
        .on_connecting(|_, e| println!("connecting: {} ({})", e.reason, e.code))
        .on_connected(|_, e| println!("connected: {}", e.client_id))
        .on_disconnected(|_, e| println!("disconnected: {} ({})", e.reason, e.code))
        .on_error(|_, e| eprintln!("client error: {}", e.error))
        .build()?;

    let sub = client
        .new_subscription("chat:index")
        .recoverable(true)
        .get_token(|ctx| async move {
            fetch_token(format!("{BACKEND}/centrifugo/subscription_token?channel={}", ctx.channel)).await
        })
        .on_subscribed(|_, e| {
            if e.was_recovering && !e.recovered {
                println!("missed publications lost: reload state from the backend");
            }
        })
        .on_unsubscribed(|_, e| println!("unsubscribed: {} ({})", e.reason, e.code))
        .on_error(|_, e| eprintln!("subscription error: {}", e.error))
        .on_publication(|_, e| {
            println!("publication offset={} data={}", e.offset, String::from_utf8_lossy(&e.data));
        })
        .build()?; // Err(Error::DuplicateSubscription) if the channel is registered

    sub.subscribe(); // returns at once
    client.connect()?; // returns at once

    match sub.publish(r#"{"text":"hello"}"#).await {
        // waits until subscribed (up to `timeout`)
        Ok(()) => {}
        Err(Error::Server(e)) => eprintln!("server error {}: {}", e.code, e.message),
        Err(e) => eprintln!("publish failed: {e}"),
    }

    tokio::signal::ctrl_c().await?;
    client.close().await;
    Ok(())
}
```

## Look up the rest offline

Crate sources, or `cargo doc --open -p centrifuge-client`:

```bash
ls ~/.cargo/registry/src/*/centrifuge-client-0.1.3/src/
# client.rs (ClientBuilder, Client), subscription.rs, error.rs, events.rs
ls ~/.cargo/registry/src/*/centrifuge-client-core-0.1.3/src/
# types.rs, filter.rs, codes.rs
```

## Traps

- Wrong: `centrifuge = "..."` in Cargo.toml → Right: crate
  `centrifuge-client` (import `centrifuge`); crates.io `centrifuge` is not this SDK.
- Wrong: `Client::new(url, config)` → Right: `Client::builder(url)...build()?`.
- Wrong: `client.connect().await` → Right: `connect()` is sync, returns
  `Result`; await `client.ready(None)` to know it connected.
- Wrong: `sub.subscribe().await?` → Right: `subscribe()` returns `()`;
  `sub.ready(None).await?`.
- Wrong: connection getter returning `Ok(token)` → Right: `Ok(Some(token))`;
  the subscription getter returns `Ok(token)`.
- Wrong: `.on("publication", ...)` / one-argument closures → Right: two
  arguments: `|sub, e|`.
- Wrong: `ready(...)` or waiting on a call inside a handler while not
  connected → Right: `tokio::spawn` it; else `Error::WouldDeadlock`.
- Wrong: capturing `client` in its own handler → Right: the handler's
  `&Client` argument or `client.downgrade()` (else a reference cycle leaks).
- Wrong: `drop(client)` at shutdown → Right: `client.close().await`.
- Wrong: `Protocol::Json` with non-JSON bytes → Right: default Protobuf for
  binary payloads (else `Error::InvalidData`).
- Wrong: `HistoryOptions::new()` expecting publications → Right: `.limit(n)`
  or `.all()`.
- Wrong: `Client::builder(...).build()` outside a Tokio runtime → Right:
  `.runtime(handle)`.
