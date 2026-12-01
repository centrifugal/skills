# Sources: references/client-java.md

Repo `centrifugal/centrifuge-java`, tag `0.8.1` (commit a13c4ef). Maven
Central `io.github.centrifugal:centrifuge-java:0.8.1` POM returns 200.
Java sources: `centrifuge/src/main/java/io/github/centrifugal/centrifuge/`.
Note: `centrifuge/api.txt` at the tag is stale (lacks tags filter, state
getter, `setOkHttpClient`); facts below come from the `.java` files.

| Fact | Source |
|---|---|
| groupId/version, artifactId | `publish-setup.gradle`, `centrifuge/build.gradle` (`artifactId = 'centrifuge-java'`) |
| OkHttp 4.12.0 as `api`, protobuf-javalite 3.25.5 | `centrifuge/build.gradle` |
| Protobuf only (`Sec-WebSocket-Protocol: centrifuge-protobuf`); `setHeaders` added to upgrade request | `Client.java` (request builder) |
| ProGuard rules in jar; INTERNET permission; protobuf-java conflict | `README.md`; `src/main/resources/META-INF/proguard/centrifuge-java.pro` |
| `Options` setters and defaults (name "java", timeout 5000, reconnect 500/20000, ping 10000), `setOkHttpClient`, proxy/dns/ssl only for default client | `Options.java` |
| `Client` constructor and public methods; `close(long)` throws InterruptedException | `Client.java` |
| `ClientState` incl. `CLOSED` | `ClientState.java` |
| `newSubscription` overloads throw checked `DuplicateSubscriptionException` | `Client.java`, `DuplicateSubscriptionException.java` (extends Exception) |
| `removeSubscription` unsubscribes, removed sub can't subscribe (IllegalStateException) | `Client.java`, `Subscription.subscribe` |
| `EventListener`, `SubscriptionEventListener` abstract classes and methods | `EventListener.java`, `SubscriptionEventListener.java` |
| Event getters (`wasRecovering()`, `getRecovered()`, `getHttpResponseCode()`, ...) | `SubscribedEvent.java`, `ErrorEvent.java`, `PublicationEvent.java`, `ClientInfo.java` |
| `SubscriptionOptions` setters, defaults 500/20000, `setSince`, `setStateGetter`, `setTagsFilter` | `SubscriptionOptions.java` |
| `FilterNodeBuilder` static methods | `FilterNodeBuilder.java` |
| `Subscription` methods incl. `setTagsFilter`; publish waits for subscribed | `Subscription.java` (`publishSynchronized`) |
| `HistoryOptions.Builder` default limit 0; `HistoryResult` getters | `HistoryOptions.java`, `HistoryResult.java` |
| `StreamPosition` getters package-private | `StreamPosition.java` |
| `ReplyError` getters; `TimeoutException` on timeouts | `ReplyError.java`; `Client.java` |
| Error wrapper classes | `TokenError.java`, `RefreshError.java`, `ConfigurationError.java`, `UnclassifiedError.java`, `Subscription*Error.java` |
| `TokenCallback.Done` (capital D); getters are abstract classes; only first callback counts; throw = error | `TokenCallback.java`, `ConnectionTokenGetter.java`, `SubscriptionTokenGetter.java`, `Client.java` `fetchConnectionToken`/`onceToken` |
| `UnauthorizedException` stops; null token without error -> bad protocol | `Client.java` (token handling around `failUnauthorized`) |
| One thread per client, listener rules, exceptions -> UnclassifiedError + code 2 | `README.md` "Threads and event listeners"; `Client.java` `ReportingExecutor`, `handleDispatchError` |
| Background: disconnect/connect | `README.md` "Usage in background"; `demo/.../MainActivity.java` |
| `cf_protocol_version=v2` in old demo | `demo/.../MainActivity.java` |

Verification: `./gradlew :centrifuge:jar` (wrapper 7.5.1, JDK 17) built the
tag jar. Java example compiled with javac 17 (`-Xlint:all`, no warnings)
against that jar + okhttp 4.12.0, okio 3.6.0, kotlin-stdlib 1.9.10,
protobuf-javalite 3.25.5, org.json, and run against Centrifugo v6.10.4
(connected, received publication, `close(5000)` -> disconnected "client
closed"). Kotlin snippet compiled with Kotlin JVM plugin 1.9.25 via Gradle
(not run). Android-specific calls (`runOnUiThread`, Handler) not compiled.

## Review fixes 2026-12-01

| Fact | Source |
|---|---|
| Listener exception during server data → `handleDispatchError` → disconnect code 2 | centrifuge-java 0.8.1 Client.java L240-260 |
| Java example compiled (javac) and Kotlin snippet compiled (kotlinc 1.9.25, JDK 17) against 0.8.1 built from tag sources | local build at the tag (scratch project, not kept) |
