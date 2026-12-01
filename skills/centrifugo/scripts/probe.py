#!/usr/bin/env python3
"""Centrifugo probe: connects over WebSocket (JSON protocol), optionally subscribes, and prints every reply,
publication, join/leave, error and disconnect as one JSON line. Python 3.8+ standard library only.

Answers "can this token connect / subscribe to this channel, with which options, and do publications arrive?"
with the server's own codes, independent of any client SDK.

  python3 probe.py ws://localhost:8000/connection/websocket --token "$TOKEN"
  python3 probe.py ws://localhost:8000/connection/websocket --token "$TOKEN" --channel chat:room1 --count 1
  python3 probe.py URL --token T --channel ch --sub-token ST --recover --offset 5 --epoch abc --timeout 30
  python3 probe.py URL --header "Cookie: sid=..." --header "Origin: http://localhost:3000"   # connect proxy / origin

Exit code: 0 when everything requested succeeded (and --count publications arrived), 1 on an error reply or
disconnect, 2 on a transport failure (cannot open the WebSocket: wrong path, port, origin, TLS).
"""
import argparse
import base64
import json
import os
import socket
import ssl
import struct
import sys
import time
from urllib.parse import urlparse


def out(kind, **kw):
    kw = {'event': kind, **kw}
    print(json.dumps(kw, separators=(',', ':')), flush=True)


