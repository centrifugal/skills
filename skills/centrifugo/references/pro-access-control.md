Centrifugo PRO only. Permissions, token extensions, server API auth and abuse
protection that PRO adds on top of OSS namespace options, tokens and proxies.

Contents: Order of permission checks · Capabilities · Channel patterns · CEL
expressions · Token extensions · Server-side tags filter · Rate limits · Traps

## Order of permission checks

PRO mechanisms only grant access; none takes away what another allowed. For
publish, history and presence the first match wins:

1. publish only: publish proxy (decides alone), then subscribe stream proxy;
2. `allow_<op>_for_client`, then `allow_<op>_for_subscriber`;
3. connection capabilities (`caps`);
4. subscription capabilities (`allow`), while subscribed to that channel;
5. `client.insecure`;
6. `<op>_cel` expression, last.

For subscribe, a subscription token or a subscribe proxy decides alone; CEL
runs only when nothing else allowed it. Denied → `103 permission denied`.

OSS alternative: namespace `allow_*` options, subscription tokens, subscribe
and publish proxies.

## Capabilities

**Connection capabilities**: `caps` claim of the connection token, or `caps`
in the connect proxy result.

```json
{"sub": "42", "caps": [
  {"channels": ["news:*"], "match": "wildcard", "allow": ["sub", "hst"]},
  {"channels": ["^posts_[0-9]+$"], "match": "regex", "allow": ["sub"]},
  {"channels": ["user_42"], "allow": ["sub", "pub", "hst", "prs"]}
]}
```

| Field | Values |
|---|---|
| `channels` | channel names or patterns |
| `match` | `""` exact (default), `wildcard`, `regex`; applies to all `channels` of the object |
| `allow` | `sub` subscribe; `pub` publish (no backend sees it); `hst` history and positioned/recoverable subscriptions; `prs` presence, presence stats, join/leave |

- Effective caps for a channel = union of all matching objects; order does
  not matter.
- Regex is not anchored: write `^…$`.

**Subscription capabilities**: `allow` claim of the subscription token (or
`allow` in the subscribe proxy result) for that channel:
`{"sub": "42", "channel": "chat:1", "allow": ["pub", "hst", "prs"]}`. `sub`
there is pointless: the valid token already allows subscribing.

| Source | Valid until | To change |
|---|---|---|
| Connection token | `exp` | Different caps in the refreshed token → client reconnects with them |
| Connect proxy | disconnect | Refresh proxy must return `caps` every time; a result without `caps` means none, and the client reconnects |
| Subscription token | `exp` | Refreshed token updates caps |
| Subscribe proxy | unsubscribe | Unsubscribe with a resubscribe code |

Removing `hst`/`prs` stops history/presence calls; positioning, recovery and
join/leave stay until the client resubscribes.

## Channel patterns

Route channels like HTTP paths; needs `channel.patterns: true`.

```json
{"channel": {"patterns": true, "namespaces": [
  {"name": "users", "pattern": "/users/:user", "subscribe_cel": "vars.user == user"},
  {"name": "project_events", "pattern": "/events/:project/:type"}
]}}
```

- `/users/mario` uses namespace `users`. A channel starting with `/` that
  matches no pattern → `102 unknown channel`.
- `:name` matches one segment. Static segments win over variables;
  same-shape patterns (`/users/:name`, `/users/:id`) conflict: `checkconfig`
  and the start fail with `… conflicts with already registered pattern …`.

OSS alternative: `namespace:rest` channels, user-limited channels (`#`),
`channel_regex`.

## CEL expressions

Namespace options `subscribe_cel`, `publish_cel`, `history_cel`,
`presence_cel`. Evaluated only when nothing else allowed the operation, never
when a subscribe, publish or subscribe stream proxy handles the channel.

| Variable | Type | Content |
|---|---|---|
| `user` | string | user ID |
| `meta` | map | connection `meta` (must be a JSON object) |
| `labels` | map[string]string | client labels, empty map when none |
| `channel` | string | channel |
| `vars` | map[string]string | channel pattern variables |
| `subscribed` | bool | client is subscribed (`false` for subscribe) |

```json
{"name": "tenant_users", "pattern": "/:tenant/users/:user",
 "subscribe_cel": "vars.tenant == meta.tenant && (vars.user == user || 'admin' in meta.roles)"}
```

- Guard optional keys: `'tier' in labels && labels.tier == 'pro'`; a missing
  key is an error, not `false`.
- A non-compiling expression fails `checkconfig` and the start.

OSS alternative: subscribe proxy or subscription tokens.

## Token extensions

| Option / claim | Effect |
|---|---|
| `client.token.meta_from_claim` | `[{"key": "role", "value": "user.role"}]`: claim at path `value` (dots nest) → `meta.role`; overrides `meta` claim fields |
| `labels` claim | string map: client labels, immutable for the connection; keep them low-cardinality (region, tier) |
| `client.token.labels_from_claim` | same shape; fills labels, wins over the `labels` claim |
| connect proxy result `labels` | labels for proxy-authenticated connections; labels reach publish, subscribe, RPC, refresh and map proxy requests as top-level `labels` |
| `client.token.jwks.providers` | several JWKS providers chosen by `iss` (and `aud`); each has `name`, `enabled`, `endpoint`, `issuer`, `audience` and its own mappings |

