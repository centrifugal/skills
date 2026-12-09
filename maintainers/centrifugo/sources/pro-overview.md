# Sources: pro-overview.md

Docs: `centrifugal.dev/docs` at main `95891eb1b`. Runtime facts: Centrifugo PRO
v6.10.4 release binary (`version`, `configdoc`, `checkconfig`, API answers) and
Centrifugo OSS v6.10.4 release binary, on local ports with Redis on localhost
(throwaway prefixes). "run" = observed with these binaries. No PRO source was
read to write text.

Re-verified for PRO v6.10.5 (2026-12-09) against the v6.10.5 release notes, the PRO binary's `configdoc -m` / `checkconfig` and docs at `7aadd0e6c`. Rows marked v6.10.5 were added then; the rest hold unchanged.

| Fact | Source |
|---|---|
| `version` output `Centrifugo PRO v6.10.4 (…)` vs `Centrifugo v6.10.4 (…)` | run: `centrifugo-pro version`, `centrifugo-oss version` |
| `info` node `version` `"6.10.4 PRO"` / `"6.10.4 OSS"`; PRO node has `process` | run: `/api/info` on both |
| Connect reply `version` `"6.10.4 PRO"` / `"6.10.4 OSS"` | run: uni_http_stream and WebSocket connect on both |
| Start log `"edition":"pro"` | run: PRO start log |
| PRO methods on OSS → HTTP 404 `404 page not found` | run: `connections`, `get_user_status`, `block_user`, `revoke_token`, `invalidate_user_tokens`, `update_user_status`, `device_register`, `send_push_notification` on OSS; docs `server/server_sdks.md` "For AI coding agents" |
| PRO method in OSS `batch` → `104 not found` | run: `/api/batch` with `connections` on OSS |
| OSS unknown keys: start warns `unknown key in configuration file` with `key`; `checkconfig` exits 0 | run: OSS with `admin.api_key`, `user_status`, `client.rate_limit`, `client.token.meta_from_claim`, `singleflight`, `channel.patterns`, namespace `subscribe_cel`, `keep_latest_publication` |
| OSS ignores unknown request keys (`label_filter`, `all_users`) | docs `server/server_api.md` (request keys paragraph); run: OSS `disconnect` with them → `{}` |
| OSS ignores `caps`, `subscribe_cel` → `103` | run: WebSocket subscribe on OSS with caps token and CEL namespace |
| `license` option, `CENTRIFUGO_LICENSE` env | docs `pro/install_and_run.md` "Setting PRO license key"; `configdoc -m` (`license`, Env `CENTRIFUGO_LICENSE`) |
| Malformed key → fatal `error validating license key` / `invalid license key format` | run: `CENTRIFUGO_LICENSE=bogus` |
| Sandbox log line and limits 20/2/5 | docs `pro/overview.md` "Try for free"; run: start log |
| >20 connections → fatal exit | run: 22 uni_http_stream connections; log `number of connections (22) exceeded allowed limit (20) …` level fatal, process gone |
| >2 nodes → warning only | run: 3 nodes with Redis engine; warn `number of nodes (3) exceeded allowed limit (2) …`, all running |
| >5 API rps → warning only | run: 2181 publishes in 15 s, all `{"result":{}}`; warn `API rps (…) exceeded allowed limit (5) …` |
| `centrifugo_license_expiration_timestamp_seconds` | docs `pro/observability_enhancements.md` "License" |
| Releases repo, `install_pro.sh`, image `centrifugo/centrifugo-pro`, distroless tags, UID 65532, DEB/RPM names, Helm values | docs `pro/install_and_run.md` (examples use v6.10.3; tag pattern assumed for v6.10.4) |
| OSS `install.sh` | docs `getting-started/installation.md` |
| Feature list and OSS alternatives | docs `pro/overview.md`, each PRO page's intro |
| Some errors only at start (Redis reachability, token key parsing) | run PRO v6.10.5: `rsa_public_key: "not-a-pem"` → `checkconfig` exit 0, start fatal `error parsing RSA public key: key must be PEM encoded`; pattern conflicts and partition counts now fail `checkconfig` (exit 1) |
| Skipped: dictionary compression (`draft: true`), ephemeral client publications (`pro/draft_client_publications.md`, not in sidebar, no `schemas` option in `configdoc`), shared poll relay (marked in progress) | docs; `src/sidebars.js`; `configdoc -m` |
| v6.10.5: OSS has a per-connection command limit; PRO row reworded to per-command/per-user | docs `server/configuration.md` `client.rate_limit`, `pro/rate_limiting.md` intro |
