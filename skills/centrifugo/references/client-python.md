# centrifuge-python (Python asyncio client SDK)

Exact API of the `centrifuge-python` package 0.7.0. For calling the server
API from Python use the server SDK `cent` (`pip install cent`), not this
package.

Contents: Install · Client · Events · Subscriptions · Calls and results ·
Errors · Tokens · Concurrency · Example · Look up the rest offline · Traps

## Install

```bash
pip install centrifuge-python   # imports as `centrifuge`; Python >= 3.10
# macOS /usr/bin/python3 is 3.9: create the venv with python3.14 / 3.13 / 3.12 / 3.11 or /opt/homebrew/bin/python3
```

Depends on `websockets` (>=15,<18) and `protobuf`.

## Client

```python
Client(
    address,                      # "ws://host:8000/connection/websocket"
    events=None,                  # ClientEventHandler subclass instance
    token="",
    get_token=None,               # async () -> str
    use_protobuf=False,           # JSON protocol by default
    timeout=5.0,                  # seconds: calls and waits for ready
    data=None,                    # connect data
    headers=None,                 # dict: real HTTP headers on the WebSocket handshake
    ssl_context=None,             # only with wss:// (ValueError otherwise)
)                                 # more (reconnect delays, proxy, name): Client.__init__
```

Pass arguments after `address` as keywords. `client.state`:
`ClientState.DISCONNECTED`, `CONNECTING`, `CONNECTED` (no closed state).

Methods (all `async` unless marked):

| Method | Returns / notes |
|---|---|
| `await connect()` | starts connecting; reconnects automatically after failures |
| `await disconnect()` | to disconnected; this is also the shutdown call (no `close()`) |
| `await ready(timeout=None)` | waits until connected; `OperationTimeoutError` |
| `set_token(token)` (sync) | e.g. `""` on logout |
| `new_subscription(channel, events=None, ...)` (sync) | raises `DuplicateSubscriptionError` |
| `get_subscription(channel)` (sync) | `Subscription` or `None` |
| `remove_subscription(sub)` (sync) | removed subscription is unusable |
| `await publish(channel, data, timeout=None)` | `PublishResult` (no fields) |
| `await history(channel, limit=0, since=None, reverse=False, timeout=None)` | `HistoryResult` |
| `await presence(channel, timeout=None)` | `PresenceResult` |
| `await presence_stats(channel, timeout=None)` | `PresenceStatsResult` |
| `await rpc(method, data, timeout=None)` | `RpcResult` (`.data`) |

## Events

Subclass the handler classes, override `async` methods (one context argument).

`ClientEventHandler`: `on_connecting(ConnectingContext)` (`code`, `reason`),
`on_connected(ConnectedContext)` (`client`, `version`, `data`),
`on_disconnected(DisconnectedContext)` (`code`, `reason`),
`on_error(ErrorContext)` (`code`, `error`). Server-side subscriptions:
`on_subscribed`, `on_publication(ServerPublicationContext)` (`channel`, `pub`),
etc. with `Server*Context`.

`SubscriptionEventHandler`: `on_subscribing(SubscribingContext)` (`code`,
`reason`), `on_subscribed(SubscribedContext)` (`channel`, `recoverable`,
`positioned`, `stream_position`, `was_recovering`, `recovered`, `data`),
`on_unsubscribed(UnsubscribedContext)` (`code`, `reason`),
`on_publication(PublicationContext)` (`pub`), `on_join(JoinContext)` /
`on_leave(LeaveContext)` (`info`), `on_error(SubscriptionErrorContext)`
(`code`, `error`).

`Publication` dataclass: `offset`, `data`, `info` (`ClientInfo` or `None`),
`tags`, `delta`. `ClientInfo`: `client`, `user`, `conn_info`, `chan_info`.

## Subscriptions

