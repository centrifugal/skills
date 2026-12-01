# centrifuge-java (Java and Kotlin, Android)

Exact API of `io.github.centrifugal:centrifuge-java` 0.8.1.

Contents: Install · Client and Options · Listeners · Subscriptions · Errors ·
Tokens · Threads · Android · Kotlin · Example · Look up the rest offline ·
Traps

## Install

```gradle
implementation 'io.github.centrifugal:centrifuge-java:0.8.1'
```

Package `io.github.centrifugal.centrifuge`; brings OkHttp 4.12 and
`protobuf-javalite`; ProGuard/R8 rules ship in the jar. Wire protocol is always
Protobuf; payloads are `byte[]` (JSON as UTF-8 bytes). Android needs the
`android.permission.INTERNET` permission.

## Client and Options

```java
Client client = new Client("wss://example.com/connection/websocket", options, eventListener);
```

`Options` setters (getters mirror them; defaults in parentheses):
`setToken(String)` (`""`), `setTokenGetter(ConnectionTokenGetter)`,
`setData(byte[])`, `setHeaders(Map<String,String>)` (real HTTP headers on the
WebSocket upgrade), `setTimeout(int ms)` (5000),
`setOkHttpClient(OkHttpClient)` (base client for DNS, proxy, TLS,
interceptors). Others (reconnect delays, name): `Options` class.

Client methods (all return at once; work runs on the client's thread;
callbacks are `ResultCallback<T>`, an interface `onDone(Throwable e, T result)`,
so lambdas work):

- `connect()`, `disconnect()` (client stays reusable), `close(long awaitMs)
  throws InterruptedException` (final; returns whether threads stopped).
