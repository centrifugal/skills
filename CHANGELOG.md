# Changelog

## v1.1.1 (2026-12-09)

- Disconnect reason limit is 32 bytes, as in the docs and server SDKs (was 123): codes.md, proxies.md,
  server-sdk-common.md.

## v1.1.0 (2026-12-09)

- `centrifugo` skill re-verified against Centrifugo (OSS and PRO) v6.10.5.
- OSS `client.rate_limit` (per-connection command limit, `reject` → `111` or `disconnect` → `3013`): config.md,
  codes, debugging, observability, production checklist, and a requirement row in SKILL.md.
- `client.allowed_origins` is enforced on every transport (HTTP-streaming, SSE, uni transports, `/emulation`);
  `Sec-Fetch-Site: same-origin` and cross-site navigation rules: transports.md, config.md, SKILL.md gotcha.
- PRO: rate limit `action` per limit and the `action` metric label; `checkconfig` now catches channel pattern
  conflicts and partition counts; ClickHouse `skip_ping_on_start` keeps ClickHouse optional on start.

## v1.0.0 (2026-12-01)

First public release.

- `centrifugo` skill: Centrifugo v6 OSS and PRO. SKILL.md (model, workflow, gotchas, routing table) and 39
  reference files: config, channels and permissions, tokens, proxies, server API, history and recovery,
  presence, map subscriptions, shared poll, transports, engines and scaling, observability, debugging, AI
  streaming, patterns, codes, eight client SDKs, seven server SDKs and the PRO features.
- Verified against Centrifugo (OSS and PRO) v6.10.4 and the client and server SDK releases listed in README.md.
- `skills/centrifugo/scripts/probe.py`: a dependency-free Python script that connects to a running Centrifugo
  as a client and prints the server's answers, for debugging tokens, permissions and recovery.
- Installation: Claude Code plugin marketplace (`centrifugal`, plugin `centrifugo`), a one-line `install.sh`
  for any agent, and `npx skills add centrifugal/skills`.
- Checks run in CI: lint, compiled code examples, config option references against the released binaries,
  option coverage, probe test, installer test; a weekly job reports upstream releases that make a skill stale.
- Evals: task scenarios judged by running the agent's work against a real Centrifugo, and a trigger eval
  (`evals/centrifugo/RESULTS.md`).
