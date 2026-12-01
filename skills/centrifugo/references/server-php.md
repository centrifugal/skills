# PHP server SDK: phpcent

Contents: Install and client · Publish and retry · Broadcast · History,
presence, commands · Tokens · Proxy handlers · Errors · Complete
example · Look up the rest offline · Traps

## Install and client

```
composer require centrifugal/phpcent:^7.0
```

PHP 8.3+. ext-curl is the default transport; ext-openssl (RSA, ECDSA tokens)
and ext-sodium (Ed25519) are optional. Namespace: `Centrifugal\Phpcent`.

<!-- example: server-php-client lang=php sdk=phpcent -->
```php
use Centrifugal\Phpcent\Client;

$client = new Client('http://localhost:8000/api', apiKey: (string) getenv('CENTRIFUGO_API_KEY'), requestTimeout: 5.0);
```

- Create the client once and reuse it.
- `requestTimeout` is in seconds (default 10, 0 refused); every method also
  takes `timeout:` for that call.
- A PSR-18 client: `httpClient: new \GuzzleHttp\Client(), httpFactory: new \GuzzleHttp\Psr7\HttpFactory()`.
- Methods take the request fields as **named arguments** and return typed
  results: `$res->offset`.

## Publish and retry

An error does not prove that nothing was published. Retry only with the same
`idempotencyKey`:

<!-- example: server-php-retry lang=php sdk=phpcent -->
```php
use Centrifugal\Phpcent\Retry;
use Centrifugal\Phpcent\Exception\CentException;

$backoff = Retry::exponentialBackoff(0.2, 5.0);      // seconds: base, cap
for ($attempt = 1; ; $attempt++) {
    try {
        $pub = $client->publish(channel: 'orders:42', data: ['status' => 'paid'], idempotencyKey: 'order-42-paid');
        break;
    } catch (CentException $e) {
        if (!Retry::retryable($e) || $attempt === 3) {
            throw $e;
        }
    }
    usleep((int) ($backoff($attempt) * 1e6));
}
```

Payload values:

| You want | Pass |
|---|---|
| A JSON object or array | A PHP array or `stdClass` |
| An empty object | `new \stdClass()` (`[]` is sent as a JSON array) |
| JSON text you already have | `new RawJson($json)` (`use Centrifugal\Phpcent\RawJson;`) |
| JSON `null` | `new RawJson('null')` (`data: null` throws `InvalidRequestException`) |

Replies give payloads as `stdClass`. `Payload::toArray($v)` converts them to
arrays.

## Broadcast

If any channel fails, `broadcast` throws `BroadcastFailedChannelsException`.
The other channels still got the publication:

<!-- example: server-php-broadcast lang=php sdk=phpcent -->
```php
use Centrifugal\Phpcent\Exception\BroadcastFailedChannelsException;

try {
    $client->broadcast(channels: ['news:1', 'news:2'], data: ['text' => 'hi'], idempotencyKey: 'msg-7');
} catch (BroadcastFailedChannelsException $e) {
    foreach ($e->failed as $f) {                 // ChannelResult: channel, result, error, attempts
        error_log("{$f->channel}: {$f->error->getMessage()}");
    }
    $retry = $e->retryableChannels();            // [] when only unknown channels failed
}
```

- `$e->result` is the full `BroadcastResult`. Any other exception means the
  whole broadcast failed.
- `broadcastWithRetry(channels:, data:, maxAttempts:, attemptTimeout:, timeout:)`
  resends only to channels that can still succeed, with one key (generated
  when none, in `$res->idempotencyKey`), and throws the same exception if
  channels still fail. It sleeps between attempts: pass a short `timeout:`
  inside a web request.

## History, presence, commands

```php
$h = $client->history(channel: 'news', limit: 10);   // default limit 0 returns no publications
foreach ($client->historyAll(channel: 'news', limit: 100) as $item) {
    echo json_encode($item->publication->data), "\n"; // your code
    $last = $item->position();                       // StreamPosition: pass as since: to resume
}
$who = $client->presence(channel: 'news')->presence; // ClientInfo: user, client, connInfo, chanInfo
$n = $client->presenceStats(channel: 'news')->numClients;
```

- Not enabled on the namespace → `NotAvailableException` (108).
- For an outbox, `Command::publish(...)` validates the request and returns
  `$cmd->method` and `$cmd->payload` (JSON text). Write them to the `method`
  and `payload` (jsonb) columns. For Kafka, use `$cmd->toJson()`.

## Tokens

<!-- example: server-php-tokens lang=php sdk=phpcent -->
```php
use Centrifugal\Phpcent\Token\{ConnectionClaims, Expiry, Key, SubscriptionClaims, Token};

$key = Key::hmac($secret);                           // client.token.hmac_secret_key
$conn = Token::connection($key, new ConnectionClaims(expiresAt: new DateTimeImmutable('+1 hour'), user: '42'));
$sub  = Token::subscription($key, new SubscriptionClaims(channel: 'private:42', expiresAt: new DateTimeImmutable('+1 hour'), user: '42'));
```

- `expiresAt` is required; `Expiry::Never` for a token that never expires.
- Other keys: `Key::fromPem()`, `Key::rsa()`, `Key::ecdsa()`, `Key::ed25519()`;
  `->withKeyId(kid)` for JWKS.
