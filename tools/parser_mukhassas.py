"""المخصص لابن سيده.

The source marks its titles in five ways:

    MARK (باب الخمر) أبو عبيد ...        the usual one: the title stands in brackets
    MARK شرح الواو فأما ما يكون ...      nothing shows where the title ends
    3 - (الجهل) صاحب العين ...           no mark, only the number and the brackets
    (القبر والدفن) MARK صاحب العين ...   the mark comes after the title
    وعلى فعلى السلحفى: ...               no sign at all

tools/mukhassas_titles.json holds the titles of the second and the last kind, taken from a second copy of the printed book
that marks them: "marked", "inline" with the letters that follow each, and "named": the first letters of an article and its
title where the title stands elsewhere or is lost (then the title is ours, in square brackets); "joined": the second lines of
titles printed on two lines, each with a mark of its own.
"""
import json
import re
from pathlib import Path

from arabic import letters, strip
from parsers import MARK, entry

TABLE = json.loads(Path(__file__).with_name('mukhassas_titles.json').read_text(encoding='utf-8'))
LISTED = sorted(((letters(t), t) for t in TABLE['marked']), key=lambda p: -len(p[0]))
JOINED = {letters(t) for t in TABLE['joined']}
BRACKETED = re.compile(r'[\s\-_\d?]*\(([^()…]{3,200})\)')
NUMBERED = re.compile(r'(?<=[ \u2028])[1-3] ?- ?\(([^()]{2,140})\)')
BEFORE_MARK = re.compile(r'\(([^()…]{4,120})\)[\s\d\-]*$')
LEVEL = re.compile(r'(?:[\s\\_\-(?\u200c]*(?<![\d/])[1-3](?= ?[\-\u200c]|\s*$) ?-?)*[\s_\-(?\u200c]*$')     # '2 - 3 - (': printer's numbers around a title
LEVEL_AFTER = re.compile(r'[\s_\-).?]*(?:[1-3] ?[-_][\s_\-]*)*')


def end_of(text, at, count):
    """The offset just after the count-th letter from at, with its vowel marks."""
    while count:
        count -= 'ء' <= text[at] <= 'ي' and text[at] != 'ـ'
        at += 1
    while at < len(text) and '\u064b' <= text[at] <= '\u0652':
        at += 1
    return at


def listed(text, a, b):
    """The end of the title that opens at a: the longest one of the table, at a word's end."""
    k = letters(text[a:min(b, a + 700)])
    for name, _ in LISTED:
        if k.startswith(name):
            end = end_of(text, a, len(name))
            if end >= b or not 'ء' <= text[end] <= 'ي':
                return end
    return None


def titles(book):
    """(start, end of title, title) of each article, in the order of the book."""
    text, found = book.text, []
    segments = book.segments()
    for n, (a, b) in enumerate(segments):
        while a < b and text[a] in ' \u2028-_?0123456789':
            a += 1
        opening = letters(text[a:min(b, a + 400)])
        named = next((title for start, title in TABLE['named'] if opening.startswith(start)), None)
        m = BRACKETED.match(text, a, b)
        if named:
            found.append((a, a, named))
        elif m:
            found.append((a, m.end(), m.group(1)))
        elif (end := listed(text, a, b)) is not None:
            found.append((a, end, text[a:end]))
        elif (m := BEFORE_MARK.search(text, max(0, a - 160), a - len(MARK))) and letters(m.group(1)):
            found.append((m.start(), a, m.group(1)))
    found += [(m.start(), m.end(), m.group(1)) for m in NUMBERED.finditer(text)]
    return found


def inline(book):
    """The titles that stand in the running text with no sign."""
    text = book.text
    places = [i for i, c in enumerate(text) if 'ء' <= c <= 'ي' and c != 'ـ']
    plain = ''.join(text[i] for i in places)
    at = 0
    for title, following in TABLE['inline']:
        name = letters(title)
        at = plain.index(name + following, at)
        start, end = places[at], end_of(text, places[at], len(name))
        yield start, end, text[start:end]


def mukhassas(book):
    rows = []
    for start, end, title in sorted(titles(book) + list(inline(book))):
        if rows and start < rows[-1][1]:                # the brackets before a mark, already read as a numbered title
            continue
        if letters(title) in JOINED and rows and not letters(book.text[rows[-1][1]:start]):
            start, _, first = rows.pop()
            title = first + ' ' + title
        rows.append((start, end, title))
    chapter = None
    for start, end, title in rows:
        numbers = LEVEL.search(book.text, max(0, start - 24), start)
        start = numbers.start() if numbers else start
        end = LEVEL_AFTER.match(book.text, end).end()
        head = ' '.join(title.replace(MARK, ' ').replace('\u2028', ' ').split()).strip(' ?.:،-_')
        if re.match(r'(كتاب|السفر)', strip(head)):
            chapter = strip(head)
        yield entry(start, end, head, None, chapter)
