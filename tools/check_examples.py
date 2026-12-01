#!/usr/bin/env python3
"""Builds every marked code example in the skills against the SDK versions in maintainers/<skill>/versions.json.

Runs for each skill whose maintainers/<skill>/checks.json has "examples": true (or the ones named with --skill).
A marked example is a fenced block in skills/<skill>/references/*.md whose opening fence directly follows

  <!-- example: <id> lang=<lang> sdk=<component> [deps=a,b@1.2] [features=x,y] [wrap=<template>] -->

- lang: go ts js py rust csharp dart swift php ruby java kotlin.
- sdk: a component of maintainers/<skill>/versions.json; its `package` field names the package, its `verified` value
  the exact version installed. A component without a package (`centrifugo`) installs nothing.
- deps: extra packages, comma separated, `name` or `name@version` (latest when unversioned). Cargo features:
  `tokio@1+macros+rt-multi-thread`. Maven: `group:artifact:version`.
- features: Cargo features of the SDK crate.
- wrap: tools/<skill>/example_wraps/<template>.<ext>; the block replaces `{{code}}` (leading import lines go to
  `{{imports}}` when the template has it). For fragments that need declarations around them.

Each example gets its own scratch project and the language's check:

  go      go mod tidy + go vet            ts      tsc --strict --noEmit
  js      node --check + import/export resolution
  py      venv, py_compile + mypy         rust    cargo check
  csharp  dotnet build                    dart    dart pub get + dart analyze
  swift   swift build                     php     composer install + php -l + `use` targets exist
  ruby    bundle install + ruby -c + Cent::... constants exist
  java, kotlin  gradle compile (skipped without gradle)

A missing toolchain is reported as skipped, not failed. Exit 1 on any failure or bad marker.

  python3 tools/check_examples.py                 # everything
  python3 tools/check_examples.py --skill centrifugo --lang go,ts
  python3 tools/check_examples.py --lang go,py    # some languages
  python3 tools/check_examples.py --id client-go  # some examples
  python3 tools/check_examples.py --list          # list marked examples
  python3 tools/check_examples.py --latest        # build against each SDK's latest release tag instead
  options: --workdir DIR (kept), --keep, --python PY, --ruby RUBY, --gradle GRADLE, -v
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import skills  # noqa: E402

REPO = skills.REPO
LANGS = ('go', 'ts', 'js', 'py', 'rust', 'csharp', 'dart', 'swift', 'php', 'ruby', 'java', 'kotlin')
EXT = {'go': 'go', 'ts': 'ts', 'js': 'mjs', 'py': 'py', 'rust': 'rs', 'csharp': 'cs', 'dart': 'dart',
       'swift': 'swift', 'php': 'php', 'ruby': 'rb', 'java': 'java', 'kotlin': 'kt'}
# Package manager each language installs from (first word of a component's `package`).
MANAGER = {'go': 'go', 'ts': 'npm', 'js': 'npm', 'py': 'pypi', 'rust': 'crates', 'csharp': 'nuget',
           'dart': 'pub', 'swift': 'spm', 'php': 'composer', 'ruby': 'gem', 'java': 'maven', 'kotlin': 'maven'}
SWIFT_PRODUCTS = {'centrifuge-swift': 'SwiftCentrifuge'}
PY_MIN = {'pycent': (3, 11), 'centrifuge-python': (3, 10)}
MARKER = re.compile(r'^<!--\s*example:\s*(\S+)((?:\s+[a-z_]+=\S+)*)\s*-->\s*$')
IMPORT_LINE = re.compile(r'^\s*(import\b|use\s|using\s|package\s|require\b|#include|@import|from\s+\S+\s+import)')


class Example:
    def __init__(self, skill, id, path, line, attrs, fence, code):
        self.skill, self.id, self.path, self.line, self.fence, self.code = skill, id, path, line, fence, code
        self.lang = attrs.get('lang', '')
        self.sdk = attrs.get('sdk', '')
        self.deps = [d for d in attrs.get('deps', '').split(',') if d]
        self.features = [f for f in attrs.get('features', '').split(',') if f]
        self.wrap = attrs.get('wrap')
        self.attrs = attrs

    @property
    def where(self):
        return '%s:%d' % (os.path.relpath(self.path, REPO), self.line)


class Skip(Exception):
    pass


class Fail(Exception):
    pass


# ---------------------------------------------------------------- parsing

def parse(skill, components):
    """Marked examples of one skill and marker errors; `components` is its versions.json components."""
    examples, errors = [], []
    refs = os.path.join(skills.skill_dir(skill), 'references')
    for name in sorted(os.listdir(refs)) if os.path.isdir(refs) else []:
        if not name.endswith('.md'):
            continue
        path = os.path.join(refs, name)
        lines = open(path).read().split('\n')
        for i, line in enumerate(lines):
            if '<!-- example' not in line:
                continue
            m = MARKER.match(line.strip())
            where = '%s:%d' % (os.path.relpath(path, REPO), i + 1)
            if not m:
                errors.append('%s: malformed example marker' % where)
                continue
            attrs = dict(kv.split('=', 1) for kv in m.group(2).split())
            if i + 1 >= len(lines) or not lines[i + 1].startswith('```'):
                errors.append('%s: marker not directly followed by a code fence' % where)
                continue
            end = next((j for j in range(i + 2, len(lines)) if lines[j].startswith('```')), None)
            if end is None:
                errors.append('%s: unclosed code fence' % where)
                continue
            ex = Example(skill, m.group(1), path, i + 2, attrs, lines[i + 1][3:].strip(), '\n'.join(lines[i + 2:end]) + '\n')
            unknown = set(attrs) - {'lang', 'sdk', 'deps', 'features', 'wrap'}
            if unknown:
                errors.append('%s: unknown marker attributes %s' % (where, sorted(unknown)))
            if ex.lang not in LANGS:
                errors.append('%s: lang=%r not one of %s' % (where, ex.lang, ','.join(LANGS)))
            if ex.sdk not in components:
                errors.append('%s: sdk=%r is not a component in maintainers/%s/versions.json' % (where, ex.sdk, skill))
            elif ex.lang in MANAGER and package(components[ex.sdk])[0] not in (None, MANAGER[ex.lang]):
                errors.append('%s: sdk=%s is a %s package, not usable from lang=%s'
                              % (where, ex.sdk, package(components[ex.sdk])[0], ex.lang))
            if ex.wrap and not os.path.exists(wrap_path(ex)):
                errors.append('%s: wrap template %s missing' % (where, os.path.relpath(wrap_path(ex), REPO)))
            if any(e.id == ex.id for e in examples):
                errors.append('%s: duplicate example id %s' % (where, ex.id))
            examples.append(ex)
    return examples, errors


def package(comp):
    """(manager, name) from a versions.json `package` field; (None, None) for binaries and docs."""
    parts = comp.get('package', '').split()
    if len(parts) < 2 or parts[0].lower() not in ('npm', 'go', 'pypi', 'crates', 'nuget', 'pub', 'spm', 'composer',
                                                  'gem', 'maven'):
        return None, None
    return parts[0].lower(), parts[1]


def wrap_path(ex):
    return os.path.join(skills.tools_dir(ex.skill), 'example_wraps', '%s.%s' % (ex.wrap, EXT.get(ex.lang, ex.lang)))


def source(ex):
    """The file content to check: the block, or the block inside its wrap template."""
    if not ex.wrap:
        return ex.code
    tpl = open(wrap_path(ex)).read()
    code = ex.code
    if '{{imports}}' in tpl:
        lines = code.split('\n')
        n = 0
        while n < len(lines) and (not lines[n].strip() or IMPORT_LINE.match(lines[n]) or lines[n].startswith('//')):
            n += 1
        tpl = tpl.replace('{{imports}}', '\n'.join(lines[:n]))
        code = '\n'.join(lines[n:])
    return tpl.replace('{{code}}', code)


def dep(spec, sep='@'):
    name, _, ver = spec.partition(sep)
    return name, ver


# ---------------------------------------------------------------- running

class Ctx:
    def __init__(self, args, workdir):
        self.args, self.workdir = args, workdir

    def run(self, cmd, cwd, env=None, timeout=1800):
        e = dict(os.environ)
        e.update(env or {})
        if self.args.verbose:
            print('    $ ' + ' '.join(cmd), flush=True)
        try:
            p = subprocess.run(cmd, cwd=cwd, env=e, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise Fail('%s: timed out after %ds' % (' '.join(cmd[:2]), timeout))
        if p.returncode != 0:
            out = (p.stdout + '\n' + p.stderr).strip().splitlines()
            shown = ' '.join([os.path.basename(cmd[0])] + [c.replace(cwd + os.sep, '') for c in cmd[1:]])
            raise Fail('`%s` exited %d:\n%s' % (shown[:200], p.returncode, '\n'.join(out[-40:])))
        return p.stdout + p.stderr


def need(tool, ctx_override=None):
    path = ctx_override or shutil.which(tool)
    if not path or not (os.path.exists(path) or shutil.which(path)):
        raise Skip('no %s' % tool)
    return path


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f:
        f.write(text)


def sdk_pkg(ctx, ex):
    """(name, exact version) of the SDK, or (None, None) when the component has no package."""
    comp = ctx.components[ex.sdk]
    _, name = package(comp)
    if not name:
        return None, None
    ver = ctx.versions[ex.sdk]
    return name, ver


def plain(ver):
    return ver[1:] if re.match(r'^v\d', ver) else ver


def check_go(ctx, ex, d):
    go = need('go')
    src = source(ex)
    if not re.search(r'^package \w+', src, re.M):
        raise Fail('no package clause: not standalone (mark a complete program or use wrap=)')
    write(os.path.join(d, 'main.go'), src)
    env = {'GOFLAGS': '-mod=mod', 'GOWORK': 'off'}
    ctx.run([go, 'mod', 'init', 'example'], d, env)
    name, ver = sdk_pkg(ctx, ex)
    gets = (['%s@%s' % (name, ver)] if name else []) + [x if '@' in x else x + '@latest' for x in ex.deps]
    if gets:
        ctx.run([go, 'get'] + gets, d, env)
    ctx.run([go, 'mod', 'tidy'], d, env)
    if name:
        got = ctx.run([go, 'list', '-m', '-f', '{{.Version}}', name], d, env).strip()
        if got != ver:
            raise Fail('go mod tidy moved %s to %s (pinned %s)' % (name, got, ver))
    # Wrapped fragments may end in a loop that returns: the template's trailing return is then unreachable.
    ctx.run([go, 'vet'] + (['-unreachable=false'] if ex.wrap else []) + ['./...'], d, env)


def npm_project(ctx, ex, d, extra):
    npm = need('npm')
    need('node')
    name, ver = sdk_pkg(ctx, ex)
    pkgs = (['%s@%s' % (name, plain(ver))] if name else []) + ex.deps + extra
    write(os.path.join(d, 'package.json'), json.dumps({'name': 'example', 'private': True, 'type': 'module'}))
    ctx.run([npm, 'install', '--save-exact', '--no-audit', '--no-fund', '--loglevel=error'] + pkgs, d)
    if name:
        got = json.load(open(os.path.join(d, 'node_modules', name, 'package.json')))['version']
        if got != plain(ver):
            raise Fail('npm installed %s@%s, pinned %s' % (name, got, ver))


def check_ts(ctx, ex, d):
    need('node')
    ext = 'tsx' if ex.fence == 'tsx' else 'ts'
    write(os.path.join(d, 'example.' + ext), source(ex))
    extra = ['typescript', '@types/node'] + (['@types/react'] if ext == 'tsx' else [])
    npm_project(ctx, ex, d, extra)
    write(os.path.join(d, 'tsconfig.json'), json.dumps({'compilerOptions': {
        'strict': True, 'noEmit': True, 'target': 'ES2022', 'module': 'nodenext', 'moduleResolution': 'nodenext',
        'lib': ['ES2023', 'DOM', 'DOM.Iterable'], 'jsx': 'react-jsx', 'skipLibCheck': True,
        'types': ['node']}, 'files': ['example.' + ext]}))
    ctx.run([os.path.join(d, 'node_modules', '.bin', 'tsc'), '-p', '.'], d)


JS_IMPORT = re.compile(r'^\s*import\s+(?:(.+?)\s+from\s+)?[\'"]([^\'"]+)[\'"]', re.M | re.S)
JS_REQUIRE = re.compile(r'\brequire\(\s*[\'"]([^\'"]+)[\'"]\s*\)')
JS_CHECKER = r'''
import { createRequire } from 'node:module';
const req = createRequire(import.meta.url);
const specs = JSON.parse(process.argv[2]);
let bad = 0;
for (const s of specs) {
  let m;
  try { m = s.cjs ? req(s.from) : await import(s.from); }
  catch (e) { console.error(`cannot load '${s.from}': ${e.message}`); bad++; continue; }
  for (const n of s.names) if (!(n in m)) { console.error(`'${s.from}' has no export '${n}'`); bad++; }
}
process.exit(bad ? 1 : 0);
'''


def js_imports(src):
    specs = []
    for clause, frm in JS_IMPORT.findall(src):
        names = []
        b = re.search(r'\{([^}]*)\}', clause or '')
        if b:
            names = [n.strip().split(' as ')[0].strip() for n in b.group(1).split(',') if n.strip()]
        specs.append({'from': frm, 'names': names, 'cjs': False})
    for frm in JS_REQUIRE.findall(src):
        specs.append({'from': frm, 'names': [], 'cjs': True})
    return specs


def check_js(ctx, ex, d):
    node = need('node')
    src = source(ex)
    cjs = bool(JS_REQUIRE.search(src)) and not JS_IMPORT.search(src)
    fname = 'example.' + ('cjs' if cjs else 'mjs')
    write(os.path.join(d, fname), src)
    npm_project(ctx, ex, d, [])
    ctx.run([node, '--check', fname], d)
    write(os.path.join(d, '_check_imports.mjs'), JS_CHECKER)
    ctx.run([node, '_check_imports.mjs', json.dumps(js_imports(src))], d)


def find_python(ctx, minimum):
    cands = [ctx.args.python] if ctx.args.python else \
        ['python3.14', 'python3.13', 'python3.12', 'python3.11', 'python3.10', 'python3']
    for c in cands:
        p = shutil.which(c)
        if not p:
            continue
        out = subprocess.run([p, '-c', 'import sys; print(*sys.version_info[:2])'], capture_output=True, text=True)
        if out.returncode == 0 and tuple(map(int, out.stdout.split())) >= minimum:
            return p
    raise Skip('no python >= %d.%d%s' % (minimum + (' (--python %s)' % ctx.args.python if ctx.args.python else '',)))


def check_py(ctx, ex, d):
    py = find_python(ctx, PY_MIN.get(ex.sdk, (3, 10)))
    name, ver = sdk_pkg(ctx, ex)
    pkgs = (['%s==%s' % (name, plain(ver))] if name else []) + \
        [x.replace('@', '==') for x in ex.deps] + ['mypy']
    key = hashlib.sha1(('%s|%s' % (py, ' '.join(sorted(pkgs)))).encode()).hexdigest()[:12]
    venv = os.path.join(ctx.workdir, '_venvs', key)
    if not os.path.exists(os.path.join(venv, '.ok')):
        shutil.rmtree(venv, ignore_errors=True)
        ctx.run([py, '-m', 'venv', venv], d)
        ctx.run([os.path.join(venv, 'bin', 'python'), '-m', 'pip', 'install', '-q', '--disable-pip-version-check']
                + pkgs, d)
        write(os.path.join(venv, '.ok'), '')
    vpy = os.path.join(venv, 'bin', 'python')
    write(os.path.join(d, 'example.py'), source(ex))
    ctx.run([vpy, '-m', 'py_compile', 'example.py'], d)
    # union-attr off: examples skip narrowing an Optional the API documents as set in that branch.
    ctx.run([vpy, '-m', 'mypy', '--ignore-missing-imports', '--follow-untyped-imports', '--check-untyped-defs', '--disable-error-code', 'union-attr',
             '--no-error-summary', '--cache-dir',
             os.path.join(venv, '.mypy_cache'), 'example.py'], d)


def check_rust(ctx, ex, d):
    cargo = need('cargo')
    src = source(ex)
    name, ver = sdk_pkg(ctx, ex)
    deps = []
    if name:
        feats = ', features = %s' % json.dumps(ex.features) if ex.features else ''
        deps.append('%s = { version = "=%s"%s }' % (name, plain(ver), feats))
    for x in ex.deps:
        parts = x.split('+')
        n, v = dep(parts[0])
        feats = ', features = %s' % json.dumps(parts[1:]) if parts[1:] else ''
        deps.append('%s = { version = "%s"%s }' % (n, v or '*', feats))
    write(os.path.join(d, 'Cargo.toml'), '[package]\nname = "example"\nversion = "0.0.0"\nedition = "2024"\n'
          'publish = false\n\n[dependencies]\n%s\n\n[workspace]\n' % '\n'.join(deps))
    write(os.path.join(d, 'src', 'main.rs' if re.search(r'\bfn main\s*\(', src) else 'lib.rs'), src)
    ctx.run([cargo, 'check', '--quiet'], d, {'CARGO_TARGET_DIR': os.path.join(ctx.workdir, '_cargo_target')})
    if name:
        lock = open(os.path.join(d, 'Cargo.lock')).read()
        if not re.search(r'name = "%s"\nversion = "%s"' % (re.escape(name), re.escape(plain(ver))), lock):
            raise Fail('Cargo.lock does not pin %s %s' % (name, plain(ver)))


def check_csharp(ctx, ex, d):
    dotnet = need('dotnet')
    major = ctx.run([dotnet, '--version'], d).strip().split('.')[0]
    name, ver = sdk_pkg(ctx, ex)
    refs = (['<PackageReference Include="%s" Version="[%s]" />' % (name, plain(ver))] if name else []) + \
        ['<PackageReference Include="%s" Version="%s" />' % (dep(x)[0], dep(x)[1] or '*') for x in ex.deps]
    write(os.path.join(d, 'example.csproj'), '''<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Exe</OutputType>
    <TargetFramework>net%s.0</TargetFramework>
    <ImplicitUsings>enable</ImplicitUsings>
    <Nullable>enable</Nullable>
  </PropertyGroup>
  <ItemGroup>
    %s
  </ItemGroup>
</Project>
''' % (major, '\n    '.join(refs)))
    write(os.path.join(d, 'Program.cs'), source(ex))
    ctx.run([dotnet, 'build', '-nologo', '-v', 'q', '-clp:ErrorsOnly'], d, {'DOTNET_CLI_TELEMETRY_OPTOUT': '1'})


def check_dart(ctx, ex, d):
    dart = need('dart')
    name, ver = sdk_pkg(ctx, ex)
    deps = (['  %s: %s' % (name, plain(ver))] if name else []) + \
        ['  %s: %s' % (dep(x)[0], dep(x)[1] or 'any') for x in ex.deps]
    write(os.path.join(d, 'pubspec.yaml'), 'name: example\npublish_to: none\nenvironment:\n'
          "  sdk: '>=3.7.0 <4.0.0'\ndependencies:\n%s\n" % '\n'.join(deps))
    write(os.path.join(d, 'lib', 'example.dart'), source(ex))
    ctx.run([dart, 'pub', 'get'], d)
    ctx.run([dart, 'analyze', 'lib'], d)


def check_swift(ctx, ex, d):
    swift = need('swift')
    name, ver = sdk_pkg(ctx, ex)
    pkgs, prods = [], []
    if name:
        repo = name.rstrip('/').split('/')[-1]
        if repo not in SWIFT_PRODUCTS:
            raise Fail('no product name for %s in SWIFT_PRODUCTS' % repo)
        pkgs.append('.package(url: "https://%s.git", exact: "%s")' % (name, plain(ver)))
        prods.append('.product(name: "%s", package: "%s")' % (SWIFT_PRODUCTS[repo], repo))
    write(os.path.join(d, 'Package.swift'), '''// swift-tools-version:6.0
import PackageDescription

let package = Package(
    name: "Example",
    platforms: [.macOS(.v13), .iOS(.v16)],
    dependencies: [%s],
    targets: [.target(name: "Example", dependencies: [%s])]
)
''' % (', '.join(pkgs), ', '.join(prods)))
    write(os.path.join(d, 'Sources', 'Example', 'Example.swift'), source(ex))
    ctx.run([swift, 'build', '-q'], d)


PHP_USE = re.compile(r'^use\s+(?:function\s+|const\s+)?([^;]+);', re.M)
PHP_CHECKER = r'''
require getcwd() . '/vendor/autoload.php';
$bad = 0;
foreach (array_slice($argv, 1) as $n) {
    if (str_contains($n, '::')) {
        [$c, $m] = explode('::', $n, 2);
        if (!method_exists($c, $m) && !defined($n)) { fwrite(STDERR, "$n: no such method or constant\n"); $bad++; }
        continue;
    }
    if (!class_exists($n) && !interface_exists($n) && !enum_exists($n) && !trait_exists($n)
        && !function_exists($n) && !defined($n)) { fwrite(STDERR, "`use $n`: not found\n"); $bad++; }
}
exit($bad ? 1 : 0);
'''


def php_uses(src):
    """Names imported with `use`, plus Class::member references to imported classes."""
    names, alias = [], {}
    for body in PHP_USE.findall(src):
        body = body.strip()
        g = re.match(r'(.*?)\\?\{(.*)\}$', body, re.S)
        items = [g.group(1).rstrip('\\') + '\\' + x.strip() for x in g.group(2).split(',') if x.strip()] if g \
            else [body]
        for x in items:
            parts = re.split(r'\s+as\s+', x, flags=re.I)
            names.append(parts[0].strip().lstrip('\\'))
            alias[(parts[1] if len(parts) > 1 else parts[0].split('\\')[-1]).strip()] = names[-1]
    for cls, member in re.findall(r'(?<![\w\\$])([A-Z]\w*)::([A-Za-z_]\w*)', src):
        if cls in alias and member != 'class':
            names.append('%s::%s' % (alias[cls], member))
    return names


def check_php(ctx, ex, d):
    php = need('php')
    composer = need('composer')
    src = source(ex)
    if not src.lstrip().startswith('<?php'):
        src = '<?php\n' + src
    name, ver = sdk_pkg(ctx, ex)
    req = {name: plain(ver)} if name else {}
    req.update({dep(x, ':')[0]: dep(x, ':')[1] or '*' for x in ex.deps})
    write(os.path.join(d, 'composer.json'), json.dumps({'require': req}, indent=2))
    write(os.path.join(d, 'example.php'), src)
    ctx.run([composer, 'install', '--no-interaction', '--no-progress', '--quiet'], d)
    ctx.run([php, '-l', 'example.php'], d)
    write(os.path.join(d, '_check_uses.php'), '<?php\n' + PHP_CHECKER)
    ctx.run([php, '_check_uses.php'] + php_uses(src), d)


def find_ruby(ctx):
    cands = [ctx.args.ruby] if ctx.args.ruby else \
        ['ruby', '/opt/homebrew/opt/ruby/bin/ruby', '/opt/homebrew/opt/ruby@3.4/bin/ruby', '/usr/local/opt/ruby/bin/ruby']
    for c in cands:
        p = shutil.which(c) or (c if os.path.exists(c) else None)
        if not p:
            continue
        out = subprocess.run([p, '-e', 'print RUBY_VERSION'], capture_output=True, text=True)
        if out.returncode == 0 and tuple(map(int, out.stdout.split('.')[:2])) >= (3, 4):
            return p
    raise Skip('no ruby >= 3.4 (--ruby)')


RUBY_CHECKER = r'''
bad = 0
ARGV.each do |ref|
  c, m = ref.split(".", 2)
  next unless Object.const_defined?(c.split("::").first)
  begin
    obj = Object.const_get(c)
  rescue NameError
    warn "#{c}: not defined"
    bad += 1
    next
  end
  if m && !obj.respond_to?(m)
    warn "#{c}.#{m}: no such method"
    bad += 1
  end
end
exit(bad.zero? ? 0 : 1)
'''


def check_ruby(ctx, ex, d):
    ruby = find_ruby(ctx)
    bindir = os.path.dirname(ruby)
    bundle = os.path.join(bindir, 'bundle')
    if not os.path.exists(bundle):
        raise Skip('no bundle next to %s' % ruby)
    name, ver = sdk_pkg(ctx, ex)
    gems = (['gem "%s", "%s"' % (name, plain(ver))] if name else []) + \
        ['gem "%s"%s' % (dep(x)[0], ', "%s"' % dep(x)[1] if dep(x)[1] else '') for x in ex.deps]
    write(os.path.join(d, 'Gemfile'), 'source "https://rubygems.org"\n%s\n' % '\n'.join(gems))
    src = source(ex)
    write(os.path.join(d, 'example.rb'), src)
    env = {'PATH': bindir + os.pathsep + os.environ.get('PATH', ''),
           'BUNDLE_PATH': os.path.join(ctx.workdir, '_bundle'), 'BUNDLE_GEMFILE': os.path.join(d, 'Gemfile')}
    ctx.run([bundle, 'install', '--quiet'], d, env)
    ctx.run([ruby, '-c', 'example.rb'], d, env)
    refs = re.findall(r'(?<![\w:.])([A-Z]\w*(?:::[A-Z]\w*)*)(?:\.([a-z_]\w*[?!]?))?', src)
    consts = sorted(set(c for c, _ in refs) | set('%s.%s' % (c, m) for c, m in refs if m))
    write(os.path.join(d, '_check_consts.rb'), RUBY_CHECKER)
    requires = ['-r' + r for r in re.findall(r'^require\s+["\']([^"\']+)["\']', src, re.M)] or \
        (['-r' + name] if name else [])
    ctx.run([bundle, 'exec', ruby] + requires + ['_check_consts.rb'] + consts, d, env)


def check_jvm(ctx, ex, d):
    gradle = need('gradle', ctx.args.gradle)
    need('java')
    comp = ctx.components[ex.sdk]
    _, name = package(comp)
    deps = (['%s:%s' % (name, plain(ctx.versions[ex.sdk]))] if name else []) + ex.deps
    src = source(ex)
    if ex.lang == 'java':
        cls = re.search(r'public\s+(?:final\s+)?class\s+(\w+)', src)
        write(os.path.join(d, 'src', 'main', 'java', (cls.group(1) if cls else 'Example') + '.java'), src)
        plugins, task = 'java', 'compileJava'
    else:
        write(os.path.join(d, 'src', 'main', 'kotlin', 'Example.kt'), src)
        plugins, task = 'kotlin("jvm") version "2.1.0"', 'compileKotlin'
    write(os.path.join(d, 'settings.gradle.kts'), 'rootProject.name = "example"\n')
    write(os.path.join(d, 'build.gradle.kts'), 'plugins { %s }\nrepositories { mavenCentral() }\n'
          'dependencies {\n%s\n}\n' % (plugins, '\n'.join('    implementation("%s")' % x for x in deps)))
    ctx.run([gradle, '-q', '--no-daemon', task], d)


CHECKS = {'go': check_go, 'ts': check_ts, 'js': check_js, 'py': check_py, 'rust': check_rust,
          'csharp': check_csharp, 'dart': check_dart, 'swift': check_swift, 'php': check_php,
          'ruby': check_ruby, 'java': check_jvm, 'kotlin': check_jvm}


def latest_versions(components):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from check_versions import latest_tag
    out = {}
    for name, comp in components.items():
        if package(comp)[0]:
            tag, err = latest_tag(comp['repo'])
            out[name] = tag or comp['verified']
            if err:
                print('WARN  %s: %s, using verified %s' % (name, err, comp['verified']))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--skill', help='comma separated skills (default: every skill with "examples" in checks.json)')
    ap.add_argument('--lang', help='comma separated languages')
    ap.add_argument('--id', help='comma separated example ids')
    ap.add_argument('--list', action='store_true', help='list marked examples and exit')
    ap.add_argument('--keep', action='store_true', help='keep the scratch directory')
    ap.add_argument('--workdir', help='scratch directory (kept)')
    ap.add_argument('--latest', action='store_true', help="use each SDK's latest release tag, not `verified`")
    ap.add_argument('--python', help='Python interpreter for py examples')
    ap.add_argument('--ruby', help='Ruby (>= 3.4) for ruby examples; bundle must sit next to it')
    ap.add_argument('--gradle', help='gradle executable for java/kotlin examples')
    ap.add_argument('-v', '--verbose', action='store_true')
    args = ap.parse_args()

    names = skills.select(args.skill) if args.skill else [s for s in skills.names() if skills.checks(s).get('examples')]
    comps, examples, errors = {}, [], []
    for s in names:
        comps[s] = skills.versions(s) or {}
        exs, errs = parse(s, comps[s])
        examples += exs
        errors += errs
    for e in errors:
        print('ERROR ' + e)
    if args.lang:
        langs = set(args.lang.split(','))
        examples = [e for e in examples if e.lang in langs]
    if args.id:
        ids = set(args.id.split(','))
        examples = [e for e in examples if e.id in ids]
    if args.list:
        for e in examples:
            print('%-32s %-7s %-18s %s%s' % (e.id, e.lang, e.sdk, e.where, ' wrap=' + e.wrap if e.wrap else ''))
        sys.exit(1 if errors else 0)

    workdir = os.path.abspath(args.workdir) if args.workdir else tempfile.mkdtemp(prefix='check-examples-')
    os.makedirs(workdir, exist_ok=True)
    ctx = Ctx(args, workdir)
    vers = {s: latest_versions(c) if args.latest else {k: v['verified'] for k, v in c.items()}
            for s, c in comps.items() if any(e.skill == s for e in examples)}
    results = []
    for ex in examples:
        ctx.components, ctx.versions = comps[ex.skill], vers[ex.skill]
        d = os.path.join(workdir, ex.skill, ex.id)
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        print('%-32s %-7s ...' % (ex.id, ex.lang), end=' ', flush=True)
        t = time.time()
        try:
            CHECKS[ex.lang](ctx, ex, d)
            status, detail = 'pass', ''
        except Skip as s:
            status, detail = 'skip', str(s)
        except Fail as f:
            status, detail = 'FAIL', str(f)
        except Exception as x:  # a bug in this script or an unexpected tool state
            status, detail = 'FAIL', '%s: %s' % (type(x).__name__, x)
        took = time.time() - t
        print('%s (%.0fs)%s' % (status, took, ' ' + detail if status == 'skip' else ''), flush=True)
        if status == 'FAIL':
            print('  ' + detail.replace('\n', '\n  '))
            print('  scratch project: %s' % d)
        results.append((ex, status, detail, took))

    print('\n%-32s %-7s %-18s %-12s %-6s %s' % ('example', 'lang', 'sdk', 'version', 'result', 'where'))
    for ex, status, detail, _ in results:
        lines = [l.strip() for l in detail.split('\n') if l.strip()]
        note = (lines[1] if len(lines) > 1 else lines[0])[:120] if lines else ''
        ver = vers[ex.skill][ex.sdk] if package(comps[ex.skill][ex.sdk])[0] else '-'
        print('%-32s %-7s %-18s %-12s %-6s %s %s' % (ex.id, ex.lang, ex.sdk, ver, status,
                                                     ex.where, note))
    counts = {s: sum(1 for r in results if r[1] == s) for s in ('pass', 'skip', 'FAIL')}
    print('%d passed, %d skipped, %d failed, %d marker errors' % (counts['pass'], counts['skip'], counts['FAIL'],
                                                                  len(errors)))
    if not (args.keep or args.workdir) and not counts['FAIL']:
        shutil.rmtree(workdir, ignore_errors=True)
    else:
        print('scratch directory: %s' % workdir)
    sys.exit(1 if counts['FAIL'] or errors else 0)


if __name__ == '__main__':
    main()
