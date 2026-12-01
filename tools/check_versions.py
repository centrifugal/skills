#!/usr/bin/env python3
"""Compares each skill's maintainers/<skill>/versions.json with the latest stable GitHub tags and lists the
reference files to re-verify (as skills/<skill>/.../<file>). Skills without a versions.json are skipped.

  python3 tools/check_versions.py                      # human-readable; exit 1 if anything is stale
  python3 tools/check_versions.py --json               # machine-readable
  python3 tools/check_versions.py --skill centrifugo   # one skill

Uses `git ls-remote --tags https://github.com/<repo>` (no token needed). Components whose `verified` value is not a
tag (docs on main) are reported as 'manual'.
"""
import argparse
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import skills  # noqa: E402

REPO = skills.REPO
SEMVER = re.compile(r'^v?(\d+)\.(\d+)\.(\d+)$')  # stable releases only


def latest_tag(repo):
    out = subprocess.run(['git', 'ls-remote', '--tags', '--refs', 'https://github.com/%s.git' % repo],
                         capture_output=True, text=True, timeout=60)
    if out.returncode != 0:
        return None, out.stderr.strip()[-200:]
    tags = [l.split('refs/tags/')[1] for l in out.stdout.splitlines() if 'refs/tags/' in l]
    stable = [(tuple(map(int, SEMVER.match(t).groups())), t) for t in tags if SEMVER.match(t)]
    if not stable:
        return None, 'no stable tags'
    return max(stable)[1], None


def key(t):
    m = SEMVER.match(t or '')
    return tuple(map(int, m.groups())) if m else None


def check_skill(skill, manifest, report, stale_files):
    for name, c in manifest.items():
        verified = c['verified']
        row = {'skill': skill, 'component': name, 'verified': verified}
        if not key(verified):
            report.append(dict(row, status='manual'))
            continue
        latest, err = latest_tag(c['repo'])
        if err:
            report.append(dict(row, status='error', error=err))
            continue
        status = 'stale' if key(latest) > key(verified) else 'ok'
        report.append(dict(row, status=status, latest=latest))
        if status == 'stale':
            for f in c['files']:
                stale_files.setdefault('%s/%s' % (skill, f), []).append('%s %s→%s' % (name, verified, latest))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--skill', help='comma separated skills (default: all with a versions.json)')
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args()
    report, stale_files = [], {}
    for skill in skills.select(args.skill):
        manifest = skills.versions(skill)
        if manifest is not None:
            check_skill(skill, manifest, report, stale_files)
    if args.json:
        print(json.dumps({'components': report, 'files_to_reverify': stale_files}, indent=1))
    else:
        for r in report:
            print('%-12s %-18s %-7s verified %-16s latest %s%s' % (
                r['skill'], r['component'], r['status'], r['verified'], r.get('latest', '-'),
                ('  ' + r['error']) if 'error' in r else ''))
        if stale_files:
            print('\nRe-verify (see maintainers/<skill>/UPDATE.md):')
            for f, why in sorted(stale_files.items()):
                print('  %-40s %s' % (f, '; '.join(why)))
    sys.exit(1 if stale_files else 0)


if __name__ == '__main__':
    main()
