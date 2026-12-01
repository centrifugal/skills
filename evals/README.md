# Skill evaluations

Each skill's scenarios are realistic tasks. A headless Claude Code run (`claude -p`) does each one in a fresh
project, once without the skill (`baseline`) and once with `skills/<skill>` installed in `.claude/skills`
(`skill`). The scenario's checker then judges the result automatically, by running it. No LLM judges.

```
evals/harness/run.py           runs scenarios x arms x repeats, then each checker   (--skill, default centrifugo)
evals/harness/report.py        per scenario and arm: solved, median turns and cost  (files, or --skill for the newest batch)
evals/harness/run_trigger.py   does the skill's description trigger on the right prompts (--skill)
evals/<skill>/scenarios/<id>/  scenario.json (prompt, edition/binary, max_turns, timeout), check.py, optional files/
evals/<skill>/lib/             helpers shared by that skill's checkers
evals/<skill>/bin/             binaries the scenarios put on PATH (not committed)
evals/<skill>/results/         JSON lines, one record per run (not committed)
evals/<skill>/trigger/         queries.json, and results-<model>.json (not committed)
evals/<skill>/README.md        the scenarios and how each one is checked; RESULTS.md: the latest numbers
```

Raw results stay local (they hold the agents' final answers and local paths, and are gitignored); the numbers
are summarized by hand in `evals/<skill>/RESULTS.md`.

## Setup of a run

- The project lives under `$SKILL_EVAL_DIR/<batch>/` (default: `skill-evals` in the system temp directory).
- The scenario's binary from `evals/<skill>/bin/` is on `PATH`.
- WebFetch and WebSearch are disabled in both arms. Package managers have network access, so agents can install
  SDKs and read installed package sources, as on a developer machine.
- `SKILL_EVAL_DENY_READ`: comma-separated path globs the agent may not read (default: none). Deny reads of your
  local checkouts of the SDKs so agents cannot peek at sources outside the installed packages, for example
  `SKILL_EVAL_DENY_READ="$HOME/src/centrifugal/**"`. `run.py` and `run_trigger.py` both use it.

## Running

```bash
python3 evals/harness/run.py --skill centrifugo --scenarios all --arms baseline,skill --repeats 1 --model sonnet --parallel 3
python3 evals/harness/report.py evals/centrifugo/results/<batch>.jsonl
python3 evals/harness/run_trigger.py --skill centrifugo --model haiku
```

The trigger eval installs every skill of the repository into the trial project, so a query that belongs to another
skill is a near-miss for this one. Each skill's `trigger/queries.json` should include near-misses for the others.

Skills: [`centrifugo`](centrifugo/README.md).
