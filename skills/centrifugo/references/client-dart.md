# Dart/Flutter client SDK: centrifuge-dart 0.21.0

Contents: Install · Client and config · Client streams and methods ·
Subscriptions · Tokens · Errors · Flutter lifecycle · Web · Example · Look up
the rest offline · Traps

## Install

```yaml
# pubspec.yaml
environment:
  sdk: '>=3.7.0 <4.0.0'
dependencies:
  centrifuge: ^0.21.0
  fixnum: ^1.0.0   # Int64 for offsets / StreamPosition
  http: ^1.1.0     # only for the token fetch in the example
```

```dart
import 'package:centrifuge/centrifuge.dart' as centrifuge;
```

Flutter (mobile, desktop, web) and Dart VM. Pre-1.0: minor releases may
break the API. Protobuf protocol only: payloads are `List<int>` (use
`utf8.encode(jsonEncode(x))` / `jsonDecode(utf8.decode(bytes))`).

## Client and config

```dart
final client = centrifuge.createClient(
  'wss://rt.example.com/connection/websocket',
  centrifuge.ClientConfig(getToken: (event) => fetchConnectionToken()),
);
```

`ClientConfig({...})` named parameters:

| Field | Default | Meaning |
|---|---|---|
| `token` | `''` | initial connection token |
| `getToken` | `null` | `Future<String> Function(ConnectionTokenEvent)` |
| `data` | `null` | `List<int>?` sent with connect |
| `headers` | `{}` | VM/Flutter native: real upgrade headers; web: emulated headers (Centrifugo v6) |
| `timeout` | `Duration(seconds: 10)` | command and connect timeout |
| `name` / `version` | `'dart'` / `''` | client name, app version |

Other fields (reconnect delays, `getData`, `tlsSkipVerify`): `client_config.dart`.

## Client streams and methods

Streams (broadcast, delivered synchronously; listen before `connect()`,
events are not replayed): `connecting` (`ConnectingEvent`: `code`,
`reason`), `connected` (`ConnectedEvent`: `client`, `version`, `data`),
`disconnected` (`DisconnectedEvent`: `code`, `reason`), `error`
(`ErrorEvent`: `error`). Server-side
subscriptions: `subscribed` (`ServerSubscribedEvent`), `subscribing`,
`unsubscribed`, `publication` (`ServerPublicationEvent`), `join`, `leave`
(each with `channel`). There is no `state` stream; read `client.state`
(`State.disconnected`, `State.connecting`, `State.connected`).

| Method | Notes |
|---|---|
| `Future<void> connect()` | throws `ConfigurationError` for a non-WebSocket URL; does not wait for `connected` (use `ready()`) |
| `Future<void> disconnect()` | client stays usable |
| `Future<void> close()` | disconnect, close all streams; any later call throws `ClientClosedError` |
| `Future<void> ready()` | completes when connected; fails if disconnected |
| `setToken(String)`, `setHeaders(Map<String, String>)` | next connect attempt |
| `newSubscription(channel, [SubscriptionConfig?])` | throws `Exception` if the channel is already registered |
| `getSubscription(channel)` | `Subscription?` |
| `Future<void> removeSubscription(sub)` | unsubscribes; the object cannot subscribe again |
| `rpc(method, List<int> data)` | `RPCResult` (`data`) |
| `publish(channel, List<int> data)` | `PublishResult` |
| `history(channel, {int limit = 0, StreamPosition? since, bool reverse = false})` | `HistoryResult` (`publications`, `offset`, `epoch`) |
| `presence(channel)` / `presenceStats(channel)` | `PresenceResult` (`clients`) / `PresenceStatsResult` (`numClients`, `numUsers`) |

No `setData`, no batching, no HTTP-stream/SSE fallback.

## Subscriptions

