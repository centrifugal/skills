#!/usr/bin/env python3
"""Tests skills/centrifugo/scripts/probe.py against a real Centrifugo (the OSS binary used by check_config_refs.py)."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_config_refs import binary, REPO  # noqa: E402

PROBE = os.path.join(REPO, 'skills', 'centrifugo', 'scripts', 'probe.py')
PORT = 18871
CFG = {"client": {"token": {"hmac_secret_key": "probe-test-secret-0123456789abcdef"},
                  "allowed_origins": ["http://localhost:3000"]},
       "http_api": {"key": "k"},
       "channel": {"namespaces": [
           {"name": "chat", "allow_subscribe_for_client": True, "history_size": 10, "history_ttl": "300s",
            "force_recovery": True, "join_leave": True, "force_push_join_leave": True},
           {"name": "secret"}]}}


def api(method, params):
    req = urllib.request.Request('http://127.0.0.1:%d/api/%s' % (PORT, method), json.dumps(params).encode(),
                                 {'X-API-Key': 'k'})
    return json.load(urllib.request.urlopen(req, timeout=5))


def probe(*args):
    r = subprocess.run([sys.executable, PROBE, *args], capture_output=True, text=True, timeout=30)
    return r.returncode, [json.loads(l) for l in r.stdout.splitlines() if l.strip()]


def main():
    cfg = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False)
    json.dump(CFG, cfg)
    cfg.close()
    srv = subprocess.Popen([binary('oss'), '-c', cfg.name, '--http_server.port', str(PORT)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    failures = []

    def expect(name, cond, detail):
        print(('ok   ' if cond else 'FAIL ') + name)
        if not cond:
            failures.append('%s: %s' % (name, detail))
    try:
        for _ in range(100):
            try:
                socket.create_connection(('127.0.0.1', PORT), 0.2).close()
                break
            except OSError:
                time.sleep(0.1)
        tok = subprocess.run([binary('oss'), 'gentoken', '-c', cfg.name, '-u', '42', '-q'],
                             capture_output=True, text=True).stdout.strip()
        url = 'ws://127.0.0.1:%d/connection/websocket' % PORT
        code, ev = probe(url, '--token', tok)
        expect('connect', code == 0 and ev[0]['event'] == 'connected' and 'OSS' in ev[0]['version'], ev)
        code, ev = probe(url.replace('/websocket', '/ws'), '--token', tok)
        expect('wrong path -> 2', code == 2 and '404' in ev[0]['error'], ev)
        code, ev = probe(url, '--token', tok, '--header', 'Origin: http://evil.example')
        expect('foreign origin -> 2', code == 2 and '403' in ev[0]['error'], ev)
        code, ev = probe(url)
        expect('no token -> 3501', code == 1 and ev[-1] == {'event': 'disconnect', 'code': 3501, 'reason': 'bad request'}, ev)
        code, ev = probe(url, '--token', tok, '--channel', 'secret:1')
        expect('permission denied -> 103', code == 1 and ev[-1].get('code') == 103, ev)
        code, ev = probe(url, '--token', tok, '--channel', 'nope:1')
        expect('unknown namespace -> 102', code == 1 and ev[-1].get('code') == 102, ev)
        api('publish', {'channel': 'chat:1', 'data': {'n': 1}})
        epoch = api('history', {'channel': 'chat:1'})['result']['epoch']
        code, ev = probe(url, '--token', tok, '--channel', 'chat:1', '--recover', '--offset', '0', '--epoch', epoch,
                         '--count', '1')
        sub = [e for e in ev if e['event'] == 'subscribed']
        expect('recovery', code == 0 and sub and sub[0]['recovered'] is True and ev[-1].get('data') == {'n': 1}, ev)
        pub = subprocess.Popen(['sh', '-c', 'sleep 1.5; curl -s -H "X-API-Key: k" -d \'{"channel":"chat:1","data":{"live":1}}\' '
                                'http://127.0.0.1:%d/api/publish >/dev/null' % PORT])
        code, ev = probe(url, '--token', tok, '--channel', 'chat:1', '--count', '1', '--timeout', '6')
        pub.wait()
        expect('live publication + join', code == 0 and ev[-1].get('data') == {'live': 1}
               and any(e['event'] == 'join' for e in ev), ev)
    finally:
        srv.terminate()
        os.unlink(cfg.name)
    if failures:
        print('\n'.join(failures))
        sys.exit(1)


if __name__ == '__main__':
    main()