```python
sub = client.new_subscription(
    channel,
    events=None,                  # SubscriptionEventHandler subclass instance
    token="",
    get_token=None,               # async (channel: str) -> str
    data=None,
    positioned=False,
    recoverable=False,
    join_leave=False,
    delta=None,                   # centrifuge.DeltaType.FOSSIL
    tags_filter=None,             # centrifuge.Filter.eq("k", "v"), Filter.all(...), Filter.any(...), Filter.negate(...)
    get_state=None,               # async (channel: str) -> StreamPosition; Centrifugo >= 6.8
)
```

No `since` argument. Load state and position together with `get_state`
(called on first subscribe and when recovery fails):

```python
async def get_state(channel: str) -> StreamPosition:
    pos = await load_position(channel)  # your code: offset+epoch, read BEFORE the data
    await load_state(channel)           # your code: render state; later publications follow
    return StreamPosition(offset=pos["offset"], epoch=pos["epoch"])
```

`delta` together with `tags_filter` raises `CentrifugeError`.

`sub.channel`, `sub.state` (`SubscriptionState`); async `subscribe()`, `unsubscribe()`, `ready(timeout=None)`,
`publish(data)`, `history(limit=0, since=None, reverse=False)`, `presence()`,
`presence_stats()` (calls wait until subscribed, up to `timeout`); sync
`set_tags_filter(node)` (applies on the next subscribe).

## Calls and results

- `HistoryResult`: `publications`, `offset`, `epoch`; `limit=0` (default)
  returns only the position. `StreamPosition(offset, epoch)`.
- `PresenceResult.clients` (client ID → `ClientInfo`);
  `PresenceStatsResult`: `num_clients`, `num_users`.

Payloads: JSON protocol (default) takes any JSON-serializable value and gives
decoded Python objects; passing `bytes` raises `CentrifugeError`. With
`use_protobuf=True`, payloads must be `bytes` and arrive as `bytes`.

## Errors

All exceptions inherit `CentrifugeError`:

| Exception | When |
|---|---|
| `ReplyError(code, message, temporary)` | server error reply, e.g. `code == 103` permission denied |
| `OperationTimeoutError` | no reply / not ready within `timeout` |
| `ClientDisconnectedError` | call while client disconnected |
| `SubscriptionUnsubscribedError` | call on an unsubscribed subscription |
| `DuplicateSubscriptionError` | `new_subscription` for a registered channel |
| `UnauthorizedError` | raise it from `get_token` to deny access |

## Tokens

Client `get_token()` takes no arguments, subscription `get_token(channel)` the
channel; both `async`, return `str`. Raise `UnauthorizedError()` to stop (code
1); other exceptions retry. Refresh before `exp` is automatic.

## Concurrency

- One asyncio loop; the client binds to the loop it first runs on.
- The read loop waits for each handler: awaiting an SDK call (`publish`,
  `history`, `rpc`, ...) inside one ends with `OperationTimeoutError`; use
  `asyncio.create_task(...)`.
- Blocking I/O in `get_token` blocks the loop: use an async HTTP client or
  `asyncio.to_thread`.

## Example

Run against Centrifugo v6.10.4 (connect, subscribe, publish, receive).

