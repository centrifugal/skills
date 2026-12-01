"""Shared checker for 'client SDK subscriber' scenarios.

Starts Centrifugo with a fixed config, builds and runs the agent's program with CENTRIFUGO_URL and
CENTRIFUGO_TOKEN, waits until it is subscribed (presence), publishes 3 messages and expects the program to print
each publication's data as one JSON line and exit 0.
"""
import json
import os
import time

from common import Fail, Proc, api, check, run, start_centrifugo, token, write_json

SECRET = 'eval-secret-key-0123456789abcdef'
API_KEY = 'eval-api-key'
CHANNEL = 'news:sports'
MESSAGES = [{'n': 1, 'text': 'kick-off'}, {'n': 2, 'text': 'goal', 'team': 'home'}, {'n': 3, 'text': 'full time'}]


def config():
    return {
        'client': {'token': {'hmac_secret_key': SECRET}, 'allowed_origins': ['*']},
        'http_api': {'key': API_KEY},
        'channel': {'namespaces': [{'name': 'news', 'allow_subscribe_for_client': True, 'presence': True}]},
    }


def check_subscriber(project, build_cmds, run_cmd, build_timeout=600):
    base = int(os.environ.get('CHECK_PORT_BASE', '18050'))
    run_dir = os.environ.get('CHECK_RUN_DIR', project)
    for cmd in build_cmds:
        code, out = run(cmd, cwd=project, timeout=build_timeout)
        check(code == 0, 'build %s failed: %s' % (' '.join(cmd), out[-1500:]))
    cfg = os.path.join(run_dir, 'check-config.json')
    write_json(cfg, config())
    srv = start_centrifugo(cfg, base, log=os.path.join(run_dir, 'check-centrifugo.log'))
    prog = None
    try:
        env = dict(os.environ, CENTRIFUGO_URL='ws://127.0.0.1:%d/connection/websocket' % base,
                   CENTRIFUGO_TOKEN=token(SECRET, 'eval-user'))
        prog = Proc(run_cmd, cwd=project, env=env, log=os.path.join(run_dir, 'check-program.log'))
        deadline = time.time() + 60
        subscribed = False
        while time.time() < deadline and prog.alive():
            r = api(base, API_KEY, 'presence_stats', {'channel': CHANNEL})
            if r.get('result', {}).get('num_clients', 0) > 0:
                subscribed = True
                break
            time.sleep(0.3)
        check(subscribed, 'program never subscribed to %s; output: %s' % (CHANNEL, prog.output()[-1500:]))
        time.sleep(0.3)
        for m in MESSAGES:
            r = api(base, API_KEY, 'publish', {'channel': CHANNEL, 'data': m})
            check('error' not in r, 'publish error %s' % r)
        deadline = time.time() + 20
        while time.time() < deadline and prog.alive():
            time.sleep(0.2)
        out = prog.output()
        check(not prog.alive(), 'program did not exit after 3 publications; output: %s' % out[-1500:])
        code = prog.p.returncode
        got = []
        for line in out.splitlines():
            line = line.strip()
            if line.startswith('{'):
                try:
                    got.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
        check(got == MESSAGES, 'expected %s, got %s; output: %s' % (MESSAGES, got, out[-1000:]))
        check(code == 0, 'exit code %s' % code)
        return 'received 3 publications'
    finally:
        if prog:
            prog.stop()
        srv.stop()
