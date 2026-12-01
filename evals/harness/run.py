#!/usr/bin/env python3
"""Runs skill evaluation scenarios: each scenario x arm x repeat is one headless Claude Code run in a fresh
project, followed by the scenario's automatic checker.

  python3 evals/harness/run.py --skill centrifugo --scenarios all --arms baseline,skill --repeats 1 --model sonnet

Arms: baseline (no skill), skill (skills/<skill> copied to project/.claude/skills/<skill>).
Scenarios: evals/<skill>/scenarios/<id>/ (scenario.json, check.py, optional files/). The scenario's binary is
evals/<skill>/bin/<scenario.json "binary", or "centrifugo-pro" for edition pro, else "centrifugo"> on PATH as
`centrifugo` (any other name: on PATH under its own name), when it exists.
Results: evals/<skill>/results/<batch>.jsonl; run dirs under $SKILL_EVAL_DIR (default: skill-evals in the system
temp directory). $SKILL_EVAL_DENY_READ: comma-separated path globs the agent may not read (default: none), e.g.
your local checkouts of the SDKs, so agents cannot peek at sources outside the installed packages.
"""
import argparse
import concurrent.futures as cf
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
EVALS = os.path.dirname(HERE)
REPO = os.path.dirname(EVALS)
SKILL = 'centrifugo'  # --skill; main() sets the paths below
SKILL_DIR = SKILL_EVALS = SCEN_DIR = None
RUNS = os.environ.get('SKILL_EVAL_DIR', os.path.join(tempfile.gettempdir(), 'skill-evals'))
DENY_READ = ['Read(/%s)' % g if g.startswith('/') else 'Read(%s)' % g
             for g in (x.strip() for x in os.environ.get('SKILL_EVAL_DENY_READ', '').split(',')) if g]

BASH_CMDS = ['ls', 'cat', 'head', 'tail', 'mkdir', 'cp', 'mv', 'rm', 'echo', 'printf', 'touch', 'pwd', 'sed', 'grep',
             'find', 'wc', 'jq', 'test', 'which', 'env', 'sleep', 'kill', 'timeout', 'chmod', 'cd', 'tree',
             'diff', 'sort', 'uniq', 'xargs', 'tr', 'cut', 'awk', 'tee', 'lsof', 'ps', 'wait', 'true', 'bash', 'sh',
             'go', 'gofmt', 'python3', 'python', 'pip', 'pip3', '.venv/bin/python', '.venv/bin/pip', 'uv', 'python3.10', 'python3.11', 'python3.12',
             'python3.13', 'python3.14', 'python3.15',
             '/opt/homebrew/bin/python3', '/opt/homebrew/bin/python3.11', '/opt/homebrew/bin/python3.12',
             '/opt/homebrew/bin/python3.13', '/opt/homebrew/bin/python3.14', '/opt/homebrew/bin/python3.15',
             '/usr/local/bin/python3',
             'node', 'npm', 'npx', 'tsc', 'cargo', 'rustc', 'dotnet', 'dart', 'swift', 'php', 'composer', 'ruby',
             'gem', 'bundle', 'centrifugo', 'curl', 'openssl', 'base64', 'java', 'javac']
ALLOWED = ['Read', 'Write', 'Edit', 'Glob', 'Grep', 'Skill', 'TodoWrite'] + ['Bash(%s:*)' % c for c in BASH_CMDS]
DISALLOWED = ['WebFetch', 'WebSearch']

lock = threading.Lock()


def load_scenarios(names):
    all_ids = sorted(d for d in os.listdir(SCEN_DIR) if os.path.isfile(os.path.join(SCEN_DIR, d, 'scenario.json')))
    if names == 'all':
        return all_ids
    out = []
    for n in names.split(','):
        out += [i for i in all_ids if i == n or (n.endswith('*') and i.startswith(n[:-1]))]
    return out