- With `client.token.jwks.enabled` only providers verify tokens;
  HMAC/RSA/ECDSA keys and `jwks_public_endpoint` are ignored.
- Server API auth by JWKS instead of a key: `http_api.jwks` /
  `grpc_api.jwks` (`Authorization: Bearer <JWT>`). Any accepted token may
  call every method: use an endpoint separate from client tokens.

OSS alternative: one `client.token.jwks_public_endpoint`; your backend puts
`meta` into tokens it issues; `http_api.key`.

## Server-side tags filter

Set by the backend per subscriber; publications whose `tags` do not match are
not delivered and clients cannot change it. Put `server_tags_filter` in the
subscribe proxy result, the subscription token, or `subs.<channel>` of the
connection token / connect proxy result:

```json
{"sub": "u1", "channel": "notifications", "server_tags_filter": {"op": "and", "nodes": [
  {"key": "team", "cmp": "eq", "val": "engineering"},
  {"key": "level", "cmp": "gte", "val": "5"}]}}
```

Operators `eq neq in nin ex nex sw ew ct gt gte lt lte` (`vals` for
`in`/`nin`), logic `and or not`. Publish with `"tags": {"team": "…"}`.
Applies to live publications and recovery. An unsubscribed client with
history permission gets unfiltered history: do not grant it.

OSS alternative: separate channels per audience (the OSS client-side tags
filter is not access control).

## Rate limits

Extends the OSS `client.rate_limit` (`client_command.total`, `action`;
config.md); OSS config works unchanged. Layers: `client_command` (per connection),
`user_command` (per user, per node), `redis_user_command` (per user,
cluster-wide), `client_error` (disconnect on repeated errors).

```json
{"client": {"rate_limit": {
  "client_command": {"enabled": true, "dry_run": true,
    "default": {"enabled": true, "buckets": [{"interval": "1s", "rate": 50}]},
    "publish": {"enabled": true, "buckets": [{"interval": "1s", "rate": 5}]}},
  "client_error": {"enabled": true, "total": {"enabled": true, "buckets": [{"interval": "5s", "rate": 20}]}}
}}}
```

- Per command (`subscribe`, `publish`, `history`, `presence`, `rpc`, …),
  `default` (each command without its own), `total` (combined cap);
  `namespace_overrides` and RPC `method_overrides` refine them.
- `dry_run` only counts hits in
  `centrifugo_rate_limit_client_over_limit_count{dry_run="true"}` (labels
  `layer`, `command`, `namespace`, `action`, `dry_run`); it never disconnects.
- `action` (`client_command`, `user_command`, `redis_user_command`):
  `reject` (default) → `111 too many requests` (temporary; SDKs retry
  subscribe and refreshes, your code handles publish, RPC, history,
  presence). `disconnect` → close with `3013`, SDKs reconnect.
  `client.rate_limit.action` is the default; `total`, `default`, a command,
  a namespace override or an RPC method override may set its own. An
  override without `action` uses `client.rate_limit.action`, not its base
  command's. Per-user layers disconnect only the sending connection.
- Reject suits quotas the app shows to the user; disconnect suits
  protection (a rejected command still costs reading and answering it).
- `client_error` exceeded → disconnect `3509 too many errors`, no reconnect.
- Other options: `centrifugo configdoc -m -s client` (PRO binary).

OSS alternative: `client.rate_limit.client_command.total` (one per-connection
limit on all commands); per-command or per-user limits in publish/RPC
proxies.

## Traps

- Wrong: a later caps object restricts an earlier one. Right: caps are a
  union per channel; they never remove access.
- Wrong: `"match": "regex"` with `posts_[0-9]+`. Right: `^posts_[0-9]+$`,
  or `xposts_1y` matches.
- Wrong: `subscribe_cel` as an extra check next to subscription tokens.
  Right: CEL only runs when nothing else allowed the operation.
- Wrong: `labels.tier == 'pro'`. Right: `'tier' in labels && labels.tier ==
  'pro'`.
- Wrong: `pattern` namespaces without `channel.patterns: true`. Right: set
  the flag.
- Wrong: `jwks_public_endpoint` as a fallback next to `jwks.providers`.
  Right: with `jwks.enabled` only providers are used.
- Wrong: refresh proxy returning `caps` only on connect. Right: every time.
- Wrong: enforcing new rate limits at once. Right: `dry_run` first, over a
  full daily cycle.
- Wrong: an RPC `method_overrides` entry without `action` inheriting
  `client_command.rpc.action: disconnect`. Right: it uses
  `client.rate_limit.action`; set `action` on the override.
