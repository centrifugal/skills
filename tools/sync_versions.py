#!/usr/bin/env python3
"""Writes each skill's verified versions (maintainers/<skill>/versions.json) into its version lists:

- skills/<skill>/SKILL.md between <!-- versions:start --> and <!-- versions:end -->;
- README.md between <!-- versions:<skill>:start --> and <!-- versions:<skill>:end -->.

A file without the markers is left alone. tools/<skill>/versions_blocks.py `blocks(components)` renders the text
(keys 'skill' and 'readme'); without it every component is listed as `display verified`. `--check` exits 1 if
anything is out of sync (lint runs it).

  python3 tools/sync_versions.py [--check] [--skill centrifugo]
"""
import argparse
import importlib.util
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import skills  # noqa: E402

REPO = skills.REPO


def default_blocks(c):
    line = ', '.join('%s %s' % (v.get('display', k), v['verified']) for k, v in c.items())
    return {'skill': '- Verified against: %s.' % line,
            'readme': '| Component | Version |\n|---|---|\n' + '\n'.join(
                '| %s | %s |' % (v.get('display', k), v['verified']) for k, v in c.items())}


def blocks(skill):
    c = skills.versions(skill)
    mod = os.path.join(skills.tools_dir(skill), 'versions_blocks.py')
    if os.path.exists(mod):
        spec = importlib.util.spec_from_file_location('versions_blocks_' + skill.replace('-', '_'), mod)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        b = m.blocks(c)
    else:
        b = default_blocks(c)
    return {(os.path.join(skills.skill_dir(skill), 'SKILL.md'), 'versions'): b['skill'],
            (os.path.join(REPO, 'README.md'), 'versions:' + skill): b['readme']}


def wrap(text, width=80):
    out = []
    for line in text.split('\n'):
        if line.startswith('|') or len(line) <= width:
            out.append(line)
            continue
        indent = '  ' if line.startswith('- ') or line.startswith('  ') else ''
        cur = ''
        for w in line.split(' '):
            if cur and len(cur) + 1 + len(w) > width:
                out.append(cur)
                cur = indent + w
            else:
                cur = (cur + ' ' + w) if cur else w
        out.append(cur)
    return '\n'.join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--check', action='store_true', help='only report; exit 1 when out of sync')
    ap.add_argument('--skill', help='comma separated skills (default: all with a versions.json)')
    args = ap.parse_args()
    bad, synced = [], 0
    for skill in skills.select(args.skill):
        if skills.versions(skill) is None:
            continue
        for (path, marker), body in blocks(skill).items():
            text = open(path).read()
            m = re.search(r'(<!-- %s:start -->\n)(.*?)(<!-- %s:end -->)' % (re.escape(marker), re.escape(marker)),
                          text, re.S)
            if not m:
                continue
            synced += 1
            body = wrap(body) + '\n'
            if m.group(2) != body:
                if args.check:
                    bad.append('%s: versions out of sync with maintainers/%s/versions.json (run tools/sync_versions.py)'
                               % (os.path.relpath(path, REPO), skill))
                else:
                    open(path, 'w').write(text[:m.start(2)] + body + text[m.end(2):])
                    print('updated', os.path.relpath(path, REPO))
    for b in bad:
        print('ERROR ' + b)
    if not bad:
        print('%d version lists in sync' % synced)
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
