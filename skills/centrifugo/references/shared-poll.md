# Shared poll subscriptions

Centrifugo v6.10.x OSS. **Experimental** since v6.8.0: options, proxy protocol and
client API may change. Client side: only centrifuge-js (5.8.0).

Clients subscribe to one channel and **track** item keys (post IDs, tickers).
Centrifugo polls your backend for the tracked keys on an interval, detects
changes and pushes only changed items to the clients tracking them. Backend load
is about unique tracked keys × Centrifugo nodes, not number of clients. Updates
arrive within `refresh_interval` unless you push them with `shared_poll_publish`.

## Contents

- Configuration
- Signatures (authorizing keys)
- Refresh proxy protocol
- Direct publish
- Client SDK
- Traps

## Configuration

```json
{
  "shared_poll": {
    "hmac_secret_key": "<random secret, also known to your backend>"
  },
  "channel": {
    "proxy": {
      "shared_poll_refresh": {
        "endpoint": "http://backend:3000/centrifugo/shared_poll_refresh",
        "timeout": "5s"
      }
    },
    "namespaces": [
      {
        "name": "post_votes",
        "subscription_type": "shared_poll",
        "shared_poll": {
          "refresh_interval": "2s",
          "mode": "versioned",
          "publish_enabled": true
        },
        "allow_subscribe_for_client": true
      }
    ]
  }
}
```

Top-level `shared_poll.hmac_secret_key` is required when any namespace uses
`shared_poll` (else config error `shared_poll.hmac_secret_key is required when subscription_type is "shared_poll"`).

Namespace `shared_poll.*`:

| Option | Default | Notes |
|---|---|---|
| `proxy_name` | `""` → `channel.proxy.shared_poll_refresh` | Or a name from the top-level `proxies` array. |
| `refresh_interval` | `10s` | Poll period. |
| `mode` | `versionless` | `versionless`: Centrifugo hashes `data` to detect changes. `versioned`: backend returns a monotonic `version` per key. |
| `publish_enabled` | `false` | Allows `shared_poll_publish`. Needs `mode: "versioned"` (config error otherwise). |

Other options (batch size, key limits, delays, secret rotation): `centrifugo
configdoc -m -s channel` and `-s shared_poll`.

## Signatures

`track()` must carry a signature from your backend over the keys, so a client
can only track keys you allowed. Format: `iat:exp:hmac_hex` where
`iat`/`exp` are Unix seconds (`exp` `0` = no expiry) and

```
hmac_hex = hex(HMAC-SHA256(hmac_secret_key, iat \x00 exp \x00 user_id \x00 channel \x00 keys_hash))
keys_hash = hex(SHA-256(key1 \x00 key2 \x00 ...))   // keys in the exact order returned to the client
```

`user_id` is the connection's user (`""` for anonymous). Node.js backend:

<!-- example: shared-poll-sign lang=js sdk=centrifugo -->
```javascript
import crypto from 'node:crypto';

function signSharedPoll(secret, userId, channel, keys, ttlSeconds = 3600) {
  const iat = Math.floor(Date.now() / 1000);
  const exp = ttlSeconds > 0 ? iat + ttlSeconds : 0;
  const keysHash = crypto.createHash('sha256').update(keys.join('\x00')).digest('hex');
  const payload = [String(iat), String(exp), userId, channel, keysHash].join('\x00');
  const mac = crypto.createHmac('sha256', secret).update(payload).digest('hex');
  return `${iat}:${exp}:${mac}`;
}
```

A signature whose `exp` is more than 5 s in the past is rejected. Server logs on
rejection (info): `invalid track signature`, `track signature expired`.

## Refresh proxy protocol

Centrifugo POSTs to the refresh endpoint:

```json
{"channel": "post_votes:feed1", "items": [{"key": "post_123", "version": 5}, {"key": "post_456", "version": 0}]}
```

(`version` only in versioned mode; `0` = Centrifugo has no data.) Respond:

```json
{"result": {"items": [
  {"key": "post_123", "data": {"votes": 42}, "version": 6},
  {"key": "post_456", "removed": true}
], "epoch": "boot-2026-12-01T10:00"}}
```

- Items left out are unchanged. In versioned mode `data` may be omitted for
  unchanged items; versions start at 1 and must grow on every change.
- `removed: true` notifies trackers and stops tracking the key.
- `epoch` (optional): change it when your version counters reset (process
  restart); Centrifugo then drops stored versions and resubscribes subscribers.
- `prev_data` (optional): previous value, used as the fossil delta base.
- `{"error": {"code": 1000, "message": "..."}}` skips this cycle; the next
  interval retries (warn log `shared poll refresh error`).

## Direct publish

Push a change immediately instead of waiting for the next poll (namespace needs
`mode: "versioned"` and `publish_enabled: true`, otherwise `108 not available`):

```bash
curl -s -X POST http://localhost:8000/api/shared_poll_publish \
  -H "X-API-Key: $CENTRIFUGO_HTTP_API_KEY" \
  -d '{"channel": "post_votes:feed1", "key": "post_123", "data": {"votes": 43}, "version": 7}'
```

`version` must be ≥ 1 (`0` → `107`); a version ≤ the stored one is silently
dropped. Optional `epoch`, `b64data`. Polling continues as a safety net.

## Client SDK

<!-- example: shared-poll-js lang=js sdk=centrifuge-js -->
```javascript
// npm install centrifuge@^5.8.0
import { Centrifuge, UnauthorizedError } from 'centrifuge';

const client = new Centrifuge('wss://example.com/connection/websocket', { getToken });
const channel = 'post_votes:feed1';
const sub = client.newSharedPollSubscription(channel, {
  getSignature: async ({ keys }) => {
    const resp = await fetch('/api/shared-poll-sign', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ channel, keys }),
    });
    if (resp.status === 403) throw new UnauthorizedError(); // stop, do not retry
    if (!resp.ok) throw new Error(`sign failed: ${resp.status}`); // retried with backoff
    return await resp.json(); // { keys: [...allowed subset, same order as signed], signature }
  },
});
sub.on('update', (ctx) => {
  if (ctx.removed) removeItem(ctx.key); else upsertItem(ctx.key, ctx.data, ctx.version);
});
sub.subscribe();
client.connect();

sub.track(['post_123', 'post_456']);   // SDK calls getSignature
sub.untrack(['post_123']);
```

- Returning fewer keys from `getSignature` revokes the others (the SDK emits
  `update` with `removed: true` for them).
- On reconnect the SDK re-tracks with the stored signature and last versions;
  `getSignature` is called again only when the signature expires or is rejected.
- `sub.trackedKeys()` returns the current set. `delta: 'fossil'` is supported.

PRO: shared poll relay, cached latest data, notification fast path — see `pro-performance.md`.

## Traps

- Wrong: subscribe and wait for data → Right: data flows only after `track(keys)`.
- Wrong: sign keys sorted and return them unsorted → Right: sign exactly the returned keys in the returned order.
- Wrong: sign with the connection token secret → Right: sign with `shared_poll.hmac_secret_key`, including the user ID and the channel.
- Wrong: `shared_poll_publish` in versionless mode → Right: `mode: "versioned"` + `publish_enabled: true`.
- Wrong: return version `0` from the refresh endpoint → Right: versions start at 1.
- Wrong: reset version counters on backend restart silently → Right: return a new `epoch`.
- Wrong: expect sub-second latency with default settings → Right: lower `refresh_interval` or use direct publish.
- Wrong: `newSubscription` for a `shared_poll` namespace → Right: `newSharedPollSubscription`.
