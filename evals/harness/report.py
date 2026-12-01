#!/usr/bin/env python3
"""Aggregates eval results: per scenario and arm, solved runs, median turns and cost; totals per arm.

  python3 evals/harness/report.py evals/<skill>/results/<batch>.jsonl [more.jsonl ...]
  python3 evals/harness/report.py --skill centrifugo      # the newest batch of that skill
"""
import glob
import json
import os
import statistics
import sys
from collections import defaultdict

EVALS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def fmt(x, d=2):
    return '-' if x is None else ('%.*f' % (d, x) if isinstance(x, float) else str(x))


def main():
    argv = sys.argv[1:]
    skill = 'centrifugo'
    if '--skill' in argv:
        i = argv.index('--skill')
        skill = argv[i + 1]
        del argv[i:i + 2]
    files = [a for a in argv if not a.startswith('--')]
    if not files:
        found = sorted(glob.glob(os.path.join(EVALS, skill, 'results', '*.jsonl')))
        if not found:
            sys.exit('no results in evals/%s/results/' % skill)
        files = found[-1:]
        print('report of %s' % os.path.relpath(files[0], os.path.dirname(EVALS)))
    recs = [json.loads(l) for f in files for l in open(f) if l.strip()]
    by = defaultdict(list)
    for r in recs:
        by[(r['scenario'], r['arm'], r.get('model', '?'))].append(r)
    arms = sorted({k[1] for k in by})
    models = sorted({k[2] for k in by})
    scen = sorted({k[0] for k in by})
    for m in models:
        print('\n### model: %s\n' % m)
        print('| scenario | ' + ' | '.join('%s solved | turns | $' % a for a in arms) + ' |')
        print('|---|' + '---|---|---|' * len(arms))
        tot = {a: [0, 0, [], []] for a in arms}
        for s in scen:
            row = [s]
            for a in arms:
                rs = by.get((s, a, m), [])
                ok = sum(1 for r in rs if r['passed'])
                tot[a][0] += ok
                tot[a][1] += len(rs)
                tot[a][2] += [r.get('turns') for r in rs]
                tot[a][3] += [r.get('cost') for r in rs]
                row += ['%d/%d' % (ok, len(rs)) if rs else '-', fmt(med([r.get('turns') for r in rs]), 0),
                        fmt(med([r.get('cost') for r in rs]))]
            print('| ' + ' | '.join(row) + ' |')
        row = ['**total**']
        for a in arms:
            t = tot[a]
            row += ['**%d/%d**' % (t[0], t[1]), fmt(med(t[2]), 0),
                    fmt(sum(c for c in t[3] if c is not None))]
        print('| ' + ' | '.join(row) + ' |')
    fails = [r for r in recs if not r['passed']]
    if fails:
        print('\nFailures:')
        for r in fails:
            line = (r.get('check') or '').strip().splitlines()
            print('- %s / %s #%s: %s' % (r['scenario'], r['arm'], r['rep'], (line[-1] if line else '')[:300]))


if __name__ == '__main__':
    main()
