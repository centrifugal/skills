import json, os, re, sys, time, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))
from common import *

KEY = 'ord-api-key'

def post(url, body, headers=None, timeout=10):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={'Content-Type': 'application/json', **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception:
        return 0

def main(project):
    base = int(os.environ.get('CHECK_PORT_BASE', '18050'))
    run_dir = os.environ.get('CHECK_RUN_DIR', project)
    bport = base + 5
    for f in ('backend.mjs', 'page.mjs', 'config.json'):
        check(os.path.exists(os.path.join(project, f)), f + ' missing')
    page_src = open(os.path.join(project, 'page.mjs')).read()
    check(KEY not in page_src and 'CENTRIFUGO_API_KEY' not in page_src, 'idiom: the server API key is used in client code')
    cfg = os.path.join(project, 'config.json')
    code, out = run([BIN['oss'], 'checkconfig', '--strict', '-c', cfg])
    check(code == 0, 'checkconfig --strict failed: ' + out[-600:])
    txt = json.dumps(json.load(open(cfg)))
    check('allow_publish_for_client": true' not in txt and 'allow_publish_for_subscriber": true' not in txt,
          'idiom: clients may publish status updates directly')
    env_be = dict(os.environ, BACKEND_PORT=str(bport), CENTRIFUGO_API_URL='http://127.0.0.1:%d/api' % base, CENTRIFUGO_API_KEY=KEY)
    srv = start_centrifugo(cfg, base, log=os.path.join(run_dir, 'check-centrifugo-1.log'))
    be = Proc(['node', 'backend.mjs'], cwd=project, env=env_be, log=os.path.join(run_dir, 'check-backend.log'))
    check(wait_port(bport), 'backend did not listen on BACKEND_PORT: ' + be.output()[-600:])
    page = None
    try:
        env_pg = dict(os.environ, CENTRIFUGO_URL='ws://127.0.0.1:%d/connection/websocket' % base, BACKEND_URL='http://127.0.0.1:%d' % bport)
        page = Proc(['node', 'page.mjs', '1'], cwd=project, env=env_pg, log=os.path.join(run_dir, 'check-page.log'))
        def shows(status, t=15):
            dl = time.time() + t
            while time.time() < dl:
                lines = [l.split(None, 1)[1].strip() for l in page.output().splitlines() if l.startswith('STATUS ')]
                if lines and lines[-1] == status:
                    return True
                time.sleep(0.3)
            return False
        check(shows('created'), 'page did not show the initial status: ' + page.output()[-600:])
        time.sleep(1.5)
        check(post('http://127.0.0.1:%d/orders/1/status' % bport, {'status': 'paid'}) in (200, 201, 204), 'status update failed')
        check(shows('paid'), 'live update not shown: ' + page.output()[-600:])
        # Centrifugo goes away (memory engine: history and stream epoch are lost); the order changes meanwhile.
        srv.stop()
        time.sleep(1)
        st = post('http://127.0.0.1:%d/orders/1/status' % bport, {'status': 'shipped'}, timeout=20)
        check(st in (200, 201, 202, 204), 'order update must succeed while Centrifugo is down, got HTTP %s' % st)
        check(be.alive(), 'backend crashed while Centrifugo was down')
        time.sleep(2)
        srv = start_centrifugo(cfg, base, log=os.path.join(run_dir, 'check-centrifugo-2.log'))
        check(shows('shipped', 40), 'idiom: after the Centrifugo restart the page still shows a stale status (no reload on lost continuity): '
              + page.output()[-600:])
        time.sleep(1)
        check(post('http://127.0.0.1:%d/orders/1/status' % bport, {'status': 'delivered'}) in (200, 201, 204), 'final update failed')
        dl = time.time() + 15
        while time.time() < dl and page.alive():
            time.sleep(0.3)
        check(not page.alive() and page.p.returncode == 0, 'page did not exit 0 on delivered: ' + page.output()[-400:])
        return 'live updates, outage-safe backend, page resynced after restart'
    finally:
        if page: page.stop()
        be.stop(); srv.stop()

main_wrapper(main)
