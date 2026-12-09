# Proxies (Centrifugo calling your backend)

Contents
- Proxy kinds and where they are configured
- Proxy object fields
- Configuration shapes
- Requests and responses
- Errors, disconnects, failures
- Headers and metadata
- Minimal backend (Node.js / Express)
- Traps

Centrifugo sends an HTTP POST with JSON (endpoint `http://`/`https://`) or a unary gRPC call (endpoint `grpc://host:port`, service `CentrifugoProxy` from `internal/proxyproto/proxy.proto`, also on Buf: `buf.build/centrifugo/proxyproto`, labels per release since v6.10.0). Both protocols use the same fields. There are no unsubscribe or disconnect hooks.

## Proxy kinds and where they are configured

| Kind | Default proxy object | Switch | Transports | Called when |
|---|---|---|---|---|
| connect | `client.proxy.connect` | `client.proxy.connect.enabled: true` | bidirectional and unidirectional | Client connects without a token |
| refresh | `client.proxy.refresh` | `client.proxy.refresh.enabled: true` | both | Connection with `expire_at` is about to expire |
| subscribe | `channel.proxy.subscribe` | namespace `subscribe_proxy_enabled` | bidirectional | Client subscribes without token, channel not user-limited |
| publish | `channel.proxy.publish` | namespace `publish_proxy_enabled` | bidirectional | Client publishes |
| sub_refresh | `channel.proxy.sub_refresh` | namespace `sub_refresh_proxy_enabled` | both | Subscription with expiration is about to expire (checked with up to ~1 min delay) |
| rpc | `rpc.proxy` | `rpc.without_namespace.proxy_enabled` / `rpc.namespaces[].proxy_enabled` | bidirectional | Client calls `rpc(method, data)` |
| subscribe_stream | `channel.proxy.subscribe_stream` | namespace `subscribe_stream_proxy_enabled` (+ `subscribe_stream_proxy_bidirectional`) | bidirectional | Experimental; gRPC only; a gRPC stream lives while the client is subscribed |

Map publish/remove (`channel.proxy.map_publish`, `map_remove`, switches `map.publish_proxy_enabled`, `map.remove_proxy_enabled`) and shared poll refresh (`channel.proxy.shared_poll_refresh`) belong to the experimental map and shared poll subscription types.

Channel and RPC proxy objects have no `enabled` field; namespaces switch them on and choose one with `*_proxy_name` (default `"default"` = the object under `channel.proxy.*` / `rpc.proxy`). Connect and refresh are global and cannot be named.

## Proxy object fields

| Field | Default | Meaning |
|---|---|---|
| `endpoint` | | Required. `http(s)://...` or `grpc://host:port`. |
| `timeout` | `1s` | Per request. |
| `http_headers` | `[]` | Transport headers of the client's connection request to forward (e.g. `Cookie`, `Authorization`, `X-Real-Ip`). For gRPC proxies they become metadata. |
| `emulated_headers` | `[]` | Headers the client SDK sent inside the connect frame (`headers` option in SDKs; browsers cannot set WebSocket headers). Client-controlled: forward only what the backend validates. Since v6.9.0. |
| `include_connection_meta` | `false` | Add the connection `meta` (from JWT or connect proxy result) as `meta` in requests. No effect for connect. |
| `http.static_headers` | `{}` | Extra headers on HTTP proxy requests (e.g. a shared secret for the backend). A forwarded header with the same name replaces it. |
| `http.status_to_code_transforms` | `[]` | Map non-200 statuses: `{"status_code": 403, "to_error": {"code": 403, "message": "forbidden", "temporary": false}}` or `"to_disconnect": {"code": 4503, "reason": "forbidden"}`. |
Other fields (`binary_encoding`, TLS, gRPC options): `centrifugo configdoc -m -s client` (and `-s channel`, `-s proxies`).

Named proxies: `proxies: [{"name": "...", <fields above>}]`. `name` matches `^[-a-zA-Z0-9_.]{2,}$`, must be unique, and `default` is reserved.

## Configuration shapes

