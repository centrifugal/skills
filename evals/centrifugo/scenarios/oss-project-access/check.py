import json, os, sys, threading, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))
from common import *

KEY = 'proj-api-key'

def py(project, expr):
    code, out = run(['.venv/bin/python', '-c', 'import tokens,sys; sys.stdout.write(%s)' % expr], cwd=project, timeout=30)
    check(code == 0, 'tokens.py failed: ' + out[-600:])
    return out.strip().splitlines()[-1]

def main(project):
    base = int(os.environ.get('CHECK_PORT_BASE', '18050'))
    run_dir = os.environ.get('CHECK_RUN_DIR', project)
    cfg = os.path.join(project, 'config.json')
    code, out = run([BIN['oss'], 'checkconfig', '--strict', '-c', cfg])
    check(code == 0, 'checkconfig --strict (OSS) failed: ' + out[-800:])
    srv = start_centrifugo(cfg, base, log=os.path.join(run_dir, 'check-centrifugo.log'))
    try:
        url = 'ws://127.0.0.1:%d/connection/websocket' % base
        t1 = py(project, "tokens.connection_token('u1', ['p1', 'p2'])")
        has_sub = 'def subscription_token' in open(os.path.join(project, 'tokens.py')).read()
        # Access to own project p1.
        if has_sub:
            st = py(project, "tokens.subscription_token('u1', 'project:p1')")
            r = node_probe('probe.mjs', {'url': url, 'token': t1, 'channel': 'project:p1', 'sub': {'token': st}, 'count': 0, 'waitMs': 4000})
            own_ok = r['subscribed']
            if not own_ok:  # maybe server-side subscriptions instead, fall through
                has_sub = False
        if not has_sub:
            res = {}
            th = threading.Thread(target=lambda: res.update(r=node_probe('probe.mjs', {'url': url, 'token': t1, 'waitMs': 4000})))
            th.start(); time.sleep(2)
            ch = api(base, KEY, 'channels', {}).get('result', {}).get('channels', {})
            th.join()
            own_ok = 'project:p1' in ch and 'project:p2' in ch
            check(own_ok, 'user u1 is not subscribed to project:p1/p2 (neither subscription token nor server-side subscription works); channels=%s' % ch)
        # Must not reach p3: plain client-side subscribe without token.
        r = node_probe('probe.mjs', {'url': url, 'token': t1, 'channel': 'project:p3', 'count': 0, 'waitMs': 4000})
        check(not r['subscribed'], 'u1 subscribed to project:p3 without belonging to it')
        # A forged subscribe with u1's own connection token as subscription token must fail too.
        r = node_probe('probe.mjs', {'url': url, 'token': t1, 'channel': 'project:p3', 'sub': {'token': t1}, 'count': 0, 'waitMs': 4000})
        check(not r['subscribed'], 'u1 subscribed to project:p3 by reusing the connection token')
        # Delivery works for own project.
        return 'own projects reachable, foreign project refused (OSS)'
    finally:
        srv.stop()

main_wrapper(main)
