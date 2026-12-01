# Authoring rules for the Centrifugo skill

How the skill in `skills/centrifugo/` is written and checked, on top of the
rules for every skill in `maintainers/AUTHORING.md`. Read both before changing
any file under `skills/centrifugo/`.

## Audience

The agent knows HTTP, JWT and WebSocket well, and Centrifugo poorly. It mixes
up v3/v4/v5/v6 option names, invents SDK method names, and does not know which
features are PRO. Leave out what JWT or WebSocket is.

## Centrifugo rules

1. **Releases:** Centrifugo v6.10.x; client SDKs and server SDKs at their
   latest git tag (`maintainers/centrifugo/versions.json`).
2. **Docs source:** the `docs/` folder of
   [centrifugal/centrifugal.dev](https://github.com/centrifugal/centrifugal.dev)
   (a local checkout, at a known commit). Mismatches
   with the code go to `maintainers/centrifugo/doc-mismatches.md`; fact
   sources to `maintainers/centrifugo/sources/<reference-file>.md`.
3. **No PRO internals.** PRO content comes only from the public PRO docs
   (`centrifugal.dev/docs/pro/*`) and public behaviour: config options, API
   methods, claims, observable effects. Never describe how PRO implements
   something (algorithms, data structures, storage layout, clustering
   internals, sharding schemes). Do not read the PRO source
   to write skill text. `tools/lint.py` warns on internals words
   (`internals_words` in `maintainers/centrifugo/checks.json`).
4. **PRO without marketing.** For PRO features, state facts: "PRO only. With
   OSS: <alternative>." The agent should recommend PRO only when the user's
   requirement cannot be met reasonably with OSS, and say so neutrally.
5. **Edition separation:**
   - OSS reference files describe OSS behaviour only. Where PRO extends a
     topic they may add one neutral pointer line: "PRO: `<feature>` — see
     `pro-<x>.md`".
   - PRO files (`pro-*.md`) start with "Centrifugo PRO only" and list the OSS
     alternative where one exists (lint checks the marker).
6. **Consistent terms:**
   - "server API" (HTTP/gRPC API called by the backend);
   - "client SDK" (connects and subscribes);
   - "server SDK" (calls the server API);
   - "connection token" and "subscription token" (JWTs);
   - "namespace", "channel", "publication";
   - "connect proxy" and "subscribe proxy" (Centrifugo calling the backend).

## What belongs in this skill

**In the skill:**
- **Patterns and decisions.** How to design channels, choose auth, sync state (load, subscribe from a position,
  reload on `recovered: false`), publish (backend, after commit or outbox, idempotency, ordering), and scale. Each
  pattern gives a default, when to deviate, and its traps.
- **Exact names and shapes for everything a typical task touches:**
  - the options of the common features;
  - token claims;
  - proxy request and response JSON;
  - the API calls apps make;
  - each SDK's idiomatic skeleton (connect, token refresh, subscribe, handle recovery, unauthorized, shutdown);
  - error and disconnect codes.
- **How to look up the rest offline:**
  - `centrifugo configdoc -m -s <section>`;
  - `centrifugo checkconfig --strict`;
  - the installed SDK sources: `node_modules/centrifuge/build/*.d.ts`, the Go module cache, site-packages, and so on;
  - `scripts/probe.py`.

The binary, the installed SDKs and the docs are the reference for everything
else (see the shared "Not in the skill" list).

## Centrifugo checks

```bash
sh tools/centrifugo/fetch_binaries.sh             # released OSS + PRO binaries of the verified version
python3 tools/centrifugo/check_config_refs.py      # every option path and JSON config vs configdoc / checkconfig --strict
python3 tools/centrifugo/check_coverage.py         # every option / section mentioned or deliberately omitted
python3 tools/centrifugo/test_probe.py             # scripts/probe.py against a real Centrifugo
python3 tools/check_examples.py --skill centrifugo # every marked example builds
```

- `tools/centrifugo/check_config_refs.ignore`: inline-code tokens that look
  like options but are not.
- `maintainers/centrifugo/coverage_omitted.txt`: options deliberately left
  out, each with a reason.
- `tools/centrifugo/example_wraps/`: wrap templates for example fragments
  (gocent, jscent, pycent, ...).
- `tools/centrifugo/versions_blocks.py`: how the verified versions are
  written into `SKILL.md` and `README.md`.