```json
{
  "client": {
    "proxy": {
      "connect": { "enabled": true, "endpoint": "http://backend:3000/centrifugo/connect",
                   "timeout": "1s", "http_headers": ["Cookie"] },
      "refresh": { "enabled": true, "endpoint": "http://backend:3000/centrifugo/refresh" }
    }
  },
  "channel": {
    "proxy": {
      "subscribe": { "endpoint": "http://backend:3000/centrifugo/subscribe", "include_connection_meta": true },
      "publish": { "endpoint": "http://backend:3000/centrifugo/publish" }
    },
    "namespaces": [
      { "name": "room", "subscribe_proxy_enabled": true, "publish_proxy_enabled": true },
      { "name": "billing", "subscribe_proxy_enabled": true, "subscribe_proxy_name": "billing" }
    ]
  },
  "rpc": {
    "proxy": { "endpoint": "http://backend:3000/centrifugo/rpc" },
    "without_namespace": { "proxy_enabled": true }
  },
  "proxies": [
    { "name": "billing", "endpoint": "grpc://billing:10001", "timeout": "500ms" }
  ]
}
```

RPC methods are namespaced like channels: method `billing:charge` uses `rpc.namespaces[name=billing]`; methods without `:` use `rpc.without_namespace`. A method in an unknown RPC namespace returns `104 method not found`; a namespace without `proxy_enabled`, or no RPC proxy configured at all, returns `108 not available`.

## Requests and responses

Every request carries `client` (connection ID), `transport` (`websocket`, `http_stream`, `sse`, `uni_sse`, ...), `protocol` (`json` or `protobuf`), `encoding` (`json` or `binary`). All except connect also carry `user` and, with `include_connection_meta`, `meta`.

| Kind | Extra request fields | `result` fields |
|---|---|---|
| connect | `data`/`b64data` (client connect data), `name`, `version`, `channels` (channels a unidirectional client asked for) | `user` (string; `""` = anonymous), `expire_at` (Unix s; 0 = never), `info`/`b64info`, `data`/`b64data` (returned to client), `channels`, `subs` (`{"ch": {"info","b64info","data","b64data","override","cache_recover"}}`), `meta` (private) |
| refresh | | `expired` (bool), `expire_at`, `info`/`b64info`, `meta` |
| subscribe | `channel`, `data`/`b64data` (client subscribe data) | `expire_at`, `info`/`b64info`, `data`/`b64data`, `override` |
| publish | `channel`, `data`/`b64data` | `data`/`b64data` (replaces client data), `skip_history`, `tags`, `idempotency_key`, `delta`, `version`, `version_epoch` |
| sub_refresh | `channel` | `expired`, `expire_at`, `info`/`b64info` |
| rpc | `method`, `data`/`b64data` | `data`/`b64data` |

`override` = `{"presence"|"join_leave"|"force_push_join_leave"|"force_recovery"|"force_positioning": {"value": bool}}`. Connect `channels`/`subs` must be in configured namespaces, otherwise the connect fails with `102`.

Observed exchange (v6.10.4, HTTP):

```text
POST /centrifugo/connect   {"client":"7ad0…","transport":"websocket","protocol":"json","encoding":"json","data":{"hello":1},"name":"py"}
  ← {"result":{"user":"42","expire_at":1796107795,"meta":{"plan":"pro"}}}
POST /centrifugo/subscribe {"client":"7ad0…","transport":"websocket","protocol":"json","encoding":"json","user":"42","channel":"sp:42","meta":{"plan":"pro"}}
  ← {"result":{"data":{"welcome":true}}}
POST /centrifugo/publish   {…,"user":"42","channel":"sp:42","data":{"text":"hi"}}
  ← {"result":{"data":{"text":"hi","by":"42"}}}        (subscribers receive the rewritten data)
POST /centrifugo/rpc       {…,"user":"42","method":"getTime","data":{}}
  ← {"result":{"data":{"now":1796104211727}}}
```

PRO: cache empty and channel state proxies, `labels` in requests — see `pro-user-management.md`; `caps`, `allow`, `server_tags_filter` in results — see `pro-access-control.md`.

## Errors, disconnects, failures

Response object: exactly one of `result`, `error`, `disconnect`. Always answer HTTP 200 with JSON.

