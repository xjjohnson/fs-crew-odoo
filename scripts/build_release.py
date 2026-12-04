#!/usr/bin/env python3
"""Builds dist/fs_crew-<version>.zip and its .sha256 from the FS Crew module folders.

Usage: python scripts/build_release.py [--root .] [--out dist]
Every folder under --root whose name starts with fs_crew and holds a __manifest__.py goes into the zip,
and every one of them must carry the same version (that is the release version, '19.0.0.1.0' -> '0.1.0').
The zip holds one top-level folder per module, without tests or caches, and the same bytes every time.
"""
import argparse
import ast
import hashlib
import os
import sys
import zipfile

SKIP_DIRS = {'__pycache__', 'tests', '.git'}
SKIP_SUFFIX = ('.pyc', '.pyo')


def short(v):
    return v[5:] if v.startswith('19.0.') else v


def modules(root):
    return sorted(d for d in os.listdir(root) if d.startswith('fs_crew') and os.path.isfile(os.path.join(root, d, '__manifest__.py')))


def version_of(root, mod):
    with open(os.path.join(root, mod, '__manifest__.py'), encoding='utf-8') as f:
        return short(str(ast.literal_eval(f.read())['version']))


def build(root, out):
    mods = modules(root)
    if 'fs_crew' not in mods:
        sys.exit('fs_crew (the core module) was not found under ' + root)
    versions = {m: version_of(root, m) for m in mods}
    if len(set(versions.values())) != 1:
        sys.exit('All modules must share one version, found: ' + ', '.join(f'{m} {v}' for m, v in versions.items()))
    version = versions['fs_crew']
    os.makedirs(out, exist_ok=True)
    name = f'fs_crew-{version}.zip'
    path = os.path.join(out, name)
    entries = []
    for mod in mods:
        src = os.path.join(root, mod)
        for r, dirs, files in os.walk(src):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            for fn in sorted(files):
                if fn.endswith(SKIP_SUFFIX):
                    continue
                full = os.path.join(r, fn)
                entries.append((full, os.path.join(mod, os.path.relpath(full, src)).replace(os.sep, '/')))
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        for full, arc in entries:
            info = zipfile.ZipInfo(arc, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            with open(full, 'rb') as f:
                z.writestr(info, f.read())
    sha = hashlib.sha256(open(path, 'rb').read()).hexdigest()
    with open(path + '.sha256', 'w') as f:
        f.write(f'{sha}  {name}\n')
    return version, path, sha, mods


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='.')
    ap.add_argument('--out', default='dist')
    a = ap.parse_args()
    v, p, s, m = build(a.root, a.out)
    print(v, p, s, ','.join(m))
