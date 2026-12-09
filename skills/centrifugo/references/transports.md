# Real-time transports

Centrifugo v6.10.x OSS. How clients connect, which endpoint to enable, and what
proxies in front of Centrifugo must do.

## Contents

- Choosing a transport
- Endpoints and enable options
- Bidirectional transports
- Unidirectional transports: connect request and pushes
- Allowed origins
- Ping/pong and timeouts
- Load balancers and reverse proxies
- Traps

## Choosing a transport

| Situation | Use |
|---|---|
| Browser app needing subscribe/unsubscribe at runtime, recovery, RPC, client publish | Bidirectional WebSocket with centrifuge-js |
| Same, but some networks block WebSocket | centrifuge-js with fallback list: `websocket`, then `http_stream` or `sse` |
| iOS/Android/Flutter/Go/Java/Python/.NET/Rust client | The official client SDK over WebSocket (emulation fallbacks exist only in centrifuge-js: `http_stream`, `sse`; centrifuge-rust and the C# SDK: `http_stream` only) |
| Only receive messages, channels known at connect time, no SDK wanted | Unidirectional: `uni_sse` (browser `EventSource`), `uni_websocket`, `uni_http_stream` (`fetch` streaming), `uni_grpc` (backend services) |
| Experiments with HTTP/3 | WebTransport (experimental, centrifuge-js only) |

Unidirectional clients cannot subscribe after connecting, call RPC/history/presence,
or publish. Their subscriptions are server-side: connection token `channels`
claim, connect proxy result `channels`/`subs`, or
`client.subscribe_to_user_personal_channel`.

## Endpoints and enable options

All on `http_server.port` (`8000`), external port.

| Transport | Enable | Default path | Client sends |
|---|---|---|---|
| WebSocket (bidirectional) | on by default; `websocket.disabled: true` turns off | `/connection/websocket` | Centrifugo protocol frames |
| HTTP-streaming (bidirectional emulation) | `http_stream.enabled: true` | `/connection/http_stream` + `/emulation` | Via SDK |
| SSE (bidirectional emulation) | `sse.enabled: true` | `/connection/sse` + `/emulation` | Via SDK |
| WebTransport | `webtransport.enabled: true` + `http_server.http3.enabled: true` + TLS | `/connection/webtransport` | Via SDK |
| Unidirectional WebSocket | `uni_websocket.enabled: true` | `/connection/uni_websocket` | ConnectRequest as first message, or `?cf_connect=<url-encoded JSON>` (since v6.3.0) |
| Unidirectional SSE | `uni_sse.enabled: true` | `/connection/uni_sse` | `GET ?cf_connect=<url-encoded JSON>`, or POST with JSON body |
| Unidirectional HTTP-streaming | `uni_http_stream.enabled: true` | `/connection/uni_http_stream` | POST with JSON body (GET → 405) |
| Unidirectional gRPC | `uni_grpc.enabled: true` | separate gRPC server, `uni_grpc.port` `11000` | `Consume` RPC with ConnectRequest |

Paths change with `<section>.handler_prefix` (e.g. `websocket.handler_prefix`,
`emulation.handler_prefix`). A disabled transport or wrong path returns HTTP 404.
`/emulation` is registered automatically when `sse` or `http_stream` is enabled.
WebTransport without `http_server.http3.enabled` stops Centrifugo at start:
`can not enable webtransport without experimental HTTP/3`.

## Bidirectional transports

```javascript
// npm install centrifuge
import { Centrifuge } from 'centrifuge';

// WebSocket only (all SDKs work like this):
const client = new Centrifuge('wss://rt.example.com/connection/websocket', { getToken });

// With fallbacks (centrifuge-js): needs sse.enabled / http_stream.enabled on the server
const client2 = new Centrifuge([
  { transport: 'websocket', endpoint: 'wss://rt.example.com/connection/websocket' },
  { transport: 'http_stream', endpoint: 'https://rt.example.com/connection/http_stream' },
  { transport: 'sse', endpoint: 'https://rt.example.com/connection/sse' },
], { getToken });
client.connect();
```

- WebSocket endpoints use `ws://`/`wss://`; HTTP-streaming, SSE and WebTransport use
  `http://`/`https://`.
- JSON protocol by default. centrifuge-js can use Protobuf (`centrifuge/build/protobuf`
  import); the Dart, Swift and Java SDKs always use Protobuf internally.
- `websocket.message_size_limit` (`65536` bytes) caps one incoming frame. Other
  options: `centrifugo configdoc -m -s websocket`.
- Debugging with `wscat`/Postman: add `?cf_ws_frame_ping_pong=true` so the tool
  does not need to answer protocol pings, then send
  `{"id":1,"connect":{"token":"<JWT>"}}` and `{"id":2,"subscribe":{"channel":"news"}}`.

## Unidirectional transports

ConnectRequest (JSON) fields: `token`, `data`, `name`, `version`, `subs`,
`headers`. `subs` maps channel → `{"recover": true, "offset": N, "epoch": "..."}`;
a channel in `subs` is subscribed only if the connection is allowed to subscribe
to it (permissions apply).

```javascript
// Browser, uni_sse:
const url = new URL('https://rt.example.com/connection/uni_sse');
url.searchParams.append('cf_connect', JSON.stringify({ token: '<JWT with "channels": ["news"]>' }));
const es = new EventSource(url);
es.onmessage = (e) => {
  const push = JSON.parse(e.data);
  if (push.connect) { /* push.connect.subs: per-channel offset/epoch/recovered */ }
  else if (push.pub) { handle(push.channel, push.pub.data); } // handle: your code
  else if (push.disconnect) { /* push.disconnect.code, reason */ }
  // {} = ping; ignore join/leave/subscribe/unsubscribe/refresh if not needed
};
```

```bash
curl -N -X POST https://rt.example.com/connection/uni_http_stream -d '{"token":"<JWT>"}'
# {"connect":{"client":"...","subs":{"news":{}},"ping":25,"session":"..."}}
# {"channel":"news","pub":{"data":{"text":"hi"}}}
# {}
```

Each push has one of `connect`, `pub`, `join`, `leave`, `disconnect`,
`unsubscribe`, `subscribe`, `refresh`; `channel` on top for channel pushes; `{}` is a
ping. A failed connect sends `{"disconnect":{"code":3500,"reason":"invalid token"}}`
then closes. On `uni_websocket` the client may only answer pings with `{}`; since
v6.10.4 anything else disconnects it with `3501 bad request`.

Recovery for unidirectional clients: track `offset`/`epoch` from `pub` and
`connect.subs`, pass them back in `subs` on reconnect, check `recovered` in
`connect.subs[ch]`. Or use cache recovery mode with `auto_cache_recover: true`
to get the latest publication on every reconnect without tracking anything.

Native `EventSource` reconnects by
itself when the stream ends: call `es.close()` on terminal disconnect codes
(3500–3999) to stop retrying with a bad token.

## Allowed origins

`client.allowed_origins` (list) protects all connection endpoints from
cross-site use:

| Value | Requests with an `Origin` header (browsers) | Without `Origin` (mobile, servers) |
|---|---|---|
| unset / `[]` (default) | Rejected; info log `request Origin is not authorized due to empty allowed_origins` | Allowed |
| `["https://app.example.com", "https://*.example.com"]` | Allowed if matching; else info log `request Origin is not authorized` | Allowed |
| `["*"]` | Allowed; warn log at start `client.allowed_origins is set to "*": browser connections are accepted from any website. …` | Allowed |

A disallowed origin (also `Origin: null`) gets HTTP 403 on every connection
endpoint: WebSocket, WebTransport, `http_stream`, `sse`, the uni transports,
`/emulation` (the HTTP-based ones since v6.10.5). Also:

- A request the browser marks `Sec-Fetch-Site: same-origin` is always
  allowed: a page served from Centrifugo's own origin works with empty
  `allowed_origins`. Still list the origin for browsers without Fetch Metadata.
- Cross-site navigations and resource loads (links, `<img>`, `<iframe>`)
  get 403, unless `allowed_origins` is `["*"]`.

Patterns may omit the scheme (`*.example.com`). A wildcard trusts every
matching subdomain. The value must match the page origin exactly
(`https://app.example.com`, no trailing slash, port included if non-default).

## Ping/pong and timeouts

- `client.ping_interval` (`25s`) — server sends a ping; `client.pong_timeout` (`8s`) —
  a bidirectional client that does not answer is closed with `3012 no pong`.
  `ping_interval` must be greater than `pong_timeout`. SDKs answer automatically.
- Unidirectional clients get `{}` pings and need not answer (except the optional
  `{}` reply on `uni_websocket`); treat silence longer than ping interval + a margin
  as a dead connection.

## Load balancers and reverse proxies

An L7 proxy in front of Centrifugo must:

1. Pass WebSocket upgrades: HTTP/1.1 upstream with `Upgrade` and `Connection` headers.
2. Not buffer responses of `sse`, `http_stream`, `uni_sse`, `uni_http_stream`.
3. Route `/emulation` (POST) to Centrifugo when `sse`/`http_stream` are used.
4. Keep read/idle timeouts above `client.ping_interval` (e.g. 60s for the default 25s).

Sticky sessions are not needed: an `/emulation` request may hit any node, which
forwards it to the node holding the stream (multi-node needs a shared broker such
as Redis). L4 (TCP) load balancers need only an idle timeout above the ping
interval.

nginx location for WebSocket:

```nginx
map $http_upgrade $connection_upgrade { default upgrade; '' close; }

location /connection/ {
    proxy_pass http://centrifugo;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_set_header Host $host;
    proxy_buffering off;
    proxy_read_timeout 60s;
}
```

Keep `/api`, `/metrics`, admin UI off the public proxy, or move them with
`http_server.internal_port` (they then listen on that port, while connection
endpoints stay on `http_server.port`).

## Traps

- Wrong: `ws://host:8000/connection` or `/websocket` → Right: `/connection/websocket` (other paths return 404).
- Wrong: `http_stream`/`sse` fallback in the client without enabling it on the server → Right: `http_stream.enabled` / `sse.enabled` and route `/emulation`.
- Wrong: `https://` URL for the WebSocket transport → Right: `wss://` for WebSocket, `https://` for HTTP-streaming/SSE.
- Wrong: connect to `/connection/uni_sse` without `uni_sse.enabled` → Right: enable each uni transport explicitly.
- Wrong: unidirectional client calling subscribe → Right: list channels in the token `channels` claim or connect proxy result.
- Wrong: `EventSource` with POST body or custom headers → Right: `cf_connect` query parameter (GET).
- Wrong: GET to `/connection/uni_http_stream` → Right: POST with JSON body.
- Wrong: `allowed_origins: ["*"]` with cookie/connect-proxy auth → Right: exact origins (prevents cross-site connections).
- Wrong: cross-origin SSE/HTTP-streaming with empty `allowed_origins` (worked before v6.10.5) → Right: list the page origin; it now gets 403 like WebSocket.
- Wrong: proxy idle timeout 30s with `ping_interval` 25s under load → Right: comfortably above, e.g. 60s.
- Wrong: SockJS transport → Right: removed in v6; use `http_stream`/`sse` fallbacks.
- Wrong: sticky sessions to make SSE/HTTP-streaming work across nodes → Right: not needed; use a shared broker.
- Wrong: expect mobile SDKs to fall back to SSE → Right: Swift/Kotlin/Dart SDKs use WebSocket only.