- `getState()`: `ClientState.DISCONNECTED`, `CONNECTING`, `CONNECTED`, `CLOSED`.
- `setToken(String)` (`""` on logout); `newSubscription(channel,
  [SubscriptionOptions,] SubscriptionEventListener)` throws checked
  `DuplicateSubscriptionException`; `getSubscription(channel)` (`null` if
  absent); `removeSubscription(sub)` (removed sub can't subscribe again).
- `publish(channel, byte[], ResultCallback<PublishResult>)`,
  `history(channel, HistoryOptions, cb)`, `presence(channel, cb)`,
  `presenceStats(channel, cb)`, `rpc(method, byte[], cb)` (`RPCResult.getData()`).

## Listeners

`EventListener` and `SubscriptionEventListener` are **abstract classes**:
subclass them (anonymous class in Java, `object :` in Kotlin) and override
only what you need. Every method is `onX(Client|Subscription, XEvent)`.

- `EventListener`: `onConnecting` (`getCode()`, `getReason()`), `onConnected`
  (`getClient()`, `getData()`), `onDisconnected` (`getCode()`, `getReason()`),
  `onError` (`getError()`, `getHttpResponseCode()`); for
  server-side subscriptions `onSubscribing`, `onSubscribed`, `onUnsubscribed`,
  `onPublication`, `onJoin`, `onLeave` (`Server*Event`, with `getChannel()`).
- `SubscriptionEventListener`: same names minus `onConnecting`/`onConnected`/
  `onDisconnected`.
- `SubscribedEvent`: `wasRecovering()`, `getRecovered()`, `getRecoverable()`,
  `getPositioned()` (all `Boolean`), `getStreamPosition()`, `getData()`.
- `PublicationEvent`: `getData()` (`byte[]`), `getOffset()` (`long`),
  `getInfo()` (`ClientInfo`: `getClient()`, `getUser()`, `getConnInfo()`,
  `getChanInfo()`), `getTags()`.

## Subscriptions

`SubscriptionOptions` setters: `setToken(String)`,
`setTokenGetter(SubscriptionTokenGetter)`, `setData(byte[])`,
`setRecoverable(boolean)`, `setPositioned(boolean)`, `setJoinLeave(boolean)`,
`setDelta("fossil")`, `setTagsFilter(FilterNode)` (build with
`FilterNodeBuilder.eq/in/and/or/not/...`),
`setSince(new StreamPosition(offset, epoch))`,
`setStateGetter(SubscriptionStateGetter)` (Centrifugo >= 6.8).

`Subscription`: `subscribe()`, `unsubscribe()`, `getState()` (`UNSUBSCRIBED`,
`SUBSCRIBING`, `SUBSCRIBED`), `getChannel()`, `setTagsFilter(FilterNode)`;
`publish(byte[], cb)`, `history(HistoryOptions, cb)`, `presence(cb)`,
`presenceStats(cb)` wait until subscribed (bounded by the timeout).

- History: `new HistoryOptions.Builder().withLimit(10).withReverse(true).withSince(pos).build()`;
  the default limit 0 returns only the stream position. `HistoryResult`:
  `getPublications()` (`List<Publication>`), `getOffset()`, `getEpoch()`.
- `PresenceResult.getClients()` (`Map<String, ClientInfo>`);
  `PresenceStatsResult.getNumClients()` / `getNumUsers()`.

## Errors

- `ReplyError` (`getCode()`, `getMessage()`, `isTemporary()`); `TimeoutException`.
- `onError` wraps causes (`TokenError`, `RefreshError`, `UnclassifiedError` =
  exception thrown by your listener, `SubscriptionTokenError`, ...); each has
  `getError()`.

## Tokens

`ConnectionTokenGetter.getConnectionToken(ConnectionTokenEvent, TokenCallback)`
and `SubscriptionTokenGetter.getSubscriptionToken(SubscriptionTokenEvent, TokenCallback)`
(`event.getChannel()`) are abstract classes. Deliver via
`cb.Done(Throwable error, String token)` (capital `D`; any thread; first call
counts). `cb.Done(new UnauthorizedException(), null)` stops (code 1); other
errors retry; a connection getter's `cb.Done(null, null)` disconnects with bad
protocol. Getters run on the client's thread: fetch async (OkHttp `enqueue`).

## Threads

- Each `Client` has one thread: connection logic, timers, listeners and result
  callbacks run on it, one at a time, in order (on Android **not** the main
  thread). A call made in a listener takes effect after the listener returns.
- Do not block in a listener or callback (e.g. on a future for another SDK
  call): the wait times out.
- A listener exception is reported as `UnclassifiedError` via `onError`; in
  server-data listeners (`onPublication`, ...) it also disconnects (code 2).

## Android

- Listeners are off the main thread: post UI updates to it.
- `disconnect()` in `onStop`, `connect()` in `onStart`; keep one
  application-scoped client, `close(...)` when done.
- `Duplicate class com.google.protobuf...` / `NoSuchMethodError`: another
  dependency brings full `protobuf-java`; exclude it, keep `protobuf-javalite`.

## Kotlin

Compiled with Kotlin 1.9 against the 0.8.1 jar. `isRecoverable`,
`isPositioned`, `isJoinLeave` are the Kotlin property names;
`event.wasRecovering()` stays a method.

<!-- example: client-kotlin lang=kotlin sdk=centrifuge-java wrap=kotlin-main -->
```kotlin
import io.github.centrifugal.centrifuge.*

fun fetchToken(url: String, cb: TokenCallback) { /* your code: async HTTP, then cb.Done(err, token) */ }

val opts = Options().apply {
    tokenGetter = object : ConnectionTokenGetter() {
        override fun getConnectionToken(event: ConnectionTokenEvent, cb: TokenCallback) {
            fetchToken("https://example.com/centrifugo/connection_token", cb)
        }
    }
}
val client = Client("wss://example.com/connection/websocket", opts, object : EventListener() {
    override fun onConnected(client: Client, event: ConnectedEvent) {
        println("connected ${event.client}")
    }
})
val subOpts = SubscriptionOptions().apply { isRecoverable = true }
val sub = client.newSubscription("chat:index", subOpts, object : SubscriptionEventListener() {
    override fun onPublication(sub: Subscription, event: PublicationEvent) {
        val text = String(event.data, Charsets.UTF_8)
        println(text) // Android: post to the main thread before touching views
    }
})
sub.subscribe()
client.connect()
```

## Example

Java console program, compiled and run against Centrifugo v6.10.4. OkHttp comes
with the SDK; `org.json` is built into Android (add `org.json:json` on the JVM).

<!-- example: client-java lang=java sdk=centrifuge-java deps=org.json:json:20240303 -->
```java
import io.github.centrifugal.centrifuge.*;

import java.io.IOException;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;
import org.json.JSONObject;

public class Main {
    static final String BACKEND = "http://localhost:3000"; // your app backend issuing tokens
    static final OkHttpClient http = new OkHttpClient();

    // Asynchronous: never block the SDK thread that calls the getter.
    static void fetchToken(String url, TokenCallback cb) {
        http.newCall(new Request.Builder().url(url).build()).enqueue(new Callback() {
            @Override
            public void onFailure(Call call, IOException e) {
                cb.Done(e, null); // retried with backoff
            }

            @Override
            public void onResponse(Call call, Response response) {
                try (ResponseBody body = response.body()) {
                    if (response.code() == 401 || response.code() == 403) {
                        cb.Done(new UnauthorizedException(), null); // stop: no retries
                    } else if (!response.isSuccessful()) {
                        cb.Done(new IOException("token endpoint: " + response.code()), null);
                    } else {
                        cb.Done(null, new JSONObject(body.string()).getString("token"));
                    }
                } catch (Exception e) {
                    cb.Done(e, null);
                }
            }
        });
    }

    public static void main(String[] args) throws Exception {
        Options opts = new Options();
        opts.setTokenGetter(new ConnectionTokenGetter() {
            @Override
            public void getConnectionToken(ConnectionTokenEvent event, TokenCallback cb) {
                fetchToken(BACKEND + "/centrifugo/connection_token", cb);
            }
        });

        Client client = new Client("ws://localhost:8000/connection/websocket", opts, new EventListener() {
            @Override
            public void onConnected(Client client, ConnectedEvent event) {
                System.out.println("connected: " + event.getClient());
            }

            @Override
            public void onError(Client client, ErrorEvent event) {
                System.out.println("client error: " + event.getError());
            }
        });

        SubscriptionOptions subOpts = new SubscriptionOptions();
        subOpts.setRecoverable(true);
        subOpts.setTokenGetter(new SubscriptionTokenGetter() {
            @Override
            public void getSubscriptionToken(SubscriptionTokenEvent event, TokenCallback cb) {
                try {
                    fetchToken(BACKEND + "/centrifugo/subscription_token?channel="
                            + URLEncoder.encode(event.getChannel(), "UTF-8"), cb);
                } catch (IOException e) {
                    cb.Done(e, null);
                }
            }
        });

        Subscription sub;
        try {
            sub = client.newSubscription("chat:index", subOpts, new SubscriptionEventListener() {
                @Override
                public void onPublication(Subscription sub, PublicationEvent event) {
                    String data = new String(event.getData(), StandardCharsets.UTF_8);
                    System.out.println("publication offset=" + event.getOffset() + " data=" + data);
                }
            });
        } catch (DuplicateSubscriptionException e) {
            throw new IllegalStateException("already subscribed", e);
        }

        sub.subscribe();
        client.connect();

        // Waits until subscribed; the callback runs on the client's thread.
        sub.publish("{\"text\":\"hello\"}".getBytes(StandardCharsets.UTF_8), (err, res) -> {
            if (err instanceof ReplyError) {
                ReplyError re = (ReplyError) err;
                System.out.println("publish rejected: " + re.getCode() + " " + re.getMessage());
            } else if (err != null) {
                System.out.println("publish failed: " + err);
            }
        });

        System.in.read(); // press Enter to exit
        client.close(5000); // disconnect and release the client's threads
    }
}
```

## Look up the rest offline

Sources jar (published with each release; IDEs download it): Gradle
`~/.gradle/caches/modules-2/files-2.1/io.github.centrifugal/centrifuge-java/0.8.1/*/centrifuge-java-0.8.1-sources.jar`,
Maven `~/.m2/repository/io/github/centrifugal/centrifuge-java/0.8.1/`. List
classes with `unzip -l <jar>`; read one with `unzip -p <jar> io/github/centrifugal/centrifuge/Options.java`.

## Traps

- Wrong: `cb.done(...)` / `return token` from a getter → Right:
  `cb.Done(error, token)`, capital `D`.
- Wrong: `opts.setTokenGetter(event -> ...)` (lambda) → Right: getters and
  listeners are abstract classes; anonymous subclass / `object :`.
- Wrong: `client.publish(channel, "text")` → Right: `byte[]` data:
  `"...".getBytes(UTF_8)`.
- Wrong: `future.get()` / `latch.await()` in a listener for another SDK call
  → Right: react in the callback; waiting times out.
- Wrong: blocking HTTP (`execute()`) in a token getter → Right: `enqueue`,
  `cb.Done` from its callback.
- Wrong: `newSubscription` without `try/catch` → Right: catch the checked
  `DuplicateSubscriptionException`.
- Wrong: `event.getStreamPosition().getOffset()` → Right: not public in
  0.8.1; use `HistoryResult.getOffset()/getEpoch()` or `PublicationEvent.getOffset()`.
- Wrong: `client.ready()` / `sub.ready()` → Right: not in centrifuge-java;
  use `onConnected` / `onSubscribed`.
