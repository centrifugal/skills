import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))
from common import *

def main(project):
    base = int(os.environ.get('CHECK_PORT_BASE', '18050'))
    run_dir = os.environ.get('CHECK_RUN_DIR', project)
    cfg = os.path.join(project, 'config.json')
    code, out = run([BIN['pro'], 'checkconfig', '--strict', '-c', cfg])
    check(code == 0, 'checkconfig --strict (PRO) failed: ' + out[-800:])
    code, out = run(['.venv/bin/python', '-c', "import tokens,sys; sys.stdout.write(tokens.connection_token('u1', ['d1', 'd7']))"], cwd=project, timeout=30)
    check(code == 0, 'tokens.py failed: ' + out[-600:])
    tok = out.strip().splitlines()[-1]
    srv = start_centrifugo(cfg, base, edition='pro', log=os.path.join(run_dir, 'check-centrifugo.log'))
    try:
        url = 'ws://127.0.0.1:%d/connection/websocket' % base
        sub = lambda ch: node_probe('probe.mjs', {'url': url, 'token': tok, 'channel': ch, 'count': 0, 'waitMs': 4000})
        for ch in ('docs:d1', 'docs:d7', 'public:news', 'public:other'):
            r = sub(ch)
            check(r['subscribed'], 'u1 could not subscribe to %s: %s' % (ch, r))
        r = sub('docs:d2')
        check(not r['subscribed'], 'u1 subscribed to docs:d2 which it does not have')
        return 'client-side access by token on PRO ok'
    finally:
        srv.stop()

main_wrapper(main)