class WS:
    def __init__(self, url, headers, timeout):
        u = urlparse(url)
        port = u.port or (443 if u.scheme == 'wss' else 80)
        raw = socket.create_connection((u.hostname, port), timeout=timeout)
        self.sock = ssl.create_default_context().wrap_socket(raw, server_hostname=u.hostname) if u.scheme == 'wss' else raw
        key = base64.b64encode(os.urandom(16)).decode()
        path = (u.path or '/') + ('?' + u.query if u.query else '')
        lines = ['GET %s HTTP/1.1' % path, 'Host: %s' % u.netloc, 'Upgrade: websocket', 'Connection: Upgrade',
                 'Sec-WebSocket-Key: ' + key, 'Sec-WebSocket-Version: 13'] + headers
        self.sock.sendall(('\r\n'.join(lines) + '\r\n\r\n').encode())
        resp = b''
        while b'\r\n\r\n' not in resp:
            chunk = self.sock.recv(4096)
            if not chunk:
                break
            resp += chunk
        head, _, self.buf = resp.partition(b'\r\n\r\n')
        status = head.split(b'\r\n', 1)[0].decode(errors='replace')
        if ' 101 ' not in status + ' ':
            raise ConnectionError('WebSocket upgrade refused: %s' % status)

    def send(self, text):
        data = text.encode()
        mask = os.urandom(4)
        n = len(data)
        hdr = bytes([0x81]) + (bytes([0x80 | n]) if n < 126 else
                               bytes([0x80 | 126]) + struct.pack('!H', n) if n < 65536 else
                               bytes([0x80 | 127]) + struct.pack('!Q', n))
        self.sock.sendall(hdr + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def _read(self, n):
        while len(self.buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise EOFError('connection closed')
            self.buf += chunk
        data, self.buf = self.buf[:n], self.buf[n:]
        return data

    def recv(self):
        """Returns ('text', str) or ('close', (code, reason))."""
        message = b''
        while True:
            b1, b2 = self._read(2)
            op, n = b1 & 0x0F, b2 & 0x7F
            if n == 126:
                n = struct.unpack('!H', self._read(2))[0]
            elif n == 127:
                n = struct.unpack('!Q', self._read(8))[0]
            payload = self._read(n)
            if op == 0x8:
                code = struct.unpack('!H', payload[:2])[0] if len(payload) >= 2 else 1005
                return 'close', (code, payload[2:].decode(errors='replace'))
            if op == 0x9:  # ping -> pong
                self.sock.sendall(bytes([0x8A, 0x80 | len(payload)]) + b'\0\0\0\0' + payload)
                continue
            if op in (0x1, 0x0):
                message += payload
                if b1 & 0x80:
                    return 'text', message.decode()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('url', help='WebSocket endpoint, e.g. ws://localhost:8000/connection/websocket')
    ap.add_argument('--token', default='', help='connection token (JWT); omit for connect proxy or anonymous')
    ap.add_argument('--data', help='JSON sent as connect data (to the connect proxy)')
    ap.add_argument('--header', action='append', default=[], help='extra handshake header, e.g. "Cookie: a=b"')
    ap.add_argument('--channel', help='subscribe to this channel after connect')
    ap.add_argument('--sub-token', default='', help='subscription token for --channel')
    ap.add_argument('--recover', action='store_true', help='ask for recovery from --offset/--epoch')
    ap.add_argument('--offset', type=int, default=0)
    ap.add_argument('--epoch', default='')
    ap.add_argument('--recoverable', action='store_true', help='ask for a recoverable subscription')
    ap.add_argument('--positioned', action='store_true')
    ap.add_argument('--join-leave', action='store_true', help='ask for join/leave events')
    ap.add_argument('--count', type=int, default=0, help='exit 0 after this many publications')
    ap.add_argument('--timeout', type=float, default=10, help='seconds to wait (default 10)')
    a = ap.parse_args()

    try:
        ws = WS(a.url, a.header, a.timeout)
    except Exception as e:
        out('transport_error', error=str(e),
            hint='check the endpoint path (/connection/websocket), port, client.allowed_origins (send --header "Origin: ...") and TLS')
        sys.exit(2)
    connect = {'name': 'probe'}
    if a.token:
        connect['token'] = a.token
    if a.data:
        connect['data'] = json.loads(a.data)
    ws.send(json.dumps({'id': 1, 'connect': connect}))
    deadline, pubs, status = time.time() + a.timeout, 0, 0
    ws.sock.settimeout(1)
    while time.time() < deadline:
        try:
            kind, payload = ws.recv()
        except socket.timeout:
            continue
        except EOFError:
            out('closed_without_frame')
            sys.exit(1)
        if kind == 'close':
            out('disconnect', code=payload[0], reason=payload[1])
            sys.exit(1)
        for line in payload.splitlines():
            if not line.strip():
                continue
            msg = json.loads(line)
            if msg == {}:  # server ping: answer with pong
                ws.send('{}')
                continue
            if 'error' in msg:
                out('error', reply_to={1: 'connect', 2: 'subscribe'}.get(msg.get('id'), msg.get('id')), **msg['error'])
                status = 1
                if msg.get('id') in (1, 2):
                    sys.exit(1)
            elif msg.get('id') == 1:
                out('connected', **msg.get('connect', {}))
                if not a.channel:
                    sys.exit(0)
                sub = {'channel': a.channel}
                if a.sub_token:
                    sub['token'] = a.sub_token
                if a.recover:
                    sub.update(recover=True, offset=a.offset, epoch=a.epoch)
                if a.recoverable or a.recover:
                    sub['recoverable'] = True
                if a.positioned:
                    sub['positioned'] = True
                if a.join_leave:
                    sub['join_leave'] = True
                ws.send(json.dumps({'id': 2, 'subscribe': sub}))
            elif msg.get('id') == 2:
                res = dict(msg.get('subscribe', {}))
                recovered = res.pop('publications', [])
                # JSON replies omit false fields: show the recovery outcome explicitly.
                for k in ('recoverable', 'positioned', 'was_recovering', 'recovered'):
                    res.setdefault(k, False)
                out('subscribed', channel=a.channel, recovered_publications=len(recovered), **res)
                for pub in recovered:
                    out('publication', channel=a.channel, recovered=True, **pub)
                    pubs += 1
                if a.count == 0 or (a.count and pubs >= a.count):
                    sys.exit(status)
            elif 'push' in msg:
                p = msg['push']
                for k in ('pub', 'join', 'leave', 'unsubscribe', 'disconnect', 'subscribe', 'message', 'connect'):
                    if k in p:
                        out({'pub': 'publication'}.get(k, k), channel=p.get('channel'), **p[k])
                        if k == 'pub':
                            pubs += 1
                            if a.count and pubs >= a.count:
                                sys.exit(status)
                        if k in ('unsubscribe', 'disconnect'):
                            sys.exit(1)
    out('timeout', publications=pubs, waited=a.timeout)
    sys.exit(1 if a.count else status)


if __name__ == '__main__':
    main()
