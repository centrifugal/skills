"""Helpers shared by scenario checkers: run Centrifugo, call the server API, mint tokens."""
import base64
import hashlib
import hmac
import json
import os
import signal
import socket
import subprocess
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN = {'oss': os.path.join(ROOT, 'bin', 'centrifugo'), 'pro': os.path.join(ROOT, 'bin', 'centrifugo-pro')}
LIB = os.path.join(ROOT, 'lib')


class Fail(Exception):
    pass


def check(cond, msg):
    if not cond:
        raise Fail(msg)


def b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b'=').decode()


def hs256(secret, claims):
    header = b64(json.dumps({'alg': 'HS256', 'typ': 'JWT'}).encode())
    body = b64(json.dumps(claims).encode())
    sig = b64(hmac.new(secret.encode(), (header + '.' + body).encode(), hashlib.sha256).digest())
    return header + '.' + body + '.' + sig


def token(secret, sub, ttl=3600, **extra):
    claims = {'sub': sub, 'exp': int(time.time()) + ttl}
    claims.update(extra)
    return hs256(secret, claims)


def wait_port(port, timeout=15):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(('127.0.0.1', port), timeout=0.5):
                return True
        except OSError:
            time.sleep(0.1)
    return False


class Proc:
    """A background process in its own process group, killed on exit."""

    def __init__(self, cmd, cwd=None, env=None, log=None):
        self.log_path = log or os.devnull
        self.log = open(self.log_path, 'w') if log else subprocess.DEVNULL
        self.p = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=self.log, stderr=subprocess.STDOUT,
                                  start_new_session=True)

    def alive(self):
        return self.p.poll() is None

    def stop(self):
        if self.p.poll() is None:
            try:
                os.killpg(self.p.pid, signal.SIGTERM)
                self.p.wait(5)
            except Exception:
                try:
                    os.killpg(self.p.pid, signal.SIGKILL)
                except Exception:
                    pass

    def output(self):
        if self.log_path == os.devnull:
            return ''
        self.log.flush()
        return open(self.log_path).read()


_private_bins = {}


def private_bin(edition):
    """A copy of the binary under a name agents running in parallel will not match (`pgrep centrifugo`,
    `ps | grep centrifugo`), so their cleanup cannot kill the checker's server."""
    if edition not in _private_bins:
        import shutil, tempfile
        d = tempfile.mkdtemp(prefix='chk-', dir=os.environ.get('TMPDIR', '/tmp'))
        dst = os.path.join(d, 'chksrv-' + edition)
        shutil.copy2(BIN[edition], dst)
        _private_bins[edition] = dst
    return _private_bins[edition]


def start_centrifugo(config_path, port, edition='oss', cwd=None, log=None, extra_args=(), env=None):
    e = dict(os.environ)
    e.update(env or {})
    p = Proc([private_bin(edition), '-c', config_path, '--http_server.port', str(port), *extra_args], cwd=cwd, env=e, log=log)
    if not wait_port(port):
        out = p.output()
        p.stop()
        raise Fail('centrifugo did not start on port %d: %s' % (port, out[-2000:]))
    return p


def api(port, key, method, params=None, timeout=5):
    req = urllib.request.Request('http://127.0.0.1:%d/api/%s' % (port, method),
                                 data=json.dumps(params or {}).encode(),
                                 headers={'X-API-Key': key, 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read() or b'{}')


def run(cmd, cwd=None, timeout=300, env=None):
    e = dict(os.environ)
    e.update(env or {})
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=e)
    return r.returncode, (r.stdout + r.stderr)


def node_probe(script, args, timeout=30):
    """Runs a probe module from lib/ with JSON args; returns parsed JSON from its last stdout line."""
    r = subprocess.run(['node', os.path.join(LIB, script), json.dumps(args)], capture_output=True, text=True,
                       timeout=timeout, cwd=LIB)
    lines = [l for l in r.stdout.strip().splitlines() if l.strip()]
    if r.returncode != 0 or not lines:
        raise Fail('probe %s failed: %s' % (script, (r.stdout + r.stderr)[-2000:]))
    return json.loads(lines[-1])


def write_json(path, obj):
    with open(path, 'w') as f:
        json.dump(obj, f, indent=2)


def main_wrapper(fn):
    """Runs a checker's main(project) and turns the outcome into an exit code and a final line."""
    import sys
    import traceback
    project = os.path.abspath(sys.argv[1])
    try:
        detail = fn(project) or 'ok'
        print('PASS ' + str(detail))
        sys.exit(0)
    except Fail as e:
        print('FAIL ' + str(e))
        sys.exit(1)
    except Exception as e:
        print('ERROR ' + repr(e) + '\n' + traceback.format_exc()[-1500:])
        sys.exit(2)
