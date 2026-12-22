#!/usr/bin/env python3
"""One SQLite file with full-text search for mobile apps and servers.

    python tools/build_sqlite.py                     # every dictionary -> khizana.db
    python tools/build_sqlite.py -o small.db lisan mufradat

Search ignores diacritics and hamza forms:
    SELECT e.id, e.head FROM search JOIN entries e ON e.rowid = search.rowid WHERE search MATCH 'الصبر' LIMIT 20;
Pass the words of the user through the same normalisation: see plain() below.
"""
import argparse
import json
import sqlite3
from pathlib import Path

from arabic import strip

DATA = Path(__file__).resolve().parent.parent / 'data'
FOLD = str.maketrans({'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ٱ': 'ا', 'ى': 'ي', 'ة': 'ه', 'ؤ': 'و', 'ئ': 'ي'})


def plain(s):
    return strip(s).translate(FOLD)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('-o', default='khizana.db')
    ap.add_argument('ids', nargs='*')
    o = ap.parse_args()
    books = [b for b in json.loads((DATA / 'index.json').read_text(encoding='utf-8'))['books'] if not o.ids or b['id'] in o.ids]
    Path(o.o).unlink(missing_ok=True)
    db = sqlite3.connect(o.o)
    db.executescript('''
        PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;
        CREATE TABLE books(id TEXT PRIMARY KEY, title TEXT, author TEXT, death_ah INT, grp TEXT, entries INT);
        CREATE TABLE entries(id TEXT UNIQUE, book TEXT, root TEXT, root_alt TEXT, root_also TEXT, root_inferred INT, head TEXT, text TEXT,
                             vol INT, page INT, chapter TEXT);
        CREATE VIRTUAL TABLE search USING fts5(head, text, content='', tokenize="unicode61 remove_diacritics 0");
    ''')
    row = 0
    for b in books:
        db.execute('INSERT INTO books VALUES(?,?,?,?,?,?)', (b['id'], b['title'], b['author'], b['death_ah'], b['group'], b['entries']))
        for f in b['files']:
            for e in json.loads((DATA / b['id'] / f['file']).read_text(encoding='utf-8')):
                row += 1
                db.execute('INSERT INTO entries(rowid,id,book,root,root_alt,root_also,root_inferred,head,text,vol,page,chapter) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                           (row, e['id'], b['id'], e['root'], e.get('root_alt'), ' '.join(e.get('root_also', ())) or None, int(e.get('root_inferred', False)), e['head'], e['text'],
                            e.get('vol'), e.get('page'), e.get('chapter')))
                db.execute('INSERT INTO search(rowid,head,text) VALUES(?,?,?)', (row, plain(e['head']), plain(e['text'])))
    db.executescript('CREATE INDEX by_root ON entries(root); CREATE INDEX by_alt ON entries(root_alt) WHERE root_alt IS NOT NULL;')
    db.commit()
    db.execute('PRAGMA optimize')
    db.close()
    print(row, 'entries ->', o.o, f'{Path(o.o).stat().st_size / 1e6:.0f} MB')


if __name__ == '__main__':
    main()
