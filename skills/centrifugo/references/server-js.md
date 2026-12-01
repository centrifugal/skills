# JavaScript/TypeScript server SDK: jscent

Contents: Install · Client · Publish and retry · Broadcast · Presence and
history · Batch and commands · Tokens · Proxy handlers · Errors · Complete
example · Testing · Look up the rest offline · Traps

## Install

```
npm install jscent
```

jscent 1.x, ES module, no dependencies: Node.js 22+, Deno 2, Bun 1.2, edge
runtimes. Entry points: `jscent` (client, errors, `command`, retry helpers),
`jscent/token`, `jscent/endpoints`, `jscent/proxy`. To receive publications use
centrifuge-js (client SDK).

## Client

<!-- example: server-js-client lang=ts sdk=jscent -->
```ts
import { Client } from 'jscent';

const client = new Client({
  apiEndpoint: 'http://localhost:8000/api', // base URL, not .../api/publish
  apiKey: process.env.CENTRIFUGO_API_KEY,   // sent as X-API-Key
  requestTimeout: 5_000,                    // ms, default 10_000
});
```

- Create once, share. `await client.close()` on shutdown.
- Every method is `client.<camelCaseMethod>(request, { timeout, signal })`.
  Request fields are camelCase (`idempotencyKey`, `skipHistory`); an unknown
  key (`skip_history`) rejects with `InvalidRequestError`. `timeout` replaces
  `requestTimeout` for the call; `signal` can only end it sooner.

## Publish and retry

<!-- example: server-js-retry lang=ts sdk=jscent wrap=jscent -->
```ts
import { exponentialBackoff, retryable, wait } from 'jscent';

const request = { channel: 'orders:42', data: { status: 'paid' }, idempotencyKey: 'order-42-paid' };
const backoff = exponentialBackoff(200, 5_000);
for (let attempt = 1; ; attempt++) {
  try {
    const res = await client.publish(request);
    console.log(res.offset, res.epoch, res.position);
    break;
  } catch (e) {
    if (!retryable(e) || attempt === 3) throw e;
  }
  await wait(backoff(attempt));
}
```

`data` is any JSON value; a string publishes a JSON string. Pre-encoded JSON
goes in `rawJSON(text)`. `null` publishes JSON null.

## Broadcast

<!-- example: server-js-broadcast lang=ts sdk=jscent wrap=jscent -->
```ts
import { ApiError, BroadcastFailedChannelsError } from 'jscent';

try {
  await client.broadcast({ channels: ['user:1', 'user:2'], data, idempotencyKey: messageId });
} catch (e) {
  if (!(e instanceof BroadcastFailedChannelsError)) throw e; // failed as a whole
  for (const f of e.failed) console.warn(f.channel, f.error instanceof ApiError ? f.error.code : f.error);
  e.retryableChannels(); // channels worth retrying, same key
  e.result;              // BroadcastResult: every channel's outcome
}

const res = await client.broadcastWithRetry(
  { channels, data },                         // key generated when absent
  { maxAttempts: 3, attemptTimeout: 2_000, timeout: 10_000 },
);
res.idempotencyKey; res.channels; // per channel: channel, result, error, attempts
```

`broadcastWithRetry` defaults to 2 attempts and resends only channels which may
still succeed. It rejects as `broadcast` does; `e.result.idempotencyKey` is the
key to retry later with.

## Presence and history

<!-- example: server-js-history lang=ts sdk=jscent wrap=jscent -->
```ts
const { presence } = await client.presence({ channel: 'chat:1' }); // Record<clientId, ClientInfo{user, client, connInfo, chanInfo}>
const { numClients, numUsers } = await client.presenceStats({ channel: 'chat:1' });
const h = await client.history({ channel: 'chat:1', limit: 10 }); // publications, offset, epoch, position
for await (const item of client.historyAll({ channel: 'chat:1', since: h.position, limit: 100 })) {
  handle(item.data, item.position); // your code; pages fetched as the loop reaches them
}
```

Not enabled on the namespace → `NotAvailableError` (108). A stale epoch rejects
with `UnrecoverablePositionError` (112).

## Batch and commands

<!-- example: server-js-batch lang=ts sdk=jscent wrap=jscent -->
```ts
const batch = client.newBatch(); // { parallel: true } for concurrent execution
const pub = batch.publish({ channel: 'news', data });
const stats = batch.presenceStats({ channel: 'news' });
await batch.send(); // BatchFailedCommandsError when some commands failed
pub.result().offset; stats.result().numClients;
```

For async consumers (outbox, Kafka): `const cmd = command.publish({ channel,
data })` (`command` from `jscent`). `cmd.method` and `cmd.payload` (JSON text,
for a `jsonb` column as is) go into outbox columns; `JSON.stringify(cmd)` is the
whole-command message for Kafka.

## Tokens

<!-- example: server-js-tokens lang=ts sdk=jscent wrap=jscent -->
```ts
import * as token from 'jscent/token';

const key = token.Key.hmac(secret); // client.token.hmac_secret_key
const conn = await token.connection(key, { user: '42', expiresAt: new Date(Date.now() + 3_600_000) });
const sub = await token.subscription(key, { user: '42', channel: 'private:42', expiresAt: token.NEVER });
```

Signing is async (Web Crypto). `expiresAt` is required: a `Date` or
`token.NEVER`. Other keys (all async): `await Key.fromPem(pem)`,
`await Key.fromJwk(jwk)`; `.withKeyId(kid)` for JWKS. Endpoints for client SDK
`getToken` callbacks (GET or POST; channel from the JSON body or `?channel=`),
Express:

