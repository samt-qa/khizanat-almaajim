#!/usr/bin/env python3
"""Index files for the search page (index.html): run after build.py.

    python tools/build_site.py

The page has no server. It finds the byte range of an entry here and reads that range alone from data/.
site/index/meta.json    dictionaries, version of the data
site/index/roots.txt    every root and the number of dictionaries that have it
site/index/r-<xy>.json  roots that begin with xy -> {dictionary: [file, offset, length, file, offset, length ...]}
site/index/w-<xy>.json  words that begin with xy -> roots ('صبر,بصر'), or for an entry without a root its place ('@lisan 1 0 90')
"""
import hashlib
import json
import re
import shutil
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from arabic import strip

ROOT = Path(__file__).resolve().parent.parent
DATA, OUT = ROOT / 'data', ROOT / 'site' / 'index'
FOLD = str.maketrans({'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ٱ': 'ا', 'ى': 'ي', 'ة': 'ه', 'ؤ': 'و', 'ئ': 'ي', 'ء': None})
WEAK = 'اوي'


def fold(s):
    """As people type: no vowels, no hamza. site/app.js has the same function."""
    return re.sub('[^ا-ي ]', ' ', strip(s).translate(FOLD))


def bare(w):
    return w[2:] if w.startswith('ال') and len(w) > 4 else w


def pattern(root):
    """Words made from the root: 'مدرسة' and 'يدرسون' from درس."""
    part = [f'[{WEAK}]?' if c in 'أوي' else c for c in root]
    if sum(len(p) == 1 for p in part) < 2:
        return None
    if len(root) == 3 and root[1] == root[2]:
        part[2] = f'(?:[{WEAK}]?{root[2]})?'
    return re.compile(r'(?<![ا-ي])(?:[وف]?[بكل]?(?:ال|لل)?)([ايتنمسوه]{0,4}?' + f'[{WEAK}تنط]{{0,2}}'.join(part) + r'[اويهتنمك]{0,4})(?![ا-ي])')


def scan(book):
    """Places by root, words by root, and entries without a root, of one dictionary."""
    places, words, loose = defaultdict(list), defaultdict(set), []
    for number, f in enumerate(book['files']):
        at = 0
        for line in (DATA / book['id'] / f['file']).read_bytes().splitlines(keepends=True):
            size = len(line)
            if line[:1] == b'{':
                e = json.loads(line.rstrip().rstrip(b','))
                all_roots = [r for r in (e['root'], e.get('root_alt'), *e.get('root_also', ())) if r]
                for r in all_roots:
                    p = places[r]
                    if p and p[-3] == number and p[-2] + p[-1] == at:
                        p[-1] += size
                    else:
                        p += [number, at, size]
                head = [bare(w) for w in fold(e['head']).split()]
                if not e['root']:
                    if not e.get('section'):
                        loose.append((head, f"@{book['id']} {number} {at} {size}"))
                else:
                    if len(head) == 1 and len(head[0]) > 1:
                        words[e['root']].add('=' + head[0])
                    if not e.get('root_inferred') and (rx := pattern(e['root'])):
                        words[e['root']].update(bare(m) for m in rx.findall(fold(e['text'])))
            at += size
    return book['id'], dict(places), dict(words), loose


def name(kind, s):
    return OUT / f"{kind}-{'-'.join(f'{ord(c):04x}' for c in s)}.json"


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(',', ':'), sort_keys=True) + '\n', encoding='utf-8')


def main():
    books = json.loads((DATA / 'index.json').read_text(encoding='utf-8'))['books']
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    roots, votes, single = defaultdict(dict), defaultdict(Counter), defaultdict(set)
    with ProcessPoolExecutor(4) as ex:
        results = dict((r[0], r[1:]) for r in ex.map(scan, sorted(books, key=lambda b: -b['entries'])))
    for b in books:                                            # the order of the books, whatever finished first
        places, words, loose = results[b['id']]
        for r, p in places.items():
            roots[r][b['id']] = p
        for r, ws in words.items():
            for w in ws:
                votes[w.lstrip('=')][r] += 3 if w[0] == '=' else 1
        for head, place in loose:
            if len(head) <= 4:
                for w in {' '.join(head), *head}:
                    if len(w) > 2:
                        single[w].add(place)
    shards = defaultdict(dict)
    for r in sorted(roots):
        shards[r[:2]][r] = roots[r]
    for c, v in shards.items():
        dump(name('r', c), v)
    shards = defaultdict(dict)
    for w in sorted(votes.keys() | single.keys()):
        rank = sorted(votes[w].items(), key=lambda x: (-x[1], x[0])) if w in votes else []
        rank = [r for r, n in rank if n > 1 and n * 4 >= rank[0][1]][:4]
        value = ','.join([*rank, *sorted(single.get(w, ()))[:12]])
        if value and value != w:
            shards[w[:2]][w] = value
    for c, v in shards.items():
        dump(name('w', c), v)
    (OUT / 'roots.txt').write_text(''.join(f'{r} {len(roots[r])}\n' for r in sorted(roots)), encoding='utf-8')
    version = hashlib.sha256(b''.join(p.read_bytes() for p in sorted(OUT.iterdir()))).hexdigest()[:10]
    dump(OUT / 'meta.json', {'version': version, 'entries': sum(b['entries'] for b in books), 'roots': len(roots), 'books': [
        {'id': b['id'], 'title': b['title'], 'author': b['author'], 'death': b['death_ah'], 'group': b['group'], 'entries': b['entries'],
         'edition': '، '.join(filter(None, (b.get('publisher'), b.get('edition')))), 'files': [f['file'] for f in b['files']]} for b in books]})
    print(len(roots), 'roots,', sum(map(len, shards.values())), 'words,', len(list(OUT.iterdir())), 'files,',
          f'{sum(p.stat().st_size for p in OUT.iterdir()) / 1e6:.1f} MB')


if __name__ == '__main__':
    main()
