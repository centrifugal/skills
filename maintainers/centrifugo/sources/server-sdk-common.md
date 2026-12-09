# Sources: server-sdk-common.md

Spec = gocent@v4.0.0:spec.md (server SDK spec 0.4). Per-language names are
verified in the per-SDK sources files (server-go.md ... server-csharp.md);
the rows below add what was checked for this file only.

Re-verified for `centrifugo@v6.10.5` (2026-12-09): `git diff v6.10.4 v6.10.5` changes only `client.rate_limit` (new), `client.allowed_origins` enforcement on HTTP-based transports, the JWKS trailing-slash fix and configdoc doc tags; the centrifuge lib pin is unchanged. Docs at `7aadd0e6c`. Rows marked v6.10.5 were added then; the rest hold unchanged.

| Fact | Source |
|---|---|
| Package names, install lines | docs/server/server_sdks.md "Official SDKs"; pycent@v6.0.0:pyproject.toml `name = "cent"`; jscent@1.0.0:package.json `"name": "jscent"` (npm 1.0.0); phpcent@v7.0.0:composer.json `centrifugal/phpcent`; rubycent@v5.0.0:cent.gemspec `spec.name = "cent"`; rustcent@v0.2.1:crates/cent/Cargo.toml `name = "cent"`; csharpcent@v0.3.0:src/Centrifugal.Cent/Centrifugal.Cent.csproj `PackageId` |
| Requirements Go 1.27, Python 3.11, Node 22, PHP 8.3, Ruby 3.4, Rust 1.85, .NET 8 | gocent go.mod `go 1.27.0`; pyproject `requires-python >=3.11`; package.json engines `node >=22`; composer.json `php >=8.3`; gemspec `required_ruby_version >= 3.4`; rustcent Cargo.toml `rust-version = "1.85"`; csproj `TargetFrameworks net8.0;net10.0` |
| Map/shared poll methods need v6.8.0 | docs/server/server_sdks.md |
| PRO method on OSS: 404 alone, 104 in a batch | spec 4.1 |
| One shared client, concurrency-safe, fork and event-loop rules | spec 3.1 |
| `api_endpoint` base URL, method-name suffix refused | spec 3.1; observed: every SDK raised InvalidConfig for `/api/publish` |
| `X-API-Key`, `bearer_token_func` exclusive with `api_key` | spec 3.1 |
| `request_timeout` 10 s, cannot be disabled, per-call replaces, ambient deadline only shortens, Go has no per-call timeout | spec 3.1, 3.2, 17 |
| `close` semantics | spec 3.6 |
| Blocking + async in Python and Rust | pycent `cent.Client`/`cent.AsyncClient`; rustcent `cent::blocking::Client` (feature `blocking`) |
| auto batch option names | gocent client.go `AutoBatch struct{MaxInFlight}`; pycent cent/_autobatch.py `AutoBatch`; jscent src/client.ts `interface AutoBatch {maxInFlight, maxBatchSize}`; rubycent README `Cent::AutoBatch.new(max_in_flight:)`; rustcent src/client.rs `Config::auto_batch`; csharpcent CentClientOptions.cs `AutoBatch` / `AutoBatchOptions`; phpcent: none |
| `rpc` API method not provided | spec 1 |
| Required fields checked, `data` or `b64data` required | spec 3.3, 3.5 |
| Payload rules (native/raw JSON, string is JSON string, b64, null via raw type, 2^53) | spec 3.4 |
| Stream position on results | spec 3.8 |
| Error kinds | spec 4.1 |
| Error codes 100..113, temporary for 100 and 111 | centrifugo@v6.10.4:internal/apiproto/errors.go |
| `retryable` rules | spec 4.4 |
| Backoff semantics | spec 6 |
| Idempotency: per channel, 5 minutes, NATS ignores | docs/server/server_api.md PublishRequest `idempotency_key`; centrifuge (v6.10.4's go.mod version) broker.go `IdempotentResultTTL` "By default ... 5 minutes"; spec 5 |
| Broadcast/batch partial failure semantics | spec 7.1, 7.2 |
| `broadcast_with_retry` defaults (2 attempts, 100 ms..5 s, generated key) | spec 7.3, 17; observed: generated keys `gocent-`, `pycent-`, `jscent-`, `csharpcent-` |
| Paged iterators, limit >= 1, no reverse, 112 | spec 3.8 |
| Commands: whole-command JSON with object payload; string payload with method apart is dropped; partitions | spec 9; `payload` attribute is JSON text in pycent, jscent, phpcent, rubycent (checked by running `cmd.payload`) |
| Token algorithms, Centrifugo key options, Ed25519 v6.10.2+ | spec 11.1 |
| Expiry explicit, `expire_at`, `sub`, `channels`/`subs`, `meta` | spec 11.2 |
| JWKS rules and rotation | spec 11.3 |
| Token endpoints, 403 Forbidden vs 500 | spec 12 |
| API tokens PRO only | spec 11.4; docs/server/server_sdks.md |
| Proxy handler code ranges, reason 32 bytes, 500 on other errors | spec 14 |
| `http.static_headers`, header forwarding only when listed in `http_headers` / `emulated_headers` | centrifugo@v6.10.4:internal/configtypes/types.go `ProxyCommonHTTP.StaticHeaders`; internal/proxy/http.go `requestHeaders` |
| 108 for presence/history on a namespace without them | ran: centrifugo v6.10.4, `presence`/`history`/`presence_stats` on a namespace with no options returned `{"code":108}` |
| `history` without `limit` returns position only | docs/server/server_api.md HistoryRequest `limit`; observed with pycent and phpcent |
| `checktoken` vs `checksubtoken` | centrifugo@v6.10.4:internal/cli/checksubtoken.go; observed: checktoken refuses a subscription token |
| Fake transport reply shapes | spec 15.3 |

## Review fixes 2026-12-01

| Fact | Source |
|---|---|
| Stream position: property in JS (`position`), C# (`Position`), Ruby (`position`, endless def); method in Go `Position()`, Python/PHP/Rust `position()` | jscent 1.0.0 client.ts L511 (`const { position } = …`); csharpcent v0.3.0 Pages.cs L15; rubycent v5.0.0 pages.rb L8; gocent v4.0.0 pages.go L10; pycent v6.0.0 _api.py L322; phpcent v7.0.0 generated/PublishResult.php L31; rustcent v0.2.1 pages.rs L30 |
| Error message field: Go `Message`, Python `message`, Rust `ApiError.message`, JS/PHP `serverMessage`, Ruby `server_message`, C# `ApiMessage` | gocent errors.go L30; pycent _errors.py; rustcent error.rs L115; jscent errors.ts L41; phpcent ApiException.php L49; rubycent errors.rb L31; csharpcent Exceptions.cs L56 |
| Proxy fn argument order: (http, req) Go/Python/Rust; (req, http) JS/PHP/Ruby/C# | server-<lang>.md proxy sections (verified earlier) |
| Disconnect reason ≤ 32 bytes (documented limit, kept on purpose; see DECISIONS.md D9; not enforced by SDKs) | see codes.md sources; SDK READMEs/doc comments say 32 |
| `checksubtoken` CLI | centrifugo v6.10.4 internal/cli/checksubtoken.go |
