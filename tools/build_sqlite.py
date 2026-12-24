#!/usr/bin/env python3
"""One SQLite file with full-text search for mobile apps and servers.

    python tools/build_sqlite.py                     # every dictionary -> khizana.db
    python tools/build_sqlite.py -o small.db lisan mufradat
    python tools/build_sqlite.py --lite              # a small choice of them -> khizana-lite.db

The tables are described in docs/RELEASES.md. Search ignores diacritics and hamza forms:
    SELECT e.id, e.head FROM search JOIN entries e ON e.n = search.rowid WHERE search MATCH 'الصبر' LIMIT 20;
Pass the words of the user through the same normalisation: see plain() below. The index holds the plain words, and snippet()
and highlight() cut the text of the entry itself; they count a mark as part of its word (Mn), so the places agree.
"""
import argparse
import json
import sqlite3
from datetime import date
from pathlib import Path

from arabic import strip

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data'
FOLD = str.maketrans({'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ٱ': 'ا', 'ى': 'ي', 'ی': 'ي', 'ک': 'ك', 'ة': 'ه', 'ؤ': 'و', 'ئ': 'ي'})
LITE = ('mukhtar', 'misbah', 'maqayis', 'mufradat', 'nihaya', 'tarifat')
TABLES = '''
    PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;
    CREATE TABLE info(key TEXT PRIMARY KEY, value TEXT);
    CREATE TABLE books(id TEXT PRIMARY KEY, title TEXT, author TEXT, death_ah INT, grp TEXT, entries INT, edition TEXT, publisher TEXT);
    CREATE TABLE entries(n INTEGER PRIMARY KEY, id TEXT UNIQUE, book TEXT, pos INT, root TEXT, root_alt TEXT, root_also TEXT,
                         root_inferred INT, head TEXT, text TEXT, vol INT, page INT, chapter TEXT, section INT);
    CREATE TABLE roots(root TEXT, n INT, PRIMARY KEY(root, n)) WITHOUT ROWID;
    CREATE TABLE moved(old TEXT PRIMARY KEY, new TEXT);
    CREATE VIRTUAL TABLE search USING fts5(head, text, content='entries', content_rowid='n',
                                             tokenize="unicode61 remove_diacritics 0 categories 'L* N* Co Mn'");
'''


def plain(s):
    return strip(s).translate(FOLD)


def build(path, chosen=()):
    index = json.loads((DATA / 'index.json').read_text(encoding='utf-8'))
    books = [b for b in index['books'] if not chosen or b['id'] in chosen]
    names = {b['id'] for b in books}
    if missing := set(chosen) - names:
        raise SystemExit(f'no such dictionary: {", ".join(sorted(missing))}')
    path = Path(path)
    path.unlink(missing_ok=True)
    db = sqlite3.connect(path)
    db.executescript(TABLES)
    n = 0
    for b in books:
        db.execute('INSERT INTO books VALUES(?,?,?,?,?,?,?,?)',
                   (b['id'], b['title'], b['author'], b['death_ah'], b['group'], b['entries'], b['edition'], b['publisher']))
        pos = 0
        for f in b['files']:
            rows, roots, words = [], [], []
            for e in json.loads((DATA / b['id'] / f['file']).read_text(encoding='utf-8')):
                n, pos = n + 1, pos + 1
                also = e.get('root_also', ())
                rows.append((n, e['id'], b['id'], pos, e['root'], e.get('root_alt'), ' '.join(also) or None, int(e.get('root_inferred', False)),
                             e['head'], e['text'], e.get('vol'), e.get('page'), e.get('chapter'), int(e.get('section', False))))
                roots += [(r, n) for r in {e['root'], e.get('root_alt'), *also} - {None}]
                words.append((n, plain(e['head']), plain(e['text'])))
            db.executemany(f'INSERT INTO entries VALUES({",".join("?" * 14)})', rows)
            db.executemany('INSERT INTO roots VALUES(?,?)', roots)
            db.executemany('INSERT INTO search(rowid,head,text) VALUES(?,?,?)', words)
    moved = json.loads((DATA / 'moved.json').read_text(encoding='utf-8'))
    db.executemany('INSERT INTO moved VALUES(?,?)', [x for x in moved.items() if x[0].rsplit('-', 1)[0] in names])
    db.executemany('INSERT INTO info VALUES(?,?)', [('version', index['version']), ('date', date.today().isoformat()), ('entries', str(n))])
    db.execute('CREATE INDEX by_place ON entries(book, pos)')
    db.execute("INSERT INTO search(search) VALUES('optimize')")
    db.commit()
    db.execute('PRAGMA optimize')
    db.execute('VACUUM')
    db.close()
    print(n, 'entries ->', path, f'{path.stat().st_size / 1e6:.0f} MB')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('-o')
    ap.add_argument('--lite', action='store_true')
    ap.add_argument('ids', nargs='*')
    o = ap.parse_args()
    build(o.o or ('khizana-lite.db' if o.lite else 'khizana.db'), LITE if o.lite else o.ids)


if __name__ == '__main__':
    main()
