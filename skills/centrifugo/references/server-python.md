# Python server SDK: pycent (`cent`)

Contents: Install · Client · Publish and retry · Broadcast · Presence and
history · Batch · Tokens · Proxy handlers · Errors · Complete example ·
Testing · Look up the rest offline · Traps

## Install

```
pip install "cent>=6,<7"            # Python 3.11+; depends on httpx2 only
pip install "cent[crypto]>=6,<7"    # adds RSA, ECDSA, Ed25519 token keys
```

cent 6 needs Python 3.11+, and pip refuses it on older interpreters. Run
`python3 --version` first; older system Pythons are common (macOS `/usr/bin/python3`
3.9, Debian 11 3.9, Ubuntu 22.04 3.10). If it is older, use a newer interpreter that is
installed:
- `python3.14` … `python3.11` (Linux packages, python.org, Homebrew, which also has
  `/opt/homebrew/bin/python3`);
- on Windows, `py -3.12`;
- `uv venv -p 3.12 .venv` (uv downloads Python).

Create the venv with it (`python3.12 -m venv .venv`; Windows: `py -3.12 -m venv .venv`).
Do not fall back to cent 5: its API differs from everything here.
Package and import name: `cent` (repo: pycent). It does not subscribe; to receive publications use `centrifuge-python`.

## Client

<!-- example: server-python-client lang=py sdk=pycent -->
```python
import os
import cent

client = cent.Client("http://localhost:8000/api", api_key=os.environ["CENTRIFUGO_API_KEY"])
```

- `request_timeout` (seconds, default 10); a call's own `timeout=` replaces
  it. Timeouts raise `cent.CentTimeoutError`.
- `cent.AsyncClient`: same constructor and methods, awaited; `async with
  cent.AsyncClient(...) as client:`. One per event loop (a second loop raises
  `InvalidConfigError`). Shut down with `client.close()` / `await client.aclose()`.
- Keyword arguments only, wire names (`skip_history`, `idempotency_key`);
  results are dataclasses.
- Payloads are plain Python values; JSON text goes in `cent.RawJSON(text)` (a
  `str` is sent as a JSON string). JSON null: `cent.RawJSON("null")`.

## Publish and retry

<!-- example: server-python-publish lang=py sdk=pycent wrap=pycent -->
```python
res = client.publish(channel="news", data={"text": "hi"}, idempotency_key="post-17-created")
print(res.offset, res.epoch, res.position())
```

An error does not mean nothing was published. Retry only with the same
`idempotency_key`, and only when `cent.retryable(err)` is true:

<!-- example: server-python-retry lang=py sdk=pycent wrap=pycent -->
```python
import itertools, time

backoff = cent.exponential_backoff(0.2, 5.0)  # seconds: base, limit
for attempt in itertools.count(1):
    try:
        client.publish(channel="orders:42", data=data, idempotency_key="order-42-paid")
        break
    except cent.CentError as e:
        if not cent.retryable(e) or attempt == 3:
            raise
    time.sleep(backoff(attempt))  # await asyncio.sleep(...) with AsyncClient
```

## Broadcast

Partial failure raises `cent.BroadcastFailedChannelsError`, never an
`ApiError`, even for one channel.

<!-- example: server-python-broadcast lang=py sdk=pycent wrap=pycent -->
```python
try:
    client.broadcast(channels=["news:1", "news:2"], data={"text": "hi"}, idempotency_key=msg_id)
except cent.BroadcastFailedChannelsError as e:
    for ch in e.failed:               # list[cent.ChannelResult]
        log.warning("%s failed: %s", ch.channel, ch.error)
    retry = e.retryable_channels()   # only these may succeed on retry
    # e.result: cent.BroadcastResult with every channel's outcome
```

Any other exception: failed as a whole. `broadcast_with_retry` resends only the
channels that may still succeed, with one key (made when none is given):

<!-- example: server-python-broadcast-retry lang=py sdk=pycent wrap=pycent -->
```python
res = client.broadcast_with_retry(channels=channels, data=data, max_attempts=5, attempt_timeout=2, timeout=10)
print(res.idempotency_key, res.attempts)
```

`max_attempts` defaults to 2 (one retry).

## Presence and history

<!-- example: server-python-history lang=py sdk=pycent wrap=pycent -->
```python
p = client.presence(channel="news")              # p.presence: dict[client_id, cent.ClientInfo]
s = client.presence_stats(channel="news")        # s.num_clients, s.num_users
h = client.history(channel="news", limit=10)     # h.publications, h.offset, h.epoch
newer = client.history(channel="news", limit=100, since=res.position())

for pub in client.history_all(channel="news", limit=100):   # pages for you
    handle(pub.data)                                         # your code
    last = pub.position()                                    # cent.StreamPosition
```