- The client SDK's `getToken` endpoints (`use Centrifugal\Phpcent\Endpoints;`):
  `Endpoints\ConnectionToken(fn (HttpRequest $h): string => ...)`,
  `Endpoints\SubscriptionToken(fn (HttpRequest $h, string $channel): string => ...)`.
  Throw `Endpoints\ForbiddenException` to answer 403 (the client SDK stops asking).

## Proxy handlers

One handler per proxy type in `Proxy` (`ConnectHandler`, `SubscribeHandler`,
`PublishHandler`, `RpcHandler`, `RefreshHandler`, ...). Each takes
`function (XRequest $req, HttpRequest $http): XResult`:

<!-- example: server-php-proxy lang=php sdk=phpcent -->
```php
use Centrifugal\Phpcent\Http\HttpRequest;
use Centrifugal\Phpcent\Proxy\{ConnectHandler, ConnectRequest, ConnectResult, Disconnect};

$connect = new ConnectHandler(function (ConnectRequest $req, HttpRequest $http): ConnectResult {
    $user = $http->header('x-user') ?? throw new Disconnect(4501, 'unauthorized');
    return new ConnectResult(user: $user, data: ['welcome' => true]);
}, onError: fn (HttpRequest $http, \Throwable $e) => error_log((string) $e));

$connect->serve();   // or ->handle($method, $headers, $body), ->psr15($factory), ->handlePsr($req, $factory)
```

Reject with `ProxyError(code, message)`, close the connection with
`Disconnect(code, reason)`. Any other exception answers 500 and goes to
`onError`.

## Errors

All exceptions are in `Centrifugal\Phpcent\Exception` and implement
`CentException`.

- `ApiException` (`getCode()`, `$serverMessage`, `$temporary`), a subclass per
  code: `UnknownChannelException` 102, `NotFoundException` 104,
  `BadRequestException` 107, `NotAvailableException` 108,
  `TooManyRequestsException` 111, `UnrecoverablePositionException` 112, ...
- `HttpException` (`$statusCode`, `$body`); a 401 throws `UnauthorizedException`.
- `TimeoutException`, `NetworkException`, `DecodeException` (wrong endpoint),
  `InvalidRequestException` (not sent), `ClosedException`.

## Complete example

<!-- example: server-php lang=php sdk=phpcent -->
```php
<?php
declare(strict_types=1);
require __DIR__ . '/vendor/autoload.php';

use Centrifugal\Phpcent\Client;
use Centrifugal\Phpcent\Exception\BroadcastFailedChannelsException;
use Centrifugal\Phpcent\Token\{ConnectionClaims, Key, Token};

$client = new Client('http://localhost:8000/api', apiKey: (string) getenv('CENTRIFUGO_API_KEY'));

$pub = $client->publish(channel: 'news:42', data: ['text' => 'paid'], idempotencyKey: 'order-42-paid');
echo "offset {$pub->offset}\n";

try {
    $client->broadcast(channels: ['news:1', 'news:2'], data: ['text' => 'hi'], idempotencyKey: 'msg-7');
} catch (BroadcastFailedChannelsException $e) {
    foreach ($e->failed as $f) {
        echo "failed {$f->channel}: code {$f->error->getCode()}\n";
    }
}

foreach ($client->history(channel: 'news:42', limit: 10)->publications as $p) {
    echo "{$p->offset}: {$p->data->text}\n";
}

$key = Key::hmac((string) getenv('CENTRIFUGO_HMAC_SECRET'));
echo Token::connection($key, new ConnectionClaims(expiresAt: new DateTimeImmutable('+1 hour'), user: '42')), "\n";
```

## Look up the rest offline

Every method with its named arguments: `vendor/centrifugal/phpcent/generated/ClientMethods.php`
(request and result types also in `generated/`); proxy types in `src/Proxy/`,
exceptions in `src/Exception/`, tokens in `src/Token/`.
In tests, pass a fake PSR-18 client as `httpClient:` answering Centrifugo's reply shapes.

## Traps

- Wrong: `new \phpcent\Client`, `setApiKey()`, `$res['result']` → Right:
  `new Centrifugal\Phpcent\Client(..., apiKey: ...)`, typed results.
- Wrong: `publish('news', $data)` → Right: `publish(channel: 'news', data: $data)`;
  argument order is not part of the API.
- Wrong: ignoring the outcome of `broadcast` → Right: catch
  `BroadcastFailedChannelsException`; some channels did get it.
- Wrong: `broadcast` inside the generic retry loop (`Retry::retryable($e)` is
  true for a partial failure) → Right: `broadcastWithRetry`, or only
  `$e->retryableChannels()` with the same key.
- Wrong: `history(channel: 'news')` → Right: `history(channel: 'news', limit: 10)`.
- Wrong: `catch (UnknownChannelException)` around `broadcast` → Right: it
  never matches; read `$e->failed`.
- Wrong: `data: []` for `{}`, `data: null` for JSON null → Right:
  `new \stdClass()`; `new RawJson('null')`.
- Wrong: `new ConnectionClaims(user: '42')` → Right: add `expiresAt:`, or `Expiry::Never`.
- Wrong: a proxy handler returning `null` or throwing `\Exception` to reject
  → Right: throw `ProxyError` or `Disconnect`.
- Wrong: `requestTimeout: 0` to disable the timeout → Right: it is refused;
  set a large value.
