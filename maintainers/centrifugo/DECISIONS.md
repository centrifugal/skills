# Design decisions: the Centrifugo skill

How the `centrifugo` skill is built and why. Each entry says what was chosen, why, and the alternative that was
considered. Open an issue to challenge one.

## Structure

**D1. One skill, not one per edition or per language.**
- `centrifugo` covers OSS, PRO, the client SDKs and the server SDKs.
- Why: the agentskills.io guidance is that a skill is a coherent unit; separate skills that load together give
  conflicting rules. The closest vendor case, Temporal (8 SDK languages), uses one skill with per-language
  references. A user's project touches several of these at once: config, backend SDK, client SDK.
- Alternative: separate `centrifugo-pro` and per-SDK skills. They would trigger on the same prompts and
  duplicate the core model.

**D2. Flat `references/` with prefixes** (`client-*`, `server-*`, `pro-*`), not per-language folders.
- Each file is linked directly from SKILL.md (one level deep, per Anthropic's guidance), and the prefix makes
  the routing obvious.
- Alternative: `references/<lang>/...` as Temporal does. Equivalent; flat is simpler to lint.

**D3. Frontmatter uses only `name`, `description` and `license`** from the six fields of the Agent Skills spec.
- Why: some consumers (claude.ai uploads, the Skills API) reject fields they do not know; these three are
  accepted everywhere.

**D4. The description is in the third person** ("Builds, configures and debugs…"), lists the SDK package
names as trigger words, says "Use when …" and names what it is not for.
- The not-for: the Go library `centrifugal/centrifuge` used directly as a framework, and other real-time
  services. A skill for the centrifuge library is a possible later addition.

## Editions (OSS / PRO)

**D5. PRO is in the same public skill, in `pro-*.md` files, written only from the public PRO docs and observable
behaviour of the released PRO binary.**
- The PRO references were written without access to PRO source, and they describe no implementation details;
  `tools/lint.py` warns on internals words.
- Each PRO file starts with "Centrifugo PRO only." and gives the OSS alternative per feature.
- SKILL.md tells the agent:
  - to find the edition first (`centrifugo version`, or `info` → `"6.10.4 OSS"` / `"6.10.4 PRO"`);
  - to design for OSS when the edition is unknown;
  - to use PRO features only when the user runs PRO or asks;
  - not to recommend PRO otherwise.
- Alternative: a public skill without full PRO references, plus a PRO edition of the skill shipped with the
  PRO binary. One public skill was chosen because PRO users install skills the same way as everybody else, and
  the PRO docs are public anyway.

**D6. No "when to choose PRO" guidance beyond "PRO only; with OSS: …".**
- `pro-overview.md` has a short "When to suggest PRO" section: only when a requirement cannot reasonably be met
  with OSS, stated neutrally.
- Lint bans marketing and pricing words.

**D7. Experimental OSS features are included and marked experimental:** map subscriptions, shared poll, the
PostgreSQL broker, subscribe streams.
- They are released (v6.8+), and agents are asked for them.

## Content

**D8. Released versions only.**
- Everything was read at release tags: Centrifugo v6.10.4, the client and server SDK tags listed in README.md.
- Work on SDK branches that is not in a release tag is not in the skill, and unreleased features are not
  mentioned.

**D9. Code wins over docs.** Where the docs disagree with the code at the tag, the skill follows the code, and
the mismatch is logged in `maintainers/centrifugo/doc-mismatches.md`. Only errors are logged: a doc that is
correct but leaves out details (an undocumented flag, header or claim) is not a mismatch. Examples found so far:
- the llms.txt link to the AI page 404s (`ai-apps` vs `ai_apps`);
- the RPC proxy config path in the docs;
- the docs' `access_revoke.md` names a `user_connections` method that does not exist;
- docs examples that fail TypeScript type checks.

Exception: the disconnect reason limit. The docs and server SDKs say at most 32 bytes; the WebSocket
close frame allows 123. 32 is the limit the project chose to encourage, so the skill says 32 and this is not
logged as a mismatch.

**D10. Sources are kept outside the skill** (`maintainers/centrifugo/sources/*.md`, one per reference): repo, tag,
path and symbol per fact. Agents never load them; maintainers use them to re-verify after releases.

**D11. Reference sizes.**
- Every reference is at most 330 lines.
- client-js, client-java and client-swift are 315–327 lines: each has a complete compiled example, and
  cutting it would remove the part that prevents invented APIs.
- SKILL.md is about 240 lines, about 2.6k tokens.

## Distribution

**D12. Repository `centrifugal/skills`, marketplace name `centrifugal`, plugin name `centrifugo`, license
Apache-2.0.**
- README install lines use these names. `claude plugin validate .` passes.
- Apache-2.0 is the license of Centrifugo OSS; `license: Apache-2.0` is in the SKILL.md frontmatter. The owner
  may change it (MIT is the alternative).

**D13. Maintainer material stays in the repository** (`maintainers/`, `evals/`, `tools/`), outside
`skills/centrifugo/`, so installers copy only the skill.

## Evaluation

**D14. Evals judge by running the result against a real Centrifugo** (OSS or PRO v6.10.4 binary), not with an
LLM judge.
- Each checker was first validated against a hand-written reference solution.
- One validation found a trap the skill now covers: proxy headers arrive as HTTP headers, not in the body.

**D15. In eval runs, WebSearch and WebFetch are disabled in both arms.**
- Package managers have network access, so agents can install SDKs and read their installed sources, as on a
  developer machine. The baseline is therefore strong: Sonnet without the skill solved 18 of 19 scenarios,
  mostly by reading installed SDK sources and running `centrifugo configdoc`.
- The skill's measurable gain is in correctness on traps (config keys, proxy shapes, PRO features), turns and
  cost, and in smaller models.
- Alternative: allow web access in an extra arm, to compare with an agent that reads centrifugal.dev.

**D16. No Java/Kotlin eval scenario.** The eval machine has no Gradle or Maven.
- The Java reference example was compiled with the SDK repository's Gradle wrapper and JDK 17, and run against
  Centrifugo.
- Kotlin and the Android-only calls were not compiled.

**D17. Trigger eval on Sonnet: 20/20 (10 should-trigger, 10 near-misses, 3 runs each); not optimised further.**
- In every skill-arm run the skill was loaded (recorded as `skill_used` in the results).

## Found along the way, outside the skill

- `centrifugal.dev/static/llms.txt` links `/docs/getting-started/ai-apps`; the page is `ai_apps`.
- The configdoc text of `force_positioning` says loss leads to disconnect 3010. Client-side subscriptions get
  unsubscribe code 2500; only server-side subscriptions get 3010.
- `checkconfig` passes configs that the server refuses at start:
  - an RSA key given as a file path;
  - `audience` together with `audience_regex`;
  - PRO channel patterns of the same shape.
- A recoverable subscription on a namespace without recovery is silently non-recoverable: nothing is logged.
  A server-side diagnostic for this would help agents and people debug it.
