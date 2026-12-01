#!/usr/bin/env python3
"""Does a skill trigger on the right prompts? Runs each query of evals/<skill>/trigger/queries.json in a scratch
project that has ALL skills of skills/ installed (so the other skills act as near-misses), for a few turns, and
records whether this skill was loaded (the Skill tool called for it, or one of its files read).

  python3 evals/harness/run_trigger.py --skill centrifugo [--model sonnet] [--runs 3]

A query counts as correct when its trigger rate is on the right side of 0.5.
Results: evals/<skill>/trigger/results-<model>.json.
"""
import argparse
import concurrent.futures as cf
import json
import os
import shutil
import subprocess
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
EVALS = os.path.dirname(HERE)
REPO = os.path.dirname(EVALS)
SKILLS = os.path.join(REPO, 'skills')
TMP = os.environ.get('SKILL_EVAL_TMP', tempfile.gettempdir())
# Comma-separated path globs the agent may not read, e.g. your local checkouts of the SDKs (see evals/README.md).
DENY_READ = ['Read(/%s)' % g if g.startswith('/') else 'Read(%s)' % g
             for g in (x.strip() for x in os.environ.get('SKILL_EVAL_DENY_READ', '').split(',')) if g]


def loaded(ev, skill):
    if ev.get('type') != 'assistant':
        return False
    for c in ev['message'].get('content', []):
        if c.get('type') != 'tool_use':
            continue
        inp = c.get('input', {})
        if c['name'] == 'Skill' and str(inp.get('skill', inp.get('command', ''))).split(':')[-1].lstrip('/') == skill:
            return True
        if c['name'] != 'Skill' and 'skills/%s/' % skill in json.dumps(inp):
            return True
    return False


def one(q, skill, model):
    os.makedirs(TMP, exist_ok=True)
    d = tempfile.mkdtemp(prefix='trig-', dir=TMP)
    for s in sorted(os.listdir(SKILLS)):
        if os.path.isfile(os.path.join(SKILLS, s, 'SKILL.md')):
            shutil.copytree(os.path.join(SKILLS, s), os.path.join(d, '.claude', 'skills', s))
    json.dump({'permissions': {'deny': DENY_READ + ['Bash', 'Write', 'Edit', 'WebFetch', 'WebSearch']}},
              open(os.path.join(d, '.claude', 'settings.json'), 'w'))
    r = subprocess.run(['claude', '-p', q, '--model', model, '--output-format', 'stream-json', '--verbose',
                        '--max-turns', '3', '--no-session-persistence', '--strict-mcp-config',
                        '--setting-sources', 'project', '--allowedTools', 'Skill', 'Read', 'Glob', 'Grep'],
                       cwd=d, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=300)
    used = False
    for line in r.stdout.splitlines():
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        used = used or loaded(ev, skill)
    shutil.rmtree(d, ignore_errors=True)
    return used


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--skill', default='centrifugo')
    ap.add_argument('--model', default='sonnet')
    ap.add_argument('--runs', type=int, default=3)
    ap.add_argument('--parallel', type=int, default=4)
    args = ap.parse_args()
    tdir = os.path.join(EVALS, args.skill, 'trigger')
    qs = json.load(open(os.path.join(tdir, 'queries.json')))
    jobs = [(i, k) for i in range(len(qs)) for k in range(args.runs)]
    res = {}
    with cf.ThreadPoolExecutor(args.parallel) as ex:
        for (i, k), used in zip(jobs, ex.map(lambda j: one(qs[j[0]]['q'], args.skill, args.model), jobs)):
            res.setdefault(i, []).append(used)
    ok, out = 0, []
    for i, q in enumerate(qs):
        rate = sum(res[i]) / len(res[i])
        good = (rate >= 0.5) == q['trigger']
        ok += good
        out.append({'q': q['q'], 'should_trigger': q['trigger'], 'trigger_rate': rate, 'ok': good})
        print('%s %.2f %-5s %s' % ('OK ' if good else 'BAD', rate, q['trigger'], q['q']))
    print('%d/%d correct' % (ok, len(qs)))
    json.dump(out, open(os.path.join(tdir, 'results-%s.json' % args.model), 'w'), indent=1)


if __name__ == '__main__':
    main()
