"""البارع للقالي: chapters by two or three letters ('الغين والضاد والنون في الثلاثي الصحيح'), then their permutations.

Every permutation stands under a line of its own ('ومن مقلوبه', 'ومن الباب أيضا'), but the root is never printed:
it is the arrangement of the chapter's letters that the words of the article spell. FIX holds what the count gets wrong.
A quadriliteral chapter runs several roots together; there a new line with a word of another root opens a new article.
"""
import json
import re
from collections import defaultdict
from functools import lru_cache
from itertools import permutations
from pathlib import Path

from arabic import HAMZA, WEAK, letter_names, letters, root_key, strip
from parsers import DI, MARK, entry
from roots import stems

NAME = r'(?:ال(?:هاء|عين|غين|حاء|خاء|قاف|كاف|جيم|شين|ضاد|صاد|سين|زاي|طاء|دال|تاء|ظاء|ذال|ثاء|راء|لام|نون|فاء|باء|ميم|واو|ياء|ألف))'
TITLE = re.compile(rf'(?:و?من )?(?:باب |الباب |مقلوب )?{NAME} (?:و?{NAME}|المكررة|والمكررة)(?= |$)[^:.]*$')
SPLIT = re.compile(r'(?:و?من )?(?:مقلوبه|مقلوبة|ملقوبه)$|ومن الباب(?: أيضا)?(?: و?(?:له |بغير |ب)?مقلوب(?:ه)?)?$|باب منه(?: \S+)?$')
# titles without letters; the copyist's lines between the parts of the book, and the editor's '[نقص]'
OTHER = re.compile(r'(?:باب الأوشاب|باب الرباعي|أول المعتل|أول الرباعي|أول الثلاثي|هذه أبواب تتصل بالثلاثي المعتل.*)$')
COPYIST = re.compile(r'(?:بسم الله الرحمن الرحيم|انتهى (?:المعتل|الثنائي|الجزء) .*|كمل (?:الجزء|التاسع) .*|الجزء (?:التاسع والثمانون|الرابع والمئة) من (?:ال)?كتاب البارع|نقص(?: كبير)?)$')
WORD = re.compile(r'[ء-ي]+')

FIX = {(144, 'توه'): 'تيه', (162, 'هوف'): 'هيف', (424, 'طغو'): 'طغي', (429, 'غثو'): 'غثي', (447, None): 'غوغ', (192, None): 'هجدم', (204, None): 'هلت', (209, None): 'هذمل', (222, 'بهنس'): 'هزنبر', (454, None): 'ضغمس', (456, 'طرغش'): 'شنغز',
       (458, None): 'دلغف', (524, None): 'قضقض', (537, None): 'نقثل', (548, None): 'طمرق', (138, 'دهو'): 'دهي', (141, 'هوت'): 'هيت', (286, None): 'ردغ', (341, None): 'غمن', (615, None): 'جنش',
       (697, 'سيد'): 'سود', (351, None): 'غندب', (513, 'أبق'): 'وبق',
       (245, 'خدي'): 'وخد', (438, 'بوغ'): 'بيغ', (512, 'قبي'): 'قبو'}
MISPRINT = {330: 'غنز', 429: 'غثوي'}      # page: letters of a chapter whose title is misprinted (العين for الغين, التاء for الثاء)     # (page, counted root): root
MORE = [      # (page, first words, root): articles that the rules miss inside a quadriliteral chapter
    (177, 'ويقال هذمه', 'هذم'), (189, 'قال والعيهب', 'عهب'), (204, 'قال يعقوب، قال الأصمعي', 'هلبس'), (220, 'قال أبو زيد: دهد', 'دهدر'),
    (222, 'ويقال: مر الرجل يتبهنس', 'بهنس'), (456, 'قال أبو زيد: وتقول اطرغش', 'طرغش'), (465, 'قال .. وإذا أخفى', 'غذمر'),
    (466, 'قال أبو زيد: والزغربة', 'زغرب'), (542, 'قال: والقميتل', 'قمثل'), (560, 'والقفندد', 'قفند'),
    (527, 'وقال يعقوب: يقال وضعت', 'قرضب'), (542, 'قال الخليل: والقرنفل', 'قرنفل')]
