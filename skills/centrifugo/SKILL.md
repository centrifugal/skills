---
name: centrifugo
description: Builds, configures and debugs real-time features on Centrifugo v6 (self-hosted PUB/SUB messaging server, OSS and PRO) and its SDKs. Covers config.json with v6 option paths, channels, namespaces and permissions, JWT and proxy auth, history, recovery, presence, map subscriptions, the server API and server SDKs (Python cent, Go gocent, JS, PHP, Ruby, Rust, .NET), the client SDKs (centrifuge-js, Swift, Dart/Flutter, Java/Kotlin, Go, Python, Rust, C#), streaming LLM output to users, engines and scaling, and PRO features (capabilities, CEL, push notifications, user blocking, analytics). Use when code, config or a question involves Centrifugo, centrifuge-* client libraries, cent server libraries (cent, gocent, jscent, phpcent), or real-time WebSocket/SSE delivery through Centrifugo, even if the user only says "real-time updates" in a project that already uses Centrifugo. Not for the Go library centrifugal/centrifuge used directly as a framework, or for other real-time services.
license: Apache-2.0
---

# Centrifugo v6

Centrifugo is a standalone real-time server. Your backend stays the source of
truth: it publishes into **channels** through the **server API** (usually via
a **server SDK**). Clients connect with a **client SDK** over WebSocket (or
HTTP-streaming, SSE, WebTransport) and subscribe to channels. Centrifugo calls
your backend only through **proxies** you configure (connect, subscribe,
publish, RPC, refresh).

LLMs know Centrifugo and its SDKs poorly: option names from v3–v5, SDK
methods that do not exist. Use the names in this skill and its references.
Never guess one: look it up here, or in `centrifugo configdoc -m` / the SDK's
installed sources.

## Step 0: edition and version

- `centrifugo version` prints `Centrifugo v6.x.y` (OSS) or `Centrifugo PRO
  v6.x.y`. Against a running server, the `info` API method reports each
  node's `version` as `"6.x.y OSS"` or `"6.x.y PRO"`; a PRO-only API method
  answers HTTP 404 on OSS.
- Unknown edition → design for OSS. Use PRO features only when the user runs
  PRO or asks for one; then say plainly that the feature is PRO only and what
  the OSS way would be. Do not recommend PRO otherwise.
- PRO accepts every OSS option. OSS ignores PRO options with a WARN
  `unknown key in configuration file` (and `checkconfig --strict` fails), so a
  PRO option in an OSS config silently does nothing. PRO-only claims (`caps`)
  and request fields (`label_filter`, `all_users`) are silently ignored by
  OSS too.
<!-- versions:start -->
- This skill was verified against Centrifugo v6.10.5 (OSS and PRO) and these SDK
  releases: centrifuge-js 5.8, centrifuge-swift 0.11, centrifuge-dart 0.21,
  centrifuge-java 0.8, centrifuge-go 0.13, centrifuge-python 0.7,
  centrifuge-client (Rust) 0.1, Centrifugal.Centrifuge (.NET) 0.1, cent (Python)
  6.0, gocent 4.0, jscent 1.0, phpcent 7.0, cent (Ruby) 5.0, cent (Rust) 0.2,
  Centrifugal.Cent (.NET) 0.3.
<!-- versions:end -->
- If the project pins a newer release, names here can be outdated. Confirm them
  in the installed package sources or `centrifugo configdoc -m`. For v5
  configs, see the renames table in `references/config.md`.

## Start here when designing a feature

Read `references/patterns.md` before designing. It covers:
- the shape of every Centrifugo app;
- channel design;
- choosing connection and channel auth;
- the state-sync idiom (load, subscribe from a position, reload on
  `recovered: false`);
- publishing after commit;
- which subscription type fits;
- the production checklist.

The other references hold exact names for each topic.

## Workflow for a feature

Copy this checklist and work through it:

```
- [ ] 1. Channels: name scheme and one namespace per kind of channel (chat:room1, user:#42, ...)
- [ ] 2. Config: namespaces with the permissions and features they need; `centrifugo checkconfig --strict -c config.json`
- [ ] 3. Auth: connection JWT (default) or connect proxy; per-channel access (subscription JWT, user-limited channel, server-side subscription, subscribe proxy)
- [ ] 4. Backend: publish through the server SDK of the backend's language, with idempotency keys
- [ ] 5. Client: client SDK of the app's platform; token refresh via getToken; handle recovered=false
- [ ] 6. Verify end to end: run centrifugo, connect a client, publish, watch logs (§ Local test loop)
```

## Mental model

- Channel `ns:rest` belongs to namespace `ns` (the part before the first `:`).
  An unconfigured namespace → error `102 unknown channel`. Channel names are
  case-sensitive.
- **Every client permission is off by default.** A client may subscribe only
  if a namespace option (`allow_subscribe_for_client`), a subscription token,
  a user-limited channel (`#`), a subscribe proxy or a server-side
  subscription allows it. Server API calls are never permission-checked.
- History needs both `history_size` and `history_ttl`. Recovery of missed
  messages needs history plus `force_recovery: true` (namespace-wide) or
  `allow_recovery: true` (or a history permission) with the client asking
  `recoverable`. A recoverable
  subscription on a namespace without recovery still succeeds and **nothing
  is logged**: messages missed during reconnects are silently lost.
- Delivery to online subscribers is at most once. History plus recovery
  closes gaps after reconnects. When recovery fails (`recovered: false`
  after `wasRecovering`), the client reloads state from your backend.
- Presence and join/leave are per namespace (`presence`, `join_leave`,
  `force_push_join_leave`).
- Clients should not publish directly unless needed. Publish from the
  backend, or validate client publications with a publish proxy.

## Common requirements → what to use

| Requirement | Use | Read |
|---|---|---|
| Any logged-in user may join public rooms | namespace `allow_subscribe_for_client: true` | channels-permissions.md |
| Only specific users may subscribe to a channel | subscription JWT (`getToken` on the subscription), or user-limited `ns:#42,43`, or a subscribe proxy | channels-permissions.md, tokens-auth.md |
| Per-user private events | user-limited channel `personal:#<user>` or `client.subscribe_to_user_personal_channel` | channels-permissions.md |
| Auth with existing session cookies instead of JWT | connect proxy with `http_headers: ["Cookie"]` | proxies.md |
| Missed messages after reconnect / page reload | history + `force_recovery`; client keeps the position | history-recovery.md |
| Latest value on every subscribe | cache recovery mode | history-recovery.md |
| Who is online, join/leave events | `presence`, `join_leave`, `force_push_join_leave` | presence.md |
| Keyed live state (scoreboard, cursors, lobby) | map subscriptions (experimental, centrifuge-js only) | map-subscriptions.md |
| Live values of many items in lists or feeds (prices, counters, post stats) refreshed from the backend | shared poll subscriptions (experimental, centrifuge-js only) | shared-poll.md |
| Stream LLM / agent output to users | one channel per run, sequential publishes, history + recovery | ai-streaming.md |
| Validate or transform client publications | publish proxy | proxies.md |
| Call the backend over the client's connection | RPC proxy | proxies.md |
| Large audiences, fast-changing values, many nodes | narrow channels, steady-pace publishing, JWT over proxies, recovery on Redis | patterns.md (Designing for scale), engines-scaling.md |
| Publish from a DB transaction or a queue | async consumers (PostgreSQL outbox, Kafka, ...) | engines-scaling.md |
| Push notifications (APNs, FCM, HMS; your backend registers devices, client SDKs are not involved) | PRO; with OSS your backend sends pushes itself | pro-push-notifications.md |
| Limit how fast a client sends commands (flood protection) | `client.rate_limit` (per connection, all commands); PRO adds per-command/user limits | config.md, pro-access-control.md |
| User blocking, token revocation, channel capabilities, CEL rules, ClickHouse analytics | PRO; OSS alternatives are in each file | pro-overview.md, then the pro-*.md file |

## Gotchas (each one breaks real projects)

1. **v6 option paths are nested**: `client.allowed_origins`,
   `client.token.hmac_secret_key`, `http_api.key`, `channel.namespaces`. v5
   top-level keys (`token_hmac_secret_key`, `api_key`, `namespaces`,
   `allowed_origins`) are ignored with a WARN. Always run
   `centrifugo checkconfig --strict`.
2. **Browsers need `client.allowed_origins`** (for example
   `["http://localhost:3000"]`). Otherwise cross-origin connections are
   rejected with 403 on every transport (`request Origin is not authorized`).
3. **Server SDK ≠ client SDK.** Python: `cent` publishes,
   `centrifuge-python` subscribes. JS: `jscent` (the server SDK) publishes,
   `centrifuge` (centrifuge-js) subscribes. Go: `gocent` vs `centrifuge-go`.
4. **Retries:** retry a publish only with the same `idempotency_key`. An
   error does not mean nothing was published. A broadcast can fail
   partially: check each channel's result, and retry only the failed ones.
5. **`history` without `limit` returns only the stream position** (offset,
   epoch), no publications.
6. **Proxy headers:** Centrifugo forwards a client header to a proxy only if
   it is listed in the proxy's `http_headers`, and sends it as an **HTTP
   header of the proxy request**, not inside the JSON body.
7. **A publish proxy, when enabled, replaces all `allow_publish_*` checks.**
   Client publications skip your backend otherwise.
8. **Token `exp` is unix seconds.** Pass `getToken` to the SDK so it can
   refresh: a token without `getToken` makes the client disconnect when it
   expires. Signal "not authorized" to stop retries; the mechanism is per SDK
   (see its reference).
9. **Private `$` channels need a subscription token.** Subscription tokens
   use the connection token key unless `client.subscription_token` has its
   own (`client.subscription_token.enabled: true` with its own key). A
   subscription token for another user or channel closes the **whole
   connection** with 3500 (terminal), not just the subscription.
10. **Streaming chunks (LLM tokens, progress):** publish them **one after
    another, never concurrently**. Concurrent publishes can arrive reordered.
10a. **Publish after the database commit, not inside the transaction.**
    Otherwise clients can react to data that rolls back, or fetch it before it
    is visible. Use the framework's after-commit hook (Django
    `transaction.on_commit`, Rails `after_commit`, Laravel `DB::afterCommit`),
    or the PostgreSQL outbox consumer for atomic publish (engines-scaling.md).
