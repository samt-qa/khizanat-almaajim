"""غريب الحديث لابن الجوزي.

'باب الباء مع الراء' gives the first two letters; the hadiths follow, a line each, with the gloss of one word.
The book marks neither the word nor its root. Where each statement begins, its word and our root were worked out by
tools/align_ibnjawzi.py from the parallel dictionaries of hadith and are kept in tools/ibnjawzi_cuts.json.
"""
import bisect
import json
import re
from pathlib import Path

from arabic import letter_names, letters, strip
from parsers import MARK, entry

NL = '\u2028'
CUTS = Path(__file__).with_name('ibnjawzi_cuts.json')
TITLE = re.compile(rf'(?:{re.escape(MARK)}|(?<={NL} )(?=بَاب الْبَاء مَعَ الظ))([^{NL}]*)')
# titles that name a wrong letter, or lack one: (letters of the title before, letters meant)
REAL = {'باب الباء مع الصاد': ('بص', 'بض'), 'باب العين مع التاء': ('غب', 'غت'), 'باب الواو مع العين': (None, 'وغ'), 'باب الغين': (None, 'غب'),
        'باب اللام مع': (None, 'لع'), 'باب الفاء مع الأف': (None, 'فء'), 'باب الألف مع الفآء': (None, 'ءف')}


def blank(text, a, b):
    return text[:a] + re.sub('[^\u2028]', ' ', text[a:b]) + text[b:]


def clean(book):
    """Blank, keeping every offset: page numbers, lines that the export prints on two pages, the copyists' closing lines."""
    t = book.text
    for m in list(re.finditer(r' [٠-٩]{3}(?= )', t)):
        t = blank(t, m.start(), m.end())
    for a, b, c in zip(book.starts, book.starts[1:], book.starts[2:] + [len(t)]):
        first = letters(t[b:c].split(NL)[0])
        at = a
        for line in t[a:b].split(NL)[:-1] if len(first) > 20 else ():
            if letters(line) == first:
                t = blank(t, at, b)
                break
            at += len(line) + 1
    end = re.search('آخر الْكتاب وَالْحَمْد لله', t)
    book.text = blank(t, end.start(), len(t))


def chapters(book):
    """(start, end of the title, end, title, letters)"""
    found, last = [], ''
    ms = list(TITLE.finditer(book.text))
    for m, nxt in zip(ms, ms[1:] + [None]):
        page = (book.starts + [len(book.text)])[bisect.bisect_right(book.starts, m.start())]          # a title ends with its page
        title = re.sub(r'\s+', ' ', strip(book.text[m.start(1):min(m.end(), page)])).strip()
        title = re.sub('^في حديث باب', 'باب', re.sub('^بال ', 'باب ', title))
        two = ''.join(letter_names(title))[:2]
        before, meant = REAL.get(title, (None, two))
        two = meant if before in (None, last) else two
        if title.startswith('كتاب'):
            two = ''
        found.append((m.start(), min(m.end(), page), nxt.start() if nxt else len(book.text), title, two))
        last = two or last
    return found


def ibnjawzi(book):
    clean(book)
    cuts = json.loads(CUTS.read_text(encoding='utf-8'))
    if cuts['length'] != len(book.text):
        raise SystemExit('the text of ibnjawzi changed: run tools/align_ibnjawzi.py')
    titles = chapters(book)
    a = book.starts[1]                               # after the library card
    yield entry(a, a, 'مقدمة المؤلف', None, None)
    for a, b, _, title, _two in titles:
        yield entry(a, a, None, None, title)
    k = 0
    for at, head, root in cuts['entries']:
        while k + 1 < len(titles) and titles[k + 1][0] <= at:
            k += 1
        yield dict(entry(at, at, head, root, titles[k][3]), inferred=bool(root))