# sentences with a word of another root that go on with the article before them
STAY = ('فيقول السامع', 'الواحد غضروف', 'الطويل العنق', 'والاسم التغضغض', 'والشنغوب عرق', 'وقدم إلي', 'عبدكم الفيادة', 'فإن النرمق', 'ويتلقلق ويتقلقل')


@lru_cache(None)
def known():
    """Roots of the other dictionaries."""
    index = json.loads((Path(__file__).resolve().parent.parent / 'data' / 'roots.json').read_text(encoding='utf-8'))
    return {root_key(r) for r, books in index.items() if set(books) - {'bari'}}


@lru_cache(None)
def arrangements(names, doubled):
    """Every root that the letters of a chapter can make."""
    strong = list(dict.fromkeys(c for c in names if c not in WEAK))
    weak = [c for c in 'ويء' if set(names) & WEAK]
    if doubled or (len(strong) == 2 and not weak):
        return {a + b + b for a, b in permutations(strong, 2)}
    if len(strong) >= 3:
        return {''.join(p) for p in permutations(strong[:3])}
    sets = [strong + [w] for w in weak] if len(strong) == 2 else [strong + [v, w] for v in weak for w in weak]
    return {''.join(p) for s in sets for p in permutations(s)}


def bare(word):
    w = letters(word).translate(HAMZA)
    for lead in ('وال', 'فال', 'بال', 'كال', 'ال', 'لل'):
        if w.startswith(lead) and len(w) - len(lead) > 1:
            return w[len(lead):]
    return w


@lru_cache(None)
def spells(word):
    """{root: cost} for one word."""
    got = {}
    for w in {word, word[1:] if word[0] in 'وف' and len(word) > 3 else word}:
        for cost, r in stems(w):
            got[r] = min(cost, got.get(r, 9))
    return got


def count(text, allowed, used):
    """The arrangement that the words of the article spell best; the first words count most."""
    score = defaultdict(float)
    for i, w in enumerate(WORD.findall(strip(text))[:220]):
        if len(w) < 2:
            continue
        for r, cost in spells(bare(w)).items():
            if r in allowed and cost < 4:
                score[r] += (4 - cost) * (3 if i < 12 else 1.5 if i < 40 else 1)
    for r in score:
        score[r] *= (1 if r in known() else 0.35) * (0.4 if r in used else 1)
    rank = sorted(score, key=lambda r: (-score[r], r))
    return rank[0] if rank else None


# --- quadriliterals ---------------------------------------------------------------

JUNK = set('عليه مدره عاءشه مجنق زرمنق'.split())
ADDED = set('اويءتنمه')
SKIP = set('''قال وقال يقال ويقال الخليل زيد أبو ابن يعقوب الأصمعي حاتم عبيدة عبيد عمرو علي بكر محمد غيره بعضهم الكلابيون الراجز الشاعر العجاج رؤبة
وأنشد أنشد تقول وتقول والجمع والجميع الواحدة الرجل رجل وهو وهي امرأة ويروى يعني الفراء الأموي الضبيون العباس الحسن وأنشدني وأنشدنا'''.split())


@lru_cache(None)
def four(word, names):
    """The quadriliteral or longer root in one word that has the letters of the chapter."""
    w, best = bare(word), None
    if len(w) < 4:
        return None
    for v in {w, w[1:] if w[0] in 'وفبكل' else w}:
        for r in by_letters(names):
            i, last, inner = 0, -1, 0
            for c in r:
                j = v.find(c, i)
                if j < 0:
                    break
                inner += j - i
                i = j + 1
            else:
                rest = list(v)
                for c in r:
                    rest.remove(c)
                if set(rest) <= ADDED and len(rest) <= 5:
                    cost = len(rest) + inner * 0.3 + (w != v) * 0.5
                    if best is None or (cost, r) < best:
                        best = (cost, r)
    return best and best[1]


