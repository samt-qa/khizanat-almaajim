"""الفائق في غريب الحديث.

A section is named by two letters ('الحاء مع اللام') and closes with a list of references ('مأبورة في (سك)'). Inside it
stand the hadiths, each followed by its gloss. The word a hadith is filed under is printed in the margin; our text lost
it or dropped it into a sentence. Where the articles begin, their words and roots, and which words of our text belong
to the margin, were found by tools/align_faiq.py and are kept in tools/faiq_cuts.json.
"""
import json
import re
from pathlib import Path

from arabic import letter_names, strip
from parsers import entry

NL = '\u2028'
CUTS = Path(__file__).with_name('faiq_cuts.json')
SLIPS = {'الحيم': 'الجيم', 'االسين': 'السين'}                         # misprints in the section titles
MISNAMED = {'الغين مع الظاء': 'الغين مع الفاء'}
SECTIONS = {'الباء مع الباء': 'بب'}
REFERENCE = re.compile(r'(?:^|[\s\[(])ف[يى] ?\(? ?[ء-ي](?: ?[ء-ي]){0,4}(?: ?\)? ?و ?\([ء-ي ]+)? ?[)\]:/ .]*$')
OPENING = 'بسم الله الرحمن الرحيم'


def letters_of(title):
    return SECTIONS.get(title) or ''.join(letter_names(title))


def blank(s):
    return not strip(s).strip(' .[]()\u200c' + NL)


def lines(book):
    """(start, end) of each printed line."""
    cuts = sorted({0, *book.starts, *(m.end() for m in re.finditer(NL, book.text)), len(book.text)})
    for a, b in zip(cuts, cuts[1:]):
        s = book.text[a:b].rstrip(NL + ' ')
        lead = len(s) - len(s.lstrip(' .\u200c'))
        if s.strip(' .\u200c'):
            yield a + lead, a + len(s)


def sections(book, lost=()):
    """(start, end of the title, title); the title is None where a new letter of the alphabet opens.
    lost: titles our text has not, with their places."""
    found = []
    for a, b in lines(book):
        title = re.sub(r'\s+', ' ', strip(book.text[a:b])).strip(' .')
        title = re.sub('^[٠-٩] - ', '', title).replace('الزاى', 'الزاي').replace('الكاف والشين', 'الكاف مع الشين')     # the last figure of the page number stuck to it
        title = ' '.join(SLIPS.get(w, w) for w in title.split())
        if '\u200c' in book.text[max(a - 5, 0):a]:
            found.append((a, b, None))
        elif re.fullmatch(r'\S+ مع \S+', title) and len(letters_of(title)) == 2:
            if title == 'الراء مع الياء' and 'الراء مع الباء' not in [t for _, _, t in found]:       # the first of the two is misprinted
                title = 'الراء مع الباء'
            found.append((a, b, MISNAMED.get(title, title)))
    return sorted(found + [(at, at, title) for at, title in lost])


def references(text, a, b):
    """Start of the list that closes a section: 'مأبورة في (سك) . إبان في (قح) .'"""
    cut, odd = b, 0
    parts = [m for m in re.finditer(r'[^.]*(?:\.|$)', text[a:b]) if not blank(m.group())]
    for m in reversed(parts):
        s = strip(m.group()).replace(NL, ' ').strip()
        if REFERENCE.search(s) and len(s.split()) < 10:
            cut, odd = a + m.start(), 0
        elif odd or len(s.split()) > 4:
            break
        else:
            odd = 1
    return cut


def faiq(book):
    cuts = json.loads(CUTS.read_text(encoding='utf-8'))
    if cuts['length'] != len(book.text):
        raise SystemExit('the text of faiq changed: run tools/align_faiq.py')
    chars = list(book.text)
    for a, b in cuts['margin']:
        chars[a:b] = ' ' * (b - a)                                    # the margin word is the head, not a part of the text
    text = book.text = ''.join(chars)
    first = re.match(r'\s*(?:\S+\s+){3}\S+', text).end()              # the author's introduction
    yield dict(entry(0, first, OPENING), section=True)
    found = sections(book, cuts['titles'])
    ends = [s[0] for s in found[1:]] + [len(text)]
    articles = cuts['entries']
    for (a, b, title), end in zip(found, ends):
        yield entry(a, b, None, None, title)
        if title is None:
            continue
        mine = [e for e in articles if b <= e[0] < end]
        stop = references(text, mine[-1][0] if mine else b, end)
        if not blank(text[stop:end]):
            yield dict(entry(stop, stop, title, None, title), section=True)
        for at, head, root, given, *also in mine:
            yield dict(entry(at, at, head, root, title), inferred=not given, also=also)
