# Updating the Centrifugo skill after a release

The skill is verified against the exact releases in `maintainers/centrifugo/versions.json`. This is the procedure when
Centrifugo, Centrifugo PRO or an SDK releases. It works for a person or a coding agent: in this repository
Claude Code also has the project skill `update-centrifugo-skill` (in `.claude/skills/`), which runs this
procedure.

## 1. What is stale

```bash
python3 tools/check_versions.py --skill centrifugo
```

It compares the verified tags with the latest stable GitHub tags and lists the reference files to re-verify. CI
runs it weekly and opens an issue when something is stale.

## 2. What changed upstream

For each stale component, read what changed between the verified tag and the new one:

- the release notes or CHANGELOG on GitHub;
- the diff of public surfaces:

```bash
# Centrifugo OSS / PRO: options and server API
sh tools/centrifugo/fetch_binaries.sh                   # after bumping `verified` in versions.json (step 4)
python3 tools/centrifugo/check_config_refs.py --snapshot  # rewrites maintainers/centrifugo/snapshots/configdoc-{oss,pro}.txt
python3 tools/centrifugo/snapshot_api.py                  # rewrites maintainers/centrifugo/snapshots/server-api-oss.txt
git diff maintainers/centrifugo/snapshots/                # new / removed options and API fields

# An SDK
git -C <sdk repo> diff <old-tag> <new-tag> --stat
git -C <sdk repo> diff <old-tag> <new-tag> -- <public API files>   # d.ts, exported symbols, README
```

For server SDKs, start from the server SDK spec (`spec.md` in gocent, the reference implementation). When a
gocent release bumps the spec version, its changelog section lists the behaviour changes every server SDK follows:
re-check `server-sdk-common.md` against them first, then each language file against its SDK tag.

`maintainers/centrifugo/sources/<file>.md` lists, for each reference file, which source each fact came from. Re-check the
facts whose sources changed.

## 3. Update the references

Follow `maintainers/AUTHORING.md` and `maintainers/centrifugo/AUTHORING.md`:

- released behaviour only;
- facts verified at the new tag, with the sources file updated;
- no PRO internals;
- no marketing;
- the size limits;
- "Wrong → Right" traps.

A new feature goes into the file of its topic. Add a row to the requirement table in SKILL.md only if agents will
be asked for it directly. Remove what was removed upstream: stale content does more harm than missing content.

## 4. Bump and check

1. Set `verified` for the component in `maintainers/centrifugo/versions.json`, then run
   `python3 tools/sync_versions.py`. It
   rewrites the version lists in SKILL.md and README.md; lint fails while they are out of sync.
2. Run every check:

   ```bash
   python3 tools/lint.py                                # structure, size, links, wording, versions in sync
   sh tools/centrifugo/fetch_binaries.sh               # binaries of the verified OSS/PRO releases
   python3 tools/centrifugo/check_config_refs.py        # every option path and JSON config against configdoc / checkconfig
   python3 tools/centrifugo/check_config_refs.py --snapshot && python3 tools/centrifugo/check_coverage.py
   python3 tools/centrifugo/test_probe.py               # scripts/probe.py against the verified binary
   python3 tools/check_examples.py --skill centrifugo   # every marked example builds against the pinned SDK versions
   ```

3. Run the evals for the scenarios that touch the changed files. Run all of them for a Centrifugo minor
   release:

   ```bash
   python3 evals/harness/run.py --skill centrifugo --scenarios <ids or all> --arms baseline,skill --model haiku
   python3 evals/harness/report.py evals/centrifugo/results/<batch>.jsonl
   ```

   The skill arm must not regress against the previous `evals/centrifugo/RESULTS.md`. Investigate every failure: it is a
   skill gap, an SDK change or a harness problem. Update `evals/centrifugo/RESULTS.md`.
4. Log docs-vs-code mismatches you found in `maintainers/centrifugo/doc-mismatches.md`, and fix them on centrifugal.dev. Log only what the docs get wrong; a correct doc that leaves out details is fine.

## When a new feature appears

- Find out whether it is released, OSS or PRO, and experimental or stable.
- Add an eval scenario when agents are likely to get it wrong without the skill. Unfamiliar features are where
  the skill helps most: shared poll, map subscriptions and PRO capabilities each cut turns or cost by about half.
- Validate the scenario's checker against a hand-written reference solution before running agents on it.