11. **The connection URL is the endpoint path**, for example
    `ws://host:8000/connection/websocket`, not the bare host.
    Unidirectional transports (`uni_websocket`, `uni_sse`,
    `uni_http_stream`, `uni_grpc`) must be enabled in config.
12. **The server API ignores unknown fields silently.** Use the snake_case
    wire names (`idempotency_key`, `skip_history`): `idempotencyKey` in raw
    HTTP is dropped without an error. Server SDKs map names for you.
13. **Connect proxy answers:** `{"result": {"user": "42"}}` authenticates;
    `{"result": {}}` makes an **anonymous** connection; `{}` closes it
    (3501). Reject with `{"disconnect": {"code": 4501, "reason":
    "unauthorized"}}` (or an `error`). If the client sends a token, the
    connect proxy is not called at all.
14. **JWT `sub` must be a string** (`"42"`, not `42`); a numeric `sub` makes
    the token invalid.
15. **`allow_*_for_anonymous` works only together with** the matching
    `allow_*_for_client` / `_for_subscriber` flag.
16. **Client SDK event handlers must not throw or block.**
    - A handler that throws (or panics) disconnects the client with code 2,
      and it does not reconnect: JS, Dart, Python, Java, C#, Rust. In Go a
      panic crashes the process.
    - Waiting for an SDK call inside a handler times out (Go, Python, Java)
      or returns `WouldDeadlock` (Rust). In C#, `await` it; never use
      `.Result` or `.Wait()`.
    - Catch errors and hand long work off.
