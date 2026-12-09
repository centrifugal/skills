# Sources: tokens-auth.md

Centrifugo source: `centrifugo@v6.10.4` (worktree of the tag; binary built from it, runs on ports 18000+ on 2026-12-01). centrifuge lib: `github.com/centrifugal/centrifuge@v0.40.2-0.20261130164511-7cc792c292fb` (go.mod of the tag). Docs: `centrifugal.dev/docs` at 95891eb1b. "run" = observed with the v6.10.4 binary.

Re-verified for `centrifugo@v6.10.5` (2026-12-09): `git diff v6.10.4 v6.10.5` changes only `client.rate_limit` (new), `client.allowed_origins` enforcement on HTTP-based transports, the JWKS trailing-slash fix and configdoc doc tags; the centrifuge lib pin is unchanged. Docs at `7aadd0e6c`. Rows marked v6.10.5 were added then; the rest hold unchanged.

| Fact | Source |
|---|---|
| Order token → connect proxy → anonymous/insecure; token skips proxy | internal/client/handler.go `OnClientConnecting`; run (token connect produced no proxy request) |
| user_id_http_header sets credentials from header | internal/middleware/user_header_auth.go; docs/server/configuration.md `client.user_id_http_header` |
| No credentials → 3501 (`client credentials not found`) | centrifuge client.go; run (close 3501) |
| disallow_anonymous_connection_tokens → 3507 | handler.go (`DisconnectPermissionDenied`); centrifuge disconnect.go 3507; run |
| Algorithms per key option | jwtverify/token_verifier_jwt.go `newAlgorithms`, `algorithms.verify`; docs/server/authentication.md |
| Keys are PEM text (PKIX or certificate), not path | internal/jwtutils/jwt.go `ParseRSAPublicKeyFromPEM`; run (path → fatal `key must be PEM encoded`; inline PEM accepted) |
| JWKS disables static keys | token_verifier_jwt.go `NewTokenVerifierJWT` (if JWKSPublicEndpoint ... else algorithms); docs authentication.md "JSON Web Key support" |
| JWKS cache 5 min, refetch ≤ every 5 s, missing key → expired, unavailable → temporary, 1 MB | docs authentication.md "JSON Web Key support"; token_verifier_jwt.go `signatureError` |
| HMAC rotation options | configdoc; token_verifier_jwt.go `verifySignature`; docs authentication.md "HMAC key rotation" |
| Separate subscription token config | handler.go (subTokenVerifier); docs/server/channel_token_auth.md; configdoc `client.subscription_token.*`; example starts (run) |
| audience array match, issuer equality, regex vars, cannot combine | token_verifier_jwt.go `extractTokenVars`, `validateClaims`, `Validate`; run (aud array token valid; audience+audience_regex fatal) |
| JWKS template must be alternation; `[a-z]+` rejected | docs authentication.md "Dynamic JWKs endpoint"; run (fatal `issuer_regex contains character class syntax...`; example with `app|admin` starts) |
| user_id_claim regexp | validate.go `customClaimRe` |
| Connection claims list | token_verifier_jwt.go `ConnectTokenClaims`, `VerifyConnectToken` |
| numeric sub invalid | run (`json: cannot unmarshal number into Go struct field RegisteredClaims.sub of type string`) |
| nbf checked | token_verifier_jwt.go `IsValidNotBefore` |
| channel claim forbidden in connection token | token_verifier_jwt.go; run (close 3500) |
| expire_at semantics (0 = never) | token_verifier_jwt.go expireAt logic; docs authentication.md `expire_at` |
| Subscription claims incl. `client` | token_verifier_jwt.go `SubscribeTokenClaims`, `VerifySubscribeToken`; handler.go OnSubscribe (client mismatch → 3500) |
| Sub token mismatch → 3500, expired → 109, bad → 103 | handler.go OnSubscribe; run |
| Connect reply `expires`/`ttl` | run (`"expires":true,"ttl":100`) |
| Refresh with other user → 3500 | handler.go OnRefresh; run |
| Expired token on connect → 109 | handler.go; run |
| Grace `expired_close_delay`/`expired_sub_close_delay` 25s; codes 3005/3006 | configdoc; centrifuge disconnect.go |
| `getToken` name in centrifuge-js | centrifuge-js@5.8.0:src/types.ts |
| Python/Node/Go snippets | run: tokens minted by each verified with `checktoken`/`checksubtoken` (PyJWT 2.13.0, jsonwebtoken 9.0.3, golang-jwt/jwt/v5 v5.4.0); Go snippet compiled |
| RS256 with jsonwebtoken + rsa_public_key | run (Node crypto key pair, `checktoken` valid) |
| Log messages `invalid connection token` etc. | handler.go log calls |

## Review fixes 2026-12-01

| Fact | Source |
|---|---|
| `client.token.ed25519_public_key` since v6.10.2 | centrifugo commit 1816bdd04 (#1288), first in tag v6.10.2; v6.10.1 types.go has no ed25519 |
| Server SDK token helper and endpoint names | gocent v4.0.0 token/handlers.go L39, L59; pycent cent/endpoints.py; jscent src/endpoints.ts; phpcent src/Token/Token.php L29, L79; rubycent lib/cent/endpoints.rb L68, L93; rustcent crates/cent/src/endpoints.rs L154, L188; csharpcent Handlers/EndpointHandlers.cs L47, L66 |