def prepare(scen, arm, run_dir, slot):
    sdir = os.path.join(SCEN_DIR, scen)
    meta = json.load(open(os.path.join(sdir, 'scenario.json')))
    project = os.path.join(run_dir, 'project')
    if os.path.isdir(os.path.join(sdir, 'files')):
        shutil.copytree(os.path.join(sdir, 'files'), project)
    else:
        os.makedirs(project)
    os.makedirs(os.path.join(project, '.claude'), exist_ok=True)
    settings = {'permissions': {'deny': DENY_READ + ['WebFetch', 'WebSearch']}}
    json.dump(settings, open(os.path.join(project, '.claude', 'settings.json'), 'w'))
    if arm == 'skill':
        shutil.copytree(SKILL_DIR, os.path.join(project, '.claude', 'skills', SKILL))
    port = 31000 + slot * 100
    prompt = meta['prompt'].replace('{{PORT}}', str(port))
    prompt += ('\n\nWork only inside the current directory. You may run tools to build and test; '
               'if you start servers or background processes for testing, stop them before you finish. '
               'Ports %d-%d are free for your own testing. Do not ask questions: make reasonable choices.'
               % (port, port + 49))
    # The binary of the scenario's edition is on PATH as `centrifugo` (centrifugo skill: evals/centrifugo/bin).
    bindir = os.path.join(run_dir, 'bin')
    os.makedirs(bindir)
    name = meta.get('binary') or ('centrifugo-pro' if meta.get('edition') == 'pro' else 'centrifugo')
    src = os.path.join(SKILL_EVALS, 'bin', name)
    if os.path.exists(src):
        os.symlink(src, os.path.join(bindir, 'centrifugo' if name.startswith('centrifugo') else name))
    return meta, project, prompt, bindir


