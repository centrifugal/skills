# Authoring rules for the skills in this repository

How every skill in `skills/<skill>/` is written and checked. Read this, then
the skill's own `maintainers/<skill>/AUTHORING.md`, before changing any file
under `skills/<skill>/`.

## Audience

The reader is a coding agent (an LLM). It writes config, backend code and
client code, and debugs running setups. It knows general web technology well
and the product the skill covers poorly: it mixes up option names across
major versions, invents SDK method names and does not know edition
boundaries.

Every sentence must change what the agent does. Leave out what it already
knows, history, and comparisons.

## Hard rules

1. **Only released behaviour.** Describe the releases listed in
   `maintainers/<skill>/versions.json`. Read sources at the tag
   (`git -C <repo> show <tag>:<path>`, or a worktree on the tag), never a
   feature branch in the working tree. Local repos often sit on unreleased
   branches.
2. **Every non-obvious fact is verified against source code or the docs
   source.** This includes:
   - option paths, defaults, method names, request and response field names;
   - error codes, log messages, SDK class, method and event names;
   - install package names.

   Docs can be stale: when docs and code disagree, code at the tag wins, and
   the mismatch goes to `maintainers/<skill>/doc-mismatches.md` (only where the
   docs are wrong, not where they leave out details). Record each
   fact's source (repo, tag, path, symbol) in
   `maintainers/<skill>/sources/<reference-file>.md`, never in the skill file
   itself.
3. **No marketing.** No "powerful", "blazing", "best", no upsell, no pricing.
   Commercial editions are described with facts and the free alternative.
4. **Size:**
   - `SKILL.md` body at most 500 lines (aim for about 300).
   - Each reference file at most about 300 lines. A file over 100 lines
     starts with a short "Contents" list.
   - References link only from `SKILL.md` (one level deep); reference files
     do not send the agent through chains of other files.
5. **Code examples:**
   - minimal, complete and correct for the released API;
   - imports and the install line (package name, and the version line when
     it matters) included;
   - no placeholder method names; error handling shown where the API returns
     errors.

   Examples are compiled (below) and exercised in `evals/<skill>/`.
6. **Each reference file ends with a "Traps" section:** the mistakes an
   agent makes, phrased as "Wrong → Right".
7. **No time-sensitive wording** ("new", "recently", "soon"). Version
   facts are stated as facts: "since v6.8".

`tools/lint.py` enforces the frontmatter, sizes, links, Contents lists, Traps
sections and banned wording for every skill, plus the per-skill rules in
`maintainers/<skill>/checks.json` under `lint`: `edition_prefix` and
`edition_marker` (files named with the prefix must carry the marker in their
first lines) and `internals_words` (warned about).

## Layout

```
skills/<skill>/SKILL.md               entry point: model, workflow, routing table to references
skills/<skill>/references/*.md        flat, one level
maintainers/AUTHORING.md              this file: rules for every skill
maintainers/<skill>/                  per skill: AUTHORING.md, UPDATE.md, DECISIONS.md, checks.json,
                                      versions.json, sources/, snapshots/, doc-mismatches.md (not shipped)
tools/                                generic checks over skills/*/ (lint, examples, versions) and skills.py
tools/<skill>/                        skill-specific checks and maintenance scripts
evals/harness/                        generic eval harness: run.py, report.py, run_trigger.py (--skill)
evals/<skill>/                        scenarios, checker lib, trigger queries, results
```

## What belongs in a skill (and what does not)

A skill is a helper for building idiomatic apps, not a copy of the docs.
Assume the agent has no docs in context and often no web access: everything a
**typical** task needs must be in the skill.

**In the skill:** patterns and decisions (a default, when to deviate, its
traps); exact names and shapes for everything a typical task touches; Traps in
"Wrong → Right" form; how to look up the rest offline (the product's CLI, the
installed SDK sources, bundled scripts).

**Not in the skill:** exhaustive option tables, every API method and field,
rarely used SDK methods, tuning and operations detail, anything modern agents
know without help (web frameworks, general language code).