- `{"error": {"code": 403, "message": "permission denied"}}` — codes 400–1999 are for applications. The client receives the code and message. `"temporary": true` makes SDKs retry a subscribe. Applies to connect, subscribe, publish, rpc.
- `{"disconnect": {"code": 4501, "reason": "unauthorized"}}` — codes 4000–4499: client reconnects; 4500–4999: terminal, no reconnect. Reason: short ASCII, at most 123 bytes (WebSocket close frame limit; a longer reason loses the close code on WebSocket). Applies to connect, subscribe, publish, rpc.
- Refresh / sub_refresh: errors and disconnects are not delivered; return `{"result": {"expired": true}}` to end the connection/subscription.
- An empty object `{}` or `{"result": {}}` **allows** subscribe, publish (data unchanged) and rpc. For connect, `{}` means no credentials (`3501 bad request` unless anonymous mode); `{"result": {}}` means an anonymous user `""`.
- Transport failure, timeout or non-200 status → bidirectional client gets `100 internal server error` (temporary; SDKs retry subscribe/connect); unidirectional connect gets disconnect `3004`. Refresh failures are retried later. Use `http.status_to_code_transforms` and `client.connect_code_to_unidirectional_disconnect` to map them.

## Headers and metadata

- Only listed headers are forwarded; names are case-insensitive. `Content-Type: application/json` is always set.
- Cookie-based auth: the browser must send the cookie to the Centrifugo origin (same site), list `Cookie` in `http_headers`, and set `client.allowed_origins` to exact origins (otherwise any website can connect as the user).
- Never put identity headers set by your gateway (e.g. `X-User-Id`) into `emulated_headers`; clients can forge them.

## Minimal backend (Node.js / Express)

<!-- example: proxies-express lang=js sdk=centrifugo deps=express -->
```js
// npm install express
const express = require("express");
const app = express();
app.use(express.json());

app.post("/centrifugo/connect", (req, res) => {
  const userId = lookupSession(req.headers["cookie"]); // your session lookup; forwarded via http_headers
  if (!userId) return res.json({ disconnect: { code: 4501, reason: "unauthorized" } });
  res.json({ result: { user: String(userId), expire_at: Math.floor(Date.now() / 1000) + 3600 } });
});

app.post("/centrifugo/refresh", (req, res) => {
  // req.body.user is the connection's user; return expired:true to close it.
  res.json({ result: { expire_at: Math.floor(Date.now() / 1000) + 3600 } });
});

app.post("/centrifugo/subscribe", (req, res) => {
  const { user, channel } = req.body;
  if (!canSubscribe(user, channel)) return res.json({ error: { code: 403, message: "permission denied" } });
  res.json({ result: {} });
});

app.post("/centrifugo/publish", (req, res) => {
  const { user, data } = req.body;
  if (!data || typeof data.text !== "string") return res.json({ error: { code: 400, message: "bad message" } });
  res.json({ result: { data: { text: data.text, by: user } } });
});

app.post("/centrifugo/rpc", (req, res) => {
  if (req.body.method !== "getTime") return res.json({ error: { code: 404, message: "method not found" } });
  res.json({ result: { data: { now: Date.now() } } });
});

function lookupSession(cookie) { return cookie === "session=good" ? "42" : null; }
function canSubscribe(user, channel) { return channel === `room:${user}`; }

app.listen(3000);
```

## Traps

- Wrong: `"channel": {"proxy": {"subscribe": {"enabled": true, ...}}}` → Right: no `enabled` there; set `subscribe_proxy_enabled: true` in the namespace.
- Wrong: `client.proxy.connect.endpoint` without `enabled: true` → Right: connect and refresh need `enabled: true`.
- Wrong: expecting the connect proxy to run while the client SDK also passes a token → Right: a token skips the proxy.
- Wrong: returning `{}` from subscribe/publish to deny → Right: return `error` or `disconnect`; empty responses allow.
- Wrong: HTTP 401/403 status to deny → Right: HTTP 200 with `{"error": ...}`; non-200 becomes a temporary `100` and the SDK keeps retrying (unless mapped with `status_to_code_transforms`).
- Wrong: error code `100`–`399` or disconnect code `3xxx` from the backend → Right: errors 400–1999, disconnects 4000–4999.
- Wrong: `user: 42` (number) in the connect result → Right: string `"42"`.
- Wrong: expecting the subscribe proxy for user-limited (`#`) channels or token subscriptions → Right: they never reach it.
- Wrong: `allow_publish_for_client` plus publish proxy → Right: with `publish_proxy_enabled` only the proxy decides.
- Wrong: `http_headers: ["Authorization"]` for a browser WebSocket client → Right: browsers cannot set it; use SDK `headers` + `emulated_headers`, or cookies.
- Wrong: naming a proxy `default` in `proxies` → Right: any other name; `default` refers to `channel.proxy.*` / `rpc.proxy`.
- Wrong: a gRPC proxy endpoint `http://host:port` → Right: `grpc://host:port`.
