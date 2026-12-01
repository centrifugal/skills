import json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))
from common import *

SECRET = 'sp-secret-0123456789abcdef0123456'

def main(project):
    base = int(os.environ.get('CHECK_PORT_BASE', '18050'))
    run_dir = os.environ.get('CHECK_RUN_DIR', project)
    bport = base + 8
    for f in ('backend.mjs', 'watch.mjs', 'config.json'):
        check(os.path.exists(os.path.join(project, f)), f + ' missing')
    txt = open(os.path.join(project, 'config.json')).read().replace('127.0.0.1:3002', '127.0.0.1:%d' % bport).replace('localhost:3002', '127.0.0.1:%d' % bport)
    cfg = os.path.join(run_dir, 'check-config.json'); open(cfg, 'w').write(txt)
    code, out = run([BIN['oss'], 'checkconfig', '--strict', '-c', cfg])
    check(code == 0, 'checkconfig --strict failed: ' + out[-800:])
    json.dump({'p1': 1, 'p2': 2}, open(os.path.join(project, 'likes.json'), 'w'))
    be = Proc(['node', 'backend.mjs'], cwd=project, env=dict(os.environ, BACKEND_PORT=str(bport)), log=os.path.join(run_dir, 'check-backend.log'))
    check(wait_port(bport), 'backend did not listen: ' + be.output()[-600:])
    srv = start_centrifugo(cfg, base, log=os.path.join(run_dir, 'check-centrifugo.log'))
    w = None
    try:
        env = dict(os.environ, CENTRIFUGO_URL='ws://127.0.0.1:%d/connection/websocket' % base,
                   CENTRIFUGO_TOKEN=token(SECRET, 'viewer'), SIGN_URL='http://127.0.0.1:%d/sign' % bport)
        w = Proc(['node', 'watch.mjs'], cwd=project, env=env, log=os.path.join(run_dir, 'check-watch.log'))
        deadline = time.time() + 15
        while time.time() < deadline and 'p2 2' not in w.output():
            time.sleep(0.3)
        check('p1 1' in w.output() and 'p2 2' in w.output(), 'initial values not printed: %s' % w.output()[-800:])
        json.dump({'p1': 1, 'p2': 5}, open(os.path.join(project, 'likes.json'), 'w'))
        t0 = time.time()
        while time.time() < t0 + 10 and w.alive():
            time.sleep(0.2)
        check('p2 5' in w.output(), 'change not delivered within 10 s: %s' % w.output()[-800:])
        check(not w.alive() and w.p.returncode == 0, 'watch.mjs did not exit 0')
        return 'shared poll change delivered in %.1f s' % (time.time() - t0)
    finally:
        if w: w.stop()
        srv.stop(); be.stop()

main_wrapper(main)
