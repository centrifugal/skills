# Streaming LLM and agent output

The backend runs the model and publishes its output to a channel through the
server API; browsers subscribe with a client SDK. A reload, a dropped
connection or a second tab resumes the response from channel history.

Contents:
- Channel and namespace
- Publishing: one ordered publisher per run
- Resume after reload or reconnect
- Cancel
- Presence and throughput
- Vercel AI SDK
- Complete example (Node backend + browser)
- Traps

## Channel and namespace

One channel per response (run), in a namespace with history and recovery:

```json
{
  "client": { "token": { "hmac_secret_key": "<secret>" }, "allowed_origins": ["https://app.example.com"] },
  "http_api": { "key": "<api key>" },
  "channel": {
    "namespaces": [
      {
        "name": "ai",
        "history_size": 3000,
        "history_ttl": "10m",
        "history_meta_ttl": "24h",
        "force_recovery": true,
        "recovery_max_publication_limit": 3000,
        "allow_user_limited_channels": true,
        "presence": true
      }
    ]
  }
}
```

- `history_size` must hold every publication of the longest response;
  `history_ttl` must outlast it plus a reconnect.
- `recovery_max_publication_limit` (namespace option since v6.10.3; global
  `client.recovery_max_publication_limit`, default 300) is the most
  publications one recovery returns. A client that missed more gets
  `recovered: false` and none of them.
- `history_meta_ttl` (default 30 days): per-run channels each leave stream
  metadata behind until it expires; shorten it in this namespace.
- Who may subscribe, pick one:
  - user-limited channel `ai:<runId>#<userId>` with
    `allow_user_limited_channels: true`: only the connection whose user is
    `<userId>` may subscribe, no extra token;
  - a subscription token for `ai:<runId>` issued by the backend (needed when
    several users watch one run).
- Use a channel per conversation instead (`chat:<id>`) when all runs of a
  conversation should reach every open tab; then mark each publication with
  its `runId`.

## Publishing: one ordered publisher per run

- Publish a run from one task, each `publish` awaiting the previous one.
  Concurrent publish calls into one channel have no defined order.
- Chunk by time: buffer tokens and publish what arrived every ~50 ms (≈20
  publications/s), not one publication per token.
- Give every publication an `idempotencyKey` derived from run and sequence
  (`<runId>:<seq>`) and retry with the same key: an error does not mean it was
  not published. The NATS broker ignores keys.
- Put a sequence number in every payload (`seq`); clients skip `seq` they
  already applied (recovery and `getState` may overlap).
- Mark the stream: `start` (its position is the resume point), `chunk`, then
  exactly one terminal `done` | `cancelled` | `error`. Publish the terminal
  marker also when the model call throws, or clients wait forever.
- When the run ends, store the full text with the conversation and serve it
  from there; history is only for the run in flight.

## Resume after reload or reconnect

- Dropped connection, same page: the SDK resubscribes and recovers missed
  publications automatically (`force_recovery`). Check the `subscribed` event:
  `ctx.wasRecovering && !ctx.recovered` means a gap the client cannot fill
  from history.
- Reload or late join: the page has no position, so the backend returns one.
  Subscribe with `since: { offset, epoch }` (the `start` publication's
  position): Centrifugo replays everything after it, then goes live.
- Runs longer than history (agents running for minutes): store a checkpoint
  of the response so far with the stream position it covers, and return that
  position from the subscription's `getState` (Centrifugo v6.8.0+).

## Cancel

- Client calls `centrifuge.rpc('cancel', { runId })`; Centrifugo forwards it
  to the RPC proxy (`rpc.proxy.endpoint`, `rpc.without_namespace.proxy_enabled:
  true`) with the authenticated `user`. The handler checks ownership and
  aborts the model call; the publisher then sends `cancelled`. A plain
  backend endpoint (`POST /runs/:id/cancel`) works the same way.
- Several backend instances: the cancel may land on an instance that does
  not run the model. Signal the running one (a `cancel` publication it
  watches, or a shared store).

## Presence and throughput

- Nobody watching? `presence: true` on the namespace, then `presence_stats`
  from the backend: `num_users == 0` → send a notification instead.
- Many runs per process: enable jscent automatic batching (`autoBatch: {
  maxInFlight }`) so publishes of different runs share HTTP requests; order
  inside a run is kept because each run awaits its own publishes.
- Delta compression saves nothing for chunk streams; it pays only when each
  publication repeats the previous one (the whole text so far).

## Vercel AI SDK

There is no Centrifugo transport package for the AI SDK. The example
`centrifugal/examples` → `v6/ai-sdk-chat` implements `useChat` over a
`chat:<id>` channel with a custom `ChatTransport`, run events `run-start` /
`chunks` / `run-end` / `cancel`, checkpoints and `getState`. Copy its pattern;
do not import it as a library.

## Complete example (Node backend + browser)

`npm install jscent centrifuge@5.8.0`. Env: `CENTRIFUGO_API_URL`
(`http://localhost:8000/api`), `CENTRIFUGO_API_KEY`, `CENTRIFUGO_HMAC_SECRET`.
Config: the namespace above plus
`"rpc": { "proxy": { "endpoint": "http://localhost:3000/centrifugo/rpc" }, "without_namespace": { "proxy_enabled": true } }`.

