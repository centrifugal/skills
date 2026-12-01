# Sources: references/client-rust.md

Repo `centrifugal/centrifuge-rust`, tag `v0.1.3` (commit d12092d). crates.io
`centrifuge-client` max_version 0.1.3. crates.io also has an unrelated
`centrifuge` crate (0.0.0 placeholder).

| Fact | Source |
|---|---|
| Package `centrifuge-client`, lib name `centrifuge`, features and defaults | `crates/centrifuge-client/Cargo.toml` |
| MSRV 1.85 | workspace `Cargo.toml` |
| Re-exported types | `crates/centrifuge-client/src/lib.rs` |
| `Client::builder`, `builder_with_transports`, `connect` (Result, ClientClosed), `disconnect`, `close` (future), `state`, `ready`, setters, calls, `events`, `downgrade`, `statistics` | `src/client.rs` |
| Builder methods and defaults (name "rust") | `src/client.rs` `ClientBuilder::new`; `src/config.rs` `defaults` (TIMEOUT 5s, HANDSHAKE 5s, reconnect 500ms/20s, ping 10s, MAX_MESSAGE_SIZE 64<<20, resubscribe 500ms/20s) |
| `build()` needs a current runtime or `.runtime()` | `src/client.rs` `build` (`Handle::try_current`) |
| Handler names and event types | `src/client.rs` `client_handlers!`, `src/subscription.rs` `sub_handlers!`, `src/events.rs` |
| `PublicationEvent` Deref to `Publication` | `src/events.rs` |
| `Publication`, `StreamPosition::new`, `HistoryOptions` (`new` = position only, `limit`, `all`, `since`, `reverse`), result structs | `crates/centrifuge-client-core/src/types.rs` |
| `Filter` functions incl. `in_` | `crates/centrifuge-client-core/src/filter.rs` |
| `SubscriptionBuilder` methods | `src/subscription.rs` |
| Token getter signatures (`Result<Option<String>, TokenError>` vs `Result<String, TokenError>`), empty sub token = unauthorized | `src/client.rs` `get_token`, `src/subscription.rs` `get_token` docs |
| `Error` variants incl. `WouldDeadlock`; `TokenError` From impl | `src/error.rs` |
| `EventDelivery::Thread` default natively, `Inline` | `src/config.rs` |
| `ProxyConfig` variants, `TlsConfig` methods | `src/config.rs` |
| Codes modules | `crates/centrifuge-client-core/src/codes.rs` |
| `State`, `SubState` variants | `crates/centrifuge-client-core/src/machine/mod.rs` |
| Handler concurrency rules, panics stop client, WeakClient, Tauri, WASM, Android init | `README.md`; `src/android.rs` `init_with_env` |

Verification: example `cargo check`ed in a scratch crate with a path
dependency on the tag worktree (plus reqwest 0.12, serde), built and run
against Centrifugo v6.10.4: connected, received publications, `close().await`
emitted unsubscribed (2) and disconnected (0).

## Review fixes 2026-12-01

| Fact | Source |
|---|---|
| Handler panic → disconnected code 2 (`BAD_PROTOCOL`, "handler panicked") | centrifuge-client-core v0.1.3 machine/mod.rs L1277-1282 |
| Example `cargo check`ed against v0.1.3 (tag archive) | local build at the tag (scratch project, not kept) |
