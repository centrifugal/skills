"""Shared checker for 'server SDK' scenarios: idempotent publish and partial broadcast failures."""
import os

from common import BIN, api, check, run, start_centrifugo, write_json

KEY = 'srv-api-key'


def check_server_sdk(project, build_cmds, run_cmd):
    base = int(os.environ.get('CHECK_PORT_BASE', '18050'))
    run_dir = os.environ.get('CHECK_RUN_DIR', project)
    for cmd in build_cmds:
        code, out = run(cmd, cwd=project, timeout=600)
        check(code == 0, 'build %s failed: %s' % (' '.join(cmd), out[-1500:]))
    cfg = os.path.join(run_dir, 'check-config.json')
    write_json(cfg, {'http_api': {'key': KEY}, 'client': {'token': {'hmac_secret_key': 'x' * 32}},
                     'channel': {'namespaces': [{'name': 'orders', 'history_size': 10, 'history_ttl': '300s'}]}})
    srv = start_centrifugo(cfg, base, log=os.path.join(run_dir, 'check-centrifugo.log'))
    env = {'CENTRIFUGO_API_URL': 'http://127.0.0.1:%d/api' % base, 'CENTRIFUGO_API_KEY': KEY}
    try:
        for i in range(2):
            code, out = run(run_cmd + ['publish'], cwd=project, timeout=60, env=env)
            check(code == 0, 'publish run %d failed (exit %s): %s' % (i + 1, code, out[-1200:]))
        h = api(base, KEY, 'history', {'channel': 'orders:42', 'limit': 10})
        pubs = h.get('result', {}).get('publications', [])
        check(len(pubs) == 1, 'expected exactly 1 publication in orders:42 after two runs (idempotency), got %d' % len(pubs))
        check(pubs[0].get('data') == {'status': 'shipped', 'order': 42}, 'wrong data %s' % pubs[0])
        code, out = run(run_cmd + ['broadcast'], cwd=project, timeout=60, env=env)
        check(code == 0, 'broadcast run failed (exit %s): %s' % (code, out[-1200:]))
        failed = sorted(l.strip() for l in out.splitlines() if l.strip().startswith('FAILED'))
        check(failed == ['FAILED unknown:3'], 'expected exactly "FAILED unknown:3", got %s; output: %s' % (failed, out[-800:]))
        for ch in ('orders:1', 'orders:2'):
            h = api(base, KEY, 'history', {'channel': ch, 'limit': 10})
            pubs = h.get('result', {}).get('publications', [])
            check(len(pubs) == 1 and pubs[0].get('data') == {'status': 'sale'}, '%s did not get the broadcast: %s' % (ch, h))
        return 'idempotent publish and partial broadcast ok'
    finally:
        srv.stop()
