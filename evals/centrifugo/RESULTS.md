# Results: the centrifugo skill

22 scenarios (see README.md). Each is judged by building and running the agent's work against a real Centrifugo
v6.10.4, OSS or PRO, release build. The agent is headless Claude Code; WebSearch and WebFetch are off.

Runs that never got an answer from the model are excluded: usage limits and network outages, marked `is_error`.
The raw per-run records (`results/*.jsonl`, `trigger/results-*.json`) stay local because they hold the agents'
final answers and local paths; these tables are their summary.

## Without vs with the skill

| Model | Round | Without skill: solved | Median turns | $ | With skill: solved | Median turns | $ |
|---|---|---|---|---|---|---|---|
| Haiku | 21 scenarios | 19/21 | 42 | 0.77 | **21/21** | 31 | 0.55 |
| Sonnet | 21 scenarios | 21/21 | 20 | 3.97 | 21/21 | 18 | 4.10 |
| Opus | 10 hardest scenarios | 10/10 | 24 | 4.63 | 10/10 | 21 | 4.66 |

Per-scenario highlights:

| Scenario | Without skill | With skill |
|---|---|---|
| PRO channel capabilities | Haiku 0/3 (design clashed with server-side subscriptions); Sonnet and Opus 17–20 turns | Haiku 3/3; Sonnet and Opus 8–9 turns |
| Shared poll | Sonnet $0.69–0.71, Opus $1.11 | Sonnet $0.19–0.32, Opus $0.52 |
| Map subscriptions | Sonnet 41–45 turns, Opus 41 | Sonnet 16–29, Opus 17 |
| Cookie connect + subscribe proxy | Sonnet failed once on an invented option | passed |
| Config writing | Haiku 1/3 | Haiku 3/3 |

## The skill as shipped

After the review fixes, the patterns layer and the trimming pass:

| Model | Scenarios | Solved |
|---|---|---|
| Haiku | all 22, twice | 39/41 |
| Sonnet | all 22 | 21/22 |
| Haiku + Sonnet | the Python-based scenarios, after restoring the Python interpreter guidance | 13/13 |

The trimming pass had shortened a step-by-step instruction for finding a Python 3.11+ interpreter. That caused
the failures in the Python-based scenarios; restoring the steps fixed them. Trimming must not compress working
step-by-step instructions.

## Idiom scenario (`idiom-order-status`)

The scenario restarts Centrifugo (losing history) while an order changes, and checks that the page resyncs.

| Model | Without skill | With skill |
|---|---|---|
| Haiku | 2/2 | 2/2 |
| Sonnet | 2/2 | 2/2 |

One Sonnet run with the skill first failed because a parallel run killed the checker's server; the harness now
runs checker servers under a private binary name, and the run counts as passed. Current models already reload
state on resubscribe, so this scenario is a regression guard, not a differentiator.

## Trigger eval

10 prompts that should load the skill and 10 near-misses (Socket.IO, Pusher, Ably, Supabase realtime, Kafka,
FastAPI websockets, SSE, nginx, Redis pub/sub, and the centrifuge Go library used directly), 3 runs each:

| Model | Correct |
|---|---|
| Sonnet | 20/20 |
| Haiku | 20/20 |

## Reading the numbers

- **Smaller models gain in success and cost.** Their failures without the skill are knowledge gaps:
  - invented config keys;
  - PRO capability designs that clash;
  - join/leave not pushed;
  - SDK programs that never exit.
- **Strong models already find exact names**, from installed SDK sources and `configdoc`. The skill helps them
  most on unfamiliar features: cost or turns roughly halve. On easy tasks reading it costs a little more.
- **Exact names are not where the value is.** It comes from decisions, idioms and traps, which is why the skill
  is built around them.