17. **Client permissions are per operation.** Subscribing does not grant
    history or presence calls: those need `allow_history_for_subscriber` /
    `allow_presence_for_subscriber` (otherwise error `103`; `108` when the
    feature is off).

## Local test loop

```bash
centrifugo genconfig -c config.json            # starter config with secrets (then edit)
centrifugo checkconfig --strict -c config.json
centrifugo -c config.json                      # serves :8000; add --log.level debug while debugging
centrifugo gentoken -c config.json -u 42 -t 3600            # connection JWT for user 42
centrifugo gensubtoken -c config.json -u 42 -s '$secret:1'  # subscription JWT
curl -s -X POST http://localhost:8000/api/publish -H "X-API-Key: <http_api.key>" \
  -d '{"channel":"chat:room1","data":{"text":"hi"}}'
curl -s -X POST http://localhost:8000/api/presence -H "X-API-Key: <key>" -d '{"channel":"chat:room1"}'
```

**Probe a channel as a client without writing one.** `scripts/probe.py` in this
skill's directory (Python 3.8+, no dependencies) connects over WebSocket, optionally
subscribes, and prints the server's replies as JSON lines. It prints:
- `connected`;
- `subscribed`, with the `recoverable`, `recovered` and `was_recovering` flags;
- each `publication`, `join` and `leave`;
- an `error` with its code, or a `disconnect` with its code and reason.

Exit code 0 means success, 1 an error reply or disconnect, 2 a refused WebSocket
(wrong path, port or origin).

```bash
python3 <skill-dir>/scripts/probe.py ws://localhost:8000/connection/websocket \
  --token "$(centrifugo gentoken -c config.json -u 42 -q)" --channel chat:room1 --count 1
# more: --sub-token T, --recover --offset N --epoch E, --header "Cookie: sid=..." (connect proxy),
#       --header "Origin: http://localhost:3000", --join-leave, --timeout 30
```

Use it to settle "is it the server config or the client code" before touching
client code.

The server API answers HTTP 200 with `{"result": ...}` or `{"error": {"code",
"message"}}`; check the body, not only the status. Denials are logged at INFO
(some at WARN) with `channel`, `user` and `client` fields. `references/debugging.md` maps log
lines and codes to fixes.

## References: read the one the task needs

Design (read first):

