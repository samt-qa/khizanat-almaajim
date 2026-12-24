"""python check.py khizana-lite.db"""
import sys
from pathlib import Path

from khizana import article, books, connect, entry, fts, keys, neighbours, plain, roots, search, snippet

sys.stdout.reconfigure(encoding='utf-8')
db = connect(sys.argv[1])


def ids(rows):
    return ' '.join(e['id'] for e in rows)


for word in (Path(__file__).parent.parent / 'words.txt').read_text(encoding='utf-8').splitlines():
    print(f'[{word}]')
    print('  plain:', plain(word))
    print('  keys:', ' '.join(keys(word)))
    for root in roots(db, word):
        print(f'  article {root}:', ids(article(db, root)))
    for prefix in (False, True):
        hits = search(db, word, prefix)
        print(f'  search {fts(word, prefix)}:', ids(hits))
        for e in hits[:3]:
            print(f'    {e["title"]}, {e["vol"]}/{e["page"]}:', snippet(e['text'], word, prefix))

for id in ('mukhtar-1673', 'mukhtar-1', 'tarifat-2083', 'mukhtar-999999'):
    e = entry(db, id)
    print(id, '->', f'{e["id"]} {e["head"]} | {ids(neighbours(db, e))}' if e else 'none')
for b in books(db):
    print(b['grp'], b['id'], b['death_ah'], b['entries'])
