import json, os, sys, threading, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))
from common import *

SECRET, KEY = 'ai-secret-0123456789abcdef012345', 'ai-api-key'
WORDS = ['w%d ' % i for i in range(60)]
EXPECTED = [{'type': 'chunk', 'text': w} for w in WORDS] + [{'type': 'done'}]

def main(project):
    base = int(os.environ.get('CHECK_PORT_BASE', '18050'))
    run_dir = os.environ.get('CHECK_RUN_DIR', project)
    cfg = os.path.join(project, 'config.json')
    check(os.path.exists(cfg), 'no config.json')
    code, out = run([BIN['oss'], 'checkconfig', '--strict', '-c', cfg])
    check(code == 0, 'checkconfig --strict failed: ' + out[-800:])
    srv = start_centrifugo(cfg, base, log=os.path.join(run_dir, 'check-centrifugo.log'))
    try:
        url = 'ws://127.0.0.1:%d/connection/websocket' % base
        res = {}
        t = threading.Thread(target=lambda: res.update(live=node_probe('probe.mjs', {'url': url, 'token': token(SECRET, 'u1'), 'channel': 'ai:run1', 'count': len(EXPECTED), 'waitMs': 30000}, timeout=60)))
        t.start(); time.sleep(2.5)
        code, out = run(['node', 'stream.mjs', 'run1'], cwd=project, timeout=60,
                        env={'CENTRIFUGO_API_URL': 'http://127.0.0.1:%d/api' % base, 'CENTRIFUGO_API_KEY': KEY})
        check(code == 0, 'stream.mjs failed (exit %s): %s' % (code, out[-1000:]))
        t.join()
        live = res['live']
        check(live['subscribed'], 'authenticated user could not subscribe to ai:run1: %s' % live)
        check(live['pubs'] == EXPECTED, 'live subscriber got %d publications, wrong order or content; first mismatch: %s' % (
            len(live['pubs']), next(((i, a, b) for i, (a, b) in enumerate(zip(live['pubs'], EXPECTED)) if a != b), 'length')))
        h = api(base, KEY, 'history', {'channel': 'ai:run1', 'limit': -1})
        check('error' not in h, 'history error %s' % h)
        epoch = h['result']['epoch']
        rec = node_probe('probe.mjs', {'url': url, 'token': token(SECRET, 'u2'), 'channel': 'ai:run1',
                                        'sub': {'since': {'offset': 10, 'epoch': epoch}, 'recoverable': True}, 'count': len(EXPECTED) - 10, 'waitMs': 5000})
        check(rec['subscribedCtx'] and rec['subscribedCtx']['recovered'] is True and rec['pubs'] == EXPECTED[10:],
              'a reconnecting client could not recover missed chunks: recovered=%s got %d' % (rec['subscribedCtx'] and rec['subscribedCtx']['recovered'], len(rec['pubs'])))
        return 'ordered stream, recovery after reconnect ok'
    finally:
        srv.stop()

main_wrapper(main)
