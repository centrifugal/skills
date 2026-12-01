<!-- What changes and why. Link the issue if there is one. -->

Checklist:

- [ ] Skill text describes released behaviour only (verified at release tags), and no Centrifugo PRO internals.
- [ ] Each new or changed fact has a line in `maintainers/<skill>/sources/<file>.md` (repo, tag, path, symbol).
- [ ] Docs-vs-code mismatches found are logged in `maintainers/<skill>/doc-mismatches.md`.
- [ ] Checks from README "Checking changes" pass (at least `python3 tools/lint.py`, and
      `python3 tools/check_examples.py` for touched examples).