**Test for every line:** would an agent without web access write wrong config
or code for a common task without it? If yes, keep it, exact. If it only
matters for rare tuning, replace it with a pointer to the offline lookup.

## Examples are compiled

`tools/check_examples.py` builds every marked code block of each skill whose
`checks.json` has `"examples": true` against the exact SDK version in
`maintainers/<skill>/versions.json` (`verified`; `--latest` uses each SDK's
newest release tag instead), so an SDK release that breaks an example shows
up as a failed check. Mark a block with an HTML comment on the line directly
before its opening fence:

```
<!-- example: client-go lang=go sdk=centrifuge-go -->
<!-- example: client-rust lang=rust sdk=centrifuge-rust deps=tokio@1+macros+rt-multi-thread,serde@1+derive -->
<!-- example: server-js-tokens lang=ts sdk=jscent wrap=jscent -->
```

- `lang`: go, ts, js, py, rust, csharp, dart, swift, php, ruby, java, kotlin.
- `sdk`: a component in the skill's `versions.json`; a component without a
  package (`centrifugo`) installs nothing.
- `deps`: extra packages, `name` or `name@version` (Cargo features `+feat`,
  Maven `group:artifact:version`).
- `wrap`: a template in `tools/<skill>/example_wraps/` that declares what a
  fragment takes from earlier blocks or from the app (`client`, `data`, ...).
  Use it only for small fragments; mark every complete example as is.

Checks: Go `go vet`, TypeScript `tsc --strict`, JavaScript syntax plus
import/export resolution, Python `mypy`, Rust `cargo check`, C# `dotnet
build`, Dart `dart analyze`, Swift `swift build`, PHP `php -l` plus `use`
targets and static calls, Ruby `ruby -c` plus `Cent::` constants and module
methods, Java/Kotlin with gradle. A missing toolchain is reported as skipped.

```bash
python3 tools/check_examples.py                                  # every skill, all marked examples
python3 tools/check_examples.py --skill centrifugo --lang py --id server-python   # a subset
python3 tools/check_examples.py --list                           # what is marked
```

Options: `--keep` / `--workdir DIR` keep the scratch projects, `--python`,
`--ruby` (3.4+), `--gradle` pick the toolchain. `tools/lint.py` checks that
markers are well formed and does not count them in file sizes.

## Versions

A skill that tracks upstream releases has `maintainers/<skill>/versions.json`
(`components`: `repo`, `verified`, `package`, `display`, and the `files` to
re-verify when it moves). `tools/check_versions.py` compares every skill's
`verified` tags with the latest releases; CI runs it weekly and opens an issue.
`tools/sync_versions.py` writes the version lists between
`<!-- versions:start -->` and `<!-- versions:end -->` in `SKILL.md`, and between
`<!-- versions:<skill>:start -->` and `<!-- versions:<skill>:end -->` in
`README.md`. `tools/<skill>/versions_blocks.py` (optional) formats them. Lint
fails while they are out of sync.

## Adding a skill

1. `skills/<skill>/SKILL.md` (frontmatter `name` = folder name) and
   `references/`, following the rules above.
2. `maintainers/<skill>/checks.json` (the `lint` rules that apply, and which
   checks CI runs), `maintainers/<skill>/AUTHORING.md` for skill-specific
   rules, `maintainers/<skill>/sources/` for fact sources.
3. `maintainers/<skill>/versions.json` if the skill tracks releases, plus the
   version markers in `SKILL.md` (and a `README.md` block if wanted).
4. `tools/<skill>/` for skill-specific checks, with their steps added to
   `.github/workflows/check.yml`.
5. `evals/<skill>/scenarios/<id>/` (`scenario.json` and a `check.py`
   validated against a hand-written reference solution) and
   `evals/<skill>/trigger/queries.json`, including near-misses that belong to
   the other skills in this repository (the trigger eval installs all of them).
6. A plugin entry in `.claude-plugin/marketplace.json`, then
   `claude plugin validate .`.
7. A row in the skills table of `README.md`.
8. Nothing for `install.sh`: it installs every `skills/*/SKILL.md` by default.
