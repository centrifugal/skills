# Sources: server-php.md

All phpcent paths at `centrifugal/phpcent@v7.0.0` (working tree verified equal to the tag).
Run checks in a scratch project (composer path repo, PHP 8.5, Centrifugo v6.10.4 built from tag) — every php block linted; complete example, retry loop, partial broadcast, batch, Command, fake PSR-18 client and ConnectHandler (behind real Centrifugo connect proxy via uni_http_stream) run.

| Fact | Source |
|---|---|
| Package `centrifugal/phpcent`, PHP >=8.3, ext suggestions (curl, openssl, sodium) | composer.json `name`, `require`, `suggest` |
| Centrifugo v6 support; namespace change from `phpcent` | README.md version table; MIGRATING.md |
| `Client` ctor args `apiEndpoint, apiKey, apiEndpointFunc, bearerTokenFunc, httpClient, httpFactory, curlOptions, requestTimeout, headers, onRequest` | src/Client.php `__construct` |
| requestTimeout default 10 s, zero refused; per-call `timeout:`; Guzzle/Symfony get the deadline, other PSR-18 clients use their own timeouts | README.md "Timeouts", "HTTP transport"; src/Internal/Limits.php `REQUEST_TIMEOUT` |
| `publish(channel, data, ..., idempotencyKey, ..., timeout)` | generated/ClientMethods.php `publish` |
| `Retry::retryable`, `Retry::exponentialBackoff(base, limit)` returns Closure(int): float seconds | src/Retry.php |
| Idempotency: same key → same result, no second publication (verified: two publishes offset 1/1, one history item); 5 min; NATS ignores | README.md "Retries"; run idem.php |
| `data: null` throws InvalidRequestException with RawJson('null') hint | run misc.php; src/Internal/Validate.php |
| Payloads as stdClass, `Payload::toArray`, `RawJson`, `new \stdClass()` for `{}` | README.md "Payloads"; src/Payload.php; src/RawJson.php |
| `broadcast` throws `BroadcastFailedChannelsException` with `failed`, `total`, `result`, `retryableChannels()` | src/Exception/BroadcastFailedChannelsException.php |
| `BroadcastResult` props `channels, idempotencyKey, attempts, replied, failed` | src/BroadcastResult.php |
| `ChannelResult` props `channel, result, error, attempts` | src/ChannelResult.php |
| `broadcastWithRetry(..., maxAttempts, attemptTimeout, onAttemptError, timeout)`; throws same partial exception (verified); makes key when none; usleep | generated/ClientMethods.php `broadcastWithRetry`; README.md "Broadcast and batch"; run idem.php |
| `history(channel, limit=0, since, reverse)`; limit 0 → no publications (verified) | generated/ClientMethods.php `history`; run idem.php |
| `historyAll` yields `HistoryItem` (`publication`, `epoch`, `position()`) | src/HistoryItem.php; README.md "Pages and stream positions" |
| `PresenceResult::$presence` of `ClientInfo(user, client, connInfo, chanInfo)`; `PresenceStatsResult(numClients, numUsers)` | generated/PresenceResult.php, ClientInfo.php, PresenceStatsResult.php |
| History/presence on a namespace without them → NotAvailableException 108 | run na2.php against Centrifugo v6.10.4 |
| `newBatch(parallel)`, `Batch::send`, `Pending::result()`, `Pending::resolved`, `FailedCommand(index, method, error)`, `BatchFailedCommandsException` | src/Client.php `newBatch`; src/Batch.php; src/Pending.php; run misc.php |
| `Command::publish`, `$cmd->method`, `$cmd->payload` (string), `toJson()`, json_encode gives object payload | src/Command.php; generated/CommandMethods.php; run misc.php |
| `Token::connection/subscription/api/jwks`, `Key::hmac/rsa/ecdsa/ed25519/fromPem`, `withKeyId` | src/Token/Token.php; src/Token/Key.php |
| `ConnectionClaims(expiresAt, user, ...)`, `SubscriptionClaims(channel, expiresAt, user, ...)`, `Expiry::Never` | src/Token/ConnectionClaims.php; SubscriptionClaims.php; Expiry.php |
| Tokens verified by `centrifugo checktoken` / `checksubtoken` | run example.php |
| `Endpoints\ConnectionToken(fn(HttpRequest): string)`, `SubscriptionToken(fn(HttpRequest, string): string)`, `ForbiddenException` → 403, `Endpoints\Jwks` | src/Endpoints/*.php; README.md "Tokens" |
| Proxy handler classes; ctor `(callable $func, ?callable $onError, int $maxBody)`; onError `(HttpRequest, Throwable)` | src/Proxy/*.php; src/Proxy/ProxyHandler.php; src/Http/Handler.php |
| `handle`, `handlePsr`, `psr15`, `serve` | src/Http/Handler.php |
| `ProxyError(code, message, temporary)` 400–1999; `Disconnect(code, reason)` 4000–4999, 4500+ no reconnect, reason ≤32 bytes | src/Proxy/ProxyError.php; src/Proxy/Disconnect.php; README.md "Proxy"; gocent@v4.0.0:spec.md §14 |
| Other answers → 500 + onError | src/Proxy/ProxyHandler.php `handle` |
| `ConnectResult(user, expireAt, info, data, ...)` | generated/Proxy/ConnectResult.php |
| Exception classes and code→subclass map | src/Exception/ApiException.php `BY_CODE`; src/Exception/*.php |
| `ApiException::$serverMessage`, `$temporary`, `fromCode` | src/Exception/ApiException.php |
| HttpException `$statusCode, $body, $headers`; 401 → UnauthorizedException (verified) | README.md "Errors"; run misc.php |
| Fake PSR-18 client testing, reply shapes | README.md "Testing your code"; run misc.php |
| 404 for PRO-only method on OSS | gocent@v4.0.0:spec.md §4.1; centrifugal.dev static/llms.txt |

## Review fixes 2026-12-01

| Fact | Source |
|---|---|
| `RawJson`, `ChannelResult`, `BroadcastResult`, `Pending` in `Centrifugal\Phpcent`; `Endpoints\ConnectionToken` | phpcent v7.0.0 src/*.php; class_exists checks against vendor 7.0.0 |
| Snippets `php -l` clean | local build at the tag (scratch project, not kept) |
