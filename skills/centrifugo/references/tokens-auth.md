# Authentication and tokens

Contents
- Ways to authenticate a connection
- Verification keys and algorithms
- Audience, issuer, JWKS
- Connection JWT claims
- Subscription JWT claims
- Expiration and refresh
- Minting tokens (server SDKs; without a server SDK)
- Errors
- Traps

## Ways to authenticate a connection

Evaluated per connection in this order:

| Method | Config | Result |
|---|---|---|
| Connection JWT sent by the client SDK | `client.token.*` keys | User = `sub` (or `client.token.user_id_claim`). If a token is sent, the connect proxy is not called. |
| Connect proxy (no token sent) | `client.proxy.connect.enabled` + `endpoint` | Backend returns `{"result": {"user": "42"}}`; Centrifugo calls it on every connect attempt. |
| Header from a trusted auth gateway | `client.user_id_http_header: "X-User-Id"` | User ID taken from that request header; no expiration, no `info`. The gateway must strip the header from client requests. |
| Anonymous | `client.allow_anonymous_connect_without_token: true` | User `""`; channel access needs `allow_*_for_anonymous`. |
| Development only | `client.insecure: true` | Anyone connects; all channel operations allowed. |

Nothing matched → the connection is closed with `3501 bad request` (`client credentials not found`). A token with empty `sub` is an anonymous connection unless `client.disallow_anonymous_connection_tokens: true` (then disconnect `3507 permission denied`).

## Verification keys and algorithms

| Option (under `client.token`) | Algorithms |
|---|---|
| `hmac_secret_key` | HS256, HS384, HS512 |
| `rsa_public_key` | RS256, RS384, RS512 |
| `ecdsa_public_key` | ES256, ES384, ES512 |
| `ed25519_public_key` (since v6.10.2) | EdDSA (Ed25519) |
| `jwks_public_endpoint` | Keys by `kid` from a JWKS URL; `kty` `RSA`, `EC`, `OKP` |

- Public keys are PEM text (`-----BEGIN PUBLIC KEY-----\n...`), not file paths. A wrong value stops the server at start (`error parsing RSA public key: key must be PEM encoded`); `checkconfig` does not catch it.
- Several static keys may be set together; each algorithm uses its key. When `jwks_public_endpoint` is set, the static keys are not used at all.
- JWKS: a token whose key is not at the endpoint is treated as expired (SDK fetches a new token); an unreachable endpoint gives a temporary error.
- HMAC rotation: `hmac_previous_secret_key` + optional `hmac_previous_secret_key_valid_until` (Unix seconds) accept old-key tokens during the switch.
- Subscription tokens use the same options unless `client.subscription_token.enabled: true`; then only `client.subscription_token.*` (same option names) is used for them:

```json
{
  "client": {
    "token": { "jwks_public_endpoint": "https://idp.example.com/realms/app/protocol/openid-connect/certs",
               "audience": "centrifugo" },
    "subscription_token": { "enabled": true, "hmac_secret_key": "<separate long secret>" }
  }
}
```

## Audience, issuer, JWKS

| Option | Effect |
|---|---|
| `client.token.audience` | `aud` must contain this value (string or array claim). Recommended with external IdPs. |
| `client.token.issuer` | `iss` must equal this value. |
| `client.token.user_id_claim` | Read user ID from another top-level claim (must match `^[a-zA-Z_]+$`). |

Multi-tenant IdPs: `audience_regex` / `issuer_regex` with named groups fill `{{name}}` in `jwks_public_endpoint`; groups must be explicit alternations (`(?P<realm>app|admin)`), and they cannot be combined with `audience`/`issuer`. These options apply to subscription tokens too unless the separate subscription token config is enabled.

## Connection JWT claims

| Claim | Type | Meaning |
|---|---|---|
| `sub` | string | User ID. Must be a JSON string: `"42"`, not `42` (a number makes the token invalid). `""` = anonymous. |
| `exp` | int (Unix s) | Token validity and, by default, connection expiration. Omit → connection never expires. |
| `nbf` | int | Token not valid before (checked). |
| `iat`, `jti` | | Optional; used by PRO token revocation. |
| `aud`, `iss` | | Checked only when configured. |
| `info` | JSON | Public connection info: in presence, join/leave, client publications. |
| `b64info` | string | Binary `info` in base64. |
| `meta` | JSON object | Private connection data, sent to proxies with `include_connection_meta`. Visible to the token holder (JWT is not encrypted). |
| `channels` | string[] | Server-side subscriptions at connect. Not a permission list. |
| `subs` | object | Server-side subscriptions with options: `{"ch": {"info", "b64info", "data", "b64data", "override"}}`. When present, `channels` is ignored. |
| `expire_at` | int | Connection expiration separate from `exp`. `0` = never expire (token `exp` still checked). |

A connection token must not contain `channel` (rejected: `connection JWT can not contain channel claim`). Every channel in `channels`/`subs` must belong to a configured namespace, otherwise connect fails with `102`.