Not enabled on the namespace → `NotAvailableError` (108). `history` with no
`limit` returns only the position. A stale epoch raises
`UnrecoverablePositionError` (112).

## Batch

<!-- example: server-python-batch lang=py sdk=pycent wrap=pycent -->
```python
batch = client.new_batch()                 # parallel=True runs commands concurrently
pub = batch.publish(channel="news", data={"n": 1})
stats = batch.presence_stats(channel="news")
batch.send()                               # raises BatchFailedCommandsError if any failed
print(pub.result().offset, stats.result().num_clients)
```

A batch is sent once. For an outbox table or Kafka, build commands without a
client: `cmd = cent.command.publish(channel=..., data=...)` gives `cmd.method`
and `cmd.payload` (JSON text, write it as is to a `jsonb` column), or
`cmd.to_json()` for a whole `{"method","payload"}` message.

## Tokens

<!-- example: server-python-tokens lang=py sdk=pycent wrap=pycent -->
```python
from datetime import UTC, datetime, timedelta
from cent import token

key = token.Key.hmac(os.environ["CENTRIFUGO_HMAC_SECRET"])   # = client.token.hmac_secret_key
exp = datetime.now(UTC) + timedelta(hours=1)                   # aware datetime
conn = token.connection(key, token.ConnectionClaims(user="42", expires_at=exp))
sub = token.subscription(key, token.SubscriptionClaims(user="42", channel="private:42", expires_at=exp))
```

`expires_at` is required: an aware `datetime` or `token.NEVER`. Other keys:
`token.Key.from_pem(pem)` (needs `cent[crypto]`), `.with_key_id(kid)` for JWKS.
`cent.endpoints.ConnectionToken(func)` / `SubscriptionToken(func)` serve the
client SDK `getToken` endpoints (GET or POST; channel from the JSON body or
`?channel=`); raise `endpoints.Forbidden` for 403. FastAPI:

<!-- example: server-python-endpoints lang=py sdk=pycent deps=fastapi wrap=pycent -->
```python
from fastapi import Depends, FastAPI, Request, Response
from cent import endpoints

app = FastAPI()

def current_user(request: Request) -> str | None:
    return request.cookies.get("user_id")  # your code: your app's authentication

def issue_connection(req: cent.HTTPRequest) -> str:
    if req.raw is None:
        raise endpoints.Forbidden  # 403: the client SDK stops asking
    return token.connection(key, token.ConnectionClaims(user=req.raw, expires_at=exp))

def issue_subscription(req: cent.HTTPRequest, channel: str) -> str:
    if req.raw is None or channel != f"private:{req.raw}":  # your access check
        raise endpoints.Forbidden
    return token.subscription(key, token.SubscriptionClaims(user=req.raw, channel=channel, expires_at=exp))

async def serve(handler, request: Request, user: str | None) -> Response:
    res = await handler.ahandle(request.method, request.headers, await request.body(),
                                query=dict(request.query_params), raw=user)
    return Response(res.body, status_code=res.status, headers=dict(res.headers))

conn_ep = endpoints.ConnectionToken(issue_connection)
sub_ep = endpoints.SubscriptionToken(issue_subscription)

@app.api_route("/centrifugo/connection_token", methods=["GET", "POST"])
async def connection_token(request: Request, user: str | None = Depends(current_user)) -> Response:
    return await serve(conn_ep, request, user)

@app.api_route("/centrifugo/subscription_token", methods=["GET", "POST"])
async def subscription_token(request: Request, user: str | None = Depends(current_user)) -> Response:
    return await serve(sub_ep, request, user)
```

Compute `exp` per request in real code (`datetime.now(UTC) + timedelta(...)`).

## Proxy handlers

`cent.proxy.<X>Handler` per proxy type (`ConnectHandler`, `SubscribeHandler`,
`PublishHandler`, `RPCHandler`, `RefreshHandler`, ...). The function gets
`(cent.HTTPRequest, proxy.<X>Request)` and returns `proxy.<X>Result`, or raises
`proxy.ProxyError(code, message)` or `proxy.Disconnect(code, reason)`.
Returning `None` answers 500.

