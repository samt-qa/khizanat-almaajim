#!/usr/bin/env python3
"""Use an EPUB as the text of a dictionary.

    python tools/import_epub.py --inspect book.epub        # show headings and page marks, write nothing
    python tools/import_epub.py lisan book.epub            # one file (or several volumes in order)
    python tools/build.py lisan

The pages go to .cache/pages/<book id>.jsonl, where build.py reads them. The EPUB itself is never copied into the
repository. Line breaks are kept, so verses stay on lines of their own. Footnotes are left out.
"""
import argparse
import json
import posixpath
import re
import sys
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree

from catalog import BOOKS

ROOT = Path(__file__).resolve().parent.parent
PAGES = ROOT / '.cache' / 'pages'
MARK = '\u200c \u200c'
DIGITS = str.maketrans('٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹', '01234567890123456789')
BLOCK = {'p', 'div', 'br', 'li', 'tr', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'hr', 'blockquote', 'section'}
HEADING = {'h1', 'h2', 'h3', 'h4', 'h5', 'h6'}
VOID = {'br', 'hr', 'img', 'meta', 'link', 'input', 'col', 'wbr'}
NOTE = re.compile(r'(^|[\s_-])(foot-?notes?|hamesh|hamish|endnotes?)($|[\s_-])', re.I)
TITLE = re.compile(r'(^|[\s_-])(title|heading|bab|fasl)($|[\s_-])', re.I)
# 'الجزء: 1 ¦ الصفحة: 25'  /  '[ص: 25]'  /  '(1/25)' alone on its line. '[الإخلاص: 1]' and '[2/25]' in running text are not page marks.
PAGE = re.compile(r'[\[(⦗]? ?(?:الجزء ?: ?(\d+) ?[¦|\-–،/]? ?)?(?<![ء-ي\u064b-\u0652])(?:الصفحة|صفحة|ص) ?: ?(\d+) ?[\])⦘]?|(?m:^)[\[(]?(\d+) ?/ ?(\d+)[\])]?(?m:$)')


class Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.stack, self.skip = [], [], 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = f"{a.get('class') or ''} {a.get('epub:type') or ''}"
        if tag in BLOCK:
            self.out.append('\n')
        if tag in VOID:
            return
        note = bool(NOTE.search(cls)) or tag in ('script', 'style', 'head')
        title = tag in HEADING or bool(TITLE.search(cls))
        if title and not self.skip and not any(t for _, _, t in self.stack):
            self.out.append(MARK)
        self.stack.append((tag, note, title))
        self.skip += note

    def handle_endtag(self, tag):
        if tag not in [t for t, _, _ in self.stack]:
            return
        while self.stack:
            t, note, _ = self.stack.pop()
            self.skip -= note
            if t == tag:
                break
        if tag in BLOCK:
            self.out.append('\n')

    def handle_data(self, data):
        if not self.skip:
            self.out.append(re.sub(r'\s+', ' ', data))


def documents(path):
    """The XHTML files of the EPUB in reading order."""
    with zipfile.ZipFile(path) as z:
        strip_ns = lambda tag: tag.rsplit('}', 1)[-1]
        box = ElementTree.fromstring(z.read('META-INF/container.xml'))
        opf = next(e.get('full-path') for e in box.iter() if strip_ns(e.tag) == 'rootfile')
        tree = ElementTree.fromstring(z.read(opf))
        items = {e.get('id'): e.get('href') for e in tree.iter() if strip_ns(e.tag) == 'item'}
        for ref in (e for e in tree.iter() if strip_ns(e.tag) == 'itemref'):
            name = posixpath.normpath(posixpath.join(posixpath.dirname(opf), unquote(items[ref.get('idref')])))
            yield name, z.read(name).decode('utf-8', 'replace')


def pages(paths):
    """Yield {'vol', 'page', 'text', 'notes'} for every page mark, or for every file when there is none."""
    vol, page = 1, 0
    for i, path in enumerate(paths, 1):
        if len(paths) > 1:
            vol = i
        for _, html in documents(path):
            parser = Text()
            parser.feed(html)
            text = ''.join(parser.out)
            text = re.sub(r' *\n[ \n]*', '\n', text).strip('\n')
            text = re.sub(re.escape(MARK) + r'\s*', MARK, text)
            seen = [m for m in PAGE.finditer(text.translate(DIGITS)) if m.group(2) or m.group(4)]
            if not seen:
                page += 1
                if text.strip():
                    yield {'vol': vol, 'page': page, 'text': text, 'notes': False}
                continue
            # '[ص: 12]' opens page 12 wherever it stands. A footer such as 'الجزء: 1 ¦ الصفحة: 12' closes the page before
            # it, unless it stands at the very top of the file.
            top = not text[:seen[0].start()].strip()
            at, opened = 0, False
            for m in seen:
                bracket = m.group().strip()[:2] in ('[ص', '⦗ص')
                opens = top or bracket
                if bracket and not page < int(m.group(2)) <= page + 3 and page:
                    continue                      # '[ص: 6]' is a verse of the sura of that name
                before = text[at:m.start()].strip('\n ')
                new_vol, new_page = int(m.group(1) or m.group(3) or vol), int(m.group(2) or m.group(4))
                if not opens and not opened:
                    vol, page = new_vol, new_page
                if before:
                    yield {'vol': vol, 'page': page, 'text': before, 'notes': False}
                vol, page, at, opened = new_vol, new_page, m.end(), opens
            if text[at:].strip():
                yield {'vol': vol, 'page': page, 'text': text[at:].strip('\n '), 'notes': False}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--inspect', action='store_true')
    ap.add_argument('--edition')
    ap.add_argument('--publisher')
    ap.add_argument('args', nargs='+', metavar='[id] file.epub')
    o = ap.parse_args(argv)
    if o.inspect:
        rows = list(pages(o.args))
        text = '\n'.join(r['text'] for r in rows)
        heads = [h.split('\n')[0][:90] for h in text.split(MARK)[1:]]
        print(len(rows), 'pages,', len(heads), 'headings,', len(re.findall('[\u064b-\u0652]', text)), 'diacritics,', len(text), 'characters')
        print('first/last page:', *[(r['vol'], r['page']) for r in rows[:1] + rows[-1:]])
        print('\n'.join(heads[::max(1, len(heads) // 40)][:40]))
        return 0
    bid, files = o.args[0], o.args[1:]
    if bid not in BOOKS or not files:
        ap.error(f'unknown dictionary {bid!r}: add it to tools/catalog.py first. Known: {", ".join(BOOKS)}')
    PAGES.mkdir(parents=True, exist_ok=True)
    target, n = PAGES / f'{BOOKS[bid][0]}.jsonl', 0
    with open(target, 'w', encoding='utf-8') as f:
        f.write(json.dumps({'meta': {'title': BOOKS[bid][2], 'edition': o.edition, 'publisher': o.publisher, 'from': 'epub'}}, ensure_ascii=False) + '\n')
        for r in pages(files):
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
            n += 1
    print(n, 'pages ->', target.relative_to(ROOT))
    return 0


if __name__ == '__main__':
    sys.exit(main())
