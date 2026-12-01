import os, sys, threading, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))
from common import *

SECRET, KEY = 'mod-secret-0123456789abcdef012345', 'mod-api-key'

def main(project):
    base = int(os.environ.get('CHECK_PORT_BASE', '18050'))
    run_dir = os.environ.get('CHECK_RUN_DIR', project)
    cfg = os.path.join(run_dir, 'check-config.json')
    write_json(cfg, {'client': {'token': {'hmac_secret_key': SECRET}}, 'http_api': {'key': KEY}})
    srv = start_centrifugo(cfg, base, edition='pro', log=os.path.join(run_dir, 'check-centrifugo.log'))
    env = {'CENTRIFUGO_API_URL': 'http://127.0.0.1:%d/api' % base, 'CENTRIFUGO_API_KEY': KEY}
    adm = lambda *a: run(['.venv/bin/python', 'admin.py', *a], cwd=project, env=env, timeout=30)
    try:
        url = 'ws://127.0.0.1:%d/connection/websocket' % base
        res = {}
        th = threading.Thread(target=lambda: res.update(r=node_probe('probe.mjs', {'url': url, 'token': token(SECRET, 'u1'), 'waitMs': 8000}, timeout=30)))
        th.start(); time.sleep(2)
        code, out = adm('online', 'u1')
        check(code == 0, 'online failed: ' + out[-600:])
        last = out.strip().splitlines()[-1].strip() if out.strip() else ''
        check(last == '1', 'online u1 should print 1, got %r' % out[-300:])
        code, out = adm('online', 'nobody')
        check(code == 0 and out.strip().splitlines()[-1].strip() == '0', 'online for an absent user should print 0, got %r' % out[-300:])
        code, out = adm('block', 'u1', '60')
        check(code == 0, 'block failed: ' + out[-600:])
        th.join()
        r = res['r']
        check(r['disconnect'] is not None and r['disconnect']['reason'] != 'disconnect called',
              'blocked user was not disconnected: %s' % r)
        r = node_probe('probe.mjs', {'url': url, 'token': token(SECRET, 'u1'), 'waitMs': 3000, 'exitOnConnect': True})
        check(not r['connected'], 'blocked user could connect again')
        code, out = adm('unblock', 'u1')
        check(code == 0, 'unblock failed: ' + out[-600:])
        time.sleep(0.5)
        r = node_probe('probe.mjs', {'url': url, 'token': token(SECRET, 'u1'), 'waitMs': 3000, 'exitOnConnect': True})
        check(r['connected'], 'user could not connect after unblock: %s' % r)
        return 'online, block (disconnect + deny), unblock ok on PRO'
    finally:
        srv.stop()

main_wrapper(main)
