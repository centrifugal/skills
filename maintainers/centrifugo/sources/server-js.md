# Sources: server-js.md

All jscent facts read at tag `1.0.0` (working tree verified equal to the tag;
npm `jscent@1.0.0` tarball `src/` identical to the tag's `src/`).

| Fact | Source |
|---|---|
| npm name `jscent`, ES module, entry points `.`, `./token`, `./endpoints`, `./proxy`, `./sharedpoll`; `engines.node >=22` | jscent@1.0.0:package.json (`name`, `type`, `exports`, `engines`); npm registry `jscent` 1.0.0 |
| Runtimes Node 22 / Deno 2 / Bun 1.2, no dependencies, Centrifugo v6 | jscent@1.0.0:README.md (table); centrifugal.dev docs/server/server_sdks.md |
| `Client` options `apiEndpoint`, `getApiEndpoint`, `apiKey`, `getBearerToken`, `fetch`, `requestTimeout`, `headers`, `onRequest`, `autoBatch`, `bigIntegers` | jscent@1.0.0:src/client.ts `ClientOptions` |
| `requestTimeout` default 10 s; per call `{ timeout, signal }` | README.md "Timeouts"; src/request.ts `CallOptions` |
| Unknown/snake_case field rejects with "did you mean" | src/validate.ts; run: `skip_history is not a field: did you mean skipHistory?` |
| `apiEndpoint` ending in method name refused (`InvalidConfigError`) | run against Centrifugo 6.10.4 build |
| `close({ timeout })`, `ClosedError` after close | src/client.ts `close`; run |
| `exponentialBackoff(base, limit)`, `wait(ms, signal)`, `retryable(err)` | src/retry.ts; src/errors.ts `retryable` |
| Idempotency key semantics (per channel, 5 min, NATS ignores) | README.md "Retries"; gocent@v4.0.0:spec.md §5 |
| `rawJSON`, null = JSON null, string = JSON string, NaN/Map/bytes refused, `b64data` | README.md "Payloads"; src/payload.ts; run (`data: null` published) |
| `BroadcastFailedChannelsError` `failed`, `total`, `result`, `retryableChannels()`; not instanceof parts | src/errors.ts L276-320; run (`nope:x` → code 102, `instanceof UnknownChannelError` false) |
| `BroadcastResult` `channels`, `idempotencyKey`, `attempts`, `replied`, getter `failed`; `ChannelResult` `channel/result/error/attempts` | src/broadcast.ts |
| `broadcastWithRetry(req, { maxAttempts, attemptTimeout, onAttemptError, timeout, signal })`, default 2 attempts, key `jscent-...`, rejects via `result().check()`, whole failure sets `err.idempotencyKey` | src/client.ts `broadcastWithRetry` L406-497; src/broadcast.ts `check`; README; run |
| `presence` → `presence: Record<string, ClientInfo>`; `ClientInfo` `user, client, connInfo, chanInfo`; `presenceStats` → `numClients, numUsers` | src/generated/api.ts `PresenceResult`, `ClientInfo`, `PresenceStatsResult` |
| `history` result `publications, epoch, offset, position`; `historyAll` items with `position`; limit ≥1, no `reverse`; code 112 `UnrecoverablePositionError` | src/generated/api.ts `HistoryResult`; src/client.ts `historyAll`, `HistoryItem`; README "Pages and positions"; run |
| `newBatch({ parallel })`, `batch.send()`, `Pending.result()`, `BatchFailedCommandsError`, `BatchSentError` | src/client.ts `newBatch`; src/batch.ts; README "Broadcast and batch" |
| `command.publish(...)` → `{ method, payload }`, `payload` JSON text, `JSON.stringify(cmd)` gives payload as object | src/generated/api.ts `command`; src/command.ts; README "Commands"; run (`typeof cmd.payload` = string) |
| `Key.hmac`, `Key.fromPem`, `Key.fromJwk`, `Key.ed25519`, `withKeyId`; `connection`, `subscription` async; `expiresAt` Date or `NEVER` | src/token.ts; run (token connected centrifuge-js 5.8.0 to Centrifugo 6.10.4) |
| `ConnectionToken`, `SubscriptionToken(issue(http, channel))`, `ForbiddenError` → 403, `JWKS` | src/endpoints.ts |
| `HttpRequest.headers` is a `Headers` (use `.get`) | src/http.ts `HttpRequest`; tsc |
| Proxy handler classes and `NotifyCacheEmpty`/`NotifyChannelState` PRO | src/proxy/index.ts L266-387; spec §14 table |
| `ProxyError(code, message, temporary)`, `Disconnect(code, reason)`, ranges 400..1999 / 4000..4999, reason ≤32 bytes, `.node` / `.fetch` adapters, mount before `express.json()` | src/proxy/index.ts; README "HTTP handlers", "Proxy"; run (connect proxy called by Centrifugo; RPC via Express) |
| Error classes and codes 100/102/104/107/108/111/112/113; `ApiError` `code, serverMessage, temporary`; `HTTPError` `status, body, headers`; `UnauthorizedError` on 401 | src/errors.ts; README "Errors"; run (wrong key → UnauthorizedError) |
| Fake fetch testing, reply shapes, `ApiError.fromCode`, `BroadcastResult` ctor | README "Testing your code"; run (snippets.mts) |

Verification run (2026-12-01): Centrifugo built from centrifugo@v6.10.4,
jscent@1.0.0 from npm, centrifuge@5.8.0, Node 25.2.1, tsc 5.9.3 strict.
Scratch programs (example, proxy, snippets, RPC run) were not kept.

## Review fixes 2026-12-01

| Fact | Source |
|---|---|
| `Key.fromJwk`, `Key.ed25519` (and `fromPem`) are async | jscent 1.0.0 src/token.ts L93, L133, L168 |
| Endpoints GET/POST, channel body or query; `.node` adapter passes the Express request as `http.raw` | src/endpoints.ts L79-155; src/http.ts L201-210 |
| Express snippet type-checked and run (express 5.3.0): 403 without user, 200 with, 403 other channel | local build at the tag (scratch project, not kept) |
