// Probe client for checkers: connects with centrifuge-js 5.8.0, subscribes, collects events, prints one JSON line.
// Args (JSON): {url, token?, headers?, channel?, sub?: {...subscription options}, count?, waitMs?, readyFile?}
import { Centrifuge } from 'centrifuge';
import WebSocket from 'ws';
import fs from 'fs';

const a = JSON.parse(process.argv[2]);
const out = { connected: false, subscribed: false, subscribedCtx: null, pubs: [], joins: [], leaves: [], errors: [], disconnect: null, unsubscribed: null };

class HWS extends WebSocket {
  constructor(u, p) { super(u, p, { headers: a.headers || {} }); }
}

const opts = { websocket: HWS };
if (a.token) opts.token = a.token;
const c = new Centrifuge(a.url, opts);
let done;
const finished = new Promise(r => (done = r));
const timer = setTimeout(() => done(), a.waitMs || 5000);

c.on('connected', ctx => { out.connected = true; out.client = ctx.client; if (!a.channel && a.exitOnConnect) done(); });
c.on('disconnected', ctx => { out.disconnect = { code: ctx.code, reason: ctx.reason }; done(); });
c.on('error', ctx => out.errors.push(String(ctx.error && (ctx.error.message || ctx.error.code))));

if (a.channel) {
  const s = c.newSubscription(a.channel, a.sub || {});
  s.on('subscribed', ctx => {
    out.subscribed = true;
    out.subscribedCtx = { recoverable: ctx.recoverable, positioned: ctx.positioned, wasRecovering: ctx.wasRecovering, recovered: ctx.recovered, streamPosition: ctx.streamPosition };
    if (a.readyFile) fs.writeFileSync(a.readyFile, 'ready');
    if (a.count === 0) done();
  });
  s.on('publication', ctx => { out.pubs.push(ctx.data); if (a.count && out.pubs.length >= a.count) done(); });
  s.on('join', ctx => out.joins.push(ctx.info.user));
  s.on('leave', ctx => out.leaves.push(ctx.info.user));
  s.on('unsubscribed', ctx => { out.unsubscribed = { code: ctx.code, reason: ctx.reason }; done(); });
  s.on('error', ctx => out.errors.push('sub: ' + String(ctx.error && (ctx.error.message || ctx.error.code))));
  s.subscribe();
}
c.connect();
await finished;
clearTimeout(timer);
c.disconnect();
console.log(JSON.stringify(out));
process.exit(0);