@lru_cache(None)
def by_letters(names):
    return [r for r in known() if len(r) in (4, 5) and r not in JUNK and all(c in r for c in names)
            and not any(c in 'وي' and r[:i] + r[i + 1:] in known() and len(r) == 5 for i, c in enumerate(r))]


def quads(text, names):
    """(offset, root) of every article in one block of a quadriliteral chapter."""
    out, now = [], None
    for m in re.finditer(r'(?:^|\u2028|(?<=[.]) )([^\u2028.]*)', text):
        words = [w for w in m.group(1).split() if strip(w).strip(':،.') not in SKIP][:5]
        line = text[m.start(1):].split('\u2028')[0].strip()
        if '...' in line or (line[-1:] not in '.:؟' and len(line) < 60):      # verse
            continue
        r = next(filter(None, (four(letters(w), names) for w in words if len(letters(w)) > 3)), None)
        if r and r != now:
            out.append((m.start(1) if now else 0, r))
            now = r
    return out or [(0, None)]


# --- the book ---------------------------------------------------------------------

def lines(book):
    """(start, end, text without vowels) of every printed line."""
    cuts = sorted({0, len(book.text), *book.starts, *(m.end() for m in re.finditer('\u2028', book.text))})
    for a, b in zip(cuts, cuts[1:]):
        yield a, b, ' '.join(re.sub(r'[\[\]\u2028\u200c]', ' ', strip(book.text[a:b])).split())


def bari(book):
    begin = book.text.index(MARK)
    blocks, chapter = [], None                       # (start, body, kind, chapter)
    for a, b, s in lines(book):
        if a < begin - 1 or not s or len(s) > 170:
            continue
        kind = 'title' if TITLE.match(s) and len(s) < 110 else 'part' if SPLIT.match(s.rstrip('.')) else 'other' if OTHER.match(s) else 'copyist' if COPYIST.match(s) else None
        if kind:
            if s.startswith('هذه أبواب'):              # the author's own sentence, which names the chapter
                s, b = 'باب الحواشي', a
            chapter = s if kind in ('title', 'other') else chapter
            blocks.append((a, b, kind, chapter))
    ends = [x[0] for x in blocks[1:]] + [len(book.text)]
    more = {}
    for page, phrase, root in MORE:
        rx = ''.join(rf'{re.escape(c)}[{DI}]*' for c in phrase)
        more[re.compile(rx).search(book.text, book.starts[book.where.index(('1', page))]).start()] = root
    names, used, quad = (), set(), False
    for (a, b, kind, chapter), end in zip(blocks, ends):
        yield entry(a, b, None, None, chapter)
        text = book.text[b:end]
        if kind == 'title':
            names, used = tuple(MISPRINT.get(book.loc(a)[1]) or dict.fromkeys(letter_names(chapter))), set()
            quad = 'رباعي' in chapter or 'سائر' in chapter or not re.search('ثلاثي|ثنائي|معتل', chapter)
        elif kind == 'other':
            names, used, quad = (), set(), False
        if not letters(text):
            continue
        page = book.loc(b)[1]
        if chapter == 'باب الأوشاب':
            yield dict(entry(b, b, chapter, None, chapter), section=True)
            continue
        strong = tuple(c for c in names if c not in WEAK)
        parts = quads(text, strong) if quad else [(0, count(text, arrangements(names, 'الثن' in chapter), used))]
        fixed = lambda r: r if FIX.get((page, r)) in used else FIX.get((page, r), r)
        parts = {b + off: fixed(r) for off, r in parts}
        parts.update({at: r for at, r in more.items() if b <= at < end})
        now = ''
        for at, r in sorted(parts.items()):
            if r == now or strip(book.text[at:at + 40]).lstrip().startswith(STAY):
                continue
            now = r
            used.add(r)
            yield dict(entry(at, at, r or chapter, r, chapter), inferred=bool(r))