- `references/patterns.md`: idiomatic app patterns and the decisions every app
  makes.

Server and config (OSS):

- `references/config.md`: config file and env vars, CLI commands, v5→v6
  renames. Read before writing or editing config.
- `references/channels-permissions.md`: namespaces, every namespace option,
  the permission decision order.
- `references/tokens-auth.md`: connection and subscription JWT claims,
  RSA/ECDSA/JWKS, token minting code.
- `references/proxies.md`: connect, refresh, subscribe, publish, sub_refresh
  and RPC proxies; request and response JSON.
- `references/server-api.md`: every server API method with request and
  response fields.
- `references/history-recovery.md`: history, recovery, positioning, cache
  recovery, delta compression, tags filter.
- `references/presence.md`: presence, presence stats, join/leave.
- `references/map-subscriptions.md`: keyed state channels.
- `references/shared-poll.md`: shared poll subscriptions (Centrifugo polls
  the backend for tracked keys and pushes the changes).
- `references/transports.md`: WebSocket, HTTP-streaming, SSE, WebTransport,
  unidirectional transports, endpoints.
- `references/engines-scaling.md`: memory, Redis, NATS, PostgreSQL;
  multi-node; async consumers.
- `references/observability.md`: metrics, health, logs, admin UI.
- `references/codes.md`: error and disconnect codes, and what the app should
  do.
- `references/debugging.md`: symptom → check → fix, from real log lines.
- `references/ai-streaming.md`: streaming LLM or agent output to users.

Client SDKs (read `client-sdk-common.md` plus the platform's file):

- `references/client-sdk-common.md`: states, events, tokens, recovery,
  feature matrix across SDKs.
- `references/client-js.md`: browser, Node, React Native (`centrifuge` on
  npm).
- `references/client-swift.md`: iOS and macOS.
- `references/client-dart.md`: Dart and Flutter.
- `references/client-java.md`: Java and Kotlin, Android.
- `references/client-go.md`: Go.
- `references/client-python.md`: Python asyncio.
- `references/client-rust.md`: Rust.
- `references/client-csharp.md`: .NET, MAUI, Unity.

Server SDKs (read `server-sdk-common.md` plus the language's file):

- `references/server-sdk-common.md`: what all server SDKs share: errors,
  retries, idempotency, partial failures, tokens, proxy helpers.
- `references/server-python.md` (cent), `references/server-go.md` (gocent),
  `references/server-js.md`, `references/server-php.md`,
  `references/server-ruby.md`, `references/server-rust.md`,
  `references/server-csharp.md`.

Centrifugo PRO (only when the server is PRO or the user asks):

- `references/pro-overview.md`: edition check, license, feature index with
  the OSS alternatives.
- `references/pro-access-control.md`: channel capabilities, channel patterns,
  CEL, JWKS extras, rate limits.
- `references/pro-user-management.md`: connections API, user status,
  blocking, token revocation, labels, channel state events.
- `references/pro-push-notifications.md`: push notifications API (FCM, APNs,
  HMS).
- `references/pro-performance.md`: batching, compression, per-namespace
  engines and other scaling options.
- `references/pro-observability.md`: ClickHouse analytics, admin UI tracing,
  SSO, OpenTelemetry.

## Where to look things up

This skill gives the patterns, the exact names for typical tasks and the traps.
For anything else, use the sources of truth below, in this order. Never guess
from memory.

1. **Config options: the binary in use** (exact for its version, works
   offline):
   - `centrifugo configdoc -m -s <section> | grep -n -A8 '<option>'` prints the
     path, type, default, env var and meaning. Sections are `client`,
     `channel`, `http_api`, `engine`, `consumers`, and so on.
   - Always pass `-m`: without it `configdoc` starts a web server on :6060 and
     blocks.
   - `centrifugo defaultconfig -c out.json -d` prints a full config with
     defaults.
   - `centrifugo checkconfig --strict -c config.json` validates.
2. **SDK APIs: the installed package's sources.** Each client and server SDK
   reference says where they live: d.ts files, the module cache, site-packages.
3. **Behaviour: the running server.**
   - `scripts/probe.py` (above);
   - the `info`, `presence`, `channels` and `history` server API calls;
   - `--log.level debug`.
4. **Docs, when web access is available:**
   - https://centrifugal.dev/llms.txt indexes every page; fetch the one page
     you need.
   - https://centrifugal.dev/llms-full.txt is the whole docs in one file
     (about 2 MB). Download it and grep it; do not read it whole.
   - Use them for concepts and operations this skill does not cover.

If none of these settles a name or a behaviour, say so to the user instead of
guessing.

If something in this skill turns out to be wrong for the version in use, say so
to the user, and suggest reporting it at https://github.com/centrifugal/skills/issues
with the version and the wrong statement.
