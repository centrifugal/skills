# JavaScript client SDK: centrifuge-js 5.8.0

Contents: Install · Client options · Client methods and events · Subscription
options · Subscription methods and events · Transports and fallback · Node.js
and React Native · React and SSR · Examples · Look up the rest offline · Traps

## Install

```ts
// npm install centrifuge
import { Centrifuge, UnauthorizedError } from 'centrifuge';            // JSON protocol
import { Centrifuge as CentrifugeProto } from 'centrifuge/build/protobuf'; // Protobuf protocol
```

- TypeScript types included. No bundler:
  `https://unpkg.com/centrifuge@5.8.0/dist/centrifuge.js` (global `Centrifuge`).
- Protobuf client: payloads are `Uint8Array` both ways.

## Client options

`new Centrifuge(endpoint: string | TransportEndpoint[], options?: Partial<Options>)`.
A string endpoint means WebSocket. Nothing connects until `connect()`.

| Option | Default | Meaning |
|---|---|---|
| `token` | `''` | Initial connection token |
| `getToken` | `null` | `(ctx) => Promise<string>`; first connect when `token` is empty, and on expiry |
| `data` / `getData` | `null` | Connect data (connect proxy `data`) / `() => Promise<any>` per attempt |
| `headers` | `{}` | Emulated headers sent in the connect command (Centrifugo v6; forwarded only for names in the proxy's `emulated_headers`) |
| `debug` | `false` | Console debug logs |
| `timeout` | `5000` | ms: transport open, every command reply, `ready()` |
| `websocket` | `null` | WebSocket constructor (Node.js without global `WebSocket`) |
| `emulationEndpoint` | `'/emulation'` | URL for `http_stream`/`sse` client→server requests |

Other options (reconnect delays, shims, `name`, …): `Options` in `types.d.ts`.
No `reconnect`, `url`, `subscribeEndpoint`, `onConnect`, `insecure` options.

## Client methods and events

| Method | Returns |
|---|---|
| `connect()` / `disconnect()` | `void` (no-op if already connecting/connected) |
| `ready(timeoutMs?)` | `Promise<void>`: resolves when connected, rejects when disconnected or on timeout |
| `newSubscription(channel, opts?)` | `Subscription`; throws if the channel is already in the registry |
| `getSubscription(channel)` | `Subscription \| null` |
| `removeSubscription(sub)` | unsubscribes and drops it from the registry |
| `rpc(method, data)` | `Promise<RpcResult>` (`{ data }`) |
| `publish(channel, data)` | `Promise<PublishResult>` (`{}`) |
| `history(channel, opts?)` | `Promise<HistoryResult>` (`{ publications, offset, epoch }`) |
| `presence(channel)` / `presenceStats(channel)` | `{ clients }` / `{ numClients, numUsers }` |
| `setToken(token)`, `setData(data)`, `setHeaders(headers)` | apply to the next connect attempt |
| `newMapSubscription(channel, opts)`, `newSharedPollSubscription(channel, opts)` | map and shared poll subscriptions (experimental, ≥ 6.8) |

Property `client.state`: `'disconnected' | 'connecting' | 'connected'`
(enum `State`). Rejected promises carry `{ code, message }` (server code, or
client codes: 1 timeout, 3 client disconnected, 7 subscription unsubscribed).

Events (`client.on(name, fn)`; also `once`, `off`):

| Event | Context fields |
|---|---|
| `connecting`, `disconnected` | `code`, `reason` |
| `connected` | `client`, `transport`, `data?` |
| `error` | `type` (`transport`, `connect`, `connectToken`, `refresh`, `configuration`, …), `error: { code, message }` |
| `subscribed`, `subscribing`, `unsubscribed`, `publication`, `join`, `leave` | server-side subscriptions: `channel` + the subscription event fields |

## Subscription options

`client.newSubscription(channel, opts?: SubscriptionOptions)`:

| Option | Meaning |
|---|---|
| `token` / `getToken(ctx)` | Subscription token; `ctx.channel`. Resolving `''` → unsubscribed, code 1 |
| `data` / `getData(ctx)` | Sent with subscribe (subscribe proxy `data`) |
| `since` | `{ offset, epoch }` to recover from on first subscribe; `{}` = cache recovery |
| `recoverable`, `positioned`, `joinLeave` | Requests; server must allow |
| `delta` | `'fossil'` only |
| `tagsFilter` | `FilterNode`: `{ key, cmp, val }`, `{ key, cmp: 'in', vals }`, `{ op: 'and', nodes: [...] }` |
| `getState` | `() => Promise<StreamPosition>`, Centrifugo ≥ 6.8 |

`delta` + `tagsFilter` throws `Error('cannot use delta and tagsFilter together')`.

## Subscription methods and events

Methods: `subscribe()`, `unsubscribe()`, `ready(timeoutMs?)`,
`publish(data)`, `history(opts)`, `presence()`, `presenceStats()`,
`setData(data)`, `setTagsFilter(filter | null)`. Properties: `channel`,
`state` (`SubscriptionState`).

| Event | Context fields |
|---|---|
| `subscribing`, `unsubscribed` | `channel`, `code`, `reason` |
| `subscribed` | `channel`, `recoverable`, `positioned`, `streamPosition?`, `wasRecovering`, `recovered`, `hasRecoveredPublications`, `data?` |
| `publication` | `channel`, `data`, `info?`, `offset?`, `tags?` |
| `join`, `leave` | `channel`, `info: { client, user, connInfo?, chanInfo? }` |
| `error` | `channel`, `type` (`subscribe`, `subscribeToken`, `refresh`, `configuration`, …), `error: { code, message }` |

## Transports and fallback

<!-- example: client-js-transports lang=ts sdk=centrifuge-js -->
```ts
import { Centrifuge } from 'centrifuge';

const client = new Centrifuge([
  { transport: 'websocket', endpoint: 'wss://rt.example.com/connection/websocket' },
  { transport: 'http_stream', endpoint: 'https://rt.example.com/connection/http_stream' },
  { transport: 'sse', endpoint: 'https://rt.example.com/connection/sse' },
], {
  emulationEndpoint: 'https://rt.example.com/emulation', // default '/emulation' is relative to the page
});
client.connect();
```

Tried in order on the first connect; the working one is reused. Server needs
`http_stream.enabled` / `sse.enabled` (these also enable `/emulation`).

## Node.js and React Native

```ts
import WebSocket from 'ws'; // npm install ws (only where no global WebSocket)
const client = new Centrifuge('ws://localhost:8000/connection/websocket', { websocket: WebSocket });
```

Browsers cannot set upgrade headers: use `headers` (emulated) or tokens.

## React and SSR

One client per app, created lazily in the browser (from an effect), never at
module scope under SSR: that would run on the server, shared by all requests.

<!-- example: client-js-react lang=ts sdk=centrifuge-js deps=react -->
```tsx
'use client';
import { useEffect, useState } from 'react';
import { Centrifuge, PublicationContext } from 'centrifuge';

let client: Centrifuge | null = null;
export function getClient(): Centrifuge { // call only from effects/handlers
  if (!client) {
    client = new Centrifuge('wss://rt.example.com/connection/websocket', {
      getToken: async () => (await (await fetch('/centrifugo/connection_token')).json()).token,
    });
    client.connect();
  }
  return client;
}

// One component owns one channel subscription.
export function useChannel(channel: string): unknown[] {
  const [messages, setMessages] = useState<unknown[]>([]);
  useEffect(() => {
    const client = getClient();
    const sub = client.newSubscription(channel);
    const onPublication = (ctx: PublicationContext) => setMessages((m) => [...m, ctx.data]);
    sub.on('publication', onPublication);
    sub.subscribe();
    return () => {
      sub.off('publication', onPublication);
      client.removeSubscription(sub); // frees the channel; StrictMode remount works
    };
  }, [channel]);
  return messages;
}
```

Several components on one channel: subscribe once (provider/store) and fan
out; a second `newSubscription` for the channel throws.

## Examples

Connect with `getToken`, subscribe with recovery:

<!-- example: client-js-connect lang=ts sdk=centrifuge-js wrap=client-js-app -->
```ts
import { Centrifuge, UnauthorizedError } from 'centrifuge';

async function fetchToken(path: string, body: object = {}): Promise<string> {
  const res = await fetch(path, { method: 'POST', body: JSON.stringify(body),
    headers: { 'Content-Type': 'application/json' } });
  if (res.status === 401 || res.status === 403) {
    throw new UnauthorizedError('not allowed'); // client: disconnected / sub: unsubscribed, code 1
  }
  if (!res.ok) throw new Error(`token endpoint: ${res.status}`); // retried with backoff
  return (await res.json()).token as string;
}

export const client = new Centrifuge('wss://rt.example.com/connection/websocket', {
  getToken: () => fetchToken('/centrifugo/connection_token'),
});
client.on('connecting', (ctx) => console.log('connecting', ctx.code, ctx.reason));
client.on('connected', (ctx) => console.log('connected', ctx.client, ctx.transport));
client.on('disconnected', (ctx) => console.log('disconnected', ctx.code, ctx.reason));
client.on('error', (ctx) => console.warn('client error', ctx.type, ctx.error.code, ctx.error.message));

const sub = client.newSubscription('chat:room-42', {
  getToken: (ctx) => fetchToken('/centrifugo/subscription_token', { channel: ctx.channel }),
  recoverable: true, // honoured with namespace allow_recovery (or force_recovery) + history
});
sub.on('publication', (ctx) => applyUpdate(ctx.data, ctx.offset)); // applyUpdate: your code
sub.on('subscribed', (ctx) => {
  if (ctx.wasRecovering && !ctx.recovered) void reloadFromBackend(); // your code: gap, reload state
});
sub.on('unsubscribed', (ctx) => console.log('unsubscribed', ctx.code, ctx.reason));
sub.subscribe();
client.connect();
```

Calls, write path, history paging:

<!-- example: client-js-calls lang=ts sdk=centrifuge-js wrap=client-js-sub -->
```ts
import { Subscription, StreamPosition } from 'centrifuge';

try {
  const { data } = await client.rpc('get_profile', { id: 42 }); // needs RPC proxy
  await sub.publish({ text: 'hi' }); // only with allow_publish_* or a publish proxy;
  // usual write path: POST to your backend, which publishes via the server API
  const { offset, epoch } = await sub.history({ limit: 0 }); // top position only
} catch (err: any) {
  console.error(err.code, err.message); // e.g. 103 permission denied, 108 not available
}

export async function* pageHistory(sub: Subscription, pageSize = 50) {
  let since: StreamPosition | undefined;
  for (;;) {
    const res = await sub.history({ limit: pageSize, reverse: true, since }); // newest first
    yield res.publications;
    if (res.publications.length < pageSize) return;
    since = { offset: res.publications[res.publications.length - 1].offset!, epoch: res.epoch };
  }
}
```

## Look up the rest offline

Types of the installed package: `node_modules/centrifuge/build/*.d.ts`
(`types.d.ts` for options, contexts and `<Event>Context` names;
`centrifuge.d.ts` and `subscription.d.ts` for methods). Version:
`node_modules/centrifuge/package.json`.

## Traps

- Wrong: `new UnauthorizedError()` in TypeScript → Right:
  `new UnauthorizedError('reason')` (argument required).
- Wrong: `sub.history()` → Right: `sub.history({ limit: 10 })`; without
  `limit > 0` no publications return.
- Wrong: v2/v3 API (`import Centrifuge from 'centrifuge'`,
  `centrifuge.subscribe('ch', fn)`, events `connect`/`disconnect`/`subscribe`)
  → Right: `import { Centrifuge }`, `newSubscription` + `on('publication')` +
  `subscribe()`, events `connected`/`disconnected`/`subscribed`.
- Wrong: `new Centrifuge(...)` at module scope in Next.js/SSR → Right:
  create lazily in the browser (effect), `'use client'`.
- Wrong: `newSubscription` for a channel already in the registry (re-render,
  StrictMode) → Right: create in `useEffect`, `removeSubscription` in cleanup,
  or `getSubscription` first.
- Wrong: `sub.unsubscribe()` to free a channel → Right:
  `client.removeSubscription(sub)`.
- Wrong: `http_stream`/`sse` on another origin with the default
  `emulationEndpoint` → Right: absolute `https://host/emulation`.
- Wrong: `delta: 'fossil'` with `tagsFilter` → Right: one of them.
- Wrong: relying on `ctx.offset` → Right: `undefined` without history.
