#!/usr/bin/env python3
"""Check the published files: structure, numbering, index, and that each root really opens its article.

    python tools/validate.py
"""
import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import ids
from arabic import spelled

DATA = Path(__file__).resolve().parent.parent / 'data'


def check(bid):
    d, errors = DATA / bid, []
    info = json.loads((d / 'meta.json').read_text(encoding='utf-8'))
    n = empty = rooted = good = marks = 0
    seen = set()
    for f in info['files']:
        rows = json.loads((d / f['file']).read_text(encoding='utf-8'))
        if f['first'] != n + 1 or f['last'] != n + len(rows):
            errors.append(f'{bid}/{f["file"]}: wrong range')
        if f['ids'] != ids.runs(rows):
            errors.append(f'{bid}/{f["file"]}: wrong ids')
        for e in rows:
            n += 1
            if not re.fullmatch(bid + r'-[1-9]\d*', e['id']) or e['id'] in seen:
                errors.append(f'{bid}: id {e["id"]} at {n}')
            seen.add(e['id'])
            if not isinstance(e.get('head'), str) or not isinstance(e.get('text'), str) or 'root' not in e:
                errors.append(f'{e["id"]}: missing field')
            if re.search('[\u200c\ufffd⦗⦘]|<[a-zA-Z/]', e['text']):
                marks += 1
            if 'النشر بالشاملة' in e['text'] or 'أعده للشاملة' in e['text']:
                errors.append(f'{e["id"]}: contains the library card')
            if len(e['text']) < 3:
                empty += 1
            elif e['root'] and not e.get('root_inferred'):
                rooted += 1
                good += spelled(e['root'], e['text'])
    if n != info['entries']:
        errors.append(f'{bid}: {n} entries, meta says {info["entries"]}')
    return bid, n, empty, marks, rooted, good, errors


def main():
    index = json.loads((DATA / 'index.json').read_text(encoding='utf-8'))
    failed, total = [], 0
    with ProcessPoolExecutor() as ex:
        for bid, n, empty, marks, rooted, good, errors in ex.map(check, [b['id'] for b in index['books']]):
            total += n
            failed += errors
            print(f'{bid:10s} entries {n:6d}  empty {empty:4d}  stray marks {marks:3d}  root confirmed by text '
                  + (f'{100 * good / rooted:5.1f}%' if rooted else '   -'))
    sizes = {b['id']: b['entries'] for b in index['books']}
    for r, where in json.loads((DATA / 'roots.json').read_text(encoding='utf-8')).items():
        for bid, nums in where.items():
            if bid not in sizes or not all(1 <= x <= sizes[bid] for x in nums):
                failed.append(f'roots.json: {r} -> {bid} {nums[:3]}')
    if ids.check():
        failed.append('ids of the last release are lost: see docs/RELEASES.md')
    if total != index['entries']:
        failed.append(f'index.json says {index["entries"]}, found {total}')
    print('total', total, '-', 'OK' if not failed else f'{len(failed)} problems')
    print('\n'.join(failed[:20]))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