PRO: additional claims (capabilities, labels, profile) — see `pro-access-control.md`.

## Subscription JWT claims

| Claim | Type | Meaning |
|---|---|---|
| `sub` | string | Must equal the connection's user ID (`""` for anonymous). Mismatch → disconnect `3500`. |
| `channel` | string | Required. Must equal the channel being subscribed. Mismatch → disconnect `3500`. |
| `client` | string | Optional. Binds the token to one connection's client ID. |
| `exp` | int | Token validity and subscription expiration. |
| `expire_at` | int | Subscription expiration separate from `exp`; `0` = never. |
| `info` / `b64info` | | Channel-specific info shown in presence/join/leave/publications. |
| `data` / `b64data` | | Returned to the client in the subscribe reply. |
| `override` | object | `{"presence"|"join_leave"|"force_push_join_leave"|"force_recovery"|"force_positioning": {"value": bool}}` |
| `aud`, `iss`, `iat`, `jti`, `nbf` | | As for connection tokens. |

A valid subscription token alone authorizes the subscribe; namespace `allow_subscribe_*` flags and the subscribe proxy are not consulted. Channels starting with `$` can only be subscribed with a token. The namespace of `channel` must exist.

## Expiration and refresh

Connection:
1. Token with `exp` (or `expire_at`) → connect reply carries `expires: true` and `ttl` (seconds).
2. Before expiry the client SDK calls its token callback (`getToken` in `centrifuge-js`) and sends a refresh command with the new token. The new token must have the same `sub`; another user → disconnect `3500`.
3. Not refreshed in time → after `client.expired_close_delay` (`25s`) the connection is closed with `3005 connection expired` and the SDK reconnects with a fresh token.
4. Connecting with an already expired token → error `109: token expired`; SDKs call the token callback and retry.

With `client.proxy.refresh.enabled`, Centrifugo asks the backend instead and clients never refresh themselves.

Subscription: same flow per subscription (subscription-level `getToken`), grace `client.expired_sub_close_delay` (`25s`), closing code `3006 subscription expired`. With `sub_refresh_proxy_enabled` in the namespace, the backend prolongs it.

Your token endpoint must authenticate the user with your normal session (cookie, OAuth) and return a fresh token, e.g. `{"token": "<jwt>"}` to the browser.

## Minting tokens

Use the server SDK's token helper (expiry is required; HMAC key = `client.token.hmac_secret_key`, 32+ random bytes, `centrifugo genconfig` makes one). Details in the `server-<lang>.md` files.

| Language | Connection token | Subscription token |
|---|---|---|
| Go (`gocent/v4/token`) | `token.Connection(token.HMAC([]byte(secret)), token.ConnectionClaims{User: "42", ExpiresAt: exp})` | `token.Subscription(key, token.SubscriptionClaims{User: "42", Channel: ch, ExpiresAt: exp})` |
| Python (`from cent import token`) | `token.connection(token.Key.hmac(secret), token.ConnectionClaims(user="42", expires_at=exp))` | `token.subscription(key, token.SubscriptionClaims(user="42", channel=ch, expires_at=exp))` |
| JS (`jscent/token`) | `await token.connection(token.Key.hmac(secret), { user: '42', expiresAt: exp })` | `await token.subscription(key, { user: '42', channel: ch, expiresAt: exp })` |
| PHP (`Centrifugal\Phpcent\Token`) | `Token::connection(Key::hmac($secret), new ConnectionClaims(expiresAt: $exp, user: '42'))` | `Token::subscription($key, new SubscriptionClaims(channel: $ch, expiresAt: $exp, user: '42'))` |
| Ruby | `Cent::Token.connection(Cent::Token::Key.hmac(secret), user: "42", expires_at: exp)` | `Cent::Token.subscription(key, user: "42", channel: ch, expires_at: exp)` |
| Rust (`cent::token`) | `token::connection(&Key::hmac(secret)?, &ConnectionClaims::new("42", Expiry::after(d)))?` | `token::subscription(&key, &SubscriptionClaims::new("42", ch, Expiry::after(d)))?` |
| C# (`Centrifugal.Cent.Tokens`) | `Token.Connection(SigningKey.Hmac(secret), new ConnectionClaims { User = "42", Expiry = Expiry.After(span) })` | `Token.Subscription(key, new SubscriptionClaims { User = "42", Channel = ch, Expiry = Expiry.After(span) })` |

Ready token endpoints answering `{"token": "..."}` (a forbidden error answers 403 and the client SDK stops asking): Go `token.Handlers{}.Connection/.Subscription`, Python `cent.endpoints.ConnectionToken/SubscriptionToken`, JS `ConnectionToken`/`SubscriptionToken` (`jscent/endpoints`), PHP `Endpoints\ConnectionToken/SubscriptionToken`, Ruby `Cent::Endpoints::ConnectionToken/SubscriptionToken`, Rust `cent::endpoints::Handlers::new().connection_token/.subscription_token`, C# `new EndpointHandlers().ConnectionToken/.SubscriptionToken`.

