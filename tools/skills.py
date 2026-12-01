#!/usr/bin/env python3
"""Shared helper for the repository tools: which skills exist and where each skill's files live.

  skills/<skill>/                     the skill
  maintainers/<skill>/checks.json     which checks apply to it
  maintainers/<skill>/versions.json   releases it was verified against (optional)
  tools/<skill>/                      skill-specific tools
  evals/<skill>/                      scenarios, checker lib, trigger queries, results

  python3 tools/skills.py             # list skills and their checks
"""
import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def names():
    """Every skill: a directory under skills/ with a SKILL.md."""
    base = os.path.join(REPO, 'skills')
    return sorted(d for d in os.listdir(base) if os.path.isfile(os.path.join(base, d, 'SKILL.md')))


def select(arg):
    """Skills named in a comma separated --skill value (all skills when empty); exits on an unknown name."""
    if not arg:
        return names()
    out = [s for s in arg.split(',') if s]
    unknown = [s for s in out if s not in names()]
    if unknown:
        sys.exit('unknown skill(s): %s (have: %s)' % (', '.join(unknown), ', '.join(names())))
    return out


def skill_dir(name):
    return os.path.join(REPO, 'skills', name)


def maint_dir(name):
    return os.path.join(REPO, 'maintainers', name)


def tools_dir(name):
    return os.path.join(REPO, 'tools', name)


def evals_dir(name):
    return os.path.join(REPO, 'evals', name)


def checks(name):
    """maintainers/<skill>/checks.json, {} when absent, merged with the optional gitignored checks.local.json
    (list values are concatenated), for maintainer-only settings such as extra internals words."""
    p = os.path.join(maint_dir(name), 'checks.json')
    cfg = json.load(open(p)) if os.path.exists(p) else {}
    lp = os.path.join(maint_dir(name), 'checks.local.json')
    if os.path.exists(lp):
        for section, vals in json.load(open(lp)).items():
            base = cfg.setdefault(section, {})
            for k, v in vals.items():
                base[k] = base.get(k, []) + v if isinstance(v, list) else v
    return cfg


def versions_path(name):
    return os.path.join(maint_dir(name), 'versions.json')


def versions(name):
    """The `components` of maintainers/<skill>/versions.json, or None when the skill tracks no releases."""
    p = versions_path(name)
    return json.load(open(p))['components'] if os.path.exists(p) else None


def skill_files(name):
    """SKILL.md and every references/*.md of a skill."""
    d = skill_dir(name)
    out = [os.path.join(d, 'SKILL.md')]
    refs = os.path.join(d, 'references')
    if os.path.isdir(refs):
        out += [os.path.join(refs, f) for f in sorted(os.listdir(refs)) if f.endswith('.md')]
    return out


if __name__ == '__main__':
    for s in names():
        print('%-20s versions.json=%s checks=%s' % (s, 'yes' if versions(s) is not None else 'no',
                                                     ','.join(k for k in checks(s) if not k.startswith('_')) or '-'))
