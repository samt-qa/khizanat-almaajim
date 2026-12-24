"""فقه اللغة وسر العربية للثعالبي: thirty chapters of words by meaning, each cut into numbered sections, then a part on grammar.

A section whose sentences each open with the word they explain ('الصِّيَاحُ صَوْتُ كلِّ شَيْءٍ إذا اشْتَدَّ. الصُّرَاخُ ...', or
'كلُّ ما عَلاك فأظلَّك فهو سماء.') gives one entry per word. The others set words against each other in a scale or a table
('إذا كان ... فهو ... فإذا ...', 'ثم ... ثم ...', 'شَجَّ الرأسَ. هَشَمَ الأنفَ.') and stay whole, under their title.
The author names no roots: ours are in fiqh_roots.json.
"""
import json
import re
from pathlib import Path

from arabic import strip
from parsers import DI, MARK, W, entry

FILE = Path(__file__).with_name('fiqh_roots.json')
ROOTS = {h: r for r, hs in json.loads(FILE.read_text(encoding='utf-8')).items() for h in hs.split()} if FILE.exists() else {}
METRE = r'(?:مجزوء |المجزوء )?(?:الطويل|البسيط|الوافر|الكامل|الر[َّ]*جز|المتقارب|الخفيف|السريع|الرمل|المنسرح|الهزج|المديد)'
LABEL = re.compile(rf' ?\[(?:مِ?نْ? )?{METRE}(?: أو {METRE})?\]:?|(?<=﴾) \[[ء-ي ]+: ?[٠-٩]+\]')
TITLE = re.compile(r'(الفصل [^"\u2028]{3,40}?):? ?"([^"\u2028]*(?:(?<!\.)(?<!\. )\u2028[^"\u2028.]{,60})?)"(?: ?\. ?)?|(الفصل(?: و?ال[^ :"\u2028]+| عشرة?)*(?: والثمانون)?) ?:? ?"?([^\u2028]*)')
SENTENCE = re.compile(r'[^ \u2028.][^.\u2028]*(?:\.(?![ \u2028]|$)[^.\u2028]*)*[.\u2028]*')
SCHOLAR = r'(?:الليث|الأصمعي|الأزهري|الخليل|الكسائي|الفراء|الأموي|المبرد|النضر|المفضل|الأحمر|الخارزنجي)'
NOT_WORD = re.compile(rf'(?:الل?ذي|التي|الذين|{SCHOLAR}|الله|القرآن)(?![ء-ي])')
# words explained that do not open with 'ال': two together, or joined to the sentence before
MORE = re.compile(r'و?(بنات الارض|عين حدرة|امرأة ثدياء|قونس الفرس|الورشان|النونة|زبرة الأسد|عفرية الديك|فراش اللسان|ضرة الضرع|ألفتيل|ذات الجنب|ذات الرئة|'
                  r'عرق النسا|داء الفيل|سلس البول|الفضلة(?= البقية)|التقريب أن|الظرب|القيق|أتان الضحل)(?! ذلك)(?![ء-ي])')
NOTE = re.compile('وجدته في تعليقات|نسبه حمزة')                    # the author on where a section comes from
ALL = re.compile(rf'.*?[وف]ه[ومين]{{1,2}} (?:من )?', re.S)


def prepare(text, notes):
    """Without the editor's names of the metres, the numbers of the footnotes and the stars between verses; every chapter gets a mark."""
    text = re.sub(r' ?[٠-٩]+', '', LABEL.sub('', text)).replace('*', ' ')
    text = re.sub(rf'^{MARK}[^\n]*\n\.\.\.\n(?=الباب|القاموس)', '', text, flags=re.M).replace('القاموس في الشدة', 'الباب الثامن في الشدة')   # a title printed twice
    return re.sub(r'^(?=(?:الفصل|الباب) (?![^\n]*وفيه))', MARK, text, flags=re.M)


def word(s):
    """The word that a sentence explains, or None."""
    m = re.match(rf'"?({W}+(?: وال{W}+)*)', s)
    more = MORE.match(strip(s))
    plain = [i for i, c in enumerate(s) if strip(c)] + [len(s)]                                # positions without the vowels
    if more:
        return s[plain[more.start(1)]:plain[more.end(1)]].removesuffix(' أن')
    if m and re.match('و?كل(?= )', strip(s)):
        at = ALL.match(strip(s))
        m = at and re.compile(rf'({W}+)').match(s, plain[at.end()] if at.end() < len(plain) else len(s))
        return m and m.group(1)
    if m and re.match('ال[ء-ي]{2}', strip(m.group(1))) and not NOT_WORD.match(strip(m.group(1))):
        return m.group(1)


def glosses(text):
    """[(start, end, word)] of a section made of glosses, else None."""
    found = [(m.start(), m.end(), word(m.group())) for m in SENTENCE.finditer(text) if m.group()[0] != '"' and not NOTE.match(strip(m.group()))]
    if len(found) < 3 or not found[0][2] or sum(bool(w) for _, _, w in found) < .8 * len(found):
        return None
    if sum(len(text[s:e].split()) == 1 for s, e, _ in found) > .3 * len(found):            # a bare list of names
        return None
    return [(s, w) for s, _, w in found if w]


def key(head):
    return re.sub('[^ء-ي]', '', strip(head).split(' ')[0])


def fiqh(book):
    chapter = None
    for a, b in book.segments():
        text = book.text[a:b]
        if text.startswith('الفصل'):
            m = TITLE.match(text)
            number, title = (strip(m.group(i) or m.group(i + 2)).strip() for i in (1, 2))
            title = re.sub(' +', ' ', title.replace('"', '')).strip(' .:')
            at, body = a - len(MARK), a + m.end()
            words = glosses(book.text[body:b]) if chapter.startswith('الباب') else None
            if not words or book.text[body:body + words[0][0]].strip(' \u2028'):
                yield entry(at, body, (m.group(2) or m.group(4) or '').strip(' .:') or number, None, f'{chapter}، {number}')
            for i, (s, w) in enumerate(words or ()):
                r = ROOTS.get(key(w))
                yield dict(entry(body + s if i or book.text[body:body + s].strip(' \u2028') else at, body + s, w, r, f'{chapter}، {number}: {title}'), inferred=bool(r))
            continue
        line = text.split('\u2028')[0]
        title = re.sub(' +', ' ', strip(line).replace('"', '')).strip(' .:')
        if text.startswith('المقدمة'):
            yield entry(0, 0, 'مقدمة المؤلف')
            continue
        chapter = title if text.startswith('الباب') else 'القسم الثاني: ' + title
        rest = text[len(line):].strip(' \u2028.')
        yield entry(a - len(MARK), a + len(line), title, None, chapter) if rest and text.startswith('الباب') and 'القسم الثاني' not in text else entry(a - len(MARK), a, None, None, chapter)
