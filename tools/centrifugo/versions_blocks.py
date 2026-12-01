"""How the centrifugo skill's verified versions are written into SKILL.md and README.md (tools/sync_versions.py)."""


def mm(v):
    return '.'.join(v.lstrip('v').split('.')[:2])


def blocks(c):
    """{'skill': text for SKILL.md, 'readme': text for README.md} from versions.json components."""
    clients = [k for k in c if k.startswith('centrifuge-')]
    servers = ['pycent', 'gocent', 'jscent', 'phpcent', 'rubycent', 'rustcent', 'csharpcent']
    skill = ('- This skill was verified against Centrifugo %s (OSS and PRO) and these SDK '
             'releases: %s.' % (c['centrifugo']['verified'],
                                   ', '.join('%s %s' % (c[k]['display'], mm(c[k]['verified'])) for k in clients + servers)))
    readme = ('| Component | Version |\n|---|---|\n| Centrifugo (OSS and PRO) | %s |\n| Client SDKs | %s |\n| Server SDKs | %s |'
              % (c['centrifugo']['verified'],
                 ', '.join('%s %s' % (c[k]['display'], c[k]['verified'].lstrip('v')) for k in clients),
                 ', '.join('%s %s' % (c[k]['display'], c[k]['verified'].lstrip('v')) for k in servers)))
    return {'skill': skill, 'readme': readme}
