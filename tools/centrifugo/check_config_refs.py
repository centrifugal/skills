#!/usr/bin/env python3
"""Checks every config reference in the skill against the released binaries' own option list (`configdoc -m`):

1. Option paths in inline code (`client.token.hmac_secret_key`) exist in the edition the file is for. Paths that
   exist only in PRO may appear in non-PRO files only on a line that says PRO.
2. Namespace option names in inline code (`allow_subscribe_for_client`, `force_recovery`, ...) exist.
3. Every ```json block that is a config (or a namespace fragment) passes `checkconfig --strict` with the edition's
   binary. Blocks with `...`, comments or placeholders that break JSON are reported as skipped.

Binaries: $CENTRIFUGO_OSS_BIN / $CENTRIFUGO_PRO_BIN, else tools/.bin/{centrifugo,centrifugo-pro}
(tools/centrifugo/fetch_binaries.sh), else evals/centrifugo/bin/{centrifugo,centrifugo-pro}.

  python3 tools/centrifugo/check_config_refs.py [--snapshot]   # --snapshot also writes maintainers/centrifugo/snapshots/*.txt
"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
SKILL = os.path.join(REPO, 'skills', 'centrifugo')
MAINT = os.path.join(REPO, 'maintainers', 'centrifugo')
NS_PREFIXES = ('allow_', 'force_', 'history_', 'join_leave', 'presence', 'subscribe_proxy', 'publish_proxy',
               'sub_refresh_proxy', 'allowed_delta', 'delta_publish', 'auto_cache_recover', 'subscription_type')


def binary(edition):
    env = os.environ.get('CENTRIFUGO_%s_BIN' % edition.upper())
    if env:
        return env
    name = 'centrifugo' if edition == 'oss' else 'centrifugo-pro'
    for d in (os.path.join(REPO, 'tools', '.bin'), os.path.join(REPO, 'evals', 'centrifugo', 'bin')):
        p = os.path.join(d, name)
        if os.path.exists(p):
            return p
    sys.exit('no %s binary: run tools/centrifugo/fetch_binaries.sh or set CENTRIFUGO_%s_BIN' % (edition, edition.upper()))


def options(edition):
    out = subprocess.run([binary(edition), 'configdoc', '-m'], capture_output=True, text=True, check=True).stdout
    return sorted(set(re.findall(r'^#+ `([^`]+)`', out, re.M)))


def norm(p):
    return re.sub(r'\[\d*\]', '', p)


def files():
    yield os.path.join(SKILL, 'SKILL.md')
    for f in sorted(os.listdir(os.path.join(SKILL, 'references'))):
        if f.endswith('.md'):
            yield os.path.join(SKILL, 'references', f)


def prose_spans(text):
    """Inline code spans outside fenced blocks, with their line numbers."""
    in_fence = False
    for i, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith('```'):
            in_fence = not in_fence
            continue
        if not in_fence:
            for m in re.finditer(r'`([^`\n]+)`', line):
                yield i, line, m.group(1)


def json_blocks(text):
    for m in re.finditer(r'^```json[^\n]*\n(.*?)^```', text, re.S | re.M):
        yield text[:m.start()].count('\n') + 1, m.group(1)


def main():
    oss, pro = options('oss'), options('pro')
    if '--snapshot' in sys.argv:
        snap = os.path.join(MAINT, 'snapshots')
        os.makedirs(snap, exist_ok=True)
        for name, opts in (('configdoc-oss.txt', oss), ('configdoc-pro.txt', pro)):
            open(os.path.join(snap, name), 'w').write('\n'.join(opts) + '\n')
    oss_n, pro_n = {norm(p) for p in oss}, {norm(p) for p in pro}
    top = {p.split('.')[0] for p in pro_n}
    leaves = {p.split('.')[-1] for p in pro_n}
    oss_leaves = {p.split('.')[-1] for p in oss_n}
    ignore = {l.strip() for l in open(os.path.join(HERE, 'check_config_refs.ignore'))
              if l.strip() and not l.startswith('#')}
    errors, warns, checked, cfg_ok, cfg_skip = [], [], 0, 0, 0
    for f in files():
        rel = os.path.relpath(f, REPO)
        is_pro = os.path.basename(f).startswith('pro-')
        text = open(f).read()
        for ln, line, span in prose_spans(text):
            for tok in re.split(r'[\s,/]+', span):
                tok = tok.strip('.:;')
                if tok in ignore or re.search(r'\.(md|json|ya?ml|toml|txt|js|mjs|ts|py|go|rs|dart|swift|cs|php|rb|java|kt)$', tok):
                    continue
                if re.fullmatch(r'[a-z_]+(\[\d*\])?(\.[a-z0-9_]+(\[\d*\])?)+', tok) and tok.split('.')[0].split('[')[0] in top:
                    # strip a trailing value like `log.level` is fine; skip file names / code
                    p = norm(tok)
                    checked += 1
                    if p not in pro_n:
                        errors.append('%s:%d unknown option `%s`' % (rel, ln, tok))
                    elif p not in oss_n and not is_pro and 'PRO' not in line:
                        errors.append('%s:%d PRO-only option `%s` in an OSS file without saying PRO' % (rel, ln, tok))
                elif re.fullmatch(r'[a-z]+(_[a-z0-9]+)+', tok) and tok.startswith(NS_PREFIXES):
                    checked += 1
                    if tok not in leaves:
                        errors.append('%s:%d unknown option name `%s`' % (rel, ln, tok))
                    elif tok not in oss_leaves and not is_pro and 'PRO' not in line:
                        warns.append('%s:%d PRO-only option name `%s` in an OSS file' % (rel, ln, tok))
        for ln, body in json_blocks(text):
            try:
                obj = json.loads(body)
            except json.JSONDecodeError:
                cfg_skip += 1
                continue
            if not isinstance(obj, dict) or not obj:
                continue
            keys = set(obj)
            if keys <= top:
                cfg = obj
            elif 'name' in keys and keys & {k.split('.')[-1] for k in pro_n if k.startswith('channel.namespaces.')}:
                cfg = {'channel': {'namespaces': [obj]}}
            else:
                continue  # a request, response or claims object
            with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as tf:
                json.dump(cfg, tf)
            r = subprocess.run([binary('pro' if is_pro else 'oss'), 'checkconfig', '--strict', '-c', tf.name],
                               capture_output=True, text=True)
            os.unlink(tf.name)
            if r.returncode != 0:
                errors.append('%s:%d json config fails checkconfig --strict (%s): %s' % (
                    rel, ln, 'PRO' if is_pro else 'OSS', (r.stdout + r.stderr).strip().splitlines()[-1][:200]))
            else:
                cfg_ok += 1
    for w in warns:
        print('WARN  ' + w)
    for e in errors:
        print('ERROR ' + e)
    print('%d option references checked, %d config blocks pass, %d json blocks skipped (not plain JSON); %d errors'
          % (checked, cfg_ok, cfg_skip, len(errors)))
    sys.exit(1 if errors else 0)


if __name__ == '__main__':
    main()
