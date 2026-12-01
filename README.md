# Centrifugal agent skills

[Agent Skills](https://agentskills.io) that let coding agents build, configure and debug real-time features with
[Centrifugo](https://centrifugal.dev) and its SDKs. They work with Claude Code, Codex, Cursor, GitHub Copilot,
Gemini CLI and other agents that read `SKILL.md`.

## Install

**Claude Code, as a plugin:**

```
/plugin marketplace add centrifugal/skills
/plugin install centrifugo@centrifugal
```

**Any agent, one line** (no Node needed). Installs every skill into the current project, in `.claude/skills` and
`.agents/skills`:

```bash
curl -fsSL https://raw.githubusercontent.com/centrifugal/skills/main/install.sh | sh
```

The installer needs a POSIX shell: Linux, macOS, or WSL / Git Bash on Windows. On Windows without them, use
the plugin or `npx skills add`, or copy `skills/centrifugo` by hand. The skill itself is platform-neutral; its
probe script needs only Python 3.8+.

Options, passed after `sh -s --`: `--skill <name>` (repeatable), `--global` (`~/.claude/skills`,
`~/.agents/skills`), `--claude-only` or `--agents-only`, `--ref <tag>` to pin a version.

**Any agent, with the [skills CLI](https://github.com/vercel-labs/skills):**

```bash
npx skills add centrifugal/skills
```

Or copy `skills/<skill>` into the folder your agent reads (`.claude/skills/`, `.agents/skills/`). To update, run
the install command again.

## What it helps with

- Config: exact v6 option names, namespaces and permissions, checked with `centrifugo checkconfig --strict`.
- Auth: connection and subscription tokens, connect and subscribe proxies, token refresh.
- Backend code with the server SDK of your language, and client code with the client SDK of your platform.
- History and recovery, presence, map subscriptions, streaming LLM output, scaling with Redis, NATS or PostgreSQL.
- Debugging a running setup: messages that do not arrive, disconnect codes, permission errors.
- Centrifugo PRO features, marked as such, with the OSS alternative.

## Skills

| Skill | What it covers | Claude Code plugin |
|---|---|---|
| [`centrifugo`](skills/centrifugo/SKILL.md) | Centrifugo v6 (OSS and PRO): config, permissions, tokens, proxies, server API, history and recovery, presence, map subscriptions, transports, scaling, debugging, AI streaming; every client and server SDK | `/plugin install centrifugo@centrifugal` |

## Using the centrifugo skill

The skill loads by itself when a task involves Centrifugo, its SDKs or a project that already uses them; in
Claude Code you can also call `/centrifugo`. Ask the way you would ask a colleague:

- "Add a `notifications` namespace so only the owner can subscribe, and the backend endpoint that issues the tokens."
- "Our Flutter app stops receiving messages after the phone sleeps. Find out why."
- "Stream the LLM answer to the React page so a reload doesn't lose it."
- "Messages from the backend never reach the browser. Here is the config."

What it does:

- **Finds out which Centrifugo you run** (`centrifugo version`, or the `info` API) and designs for OSS unless the
  server is PRO or you ask for a PRO feature.
- **Uses exact v6 option names and SDK APIs**, and validates configs with the `centrifugo` binary.
- **Debugs against your running server, when you let it:** `scripts/probe.py` (Python, no dependencies) connects
  as a client and shows the server's real answer. It needs only the WebSocket URL and a token.

It helps to have the `centrifugo` binary on PATH (the same version as your server) and to say which edition and
version you run, for example in `AGENTS.md`/`CLAUDE.md`. The skill holds no credentials and calls nothing on its
own. It does not replace the docs for operations (Kubernetes, load balancers, capacity planning).

## Versions covered

Checked against the source code at these release tags:

<!-- versions:centrifugo:start -->
| Component | Version |
|---|---|
| Centrifugo (OSS and PRO) | v6.10.4 |
| Client SDKs | centrifuge-js 5.8.0, centrifuge-swift 0.11.0, centrifuge-dart 0.21.0, centrifuge-java 0.8.1, centrifuge-go 0.13.0, centrifuge-python 0.7.0, centrifuge-client (Rust) 0.1.3, Centrifugal.Centrifuge (.NET) 0.1.1 |
| Server SDKs | cent (Python) 6.0.0, gocent 4.0.0, jscent 1.0.0, phpcent 7.0.0, cent (Ruby) 5.0.0, cent (Rust) 0.2.1, Centrifugal.Cent (.NET) 0.3.0 |
<!-- versions:centrifugo:end -->

With newer releases, names can be outdated; the skill tells the agent to confirm them in the installed SDK or
with `centrifugo configdoc`.

## How it was validated

- Every fact in the skill was checked against the source code or docs at the release tags above; the source of
  each fact is recorded in `maintainers/centrifugo/sources/`.
- Code examples are compiled against the pinned SDK versions, and every config option and JSON config is checked
  against the released binaries, in CI.
- Real agents did 21 tasks, each judged by running the result against a real Centrifugo
  ([`evals/centrifugo/RESULTS.md`](evals/centrifugo/RESULTS.md)). With Haiku: 21/21 solved with the skill
  against 19/21 without, at about 30% lower cost. With Sonnet: fewer invented options and much cheaper work on
  unfamiliar features.

Design decisions: [`maintainers/centrifugo/DECISIONS.md`](maintainers/centrifugo/DECISIONS.md).

## Contributing

Found a wrong statement? [Open an issue](https://github.com/centrifugal/skills/issues/new?template=skill-inaccuracy.yml).
How to fix a skill or add one: [CONTRIBUTING.md](CONTRIBUTING.md).

| Path | What |
|---|---|
| `skills/<skill>/` | the skills, the only part agents load |
| `.claude-plugin/marketplace.json` | Claude Code marketplace: one plugin per skill |
| `maintainers/AUTHORING.md` | rules for every skill, and the "Adding a skill" checklist |
| `maintainers/<skill>/` | per skill: authoring rules, update procedure, decisions, fact sources, version pins, doc mismatches |
| `tools/`, `tools/<skill>/` | checks and maintenance scripts |
| `evals/` | eval harness, scenarios and results |
| `.claude/skills/update-centrifugo-skill/` | project skill that runs `maintainers/centrifugo/UPDATE.md` |

### Checking changes

```bash
python3 tools/lint.py                                  # every skill: structure, size, links, wording, versions in sync
python3 tools/check_examples.py                        # every marked example builds against the pinned SDK versions
python3 tools/check_versions.py                        # newer upstream releases → files to re-verify
sh tools/centrifugo/fetch_binaries.sh                 # released OSS + PRO binaries of the verified version
python3 tools/centrifugo/check_config_refs.py          # option paths and JSON configs vs configdoc / checkconfig --strict
python3 tools/centrifugo/check_coverage.py             # every option mentioned or deliberately omitted
python3 tools/centrifugo/test_probe.py                 # the bundled probe script against a real Centrifugo
```

CI runs these on every push (`.github/workflows/check.yml`); a weekly job opens an issue when an upstream release
makes a skill stale. The evals are run by hand (`evals/README.md`).

## License

[Apache License 2.0](LICENSE).
