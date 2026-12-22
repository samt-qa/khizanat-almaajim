#!/usr/bin/env python3
"""Download the dictionaries that catalog.py takes from Turath and cache their pages.

    python tools/fetch_turath.py            # those not cached yet
    python tools/fetch_turath.py faiq       # some of them, again

Source: https://files.turath.io/books-v3/<shamela id>.json
Editors' footnotes are not copied: only a flag that the page had some.
"""
import importlib.util
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

from catalog import BOOKS, TURATH_PAGES

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / '.cache' / 'turath'
PAGES = ROOT / '.cache' / 'pages'
URL = 'https://files.turath.io/books-v3/{}.json'
MARK = '\u200c \u200c'
NOTES = re.compile(r'\n?_{6,}\s*\n')


def download(sid):
    f = RAW / f'{sid}.json'
    if not f.exists():
        RAW.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(URL.format(sid), headers={'User-Agent': 'Mozilla/5.0 (compatible; dictionary-import)'})
        with urllib.request.urlopen(req, timeout=120) as r:
            f.write_bytes(r.read())
        time.sleep(1)
    return json.loads(f.read_text(encoding='utf-8'))


def card(book):
    """Publisher and edition as printed on the book's card."""
    text = json.dumps(book.get('meta') or {k: v for k, v in book.items() if k != 'pages'}, ensure_ascii=False).replace('\\n', '\n')
    find = lambda key: (m.group(1).strip() if (m := re.search(rf'^{key}:\s*(.+)$', text, re.M)) else None)
    return {'publisher': find('الناشر'), 'edition': find('الطبعة') or find('عام النشر')}


def page(p):
    """(text without footnotes, footnotes)"""
    parts = NOTES.split(p['text'], maxsplit=1)
    text = re.sub(r'''<span data-type=['"]title['"][^>]*>(.*?)</span>''', lambda m: MARK + re.sub(r'\s+', ' ', m.group(1)).strip() + ' ', parts[0], flags=re.S)
    text = re.sub(r'<[^>]+>', '', text).replace('\u200c\u200c \u200c', MARK)
    return re.sub(r' ?\(\^\d{1,3}\)', '', text), parts[1] if len(parts) > 1 else ''


def convert(sid, prepare=None):
    book = download(sid)
    PAGES.mkdir(parents=True, exist_ok=True)
    with open(PAGES / f'{sid}.jsonl', 'w', encoding='utf-8') as f:
        f.write(json.dumps({'meta': {'from': 'turath', **card(book)}}, ensure_ascii=False) + '\n')
        for p in book['pages']:
            text, notes = page(p)
            if prepare:
                text = prepare(text, notes)
            f.write(json.dumps({'vol': p.get('vol'), 'page': p.get('page'), 'text': text, 'notes': bool(notes)}, ensure_ascii=False) + '\n')


def complete(sid, numbers):
    """Add to pages of the main source the articles it lacks; every 'head:' line of Turath's copy is one article."""
    f = PAGES / f'{sid}.jsonl'
    rows = [json.loads(x) for x in f.read_text(encoding='utf-8').splitlines()]
    if rows[0]['meta'].get('completed'):
        return
    rows[0]['meta']['completed'] = numbers
    head = lambda line: re.sub('[^ء-ي]', '', line.split(':')[0])
    for r in rows[1:]:
        n = int(float(r['page'])) if re.fullmatch(r'\d+(\.\d+)?', str(r['page'])) else None
        if n not in numbers:
            continue
        seen = {head(x) for x in r['text'].split(MARK)}
        for p in download(sid)['pages']:
            if p.get('page') != n:
                continue
            for line in re.sub(r'(?<=\S) ?[٠-٩]{1,2}(?=[ .،]|$)', '', page(p)[0].replace(MARK, ''), flags=re.M).splitlines():
                if ':' in line[:40] and head(line) not in seen:
                    seen.add(head(line))
                    r['text'] += ' ' + MARK + line.strip()
    f.write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows), encoding='utf-8')


def main(names):
    for bid, v in BOOKS.items():
        if v[1] == 'turath' and (bid in names or not names and not (PAGES / f'{v[0]}.jsonl').exists()):
            print(bid, v[0])
            own = f'parser_{v[6]}'                # a book's own parser may also prepare or convert its pages
            found = importlib.util.find_spec(own)
            own = importlib.import_module(own) if found else None
            if hasattr(own, 'convert'):
                own.convert(v[0])
            else:
                convert(v[0], getattr(own, 'prepare', None))
        if bid in TURATH_PAGES and (bid in names or not names):
            print(bid, 'pages', TURATH_PAGES[bid])
            complete(v[0], TURATH_PAGES[bid])


if __name__ == '__main__':
    main(sys.argv[1:])
