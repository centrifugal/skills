# Sources: references/client-python.md

Repo `centrifugal/centrifuge-python`, tag `0.7.0` (commit a6da509). PyPI
package `centrifuge-python`, latest 0.7.0 (checked on pypi.org JSON API).

| Fact | Source |
|---|---|
| Package name, `requires-python >=3.10`, deps websockets >=15,<18 and protobuf | `pyproject.toml` |
| Import name `centrifuge`; exported names | `centrifuge/__init__.py` |
| `Client.__init__` parameters and defaults | `centrifuge/client.py` `Client.__init__` |
| `ssl_context` only with wss (ValueError); proxy semantics; python-socks for SOCKS | `client.py` docstring; `README.md` |
| `headers` sent on the WebSocket handshake | `client.py` (`additional_headers=self._headers`) |
| `ClientState` has no CLOSED; no `close()` method | `client.py` `ClientState`, method list |
| `connect`, `disconnect`, `ready`, `set_token`, `new_subscription`, `get_subscription`, `remove_subscription`, `subscriptions`, `publish`, `history`, `presence`, `presence_stats`, `rpc` signatures | `client.py` |
| `new_subscription` parameters and defaults (min/max resubscribe 0.1/10.0), no `since` | `client.py` `new_subscription` |
| delta + tags_filter -> `CentrifugeError` | `client.py` `Subscription._initialize` |
| `Subscription` methods incl. `set_tags_filter` (next subscribe) | `client.py` `Subscription` |
| Handler classes and method names | `centrifuge/handlers.py` |
| Context dataclass fields | `centrifuge/contexts.py` |
| Result dataclasses, `Publication.delta`, `StreamPosition` | `centrifuge/types.py` |
| Exceptions and `ReplyError(code, message, temporary)` | `centrifuge/exceptions.py` |
| `Filter.eq/.../all/any/negate` | `centrifuge/filter.py` |
| `DeltaType.FOSSIL` | `client.py` |
| JSON vs Protobuf payload rules (bytes raise on JSON) | `README.md`; `client.py` `_encode_data` |
| Handlers block the read loop; SDK calls in handlers -> `OperationTimeoutError` | `README.md` "Callbacks should not block" |
| Handler exception -> disconnect code 2, no reconnect | `README.md` "Callbacks should not raise"; `client.py` `_handler_raised` |
| Client bound to first loop | `client.py` `_loop` property |
| `get_token` raising `UnauthorizedError` stops | `exceptions.py` docstring; `example.py` comments |

Verification: venv with Python 3.14, `pip install` of the tag worktree,
`mypy` clean on the example, example run against Centrifugo v6.10.4:
connected, received publications, clean disconnect on SIGINT.

## Review fixes 2026-12-01

| Fact | Source |
|---|---|
| Server SDK PyPI package `cent` | pycent v6.0.0 README / pyproject |
| `get_state` async (channel) → `StreamPosition(offset, epoch)` | centrifuge-python 0.7.0 client.py L2428, types.py L6-10 |
| Example + get_state snippet executed against 0.7.0 sources (import + run) | local build at the tag (scratch project, not kept) |
