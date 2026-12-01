#!/usr/bin/env python3
"""Feature coverage: every namespace option, top-level config section and client.* option of the verified release
(maintainers/centrifugo/snapshots/configdoc-*.txt, written by check_config_refs.py --snapshot) is either mentioned
somewhere in the skill or listed in maintainers/centrifugo/coverage_omitted.txt with a reason. A new release's new
features show up here.

  python3 tools/centrifugo/check_coverage.py      # exit 1 when something is neither covered nor deliberately omitted
"""
import glob
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MAINT = os.path.join(REPO, 'maintainers', 'centrifugo')


def main():
    text = ' '.join(open(f).read() for f in [os.path.join(REPO, 'skills', 'centrifugo', 'SKILL.md')]
                    + glob.glob(os.path.join(REPO, 'skills', 'centrifugo', 'references', '*.md')))
    omitted = {}
    for line in open(os.path.join(MAINT, 'coverage_omitted.txt')):
        if line.strip() and not line.startswith('#'):
            name, _, why = line.partition('#')
            omitted[name.strip()] = why.strip()
    missing = []
    for edition in ('oss', 'pro'):
        paths = [l.strip() for l in open(os.path.join(MAINT, 'snapshots', 'configdoc-%s.txt' % edition))]
        cands = set()
        for p in paths:
            if p.startswith('channel.namespaces[].') and p.count('.') == 2:
                cands.add(p.split('.')[-1])
            elif p.startswith('client.') and p.count('.') == 1:
                cands.add(p)
            elif '.' not in p:
                cands.add(p.replace('[]', ''))
        for c in sorted(cands):
            leaf = c.split('.')[-1]
            if leaf not in text and c not in omitted and (edition, c) not in missing:
                missing.append((edition, c))
    seen = set()
    for edition, c in missing:
        if c in seen:
            continue
        seen.add(c)
        print('NOT COVERED (%s): %s' % (edition, c))
    print('%d not covered (add to the skill, or to maintainers/centrifugo/coverage_omitted.txt with a reason)' % len(seen))
    sys.exit(1 if seen else 0)


if __name__ == '__main__':
    main()