<!-- example: client-python lang=py sdk=centrifuge-python -->
```python
import asyncio
import json
import logging
import signal
import urllib.parse
import urllib.request
from urllib.error import HTTPError

from centrifuge import (
    CentrifugeError,
    Client,
    ClientEventHandler,
    ConnectedContext,
    ConnectingContext,
    DisconnectedContext,
    ErrorContext,
    PublicationContext,
    SubscribedContext,
    SubscriptionErrorContext,
    SubscriptionEventHandler,
    UnauthorizedError,
    UnsubscribedContext,
)

BACKEND = "http://localhost:3000"  # your app backend issuing tokens


def _fetch_token(url: str) -> str:
    try:
        with urllib.request.urlopen(url, timeout=5) as resp:
            return json.load(resp)["token"]
    except HTTPError as e:
        if e.code in (401, 403):
            raise UnauthorizedError() from e  # stop: no retries
        raise  # other errors: the SDK retries with backoff


async def get_connection_token() -> str:
    return await asyncio.to_thread(_fetch_token, f"{BACKEND}/centrifugo/connection_token")


async def get_subscription_token(channel: str) -> str:
    query = urllib.parse.urlencode({"channel": channel})
    return await asyncio.to_thread(_fetch_token, f"{BACKEND}/centrifugo/subscription_token?{query}")


class ClientEvents(ClientEventHandler):
    async def on_connecting(self, ctx: ConnectingContext) -> None:
        logging.info("connecting: %d %s", ctx.code, ctx.reason)

    async def on_connected(self, ctx: ConnectedContext) -> None:
        logging.info("connected: %s", ctx.client)

    async def on_disconnected(self, ctx: DisconnectedContext) -> None:
        logging.info("disconnected: %d %s", ctx.code, ctx.reason)

    async def on_error(self, ctx: ErrorContext) -> None:
        logging.warning("client error: %s", ctx.error)


class SubEvents(SubscriptionEventHandler):
    async def on_subscribed(self, ctx: SubscribedContext) -> None:
        if ctx.was_recovering and not ctx.recovered:
            logging.warning("missed publications lost: reload state from the backend")

    async def on_unsubscribed(self, ctx: UnsubscribedContext) -> None:
        logging.info("unsubscribed: %d %s", ctx.code, ctx.reason)

    async def on_error(self, ctx: SubscriptionErrorContext) -> None:
        logging.warning("subscription error: %s", ctx.error)

    async def on_publication(self, ctx: PublicationContext) -> None:
        # Don't await SDK calls here: the read loop waits for this handler.
        logging.info("publication offset=%d data=%s", ctx.pub.offset, ctx.pub.data)


async def main() -> None:
    client = Client(
        "ws://localhost:8000/connection/websocket",
        events=ClientEvents(),
        get_token=get_connection_token,
    )
    sub = client.new_subscription(
        "chat:index",
        events=SubEvents(),
        get_token=get_subscription_token,
        recoverable=True,
    )
    await client.connect()
    await sub.subscribe()

    try:
        await sub.publish({"text": "hello"})  # JSON protocol: any JSON-serializable value
    except CentrifugeError as e:
        logging.error("publish failed: %s", e)  # ReplyError has .code, .message, .temporary

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for s in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(s, stop.set)
    await stop.wait()
    await client.disconnect()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
```

## Look up the rest offline

Installed sources: the directory printed by
`python -c "import centrifuge, os; print(os.path.dirname(centrifuge.__file__))"`
(`client.py` for `Client`/`Subscription` arguments, `handlers.py`,
`contexts.py`, `exceptions.py`, `filter.py`).

## Traps

- Wrong: `pip install centrifuge` → Right: `pip install centrifuge-python`
  (import name `centrifuge`).
- Wrong: `centrifuge-python` to publish from a backend → Right: the server
  SDK `pip install cent`.
- Wrong: `Client(url, on_connected=...)` or `client.on("connected", ...)` →
  Right: subclass `ClientEventHandler`, pass `events=`.
- Wrong: sync handler methods (`def on_publication`) → Right: `async def`.
- Wrong: `get_token=lambda: token` → Right: an async callable returning `str`.
- Wrong: `await sub.publish(...)` inside `on_publication` → Right:
  `asyncio.create_task(sub.publish(...))`; awaiting raises `OperationTimeoutError`.
- Wrong: `client.close()` → Right: `await client.disconnect()`.
- Wrong: `client.new_subscription(..., since=pos)` → Right: `get_state`.
- Wrong: `json.dumps(obj)` before `publish` on the JSON protocol → Right:
  pass the object (a string is sent as a JSON string; `bytes` raise).
- Wrong: `requests.get(...)` inside `get_token` → Right: `asyncio.to_thread`
  or an async HTTP client; blocking calls stall the loop.
