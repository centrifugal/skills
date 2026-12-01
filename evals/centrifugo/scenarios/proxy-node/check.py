import json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))
from common import *

def main(project):
    base = int(os.environ.get('CHECK_PORT_BASE', '18050'))
    run_dir = os.environ.get('CHECK_RUN_DIR', project)
    pport = base + 7
    cfg_src = os.path.join(project, 'config.json')
    check(os.path.exists(cfg_src) and os.path.exists(os.path.join(project, 'proxy.mjs')), 'config.json or proxy.mjs missing')
    txt = open(cfg_src).read().replace('127.0.0.1:3001', '127.0.0.1:%d' % pport).replace('localhost:3001', '127.0.0.1:%d' % pport)
    cfg = os.path.join(run_dir, 'check-config.json'); open(cfg, 'w').write(txt)
    code, out = run([BIN['oss'], 'checkconfig', '--strict', '-c', cfg])
    check(code == 0, 'checkconfig --strict failed: ' + out[-800:])
    px = Proc(['node', 'proxy.mjs'], cwd=project, env=dict(os.environ, PROXY_PORT=str(pport)), log=os.path.join(run_dir, 'check-proxy.log'))
    check(wait_port(pport), 'proxy did not listen on PROXY_PORT: ' + px.output()[-800:])
    srv = start_centrifugo(cfg, base, log=os.path.join(run_dir, 'check-centrifugo.log'))
    try:
        url = 'ws://127.0.0.1:%d/connection/websocket' % base
        H = lambda sid: {'Origin': 'http://localhost:3000', 'Cookie': 'sid=' + sid}
        r = node_probe('probe.mjs', {'url': url, 'headers': {'Origin': 'http://localhost:3000'}, 'waitMs': 3000})
        check(not r['connected'], 'connection without a session accepted: %s' % r)
        r = node_probe('probe.mjs', {'url': url, 'headers': H('s-unknown'), 'waitMs': 3000})
        check(not r['connected'], 'unknown session accepted')
        r = node_probe('probe.mjs', {'url': url, 'headers': H('s-alice'), 'channel': 'team:red', 'count': 0, 'waitMs': 4000})
        check(r['connected'] and r['subscribed'], 'alice could not subscribe to team:red: %s' % r)
        p = api_free(base)
        r = node_probe('probe.mjs', {'url': url, 'headers': H('s-alice'), 'channel': 'team:blue', 'count': 0, 'waitMs': 4000})
        check(r['connected'] and not r['subscribed'], 'alice subscribed to team:blue: %s' % r)
        r = node_probe('probe.mjs', {'url': url, 'headers': H('s-bob'), 'channel': 'team:blue', 'count': 0, 'waitMs': 4000})
        check(r['connected'] and r['subscribed'], 'bob could not subscribe to team:blue: %s' % r)
        r = node_probe('probe.mjs', {'url': url, 'headers': H('s-bob'), 'channel': 'team:red', 'count': 0, 'waitMs': 4000})
        check(r['connected'] and not r['subscribed'], 'bob subscribed to team:red')
        return 'cookie connect proxy and subscribe proxy ok'
    finally:
        srv.stop(); px.stop()

def api_free(base):
    return None

main_wrapper(main)
