#!/usr/bin/env python3
"""Writes maintainers/centrifugo/snapshots/server-api-oss.txt: every server API method of the verified Centrifugo OSS release
with its request fields, taken from the public api.proto at that tag. After bumping the verified version, re-run and
`git diff maintainers/centrifugo/snapshots/` shows new or removed methods and fields to cover in server-api.md and the server SDK
files.

  python3 tools/centrifugo/snapshot_api.py [--tag v6.11.0]
"""
import json
import os
import re
import sys
import urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MAINT = os.path.join(REPO, 'maintainers', 'centrifugo')


def main():
    tag = json.load(open(os.path.join(MAINT, 'versions.json')))['components']['centrifugo']['verified']
    if '--tag' in sys.argv:
        tag = sys.argv[sys.argv.index('--tag') + 1]
    url = 'https://raw.githubusercontent.com/centrifugal/centrifugo/%s/internal/apiproto/api.proto' % tag
    proto = urllib.request.urlopen(url, timeout=30).read().decode()
    messages, name, depth = {}, None, 0
    for line in proto.splitlines():
        code = line.split('//')[0]
        if depth == 0:
            m = re.match(r'\s*message\s+(\w+)\s*\{', code)
            if m:
                name, depth = m.group(1), code.count('{') - code.count('}')
                messages[name] = []
            continue
        if depth == 1:
            f = re.match(r'\s*(?:repeated\s+|optional\s+)?(?:map<[^>]+>|[\w.]+)\s+(\w+)\s*=\s*\d+', code)
            if f:
                messages[name].append(f.group(1))
        depth += code.count('{') - code.count('}')
    lines = ['# Centrifugo OSS %s server API: method(request fields), from internal/apiproto/api.proto' % tag]
    for name, req in re.findall(r'rpc\s+(\w+)\s*\((\w+)\)', proto):
        snake = re.sub(r'(?<!^)(?=[A-Z])', '_', name).lower().replace('r_p_c', 'rpc')
        lines.append('%s(%s)' % (snake, ', '.join(messages.get(req, []))))
    out = os.path.join(MAINT, 'snapshots', 'server-api-oss.txt')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'w').write('\n'.join(lines) + '\n')
    print('wrote %s (%d methods)' % (os.path.relpath(out, REPO), len(lines) - 1))


if __name__ == '__main__':
    main()
