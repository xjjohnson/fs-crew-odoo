#!/usr/bin/env python3
"""Builds dist/fs_crew-<version>.zip and its .sha256 from the fs_crew folder.

Usage: python scripts/build_release.py [--src fs_crew] [--out dist]
The version comes from the manifest ('19.0.0.1.0' -> '0.1.0'). The zip holds one
top-level folder named fs_crew, without tests or caches, and the same bytes every time.
"""
import argparse
import ast
import hashlib
import os
import sys
import zipfile

SKIP_DIRS = {'__pycache__', 'tests', '.git'}
SKIP_SUFFIX = ('.pyc', '.pyo')


def version_of(src):
    with open(os.path.join(src, '__manifest__.py'), encoding='utf-8') as f:
        v = str(ast.literal_eval(f.read())['version'])
    return v[5:] if v.startswith('19.0.') else v


def build(src, out):
    version = version_of(src)
    os.makedirs(out, exist_ok=True)
    name = f'fs_crew-{version}.zip'
    path = os.path.join(out, name)
    entries = []
    for root, dirs, files in os.walk(src):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for fn in sorted(files):
            if fn.endswith(SKIP_SUFFIX):
                continue
            full = os.path.join(root, fn)
            entries.append((full, os.path.join('fs_crew', os.path.relpath(full, src)).replace(os.sep, '/')))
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
    return version, path, sha


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default='fs_crew')
    ap.add_argument('--out', default='dist')
    a = ap.parse_args()
    v, p, s = build(a.src, a.out)
    print(v, p, s)
