# Sources: client-js.md

All facts read at centrifuge-js tag `5.8.0` (git worktree of
the tag).
npm `centrifuge@5.8.0` installed in a scratch dir; its `build/*.d.ts` match
the tag (`pageEventTarget`, `getState`, `newMapSubscription`,
`UnauthorizedError constructor(message: any)`, `history(opts: HistoryOptions)`).

| Fact | Source |
|---|---|
| Package `centrifuge`, exports `.` and `./build/protobuf`, ESM+CJS, types | package.json `name`, `exports`, `main`, `module`, `types` |
| Exports `Centrifuge`, `UnauthorizedError`, `Subscription`, types, codes | src/index.ts; src/protobuf.ts (`CentrifugeProtobuf as Centrifuge`) |
| unpkg `dist/centrifuge.js` / `dist/centrifuge.protobuf.js`, global `Centrifuge` | README "Install", "Protobuf support"; src/browser.ts; package.json `build-browser*` |
| Protobuf: `Uint8Array` payloads | README "Protobuf support" |
| v5 compatible with Centrifugo v4–v6 | README intro |
| Options and defaults | src/types.ts `Options`; src/centrifuge.ts `defaults` L64-86 |
| `headers` emulation needs Centrifugo v6 | src/types.ts `Options.headers`; README "headers" |
| `networkEventTarget` offline → disconnect with reconnect, online → reconnect | src/centrifuge.ts `_setNetworkEvents` (~L800-830) |
| `pageEventTarget` bfcache behaviour, `new EventTarget()` disables | src/types.ts `Options.pageEventTarget`; README "pageEventTarget" |
| SockJS deprecated, removed in Centrifugo v6 | README "Using SockJS"; types.ts `@deprecated` |
| Client methods and signatures | src/centrifuge.ts L252-680 |
| `ready()` rejects when disconnected / timeout | src/centrifuge.ts L440-464 |
| `setToken` / `setData` / `setHeaders` next attempt | src/centrifuge.ts L489-511 |
| Error codes 1, 3, 7, 10 | src/codes.ts `errorCodes` |
| Client events and context fields | src/types.ts `ClientEvents`, `*Context` interfaces |
| Client `error` types | `grep "type:"` in src/centrifuge.ts: transport, connect, connectToken, connectData, refresh, refreshToken, configuration |
| `State`, `SubscriptionState` enums | src/types.ts L50-54, L106-110 |
| Subscription options | src/types.ts `SubscriptionOptions` L614-673; defaults 500/20000 in src/subscription.ts constructor |
| delta+tagsFilter throws `cannot use delta and tagsFilter together` | src/subscription.ts `_setOptions` |
| Subscription methods, properties `channel`, `state`, `type` | src/subscription.ts L25-28, L209-395, L2859-2876 |
| Subscription events and `SubscriptionErrorType` | src/types.ts `SubscriptionEvents`, L370-379 |
| Map subscription API, `sync`/`update`, `MapEntry extends PublicationContext` (no `version`), no `history` on `MapSubscription` | src/types.ts `MapSubscriptionOptions`, `MapSyncContext`, `MapUpdateContext`, `MapEntry`; src/centrifuge.ts `MapSubscription` type L50-53, `newMap*` L267-347; README "Map subscriptions" |
| Shared poll methods | src/centrifuge.ts L350-435 |
| Transport fallback array, names, order and reuse | README "HTTP-based WebSocket fallbacks"; src/centrifuge.ts `_configure` L730-748, `_createTransport` L1072-1100 |
| `emulationEndpoint` used as a fetch URL as given (relative → page origin) | src/transport_http_stream.ts L198; src/transport_sse.ts L115 |
| same-origin credentials for emulation | README "HTTP-based WebSocket fallbacks" |
| Server `http_stream.enabled`, `sse.enabled`, `/emulation`; `webtransport.enabled`, `/connection/webtransport` | docs transports/http_stream.md, sse.md, webtransport.md |
| Node: `websocket: WebSocket` from `ws`; custom WebSocket subclass for headers | README "Using with NodeJS", "Custom WebSocket constructor" |
| SSE shim `eventsource` | src/types.ts `Options.eventsource` |
| Throwing handler → disconnect code 2 `exception in event handler`, no reconnect | src/centrifuge.ts `emit` L1794-1814; README "Errors in callbacks" |
| `removeSubscription` deletes from registry before unsubscribing (StrictMode remount works) | src/centrifuge.ts L385-403 |
| `unsubscribe()` keeps handlers | README "unsubscribe method of subscription" |
| `history` without `limit` returns only position | src/subscription.ts L2870-2876 doc comment; README "history method" |
| `offset?` undefined without history | src/types.ts `PublicationContext.offset` |

Compile check: all 6 `ts`/`tsx` blocks of client-js.md extracted
(with a small extraction script) with `declare`
stubs for `client`, `sub`, `applyUpdate`, `reloadFromBackend`; `npx tsc`
(TypeScript 5, `strict`, `@types/react@18`, `@types/ws@8`, `ws@8`) against
`centrifuge@5.8.0`: no errors. Traps checked with `@ts-expect-error`:
`new UnauthorizedError()`, `sub.history()`, unknown option `reconnect` all
fail to compile.

Not run against a live server (type check only).

## Review fixes 2026-12-01

| Fact | Source |
|---|---|
| SSR: create client lazily in the browser (`'use client'`, effect) | general Next.js/React semantics; snippet type-checked with centrifuge 5.8.0 + @types/react |
| Examples type-checked (tsc) | local build at the tag (scratch project, not kept) |
