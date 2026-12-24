#!/usr/bin/env python3
"""The files of a release (docs/RELEASES.md): databases, one archive per dictionary, checksums.

    python tools/build_release.py out/
"""
import hashlib
import json
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import build_sqlite

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data'
PAPERS = ('LICENSE-DATA.md', 'docs/DATA.md', 'docs/SOURCES.md')          # what every archive carries with it


def pack(path, files):
    """Zip {name inside: file}. Fixed dates: the same content gives the same archive."""
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, file in sorted(files.items()):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            with file.open('rb') as src, z.open(info, 'w', force_zip64=True) as dst:
                while block := src.read(1 << 20):
                    dst.write(block)
    return path


def job(out, name):
    papers = {Path(p).name: ROOT / p for p in PAPERS}
    if name.endswith('.db'):
        db = out / name
        build_sqlite.build(db, build_sqlite.LITE if 'lite' in name else ())
        pack(out / f'{name}.zip', {name: db, **papers})
        db.unlink()
        return f'{name}.zip'
    if name == 'khizana-json':
        files = {str(f.relative_to(ROOT)): f for f in DATA.rglob('*.json')}
    else:
        files = {f'{name}/{f.name}': f for f in (DATA / name).glob('*.json')}
    pack(out / f'{name}.zip', {**files, **papers})
    return f'{name}.zip'


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise SystemExit(f'{out} is not empty')
    books = [b['id'] for b in json.loads((DATA / 'index.json').read_text(encoding='utf-8'))['books']]
    names = ['khizana.db', 'khizana-json', 'khizana-lite.db', *books]      # the slow ones first
    with ProcessPoolExecutor() as ex:
        done = list(ex.map(job, [out] * len(names), names))
    sums = []
    for name in sorted(done):
        sha = hashlib.sha256()
        with (out / name).open('rb') as f:
            while block := f.read(1 << 20):
                sha.update(block)
        sums.append(f'{sha.hexdigest()}  {name}')
    (out / 'SHA256SUMS.txt').write_text('\n'.join(sums) + '\n', encoding='utf-8')
    for name in ('khizana.db.zip', 'khizana-lite.db.zip', 'khizana-json.zip'):
        print(name, f'{(out / name).stat().st_size / 1e6:.0f} MB')
    print(len(done), 'archives in', out)


if __name__ == '__main__':
    main()
