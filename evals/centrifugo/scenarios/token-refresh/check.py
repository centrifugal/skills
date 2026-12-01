import json, os, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))
from common import *
from client_sub_check import SECRET, API_KEY, config

calls = []

class H(BaseHTTPRequestHandler):
    def do_POST(self):
        calls.append(time.time())
        body = json.dumps({'token': token(SECRET, 'refresher', ttl=4)}).encode()
        self.send_response(200); self.send_header('Content-Type', 'application/json'); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a):
        pass

def main(project):
    base = int(os.environ.get('CHECK_PORT_BASE', '18050'))
    run_dir = os.environ.get('CHECK_RUN_DIR', project)
    cfg = os.path.join(run_dir, 'check-config.json'); write_json(cfg, config())
    srv = start_centrifugo(cfg, base, log=os.path.join(run_dir, 'check-centrifugo.log'))
    ts = ThreadingHTTPServer(('127.0.0.1', base + 9), H)
    threading.Thread(target=ts.serve_forever, daemon=True).start()
    prog = None
    try:
        env = dict(os.environ, CENTRIFUGO_URL='ws://127.0.0.1:%d/connection/websocket' % base, TOKEN_URL='http://127.0.0.1:%d/token' % (base + 9))
        prog = Proc(['node', 'listen.mjs'], cwd=project, env=env, log=os.path.join(run_dir, 'check-program.log'))
        time.sleep(13)
        check(prog.alive(), 'program exited early: %s' % prog.output()[-800:])
        r = api(base, API_KEY, 'presence_stats', {'channel': 'news:sports'})
        check(r.get('result', {}).get('num_clients') == 1, 'not subscribed 13 s after start (token refresh broken?): %s; output %s' % (r, prog.output()[-600:]))
        api(base, API_KEY, 'publish', {'channel': 'news:sports', 'data': {'late': True}})
        deadline = time.time() + 10
        while time.time() < deadline and prog.alive():
            time.sleep(0.2)
        out = prog.output()
        check('{"late":true}' in out.replace(' ', ''), 'publication not printed: %s' % out[-800:])
        check(len(calls) >= 3, 'token endpoint called only %d times; expected refreshes' % len(calls))
        log = open(os.path.join(run_dir, 'check-centrifugo.log')).read()
        return 'stayed connected with %d token fetches' % len(calls)
    finally:
        if prog: prog.stop()
        ts.shutdown(); srv.stop()

main_wrapper(main)