<!-- example: server-python-proxy lang=py sdk=pycent wrap=pycent -->
```python
from cent import proxy

def connect(request: cent.HTTPRequest, req: proxy.ConnectRequest) -> proxy.ConnectResult:
    user = user_from_cookie(request.headers.get("cookie"))  # your code
    if user is None:
        raise proxy.Disconnect(4501, "unauthorized")
    return proxy.ConnectResult(user=user)

connect_handler = proxy.ConnectHandler(connect, on_error=lambda req, err: log.error("proxy: %s", err))
```

Serve it as `connect_handler.asgi` (mounted in Starlette/FastAPI; alone under
uvicorn pass `--interface asgi3`), `connect_handler.wsgi` (blocking functions
only), or `res = await connect_handler.ahandle(method, headers, body)` and
return `res.body`, `res.status`, `res.headers`.

## Errors

All inherit `cent.CentError`. `cent.ApiError` (`code`, `message`, `temporary`)
has a subclass per code: `UnknownChannelError` 102, `NotFoundError` 104,
`BadRequestError` 107, `NotAvailableError` 108, `TooManyRequestsError` 111,
`UnrecoverablePositionError` 112, ... Others: `HTTPError` (`status_code`,
`body`; `UnauthorizedError` for 401), `DecodeError` (wrong endpoint),
`InvalidRequestError`, `NetworkError`, `CentTimeoutError`, `ClosedError`.

## Complete example

<!-- example: server-python lang=py sdk=pycent -->
```python
import os
import cent

with cent.Client("http://localhost:8000/api", api_key=os.environ["CENTRIFUGO_API_KEY"]) as client:
    res = client.publish(channel="news:1", data={"text": "hello"}, idempotency_key="news-1-hello")
    print("offset", res.offset)
    try:
        client.broadcast(channels=["news:1", "nope:x"], data={"text": "hi"})
    except cent.BroadcastFailedChannelsError as e:
        print("failed:", [(f.channel, f.error.code) for f in e.failed])   # [('nope:x', 102)]
    print(client.presence_stats(channel="news:1").num_clients)
    for pub in client.history_all(channel="news:1", limit=50):
        print(pub.offset, pub.data)
```

## Testing

Give the client a fake transport answering `/api/<method>` with Centrifugo's
reply shapes (`httpx2` is installed with cent; `httpx.Client` is refused):

<!-- example: server-python-testing lang=py sdk=pycent wrap=pycent -->
```python
import httpx2

REPLIES = {
    "/api/publish": {"result": {"offset": 1, "epoch": "e"}},
    "/api/broadcast": {"result": {"responses": [{"result": {"offset": 1}},
                                                {"error": {"code": 102, "message": "unknown channel"}}]}},
    "/api/batch": {"replies": [{"publish": {"offset": 1}}, {"error": {"code": 102, "message": "unknown channel"}}]},
}
transport = httpx2.MockTransport(lambda req: httpx2.Response(200, json=REPLIES[req.url.path]))
client = cent.Client("http://centrifugo/api", http_client=httpx2.Client(transport=transport))
```

## Look up the rest offline

Other methods, request fields and options are in the installed package (typed,
`py.typed`): `python -c "import cent, os; print(os.path.dirname(cent.__file__))"`;
methods in `_client.py`, request and result types in `_api.py`, proxy types in
`proxy/`.

## Traps

- Wrong: `pip install pycent` / `import pycent` → Right: `pip install cent`, `import cent`.
- Wrong: `client.publish("news", {...})` (positional) → Right: keyword arguments only.
- Wrong: `data=json.dumps(obj)` (publishes a string) → Right: `data=obj` or `data=cent.RawJSON(text)`.
- Wrong: `broadcast` inside the generic retry loop (`cent.retryable(e)` is true for a
  partial failure) → Right: `broadcast_with_retry`, or retry `e.retryable_channels()` with the same key.
- Wrong: `except cent.UnknownChannelError` around `broadcast` → Right:
  `except cent.BroadcastFailedChannelsError`, inspect `e.failed`.
- Wrong: `e.result.failed()` → Right: a property: `e.result.failed`.
- Wrong: `expires_at=3600` or a naive `datetime` → Right: aware `datetime` or `token.NEVER`.
- Wrong: `AsyncClient` created at import and used across `asyncio.run` calls → Right: one per event loop.
- Wrong: `cent.Client` to read publications → Right: the client SDK `centrifuge-python`.
- Wrong: `exp`/`sub` dict with PyJWT by hand → Right: `token.connection(key, token.ConnectionClaims(...))`.
- Wrong: `uvicorn mod:handler.asgi` ("missing 'receive' and 'send'") → Right:
  `--interface asgi3`, or mount it in the app.
