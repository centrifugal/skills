# Contributing

The skills here are read by coding agents, which follow them literally. A wrong option name or method in a skill
becomes wrong code in many projects, so accuracy comes before everything else.

## Report a wrong statement

Open an issue with the [skill inaccuracy form](https://github.com/centrifugal/skills/issues/new?template=skill-inaccuracy.yml):
the file, the wrong statement, what is right and how you know it, your Centrifugo and SDK versions, and the agent
and model you used. A short transcript excerpt helps (remove secrets first).

General Centrifugo questions belong in [Centrifugo discussions](https://github.com/centrifugal/centrifugo/discussions).

## Propose a fix

1. Read the authoring rules: [`maintainers/AUTHORING.md`](maintainers/AUTHORING.md) (every skill) and
   `maintainers/<skill>/AUTHORING.md` (for example [the Centrifugo rules](maintainers/centrifugo/AUTHORING.md)).
2. Edit the reference file under `skills/<skill>/`. The text must describe **released behaviour only**: verify
   each fact against the source code or docs at a release tag, never a branch.
3. Record where each new or changed fact comes from in `maintainers/<skill>/sources/<file>.md` (repo, tag, path,
   symbol). If the docs disagree with the code, the code wins; log the mismatch in
   `maintainers/<skill>/doc-mismatches.md`.
4. Run the checks listed in [README.md](README.md#checking-changes). At least `python3 tools/lint.py`, and
   `python3 tools/check_examples.py --skill <skill> --id <id>` for every code example you touched.
5. Open a pull request; the template has the checklist.

**Centrifugo PRO:** skill text about PRO comes only from the public PRO docs
(`centrifugal.dev/docs/pro/...`) and the released PRO binary's observable behaviour (`configdoc`, `checkconfig`,
API answers). It never describes how PRO is implemented. Mark PRO-only content as such and give the OSS
alternative.

No marketing wording, no time-sensitive wording ("new", "recently"); `tools/lint.py` checks both.

## Add a skill

Follow the "Adding a skill" checklist in [`maintainers/AUTHORING.md`](maintainers/AUTHORING.md#adding-a-skill):
the skill directory, its `maintainers/<skill>/` material, checks, eval scenarios, a plugin entry and a row in the
README table.

## License

By contributing you agree that your contributions are licensed under the [Apache License 2.0](LICENSE).