### Without a server SDK

Any JWT library works; these produce tokens accepted by `centrifugo checktoken` / `checksubtoken` with the same `client.token.hmac_secret_key`.

Python:

<!-- example: tokens-pyjwt lang=py sdk=centrifugo deps=pyjwt -->
```python
# pip install pyjwt
import os
import time
import jwt

secret = os.environ["CENTRIFUGO_HMAC_SECRET"]
now = int(time.time())
connection_token = jwt.encode({"sub": "42", "exp": now + 900}, secret, algorithm="HS256")
subscription_token = jwt.encode({"sub": "42", "channel": "chat:room1", "exp": now + 900}, secret, algorithm="HS256")
```

Node.js:

<!-- example: tokens-jsonwebtoken lang=js sdk=centrifugo deps=jsonwebtoken -->
```js
// npm install jsonwebtoken
const jwt = require("jsonwebtoken");
const secret = process.env.CENTRIFUGO_HMAC_SECRET;

const connectionToken = jwt.sign({ sub: "42" }, secret, { algorithm: "HS256", expiresIn: "15m" });
const subscriptionToken = jwt.sign({ sub: "42", channel: "chat:room1" }, secret, { algorithm: "HS256", expiresIn: "15m" });
```

Go:

<!-- example: tokens-golang-jwt lang=go sdk=centrifugo deps=github.com/golang-jwt/jwt/v5 -->
```go
// go get github.com/golang-jwt/jwt/v5
package main

import (
	"fmt"
	"log"
	"os"
	"time"

	"github.com/golang-jwt/jwt/v5"
)

func sign(claims jwt.MapClaims) (string, error) {
	return jwt.NewWithClaims(jwt.SigningMethodHS256, claims).SignedString([]byte(os.Getenv("CENTRIFUGO_HMAC_SECRET")))
}

func main() {
	exp := time.Now().Add(15 * time.Minute).Unix()
	connToken, err := sign(jwt.MapClaims{"sub": "42", "exp": exp})
	if err != nil {
		log.Fatal(err)
	}
	subToken, err := sign(jwt.MapClaims{"sub": "42", "channel": "chat:room1", "exp": exp})
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(connToken, subToken)
}
```

RS256 works the same with a private key (`jwt.sign(claims, privateKeyPem, {algorithm: "RS256"})`); put the matching public key PEM into `client.token.rsa_public_key`.

## Errors

| Situation | Client sees |
|---|---|
| Connection token expired (or `nbf` in future, or JWKS key missing) | error `109 token expired` → SDK refreshes |
| Connection token bad signature / wrong `aud`/`iss` / malformed | disconnect `3500 invalid token` (terminal) |
| No token, no proxy, no anonymous mode | disconnect `3501 bad request` |
| Empty `sub` with `disallow_anonymous_connection_tokens` | disconnect `3507 permission denied` |
| Channel in `channels`/`subs` with unknown namespace | error `102 unknown channel` on connect |
| Subscription token expired | error `109` → SDK gets a new subscription token |
| Subscription token bad signature | error `103 permission denied` |
| Subscription token for another channel/user/client | disconnect `3500` |
| `$` channel without token | error `103` |

Server logs at INFO explain rejections: `invalid connection token`, `invalid subscription token`, `token channel mismatch`, `token user mismatch`.

## Traps

- Wrong: `{"sub": 42}` → Right: `{"sub": "42"}`.
- Wrong: putting `channel` into the connection token → Right: `channel` belongs only in subscription tokens.
- Wrong: treating `channels` as "channels the user may join" → Right: it subscribes the connection to them at connect.
- Wrong: subscription token `sub` different from the connection user (or set when the connection is anonymous) → Right: same user ID as the connection.
- Wrong: `"rsa_public_key": "/keys/pub.pem"` → Right: inline PEM text with `\n` newlines.
- Wrong: setting `jwks_public_endpoint` and still signing some tokens with the HMAC secret → Right: JWKS disables static keys; use `client.subscription_token` for a separate HMAC setup.
- Wrong: no `audience` check with an external IdP → Right: set `client.token.audience`.
- Wrong: expecting the connect proxy to run when the client also sends a token → Right: a token always wins; omit the token to use the proxy.
- Wrong: `user_id_http_header` behind a gateway that passes the client's header through → Right: the gateway must overwrite/strip it.
- Wrong: hand-built JWTs when a server SDK is available → Right: the SDK's token helper (claim names, expiry and key types checked).
- Wrong: tokens without `exp` in production → Right: short `exp` plus SDK token callback, so banned users lose access.
- Wrong: debugging with jwt.io only → Right: `centrifugo checktoken -c config.json <TOKEN>` uses the real config.
