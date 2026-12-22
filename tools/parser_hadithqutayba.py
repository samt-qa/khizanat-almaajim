"""غريب الحديث لابن قتيبة.

The book opens with the words of the jurists ('الشفعة', 'الظهار'), most of them under a printed title. Then come the
hadiths of the Prophet, of each Companion and Follower, and those whose speaker is unknown. A hadith is quoted with its
chain, and its phrases are explained one after the other ('وقوله: ...', 'والغيمة أن يكون ...').
An article is one explained phrase; the first one of a hadith begins with the hadith itself. The book prints no roots.
Where the phrases begin, their heads and our roots are worked out by tools/align_hadithqutayba.py from the parallel
dictionaries of hadith and are kept in tools/hadithqutayba_cuts.json.
"""
import json
import re
from pathlib import Path

from arabic import letters, strip
from parsers import MARK, entry

NL = '\u2028'
CUTS = Path(__file__).with_name('hadithqutayba_cuts.json')
D = '[\u064b-\u0652\u0670]*'


def loose(words):
    """The words with any vowels between their letters."""
    return ' '.join(D.join(w) + D for w in words.split())


METRE = '|'.join(loose(w) for w in 'الطويل البسيط الوافر الكامل الرجز الرمل السريع المنسرح الخفيف المتقارب المديد الهزج الزجر'.split())
NAME = f"(?:(?:{loose('من')}|{loose('عن')}) )?(?:(?:{loose('مجزوء')}|{loose('مخلع')}) )?(?:{METRE})"
EDITOR = [
    r'\[[٠-٩]+ ?/ ?[أاب]\]',                                                     # leaves of the manuscript
    r'\([٠-٩]+\)',                                                               # note numbers
    rf'(?:{NL}|^)\W*[٠-٩]+ *- ?(?=\S|$)|(?<=\. )[٠-٩]+ - (?=\S)|(?<=\] )[٠-٩]+ - (?=\.\.\.)|(?<= )٤٥٧(?= )',     # numbers of hadiths and verses
    rf'\[{NAME} ?[\[\]]:?',                                                           # metres
    rf"(?<= ){loose('من')} (?:{loose('مجزوء')} )?(?:{METRE})[.:]?(?= +(?:{NL} *)*\.\.|\.? *$| *{NL})",
    rf"(?<=: ){loose('من')} (?:{loose('مجزوء')} )?(?:{METRE})(?= )",
]
SCRIBE = (r'آخر الجزء الأول من الأصل', r'آخر الجزء الثاني', r'آخر الجزء الخامس من غريب الحديث من أصل النجيرمي', r'آخر الجزء السادس والحمد لله')
CLOSING = re.compile(rf"(?:{NL}|^|(?<=\.))[ .]*(?:{loose('نجز')}|{loose('تم')} {loose('حديث')}|{loose('آخر حديث')}|{loose('وصلى الله على محمد')})[ .][^{NL}]*")      # 'نجز بحمد الله'
# the chapters of the first part; every other title in it is a word to explain
PARTS = ('ذكر الألفاظ', 'الوضوء وما', 'في الصلاة', 'وقال أبو محمد', 'النكاح والطلاق', 'الفاظ تعرض', 'تفسير ما', 'ذكر ألفاظ', 'ذكر أهل')


def blank(text, a, b):
    return text[:a] + re.sub(f'[^{NL}]', ' ', text[a:b]) + text[b:]


def clean(book):
    """Blank what is not Ibn Qutayba's, keeping every offset."""
    t = book.text
    for a, b in zip(book.starts, book.starts[1:] + [len(t)]):
        page = t[a:b]
        for rx in EDITOR:
            page = re.sub(rx, lambda m: re.sub(f'[^{NL}]', ' ', m.group()), page)
        t = t[:a] + page + t[b:]
    for rx in (EDITOR[-2], r'\[(?=معمر)|(?<=معمر )[^\[\]]*\]'):                    # a metre across two pages; '[معمر من الخفيف]'
        t = re.sub(rx, lambda m: re.sub(f'[^{NL}]', ' ', m.group()), t)
    for words in SCRIBE:                                                         # the copyists' closing lines
        m = re.search(loose(words), t)
        a, b = m.start() - (len(MARK) if t[m.start() - 1] == '\u200c' else 0), next(x for x in book.starts if x > m.start())
        t = blank(t, a, b)
    for a, b in zip(book.starts, book.starts[1:]):                               # they fill a line
        for m in CLOSING.finditer(t[a:b]):
            t = blank(t, a + m.start(), a + m.end())
    t = blank(t, book.starts[-1], len(t))                                        # the colophon
    # marks inside a sentence are no titles
    for m in re.finditer(re.escape(MARK), t):
        before = t[:m.start()].rstrip(' -')
        page = max(x for x in book.starts if x <= m.start())
        if before and before[-1] != NL and letters(t[page:m.start()]) \
                and not strip(t[m.end():m.end() + 60]).startswith('الوضوء وما'):
            t = blank(t, m.start(), m.end())
    for m in re.finditer(re.escape(MARK), t):
        if strip(t[m.end():m.end() + 60]).startswith(('فكأن المعتق', 'ما تراءت')):
            t = blank(t, m.start(), m.end())
    book.text = t


def titles(book):
    """(start, end of the line, title)"""
    out = []
    for m in re.finditer(re.escape(MARK) + f'([^{NL}\u200c]*)', book.text):
        page = next((x for x in book.starts if x > m.start()), len(book.text))
        end = min(m.end(), page)
        out.append((m.start(), end, re.sub(r'\s+', ' ', strip(book.text[m.start(1):end])).strip(' .-')))
    return out


def chapters(book):
    """(start, end of the title, end, title, whether it belongs to the first part)"""
    ts, out, first = titles(book), [], True
    for t in ts:
        first = first and not t[2].startswith('حديث النبي')
        if not first or t[2].startswith(PARTS):
            name = 'الزكاة والصدقات' if 'الزكاة' in t[2] else 'البيوع' if t[2] == 'وقال أبو محمد' else re.sub(r'^في | وما يعرض.*$| من الفقه مختلفة', '', t[2])
            out.append([t[0], t[1], None, name, first])
    for x, y in zip(out, out[1:] + [[len(book.text)]]):
        x[2] = y[0]
    return out


def hadithqutayba(book):
    clean(book)
    cuts = json.loads(CUTS.read_text(encoding='utf-8'))
    if cuts['length'] != len(book.text):
        raise SystemExit('the text of hadithqutayba changed: run tools/align_hadithqutayba.py')
    yield entry(0, 0, 'مقدمة المؤلف')
    parts = chapters(book)
    for a, b, _, title, _first in parts:
        yield entry(a, a, None, None, title)
    k = 0
    for at, head, root in cuts['entries']:
        while k + 1 < len(parts) and parts[k + 1][0] <= at:
            k += 1
        yield dict(entry(at, at, head, root, parts[k][3]), inferred=bool(root))