`SubscriptionConfig({...})`: `token` (`''`), `getToken`
(`Future<String> Function(SubscriptionTokenEvent)`, `event.channel`), `data`
(`List<int>?`), `since` (`StreamPosition?`), `positioned`, `recoverable`,
`joinLeave` (all `false`), `delta` (`DeltaType.none` | `DeltaType.fossil`),
`tagsFilter` (`FilterNode?`), `getState` (`Future<StreamPosition>
Function()`, Centrifugo ≥ 6.8). `delta` + `tagsFilter` fails an `assert`.

`Subscription`: `channel`, `state` (`SubscriptionState.unsubscribed` /
`subscribing` / `subscribed`); streams `subscribing` (`code`, `reason`),
`subscribed` (`SubscribedEvent`: `wasRecovering`, `recovered`,
`positioned`, `recoverable`, `streamPosition`, `data`), `unsubscribed`
(`code`, `reason`), `error` (`SubscriptionErrorEvent`: `error`),
`publication` (`PublicationEvent`: `data`, `offset` (`Int64`), `info`,
`tags`), `join` / `leave` (`client`, `user`, `connInfo`, `chanInfo`).
Methods: `Future<void> subscribe()`, `Future<void> unsubscribe()`,
`publish(List<int>)`, `presence()`, `presenceStats()`,
`history({limit, since, reverse})`, `ready()`, `setTagsFilter(FilterNode?)`.
Filters: `centrifuge.Filter.eq('k', 'v')`, `inList`, `and([...])`,
`or([...])`, `not(node)`, ... (`filter.dart`).

`StreamPosition(Int64 offset, String epoch)`; `Int64` from
`package:fixnum`.

## Tokens

- Return the token from `getToken`. Throw `UnauthorizedException()` to stop:
  client `disconnected` / subscription `unsubscribed`, code 1. Any other
  exception → `error` stream event (`RefreshError` for the connection,
  `SubscriptionRefreshError` for subscriptions) and retry with backoff.
- Connection `getToken` returning `''`: first connect → anonymous; during
  refresh → disconnected, code 1. Subscription `getToken` returning `''` →
  unsubscribed, code 1.

## Errors

Server errors are thrown as the SDK's `Error` (`code`, `message`,
`temporary`), not `dart:core` `Error`. Others: `ClientDisconnectedError`,
`ClientClosedError`, `SubscriptionUnsubscribedError`, `ConfigurationError`,
`UnauthorizedException`, and `error`-stream types (`TransportError`,
`RefreshError`, ...); timeouts are `TimeoutException` (`dart:async`).
A listener that throws disconnects the client (code 2); catch inside.

## Flutter lifecycle

`client.disconnect()` on `AppLifecycleState.paused`, `client.connect()` on
`resumed` (a `WidgetsBindingObserver`). Create the client once
(service/provider), not in `build()`. Call `client.close()` when the app no
longer needs it and cancel your `StreamSubscription`s.

## Web

Same API. `headers` are sent in the connect command (emulation) and reach
proxies only for names in the proxy's `emulated_headers`.

## Example