<!-- example: server-js-endpoints lang=ts sdk=jscent deps=express,@types/express wrap=jscent-endpoints -->
```ts
import express from 'express';
import { ConnectionToken, ForbiddenError, SubscriptionToken } from 'jscent/endpoints';

const exp = () => new Date(Date.now() + 15 * 60_000);
// your code: your app's authentication (e.g. session middleware setting req.user)
const userOf = (raw: unknown) => (raw as { user?: { id: string } }).user?.id;

const connectionToken = new ConnectionToken(async (http) => {
  const user = userOf(http.raw); // http.raw is the Express request
  if (!user) throw new ForbiddenError(); // 403: the client SDK stops asking
  return token.connection(key, { user, expiresAt: exp() });
});
const subscriptionToken = new SubscriptionToken(async (http, channel) => {
  const user = userOf(http.raw);
  if (!user || channel !== `private:${user}`) throw new ForbiddenError(); // your access check
  return token.subscription(key, { user, channel, expiresAt: exp() });
});

const app = express(); // your session middleware first; these before express.json()
app.all('/centrifugo/connection_token', connectionToken.node);
app.all('/centrifugo/subscription_token', subscriptionToken.node);
app.listen(3000);
```

## Proxy handlers

<!-- example: server-js-proxy lang=ts sdk=jscent deps=express,@types/express wrap=jscent-proxy -->
```ts
import { ConnectHandler, Disconnect, ProxyError, RPCHandler } from 'jscent/proxy';

const connect = new ConnectHandler(async (req, http) => {
  const user = await userFromCookie(http.headers.get('cookie')); // your code
  if (!user) throw new ProxyError(403, 'not authenticated'); // code 400..1999
  return { user: user.id, channels: [`user:${user.id}`] };
}, { onError: (e) => console.error(e) });

app.post('/centrifugo/connect', connect.node); // Express / node:http
export const POST = connect.fetch;              // Fetch API: Next.js, Workers, Bun, Deno
```

One class per proxy type (`ConnectHandler`, `SubscribeHandler`,
`PublishHandler`, `RPCHandler`, `RefreshHandler`, ...). Close the connection
with `throw new Disconnect(code, reason)`. Mount before `express.json()`.

## Errors

All extend `CentError`. `ApiError` (`code`, `serverMessage`, `temporary`) with
a subclass per code: `UnknownChannelError` (102), `NotFoundError` (104),
`BadRequestError` (107), `NotAvailableError` (108), `TooManyRequestsError`
(111), `UnrecoverablePositionError` (112), ... Transport: `HTTPError`
(`status`, `body`; `UnauthorizedError` on 401), `NetworkError`,
`TimeoutError`, `DecodeError`. Not sent: `InvalidRequestError`, `ClosedError`.

## Complete example

<!-- example: server-js lang=ts sdk=jscent -->
```ts
// main.mts - node main.mts
import { BroadcastFailedChannelsError, Client } from 'jscent';
import * as token from 'jscent/token';

const client = new Client({ apiEndpoint: 'http://localhost:8000/api', apiKey: process.env.CENTRIFUGO_API_KEY });

const res = await client.publish({ channel: 'news:1', data: { text: 'hi' }, idempotencyKey: 'news-1-hello' });
console.log('offset', res.offset);
try {
  await client.broadcast({ channels: ['news:1', 'news:2'], data: { text: 'hi all' }, idempotencyKey: 'msg-1001' });
} catch (e) {
  if (!(e instanceof BroadcastFailedChannelsError)) throw e;
  console.warn('failed channels', e.failed.map((f) => f.channel));
}
const { numClients } = await client.presenceStats({ channel: 'news:1' });
const key = token.Key.hmac(process.env.CENTRIFUGO_HMAC_SECRET ?? '');
const connToken = await token.connection(key, { user: '42', expiresAt: new Date(Date.now() + 3_600_000) });
console.log(numClients, connToken);
await client.close();
```

## Testing

Pass a fake `fetch` answering as Centrifugo does:
`new Client({ apiEndpoint: 'http://centrifugo.test/api', fetch: async (url, init) => Response.json({ result: { offset: 1, epoch: 'e' } }) })`.

## Look up the rest offline

Every method, request field and option is typed in
`node_modules/jscent/dist/index.d.ts` (also `token.d.ts`, `endpoints.d.ts`,
`proxy/index.d.ts`); TypeScript sources ship in `node_modules/jscent/src/`.

## Traps

- Wrong: `npm install centrifuge` to publish from a backend → Right:
  `npm install jscent`; centrifuge-js is the client SDK.
- Wrong: `{ idempotency_key: ... }` / `{ skip_history: true }` → Right:
  camelCase `idempotencyKey`, `skipHistory` (snake_case is refused).
- Wrong: `broadcast` inside the generic retry loop (`retryable(e)` is true for
  a partial failure) → Right: `broadcastWithRetry`, or `e.retryableChannels()`
  with the same key.
- Wrong: `e instanceof UnknownChannelError` around `broadcast` → Right:
  `BroadcastFailedChannelsError` and each `e.failed[i].error`.
- Wrong: `token.connection(key, { user: '42' })` with no expiry → Right:
  `expiresAt: Date` or `token.NEVER`, and `await` it.
- Wrong: `Key.fromPem(pem)` / `Key.fromJwk(jwk)` used without `await` →
  Right: they return promises.
- Wrong: `JSON.stringify(cmd.payload)` into a `jsonb` column → Right: insert
  `cmd.payload` as is (already JSON text).
- Wrong: `data: JSON.stringify(obj)` → Right: `data: obj` (a string publishes
  a JSON string), or `rawJSON(text)`.
- Wrong: `throw new ProxyError(4001, ...)` → Right: `ProxyError` 400..1999;
  disconnects use `Disconnect` with 4000..4999.
- Wrong: proxy or token route after `express.json()` → Right: mount the
  handler before body parsers.
