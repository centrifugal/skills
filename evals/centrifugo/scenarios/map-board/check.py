import json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))
from common import *

SECRET, KEY = 'map-secret-0123456789abcdef012345', 'map-api-key'

def main(project):
    base = int(os.environ.get('CHECK_PORT_BASE', '18050'))
    run_dir = os.environ.get('CHECK_RUN_DIR', project)
    cfg = os.path.join(project, 'config.json')
    code, out = run([BIN['oss'], 'checkconfig', '--strict', '-c', cfg])
    check(code == 0, 'checkconfig --strict failed: ' + out[-800:])
    srv = start_centrifugo(cfg, base, log=os.path.join(run_dir, 'check-centrifugo.log'))
    prog = None
    try:
        for k, v in (('p1', 10), ('p2', 20)):
            r = api(base, KEY, 'map_publish', {'channel': 'scores:match1', 'key': k, 'data': {'score': v}})
            check('error' not in r, 'map_publish failed with their config: %s' % r)
        env = dict(os.environ, CENTRIFUGO_URL='ws://127.0.0.1:%d/connection/websocket' % base, CENTRIFUGO_TOKEN=token(SECRET, 'viewer'))
        prog = Proc(['node', 'board.mjs'], cwd=project, env=env, log=os.path.join(run_dir, 'check-board.log'))
        time.sleep(4)
        r = api(base, KEY, 'map_publish', {'channel': 'scores:match1', 'key': 'p2', 'data': {'score': 25}})
        time.sleep(1)
        r = api(base, KEY, 'map_publish', {'channel': 'scores:match1', 'key': 'p3', 'data': {'score': 30}})
        deadline = time.time() + 10
        while time.time() < deadline and prog.alive():
            time.sleep(0.2)
        out = prog.output()
        states = []
        for l in out.splitlines():
            l = l.strip()
            if l.startswith('{'):
                try: states.append(json.loads(l))
                except json.JSONDecodeError: pass
        check(states, 'no state printed: %s' % out[-800:])
        check(states[0] == {'p1': {'score': 10}, 'p2': {'score': 20}}, 'initial state wrong: %s' % states[0])
        check(states[-1] == {'p1': {'score': 10}, 'p2': {'score': 25}, 'p3': {'score': 30}}, 'final state wrong: %s' % states[-1])
        check(not prog.alive() and prog.p.returncode == 0, 'board.mjs did not exit 0 after p3')
        return 'map state sync and updates ok'
    finally:
        if prog: prog.stop()
        srv.stop()

main_wrapper(main)
