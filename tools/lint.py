#!/usr/bin/env python3
"""Static checks of every skill in skills/: frontmatter per the Agent Skills spec, sizes, links, contents lists,
Traps sections, banned wording, example markers, versions in sync. Per-skill rules (the edition prefix, internals
words) come from maintainers/<skill>/checks.json "lint". Exit 1 on any error.

  python3 tools/lint.py [--skill centrifugo]
"""
import argparse
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import skills  # noqa: E402
from check_examples import parse  # noqa: E402

REPO = skills.REPO
ALLOWED_FM = {'name', 'description', 'license', 'compatibility', 'metadata', 'allowed-tools'}
BANNED = [r'\bpowerful\b', r'\bblazing', r'\bbest-in-class\b', r'\bseamless', r'\bupgrade to pro\b',
          r'\bpricing\b', r'\bbuy\b', r'\bpurchase\b', r'\bcutting-edge\b', r'\brecently\b', r'\bnew feature\b',
          r'\bcoming soon\b']
errors, warns = [], []


def err(f, m):
    errors.append('%s: %s' % (os.path.relpath(f, REPO), m))


def warn(f, m):
    warns.append('%s: %s' % (os.path.relpath(f, REPO), m))


def frontmatter(path):
    text = open(path).read()
    m = re.match(r'^---\n(.*?)\n---\n', text, re.S)
    if not m:
        err(path, 'no frontmatter')
        return {}, text
    fm = {}
    for line in m.group(1).splitlines():
        if re.match(r'^[a-zA-Z-]+:', line):
            k, v = line.split(':', 1)
            fm[k.strip()] = v.strip()
    return fm, text[m.end():]


def lint_skill(skill):
    SKILL = skills.skill_dir(skill)
    cfg = skills.checks(skill).get('lint', {})
    internals = cfg.get('internals_words', [])  # words that would indicate implementation internals leaking
    edition_prefix, edition_marker = cfg.get('edition_prefix'), cfg.get('edition_marker')
    skill_md = os.path.join(SKILL, 'SKILL.md')
    fm, body = frontmatter(skill_md)
    for k in fm:
        if k not in ALLOWED_FM:
            err(skill_md, 'frontmatter field %r is not in the Agent Skills spec' % k)
    name = fm.get('name', '')
    if not re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)*', name) or len(name) > 64 or name != os.path.basename(SKILL):
        err(skill_md, 'bad name %r' % name)
    if 'claude' in name or 'anthropic' in name:
        err(skill_md, 'reserved word in name')
    desc = fm.get('description', '')
    if not (1 <= len(desc) <= 1024):
        err(skill_md, 'description length %d not in 1..1024' % len(desc))
    if re.search(r'<[a-zA-Z/]', desc):
        err(skill_md, 'XML-like tag in description')
    if len(body.splitlines()) > 500:
        err(skill_md, 'SKILL.md body over 500 lines (%d)' % len(body.splitlines()))
    words = len(body.split())
    if words > 3700:  # ~5k tokens
        warn(skill_md, 'SKILL.md body has %d words (~%d tokens), target under 5k tokens' % (words, words * 1.35))

    refs_dir = os.path.join(SKILL, 'references')
    refs = sorted(f for f in os.listdir(refs_dir) if f.endswith('.md')) if os.path.isdir(refs_dir) else []
    linked = set(re.findall(r'references/([a-z0-9-]+\.md)', body))
    for f in refs:
        if f not in linked:
            err(os.path.join(refs_dir, f), 'not linked from SKILL.md')
    for f in linked:
        if f not in refs:
            err(skill_md, 'links missing reference %s' % f)

    for f in [skill_md] + [os.path.join(refs_dir, r) for r in refs]:
        text = open(f).read()
        lines = text.splitlines()
        low = text.lower()
        for b in BANNED:
            if re.search(b, low):
                err(f, 'banned wording %r' % b)
        for b in internals:
            if re.search(b, low):
                warn(f, 'possible PRO internals wording %r (check)' % b)
        if f == skill_md:
            continue
        # `<!-- example: ... -->` markers are for tools/check_examples.py, not counted in the size.
        lines = [l for l in lines if not l.startswith('<!-- example:')]
        if len(lines) > 330:
            err(f, '%d lines (limit ~300)' % len(lines))
        elif len(lines) > 300:
            warn(f, '%d lines (target <= 300)' % len(lines))
        if len(lines) > 100 and not re.search(r'^(#+ *)?\*{0,2}Contents\b', text, re.M | re.I):
            err(f, 'over 100 lines without a Contents section')
        if not re.search(r'^#+ *Traps', text, re.M):
            err(f, 'no Traps section')
        if edition_prefix and os.path.basename(f).startswith(edition_prefix) \
                and edition_marker not in '\n'.join(lines[:6]):
            err(f, '%s* file must say "%s" at the top' % (edition_prefix, edition_marker))
        # references must not chain to other reference files
        others = set(re.findall(r'\(([a-z0-9-]+\.md)\)', text)) | set(re.findall(r'references/([a-z0-9-]+\.md)', text))
        if others - {os.path.basename(f)}:
            warn(f, 'links other reference files %s (keep one level deep; plain mentions are fine)' % sorted(others))
    # Example markers must be well formed (building them is tools/check_examples.py).
    errors.extend(parse(skill, skills.versions(skill) or {})[1])
    return len(refs)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--skill', help='comma separated skills (default: all in skills/)')
    args = ap.parse_args()
    names = skills.select(args.skill)
    counts = {n: lint_skill(n) for n in names}
    # Version lists in SKILL.md / README.md match maintainers/<skill>/versions.json.
    r = subprocess.run([sys.executable, os.path.join(REPO, 'tools', 'sync_versions.py'), '--check',
                        '--skill', ','.join(names)], capture_output=True, text=True)
    if r.returncode != 0:
        errors.extend(l[6:] for l in r.stdout.splitlines() if l.startswith('ERROR '))
    for w in warns:
        print('WARN  ' + w)
    for e in errors:
        print('ERROR ' + e)
    print('%d errors, %d warnings; %s' % (len(errors), len(warns),
                                          ', '.join('%s: %d reference files' % kv for kv in counts.items())))
    sys.exit(1 if errors else 0)


if __name__ == '__main__':
    main()