def run_agent(project, prompt, model, max_turns, timeout, bindir, run_dir):
    cmd = ['claude', '-p', prompt, '--model', model, '--output-format', 'stream-json', '--verbose',
           '--max-turns', str(max_turns), '--permission-mode', 'acceptEdits',
           '--allowedTools', *ALLOWED, '--disallowedTools', *DISALLOWED,
           '--no-session-persistence', '--strict-mcp-config', '--setting-sources', 'project']
    env = dict(os.environ, PATH=bindir + os.pathsep + os.environ['PATH'])
    t0 = time.time()
    timed_out = False
    with open(os.path.join(run_dir, 'transcript.jsonl'), 'w') as out:
        p = subprocess.Popen(cmd, cwd=project, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                             env=env, start_new_session=True)
        try:
            p.wait(timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            try:
                os.killpg(p.pid, 9)
            except Exception:
                pass
    return time.time() - t0, timed_out


def summarize(path):
    tools, result, skill_used, reads = {}, {}, False, []
    for line in open(path):
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get('type') == 'assistant':
            for c in ev.get('message', {}).get('content', []):
                if c.get('type') != 'tool_use':
                    continue
                name = c['name']
                inp = c.get('input', {})
                if name == 'Skill':
                    skill_used = True
                if name == 'Read' and '/skills/%s/' % SKILL in inp.get('file_path', ''):
                    skill_used = True
                    reads.append(os.path.basename(inp['file_path']))
                if name == 'Bash':
                    cmdline = inp.get('command', '')
                    if '.claude/skills/%s' % SKILL in cmdline:
                        skill_used = True
                    first = cmdline.split()[:1]
                    name = 'Bash:' + (first[0] if first else '')
                tools[name] = tools.get(name, 0) + 1
        if ev.get('type') == 'result':
            result = ev
    return {'turns': result.get('num_turns'), 'cost': result.get('total_cost_usd'),
            'duration_ms': result.get('duration_ms'), 'is_error': result.get('is_error'),
            'skill_used': skill_used, 'skill_reads': reads, 'tools': tools,
            'final_text': (result.get('result') or '')[-3000:]}


def check(scen, project, slot, run_dir):
    env = dict(os.environ, CHECK_PORT_BASE=str(31000 + slot * 100 + 50), CHECK_RUN_DIR=run_dir)
    try:
        r = subprocess.run([sys.executable, os.path.join(SCEN_DIR, scen, 'check.py'), project], capture_output=True,
                           text=True, timeout=600, env=env, cwd=os.path.join(SCEN_DIR, scen))
        out = (r.stdout + r.stderr).strip()
        return r.returncode == 0, out[-3000:]
    except subprocess.TimeoutExpired:
        return False, 'checker timeout'


def one(job, args, batch, results_path, slots):
    scen, arm, rep = job
    slot = slots.get()
    try:
        run_dir = os.path.join(RUNS, batch, '%s__%s__%d' % (scen, arm, rep))
        shutil.rmtree(run_dir, ignore_errors=True)
        os.makedirs(run_dir)
        meta, project, prompt, bindir = prepare(scen, arm, run_dir, slot)
        dur, timed_out = run_agent(project, prompt, args.model, meta.get('max_turns', args.max_turns),
                                   meta.get('timeout', args.timeout), bindir, run_dir)
        s = summarize(os.path.join(run_dir, 'transcript.jsonl'))
        ok, detail = check(scen, project, slot, run_dir)
        rec = dict(batch=batch, skill=SKILL, scenario=scen, arm=arm, rep=rep, model=args.model, passed=ok, check=detail,
                   wall_s=round(dur, 1), timed_out=timed_out, **s)
        with lock:
            with open(results_path, 'a') as f:
                f.write(json.dumps(rec) + '\n')
            print('%-28s %-8s #%d %s turns=%s cost=%s skill=%s  %s' % (
                scen, arm, rep, 'PASS' if ok else 'FAIL', s['turns'], s['cost'], s['skill_used'],
                detail.splitlines()[-1][:120] if detail else ''), flush=True)
    finally:
        slots.put(slot)


def main():
    global SKILL, SKILL_DIR, SKILL_EVALS, SCEN_DIR
    ap = argparse.ArgumentParser()
    ap.add_argument('--skill', default='centrifugo', help='skill under skills/; scenarios from evals/<skill>/scenarios')
    ap.add_argument('--scenarios', default='all')
    ap.add_argument('--arms', default='baseline,skill')
    ap.add_argument('--repeats', type=int, default=1)
    ap.add_argument('--model', default='sonnet')
    ap.add_argument('--max-turns', type=int, default=60)
    ap.add_argument('--timeout', type=int, default=1200)
    ap.add_argument('--parallel', type=int, default=3)
    ap.add_argument('--tag', default='')
    args = ap.parse_args()
    SKILL = args.skill
    SKILL_DIR = os.path.join(REPO, 'skills', SKILL)
    SKILL_EVALS = os.path.join(EVALS, SKILL)
    SCEN_DIR = os.path.join(SKILL_EVALS, 'scenarios')
    if not os.path.isfile(os.path.join(SKILL_DIR, 'SKILL.md')) or not os.path.isdir(SCEN_DIR):
        sys.exit('no skills/%s/SKILL.md or evals/%s/scenarios/' % (SKILL, SKILL))
    import queue
    slots = queue.Queue()
    for i in range(args.parallel):
        slots.put(i)
    batch = time.strftime('%Y%m%d-%H%M%S') + ('-' + args.tag if args.tag else '')
    os.makedirs(os.path.join(SKILL_EVALS, 'results'), exist_ok=True)
    results_path = os.path.join(SKILL_EVALS, 'results', batch + '.jsonl')
    jobs = [(s, a, r) for r in range(args.repeats) for s in load_scenarios(args.scenarios)
            for a in args.arms.split(',')]
    print('batch %s: %d runs -> %s' % (batch, len(jobs), results_path), flush=True)
    with cf.ThreadPoolExecutor(args.parallel) as ex:
        futs = [ex.submit(one, j, args, batch, results_path, slots) for j in jobs]
        for f in futs:
            f.result()


if __name__ == '__main__':
    main()
