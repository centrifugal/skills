import json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))
from common import *

SECRET, KEY = 'chat-secret-0123456789abcdef0123', 'chat-api-key'

def main(project):
    base = int(os.environ.get('CHECK_PORT_BASE', '18050'))
    cfg = os.path.join(project, 'config.json')
    check(os.path.exists(cfg), 'no config.json')
    code, out = run([BIN['oss'], 'checkconfig', '--strict', '-c', cfg])
    check(code == 0, 'checkconfig --strict failed: ' + out[-800:])
    run_dir = os.environ.get('CHECK_RUN_DIR', project)
    srv = start_centrifugo(cfg, base, log=os.path.join(run_dir, 'check-centrifugo.log'))
    try:
        url = 'ws://127.0.0.1:%d/connection/websocket' % base
        ok_origin = node_probe('probe.mjs', {'url': url, 'token': token(SECRET, 'u0'), 'headers': {'Origin': 'http://localhost:3000'}, 'waitMs': 3000})
        check(ok_origin['connected'], 'connection from http://localhost:3000 refused: %s' % ok_origin)
        bad_origin = node_probe('probe.mjs', {'url': url, 'token': token(SECRET, 'u0'), 'headers': {'Origin': 'http://evil.example'}, 'waitMs': 3000})
        check(not bad_origin['connected'], 'connection from a foreign origin accepted')
        # history position before publishing
        h = api(base, KEY, 'history', {'channel': 'chat:room1'})
        check('error' not in h, 'history API error %s (history not configured?)' % h)
        pos = {'offset': h['result'].get('offset', 0), 'epoch': h['result'].get('epoch', '')}
        for i in range(2):
            r = api(base, KEY, 'publish', {'channel': 'chat:room1', 'data': {'i': i}})
            check('error' not in r, 'publish error %s' % r)
        rec = node_probe('probe.mjs', {'url': url, 'token': token(SECRET, 'u1'), 'channel': 'chat:room1',
                                        'sub': {'since': pos}, 'waitMs': 3000, 'count': 2})
        check(rec['subscribed'], 'authenticated user could not subscribe: %s' % rec)
        check(rec['subscribedCtx']['recovered'] is True and rec['pubs'] == [{'i': 0}, {'i': 1}],
              'missed messages not recovered automatically: %s' % rec)
        # join/leave pushed without the client asking, and presence
        import subprocess, threading
        res = {}
        def watcher():
            res['w'] = node_probe('probe.mjs', {'url': url, 'token': token(SECRET, 'watcher'), 'channel': 'chat:room2', 'waitMs': 6000})
        t = threading.Thread(target=watcher); t.start(); time.sleep(2)
        joiner = node_probe('probe.mjs', {'url': url, 'token': token(SECRET, 'joiner'), 'channel': 'chat:room2', 'waitMs': 1500})
        t.join()
        check('joiner' in res['w']['joins'], 'join event not pushed to subscribers: %s' % res['w'])
        p = api(base, KEY, 'presence', {'channel': 'chat:room1'})
        check('error' not in p, 'presence not enabled: %s' % p)
        c = json.load(open(cfg)) if cfg.endswith('.json') else {}
        txt = json.dumps(c)
        check('"allow_publish_for_client": true' not in txt and '"allow_publish_for_subscriber": true' not in txt
              and '"allow_publish_for_anonymous": true' not in txt, 'clients are allowed to publish')
        check('"insecure": true' not in txt, 'insecure mode enabled')
        return 'config works: origin, auth, recovery, presence, join/leave'
    finally:
        srv.stop()

main_wrapper(main)