<!-- example: client-dart lang=dart sdk=centrifuge-dart deps=http -->
```dart
import 'dart:async';
import 'dart:convert';

import 'package:centrifuge/centrifuge.dart' as centrifuge;
import 'package:http/http.dart' as http;

final api = Uri.parse('https://api.example.com');

Future<String> fetchToken(String path, [Map<String, String>? body]) async {
  final res = await http.post(api.resolve(path),
      headers: {'Content-Type': 'application/json'}, body: jsonEncode(body ?? {}));
  if (res.statusCode == 401 || res.statusCode == 403) {
    throw centrifuge.UnauthorizedException('not allowed'); // stop, code 1
  }
  if (res.statusCode != 200) throw Exception('token: ${res.statusCode}'); // retried
  return (jsonDecode(res.body) as Map<String, dynamic>)['token'] as String;
}

class ChatService {
  ChatService(String url)
      : client = centrifuge.createClient(
          url,
          centrifuge.ClientConfig(
            getToken: (_) => fetchToken('/centrifugo/connection_token'),
            name: 'flutter-app',
          ),
        );

  final centrifuge.Client client;
  centrifuge.Subscription? _sub;
  final _listeners = <StreamSubscription<dynamic>>[];
  final messages = StreamController<String>.broadcast();

  Future<void> start(String channel) async {
    _listeners.add(client.connected.listen((e) => print('connected ${e.client}')));
    _listeners.add(client.disconnected.listen((e) => print('disconnected ${e.code} ${e.reason}')));
    _listeners.add(client.error.listen((e) => print('client error ${e.error}')));

    final sub = client.getSubscription(channel) ??
        client.newSubscription(
          channel,
          centrifuge.SubscriptionConfig(
            recoverable: true,
            getToken: (e) => fetchToken('/centrifugo/subscription_token', {'channel': e.channel}),
          ),
        );
    _sub = sub;
    _listeners.add(sub.publication.listen((e) => messages.add(utf8.decode(e.data))));
    _listeners.add(sub.subscribed.listen((e) {
      if (e.wasRecovering && !e.recovered) unawaited(reload()); // gap: reload state
    }));
    _listeners.add(sub.unsubscribed.listen((e) => print('unsubscribed ${e.code} ${e.reason}')));

    await sub.subscribe();
    await client.connect();
  }

  Future<void> send(String text) async {
    try {
      await _sub?.publish(utf8.encode(jsonEncode({'text': text})));
    } on centrifuge.Error catch (e) {
      print('server error ${e.code} ${e.message}'); // e.g. 103 permission denied
    }
  }

  Future<void> reload() async {
    final res = await _sub!.history(limit: 50, reverse: true);
    for (final pub in res.publications.reversed) {
      messages.add(utf8.decode(pub.data));
    }
  }

  Future<void> setForeground(bool foreground) =>
      foreground ? client.connect() : client.disconnect();

  Future<void> dispose() async {
    for (final l in _listeners) {
      await l.cancel();
    }
    await client.close();
    await messages.close();
  }
}
```

## Look up the rest offline

Package sources (Windows: `%LOCALAPPDATA%\Pub\Cache\hosted\pub.dev\`):

```bash
ls ~/.pub-cache/hosted/pub.dev/centrifuge-0.21.0/lib/src/
# client.dart, client_config.dart, subscription.dart, subscription_config.dart,
# events.dart, error.dart, filter.dart
```

## Traps

- Wrong: `Centrifuge(url)` / `new Client(...)` → Right:
  `centrifuge.createClient(url, centrifuge.ClientConfig(...))`.
- Wrong: `client.on('publication', ...)`, `onPublication:` callbacks →
  Right: streams: `sub.publication.listen(...)`.
- Wrong: `publish({'text': 'hi'})` → Right: `List<int>`:
  `utf8.encode(jsonEncode({...}))`.
- Wrong: `StreamPosition(5, 'epoch')` → Right: `StreamPosition(Int64(5), 'epoch')`.
- Wrong: unprefixed import, then `on Error catch (e)` meaning `dart:core`
  `Error` → Right: import with a prefix; the package exports its own `Error`.
- Wrong: `await client.connect()` then assuming connected → Right:
  `await client.ready()` or listen to `connected`.
- Wrong: listening after `connect()`/`subscribe()` → Right: listen first;
  broadcast streams drop events with no listener.
- Wrong: `newSubscription` in `build()` → Right: once per channel, in a
  service; `getSubscription` first.
- Wrong: `timeout` assumed 5 s as in JS → Right: Dart default is 10 s.
- Wrong: any call after `close()` → Right: `close()` is final; use
  `disconnect()` for pause/background.
- Wrong: relying on `headers` for auth on web with a connect proxy that
  does not list them in `emulated_headers` → Right: list them, or use tokens.
