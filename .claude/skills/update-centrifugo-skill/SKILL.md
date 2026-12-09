---
name: update-centrifugo-skill
description: Updates the Centrifugo agent skill in this repository after a Centrifugo, Centrifugo PRO or SDK release, or fixes a reported inaccuracy in it. Finds stale components, diffs the upstream public surfaces, edits the affected reference files under the authoring rules, bumps the verified versions and runs every check and the evals. Use when asked to update, refresh, re-verify or fix the centrifugo skill, or when tools/check_versions.py reports something stale for centrifugo.
metadata:
  internal: "true"
---

# Updating the Centrifugo skill

Read these first:
- `maintainers/centrifugo/UPDATE.md`: the procedure. Follow it in order.
- `maintainers/AUTHORING.md` (every skill) and `maintainers/centrifugo/AUTHORING.md` (this skill): the rules every
  edit must meet.

Ground rules that are easy to break:

- **Verify at the release tag, never at a branch.** Read with `git show <tag>:<path>`. Local checkouts are often
  on unreleased branches.
- **Centrifugo PRO content comes only from the public PRO docs** (`centrifugal.dev/docs/pro`) and the released
  binary's observable behaviour (`configdoc`, `checkconfig`, API answers). Do not read PRO source to write skill
  text. Never describe how PRO implements something.
- **Each fact you add or change gets a line in `maintainers/centrifugo/sources/<file>.md`:** repo, tag, path, symbol.
- **An example you touch must build.** Run `python3 tools/check_examples.py --skill centrifugo --id <id>`.
- **Remove what was removed upstream.**
- **Done means all of these pass, and the results are reported with the numbers:**
  - `python3 tools/lint.py`
  - `python3 tools/centrifugo/check_config_refs.py`
  - `python3 tools/centrifugo/check_coverage.py` (after `check_config_refs.py --snapshot`)
  - `python3 tools/centrifugo/test_probe.py`
  - `python3 tools/check_examples.py --skill centrifugo`
  - the evals named in UPDATE.md step 4

Progress checklist (copy it):

```
- [ ] check_versions.py --skill centrifugo: list stale components and files
- [ ] read release notes and diff public surfaces (snapshots, SDK tag diffs)
- [ ] edit references + sources files; update SKILL.md only if routing or gotchas change
- [ ] bump maintainers/centrifugo/versions.json, run tools/sync_versions.py (SKILL.md + README tables)
- [ ] lint, check_config_refs, check_coverage, test_probe, check_examples green
- [ ] evals for affected scenarios; no regression; evals/centrifugo/RESULTS.md updated
- [ ] doc mismatches (docs wrong, not merely incomplete) logged in maintainers/centrifugo/doc-mismatches.md
```
