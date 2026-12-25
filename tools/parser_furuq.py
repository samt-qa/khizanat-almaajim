"""الفروق اللغوية لأبي هلال العسكري.

The source marks every title. A title is a chapter ('الباب الثالث عشر في الفرق بين ...'), a phrase that leads to the next
articles ('ومن قبيل الكلام السؤال') or the words compared ('الفرق بين الصبر والحلم أن ...'), often two of these in a row,
and the word الفرق is misprinted in some twenty places ('القرق بين', 'الفرق قين').

The author does not state a root: tools/furuq_roots.json gives the root of each compared word, reviewed one by one.
"""
import json
import re
from pathlib import Path

from arabic import letters, strip
from parsers import entry

ROOTS = json.loads(Path(__file__).with_name('furuq_roots.json').read_text(encoding='utf-8'))
D = '[\u064b-\u0652]*'
OPENING = re.compile(r'و?(?:الفرق|القرق|الغرق|الفرقت|الفقرق|الفر|الفروق) (?:بين|يبن|ين|قين|بينها|بينه|بينهما)')
GLUED = re.compile(rf'(ب{D}ي{D}ن{D}|أ{D}ن{D})(?=ا{D}ل(?:{D}[ء-ي]){{3}})')      # 'بينالعقل', 'أنالتقدير'
END = set('أن أنه إن هو هي قال ان أنك أنا أنت ويقال قالوا الن أنكل نما نقيض فان فإن يقتضي إيصال أالكلاءة'.split())
END_PAIRS = {('على', 'ما'), ('في', 'ما'), ('ما', 'طال')}


def words_of(book, a, b):
    """(offset, bare word) of each word from a to b."""
    out = []
    for m in re.finditer(r'[^\s\u200c\u2028]+', book.text[a:b]):
        cut = GLUED.match(m.group())
        parts = [(0, cut.group(1)), (cut.end(), m.group()[cut.end():])] if cut else [(0, m.group())]
        out += [(a + m.start() + k, strip(w).strip(' .:،؟')) for k, w in parts]
    return out


def compared(words, i, title):
    """The number of the first word after 'الصبر والحلم' that opens at i, or None when the words compare nothing."""
    first, quoted = words[i][1] if i < len(words) else 'ما', False
    after = lambda j: words[j + 1][1] if j + 1 < len(words) else ''
    if first == 'ما' and not after(i).startswith('و'):
        return None
    j = i
    while j < len(words):
        w = words[j][1]
        if w in ('الفرق', 'والفرق') and after(j).startswith('بين') or w == 'إنما' or j - i > 17:
            return None
        if j > i and not quoted and (w in END and not (w == 'هو' and words[j - 1][1] in ('قولك', 'وقولك')) or (w, after(j)) in END_PAIRS or w == first and w.startswith('ال') and j - i > 1 and words[j - 1][1] != 'وبين'):
            break
        quoted = '(' in w and ')' not in w or quoted and ')' not in w
        j += 1
    if j == len(words) and (j - i > 8 or not title):
        return None
    pair = first == 'وبين' or any(w.startswith('و') and len(w) > 2 for _, w in words[i + 1:j])
    return j if pair or title and j > i else None


def roots_of(words):
    """The roots of the compared words, in their order."""
    found = ROOTS.get(letters(''.join(words)), '').split()          # 'السنة والنافلة', but 'السنة والعام'
    for w in words if not found else ():
        k = letters(w)
        r = ROOTS.get(k, ROOTS.get(k[1:], '') if k[:1] == 'و' else '')
        found += [x for x in r.split() if x not in found]
    return [r for r in found if r != '—']                           # '—': particles only


def furuq(book):
    chapter = under = None
    for a, b in book.segments():
        words = words_of(book, a, b)
        bare = [w for _, w in words]
        at = lambda k: words[k][0] if k < len(words) else b
        shown = lambda p, q: ' '.join(book.text[at(p):at(q)].replace('\u2028', ' ').replace('\u200c', ' ').split()).strip(' .:،')
        plain = lambda text: strip(text).replace('فيالفرقبين', 'في الفرق بين')
        if bare[:2] == ['مقدمة', 'المؤلف']:
            yield entry(a, at(2), 'مقدمة المؤلف', None, None)
            continue
        opens = bare[:1] == ['الباب']
        if opens:
            chapter = under = None
        begun, i = False, 0                          # begun: the first article of this title is found
        while i < len(words) and bare[:2] != ['الباب', 'الأول']:
            here = ' '.join(bare[i:i + 2])
            if begun:
                step = 2 if re.fullmatch('و?الفرق بين', here) else 0
            else:
                step = 2 if OPENING.fullmatch(here) else 1 if i == 0 and bare[0] == 'بين' else 0
            title = not begun and (i == 0 or i < 12 and not opens)
            both = step and bare[i + 1] == 'بينهما' and title
            j = i + step if both else step and compared(words, i + step, title and i == 0)
            if not j or opens and not begun and j - i > 9:
                i += 1
                continue
            lead, named = shown(0, i) if not begun else '', bare[i + step:j]
            head = 'الفرق بين ' + shown(i + step, j)
            if step == 2 and bare[i + 1] in ('بينه', 'بينها', 'بينهما'):      # what it stands for is the last word before it
                head, named = ' '.join(filter(None, (lead, shown(i, j)))), bare[i - 2 if both else i - 1:i] * bool(i) + named
            start = a if title else at(i)
            if opens and not begun:
                chapter = plain(lead + (' ' + head if re.search('في$', strip(lead)) else ''))
                yield entry(a, a, None, None, chapter)
                start = at(i)
            elif len(strip(lead)) > 1:
                under = plain(lead)
            found = roots_of(named)
            e = entry(start, at(j), head, found[0] if found else None, ' / '.join(filter(None, (chapter, under))) or None)
            yield dict(e, inferred=True, also=found[1:]) if found else e
            begun, i = True, j
        if opens and not begun:
            chapter = plain(shown(0, 40 if len(words) < 60 else 16))
            yield entry(a, a, None, None, chapter)
