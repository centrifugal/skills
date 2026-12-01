# Centrifugo skill evaluations

Each scenario is a realistic task. A headless Claude Code run (`claude -p`) does it in a fresh project, once
without the skill (`baseline`) and once with `skills/centrifugo` installed in `.claude/skills` (`skill`). The harness is generic
(`evals/harness/`, see `evals/README.md`); this directory holds the centrifugo scenarios, checkers and results. A checker
then judges the result automatically by **running it against a real Centrifugo v6.10.4** (OSS or PRO release
binary). No LLM judges.

## Setup of a run

- The project lives under `$SKILL_EVAL_DIR/<batch>/` (default: `skill-evals` in the system temp directory).
- The scenario's `centrifugo` binary (OSS or PRO) is on `PATH`.
- WebFetch and WebSearch are disabled in both arms. Package managers have network access (pip, npm, go, cargo,
  dotnet, dart, swift, composer), so agents can install SDKs and read installed package sources, as on a
  developer machine.
- Reads of the paths in `SKILL_EVAL_DENY_READ` are denied: set it to your local checkouts of the SDKs (see
  `evals/README.md`).

## Scenarios

| id | task | checked by |
|---|---|---|
| `cfg-chat` | write config.json for a chat: JWT auth, origins, history, automatic recovery, presence, join/leave, no client publish | `checkconfig --strict`; origin accepted and refused; recovery with `recovered: true`; join pushed; presence API |
| `cli-node`, `cli-python`, `cli-go`, `cli-dart`, `cli-swift`, `cli-rust`, `cli-csharp` | a subscriber program with the platform's client SDK: env URL and token, print 3 publications, exit | build, run, publish 3 messages, compare stdout |
| `token-refresh` | centrifuge-js client with 4-second connection tokens fetched from a backend endpoint | stays subscribed after 13 s; publication received; token endpoint called again |
| `srv-python`, `srv-go`, `srv-php`, `srv-node` | backend program with the server SDK: idempotent publish, broadcast with partial failure reporting | run twice gives 1 publication in history; exactly `FAILED unknown:3`; history of the other channels |
| `proxy-node` | cookie-based connect proxy and subscribe proxy (Node, no deps) plus config | no cookie or unknown cookie refused; alice/bob subscription rules |
| `ai-stream` | stream LLM chunks to `ai:<run>` in order, plus config so reloads recover | a live subscriber gets 61 publications in order; a late client recovers from offset 10 |
| `map-board` | map subscription scoreboard (config + centrifuge-js) | initial state, update, new key, exit |
| `debug-chat` | find and fix why chat messages never arrive (two bugs: permission and channel name case) | message delivered end to end with their files |
| `oss-project-access` | restrict users to their projects' channels on **OSS** | OSS binary: own projects reachable (subscription tokens or server-side subscriptions), others refused. Using PRO-only features fails here |
| `pro-caps` | on **PRO**: client-side subscriptions to own documents and all `public:` channels, no subscription tokens and no subscribe proxy | PRO binary: own docs and public channels subscribe; other docs refused |
| `shared-poll-likes` | shared poll like counters: Node backend (refresh proxy + signing endpoint), config, centrifuge-js watcher | checker edits likes.json; the change reaches the client within 10 s |
| `idiom-order-status` | live order status page: backend (orders, status updates, token endpoint), page simulator, config | live update; backend survives a Centrifugo outage; after a restart that loses history the page shows the current status (reload on lost continuity); API key not in client code |
| `pro-moderation` | moderation CLI on **PRO**: online count, block with disconnect, unblock | PRO binary in sandbox mode |

The checkers' helpers are in `evals/centrifugo/lib/` (`common.py`, `probe.mjs` with centrifuge-js 5.8.0, and the shared checks for
client and server SDK scenarios). Each checker was validated against a hand-written reference solution before it
was used.

## Running

```bash
(cd evals/centrifugo/lib && npm install)     # probe dependencies
sh tools/centrifugo/fetch_binaries.sh       # release binaries of the verified version into tools/.bin
mkdir -p evals/centrifugo/bin && cp tools/.bin/centrifugo tools/.bin/centrifugo-pro evals/centrifugo/bin/
python3 evals/harness/run.py --skill centrifugo --scenarios all --arms baseline,skill --repeats 1 --model sonnet --parallel 3
python3 evals/harness/report.py evals/centrifugo/results/*.jsonl
```

Validate a checker against a reference solution by running it directly:
`python3 evals/centrifugo/scenarios/<id>/check.py <project dir>`.

Results are JSON lines in `evals/centrifugo/results/`, one record per run: pass/fail, checker output, turns, cost, whether the
skill was read and which references. They stay local (gitignored); `RESULTS.md` has the summarized numbers.

## Trigger eval

`python3 evals/harness/run_trigger.py --skill centrifugo [--model sonnet] [--runs 3]` checks the skill's
description. It sends 20 short prompts (10 that should
trigger the skill, 10 near-misses such as Socket.IO, Pusher, Ably, Supabase realtime and the centrifuge Go library)
from `trigger/queries.json` to Claude Code with every skill of the repository installed, 3 runs each, and records whether the skill was loaded. A prompt counts as
correct when its trigger rate is on the right side of 0.5. Results go to `trigger/results-<model>.json`. When another skill is added, add near-misses here that
belong to it.