<!-- example: ai-streaming-server lang=js sdk=jscent -->
```js
// server.mjs
import http from 'node:http';
import { randomUUID } from 'node:crypto';
import { Client, exponentialBackoff, retryable, wait } from 'jscent';
import * as token from 'jscent/token';
import { ProxyError, RPCHandler } from 'jscent/proxy';

const api = new Client({ apiEndpoint: process.env.CENTRIFUGO_API_URL, apiKey: process.env.CENTRIFUGO_API_KEY });
const key = token.Key.hmac(process.env.CENTRIFUGO_HMAC_SECRET);
const runs = new Map();

async function publish(channel, data, idempotencyKey) {
  const backoff = exponentialBackoff(100, 2_000);
  for (let attempt = 1; ; attempt++) {
    try { return await api.publish({ channel, data, idempotencyKey }); }
    catch (e) { if (!retryable(e) || attempt === 5) throw e; }
    await wait(backoff(attempt));
  }
}

async function streamRun(run, tokens) {
  let seq = 0, buf = '', last = Date.now(), end = 'done';
  const flush = async () => {
    if (!buf) return;
    const text = buf; buf = ''; seq++;
    await publish(run.channel, { type: 'chunk', seq, text }, `${run.id}:${seq}`);
    run.text += text;
  };
  try {
    for await (const t of tokens) {
      if (run.controller.signal.aborted) { end = 'cancelled'; break; }
      buf += t;
      if (Date.now() - last >= 50) { await flush(); last = Date.now(); }
    }
    await flush();
  } catch (e) { console.error(e); end = 'error'; }
  seq++;
  await publish(run.channel, { type: end, seq }, `${run.id}:${seq}`).catch(console.error);
  run.done = true; // store run.text with the conversation
}

async function* model(prompt, signal) { // replace with your LLM stream, passing signal
  for (let i = 0; i < 200 && !signal.aborted; i++) { await wait(5); yield `t${i} `; }
}

const rpc = new RPCHandler(async (req) => {
  const run = runs.get(req.data?.runId);
  if (req.method !== 'cancel' || !run || run.user !== req.user) throw new ProxyError(403, 'permission denied');
  run.controller.abort();
  return { data: {} };
});

const json = (res, status, body) => res.writeHead(status, { 'Content-Type': 'application/json' }).end(JSON.stringify(body));

http.createServer(async (req, res) => {
  const url = new URL(req.url, 'http://localhost');
  if (url.pathname === '/centrifugo/rpc') return rpc.node(req, res);
  const user = '42'; // from your session
  if (url.pathname === '/token') {
    return json(res, 200, { token: await token.connection(key, { user, expiresAt: new Date(Date.now() + 3_600_000) }) });
  }
  if (req.method === 'POST' && url.pathname === '/runs') {
    const id = randomUUID();
    const channel = `ai:${id}#${user}`;
    const { position } = await publish(channel, { type: 'start', seq: 0 }, `${id}:start`);
    const run = { id, user, channel, since: position, controller: new AbortController(), text: '', done: false };
    runs.set(id, run);
    streamRun(run, model('...', run.controller.signal));
    return json(res, 200, { runId: id });
  }
  const run = runs.get(url.pathname.match(/^\/runs\/([\w-]+)$/)?.[1]);
  if (!run || run.user !== user) return json(res, 404, {});
  json(res, 200, run.done ? { done: true, text: run.text } : { channel: run.channel, since: run.since });
}).listen(3000);
```

<!-- example: ai-streaming-browser lang=js sdk=centrifuge-js -->
```js
// browser
import { Centrifuge } from 'centrifuge';

const centrifuge = new Centrifuge('ws://localhost:8000/connection/websocket', {
  getToken: async () => (await (await fetch('/token')).json()).token,
});
centrifuge.connect();

export async function watchRun(runId, render) {
  const run = await (await fetch(`/runs/${runId}`)).json();
  if (run.done) return render(run.text, 'done');
  let text = '', lastSeq = 0;
  const sub = centrifuge.newSubscription(run.channel, { since: run.since });
  sub.on('subscribed', (ctx) => { if (ctx.wasRecovering && !ctx.recovered) render(text, 'gap'); });
  sub.on('publication', ({ data }) => {
    if (data.seq <= lastSeq) return;
    lastSeq = data.seq;
    if (data.type === 'chunk') return render((text += data.text), 'streaming');
    render(text, data.type); // done | cancelled | error
    sub.unsubscribe();
    centrifuge.removeSubscription(sub);
  });
  sub.subscribe();
}

export const cancelRun = (runId) => centrifuge.rpc('cancel', { runId });
```

## Traps

- Wrong: publishing chunks with `Promise.all` or from several workers →
  Right: one task per run, `await` each publish.
- Wrong: one publication per token → Right: buffer ~50 ms per publication.
- Wrong: retrying a failed publish without a key, or with a new key → Right:
  the same `idempotencyKey` (`<runId>:<seq>`) on every attempt.
- Wrong: no terminal marker on model errors → Right: always publish
  `done`/`cancelled`/`error`.
- Wrong: subscribing after reload without `since` → Right: pass the `start`
  position (or use `getState`); a fresh subscription gets only new publications.
- Wrong: `history_size` 100 for a 2-minute stream → Right: size for the whole
  response, and raise `recovery_max_publication_limit` (default 300).
- Wrong: treating `recovered: false` as "nothing missed" → Right: it means a
  gap; load the stored response or checkpoint.
- Wrong: one shared channel for all users → Right: per-run channel with
  `#<userId>` or a subscription token.
- Wrong: aborting via an in-memory map with several backend instances →
  Right: signal the instance running the model (cancel publication or shared store).
- Wrong: delta compression for chunk streams → Right: only for publishing
  full snapshots.
- Wrong: importing a Centrifugo AI SDK transport package → Right: none
  exists; follow `v6/ai-sdk-chat`.
