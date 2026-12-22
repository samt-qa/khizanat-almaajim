"""غريب الحديث لأبي عبيد: hadith by hadith, the Prophet's first, then each Companion's and Follower's.

The printed margin names the roots a page explains; the export puts them where a paragraph begins, one to five in a row
('جبه كسع نخخ وقال أبو عبيد في حديثه ...'). A hadith opens an article. A marginal word named later in the same hadith
opens another where its gloss begins ('وقوله: ...', 'وأما ...'), or at its paragraph; if the gloss cannot be told apart
the word stays in the head of the article before it. The first word that the article spells is its root.
"""
import json
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from arabic import HAMZA, WEAK, letters, root_key, strip
from parsers import DI, MARK, entry
from roots import infer

NL = '\u2028'
D = f'[{DI}ـ]*'


def loose(words):
    """A pattern for these words with any vowels."""
    return ''.join(c + D if 'ء' <= c <= 'ي' else c for c in words)


METRE = re.compile(r'[^\S\n]*[\[(]\s*(?:' + loose('مجزو') + '[ء]? )?' + loose('ال') + '(?:' + '|'.join(map(loose, (
    'طويل كامل رجز زجر بسيط وافر خفيف متقارب رمل منسرح سريع مديد هزج مجتث مضارع مقتضب متدارك').split())) + r')\s*[\])][^\S\n]*')
FOLIO = re.compile(r'(?:[٠-٩]+\s*-?\s*)?/\s*(?:' + loose('الف') + '|' + loose('ألف') + r'|ب)(?![ء-ي\u064b-\u0652])(?:\s*/)?')
SHORT = f'(?:[ء-ي]{D}){{2,4}}'
SAID = f'(?:(?:{loose("و")})?{loose("قال")}|{loose("وقا")}|{loose("قا")})'
CUT = re.compile(rf'(?<![ء-ي\u064b-\u0652])(?:{loose("وقا")}|{loose("قا")})(?= {loose("أبو")} {loose("عبيد")})')     # 'وقا أبو عبيد'
# a paragraph that opens with marginal words the export did not mark: 'أذن غنا قال أبو عبيد'
PROSE = '|'.join(map(loose, 'قال وقال وقا قا ثم وكان كان أم كذلك وكذلك فقال رحمه وزعم وعن مكة كل من عن حدثنا سمعت سأل وسألت قول قاله وأما الله له به هو'.split()))
UNMARKED = re.compile(rf'(?m)^(?=(?:(?!(?:{PROSE}) ){SHORT} ){{1,5}}(?:\[?{SAID} )?\[?{loose("أبو")} {loose("عبيد")})')
# words of the line that the marking cut in two
MENDED = (('¦كثر .', ' كثر.'), ('¦خضر ة', ' خضرة'), ('¦ثم د عا', ' ثم دعا'), ('ك\n¦أذن ه', 'كأذنه'), ('أ\n¦رقع ة', 'أرقعة'), ('نشش\nومن', '\n¦نشش ومن'), ('شقح\nوأما', '\n¦شقح وأما'))
SPLIT = [(re.compile(r'\s*'.join(MARK + ' ?' if c == '¦' else r'\s+' if c in ' \n' else re.escape(c) + D for c in a).replace(r'\s*\s+\s*', r'\s+')), b)
         for a, b in MENDED]


def prepare(text, notes):
    """Remove what is the editor's: folios of the manuscript, names of metres, note numbers, the brackets round words
    taken from other manuscripts ('[أبو عبيد -]'; the words stay). The copyist's colophon is left out."""
    if strip(text).startswith('تم كتاب غريب الحديث'):
        return ''
    for pattern, whole in SPLIT:
        text = pattern.sub(whole.replace('¦', MARK), text)
    text = METRE.sub(' ', FOLIO.sub(' ', text))
    text = re.sub(r'[٠-٩]+|/', ' ', text)
    text = re.sub(r'\s?-\s*\]|[\[\]]', ' ', text)
    text = re.sub(r'(?<=[ء-ي\u064b-\u0652]) +(?=[:.،])', '', re.sub(r'[^\S\n]+', ' ', text))
    text = re.sub(r'(?m)^ +', '', text)
    if re.match(r'(?:أحاديث|حديث) (?!عروة أنه)', strip(text)):             # a title at the top of its page
        text = '\n' + text
    for pattern, whole in SPLIT:
        text = pattern.sub(whole.replace('¦', MARK), text)
    text = re.sub(CUT, lambda m: m[0] + 'لَ', text)
    return UNMARKED.sub(MARK, text)


# what the marking took from the titles above it, or from the text; not marginal words
DEBRIS = set('بن ابنة الشعبي الخدري الفارسي الليثي الداري الربعي النخعي الأشعري العب حديث فجعلناهن نزاعة ما الله رحمه'.split())
# marginal words that are not bare roots
WORDS = dict(p.split('=') for p in '''أحياء=حيي الطوف=طوف المركن=ركن رهافهي=رهأ حا=حيي آله=أله افتك=فتك ولقت=ولق ضمير=ضمر أسيا=أسو برة=برو وثلة=ثلل جلة=جلل عربا= سى= در= '''.split())
HEAD = re.compile(re.escape(MARK) + r' *((?:[ء-ي]{2,8} )+?)(?=و?قال |وقا |قا |و?[أا]بو |في حديث |و?يقال |و?حدث)')
FIRST = re.compile(re.escape(MARK) + r' *([ء-ي]{2,4}) ')
HADITH = re.compile(r'(?:(?:وقال|وقا|قا) أبو عبيد|(?<=\u200c)(?:و?قال )?و?أبو عبيد) ?:? ?و?في حديث(?! آخر)')
OTHER = re.compile(r'(?:و?قال |وقا )?(?:أبو عبيد:? )?و?في حديث آخر')
TITLE = re.compile(rf'(?<={NL}) *((?:أحاديث|حديث) (?!عروة أنه)[^{NL}\u200c]{{3,75}}?) *(?={NL}|و?قال أبو عبيد|أبو عبيد|\u200c)')
LOST = '''عبد الله مسعود|عمران الحصين|صفوان محرز|عمار ياسر|حذيفة اليمان|معاذ جبل|عبادة الصامت|رافع خديج|الحباب المنذر|زيد ثابت|عمرو العاص|عتبة غزوان|عقبة عامر|شداد أوس|عبد الرحمن سمرة|عبد الله عباس|عبد الله عمر
عبد الله عمرو|عبد الله مغفل|سلمة الأكوع|معاوية أبي|عبد الله عامر|قيس عاصم|سمرة جندب|عبد الله الزبير|مجالد مسعود|عثمان أبي|البراء عازب|عبيد عمير|يزيد شجرة|علقمة قيس|شريح الحارث|الربيع خثيم
مرة شراحيل|عمرو ميمون|زيد صوحان|عبد الرحمن يزيد|الأحنف قيس|صلة أشيم|مطرف عبد|سيار سلامة|عبد الله خباب|سعيد المسيب|عروة الزبير|القاسم محمد|سالم عبد|عبد الله عبد|سلمة عبد|عمر عبد|سعيد جبير
محمد سيرين|عطاء أبي|ميمون مهران|عبد الملك مروان|الحجاج يوسف|عبيد الله زياد|عاصم أبي|علي أبي|طلحة عبيد|عبد الرحمن عوف|سعد أبي|عبيدة الجراح|العباس عبد'''.replace('\n', '|').split('|')
LOST = re.compile('(' + '|'.join(re.escape(x.rsplit(' ', 1)[0]) + ' (?=' + x.rsplit(' ', 1)[1] + r'\b)' for x in LOST) + ')')


def title(s):
    s = re.sub(r'رحمه الله تعالى|رحمها الله|الله عنه|الله$|[^ء-ي ]', ' ', s)
    s = ' '.join(LOST.sub(r'\1بن ', re.sub(' +', ' ', s)).split())
    return s.replace('صفية أبي', 'صفية بنت أبي').replace('عائشة المؤمنين', 'عائشة أم المؤمنين')


@lru_cache(None)
def named(root):
    """A pattern for a word made of this root; weak letters may change or vanish."""
    k = root_key(WORDS.get(root, root))
    if not k:
        return re.compile('(?!)')
    if len(k) == 3 and k[1] == k[2]:
        k = [k[0], k[1] + '[اوي]?' + k[1] + '?']
    out = []
    for i, c in enumerate(k):
        c = c if len(c) > 1 else '[اويىءأإآؤئ]' + ('' if i == 0 and k[0] not in 'وي' else '?') if c in WEAK else c
        out.append(c)
    body = out[0] + ''.join('[اويتئء]{0,2}' + c for c in out[1:])
    return re.compile(rf'(?<![ء-ي])(?:[وفبكل]{{0,2}}(?:ال|لل)?)(?:است|[مأايتنإآس]{{0,3}}){body}[ء-ي]{{0,4}}(?![ء-ي])')


GLOSS = r'(?:(?<=[.:؟﴾] )|(?<=\u2028 ))(?:[وف]?(?:أما|قوله|قولها|قولهم|قول [ء-ي]+)(?![ء-ي])[ :]*(?:[ء-ي]+[ :،]+){0,3}?|(?=[وف]?ال))'


SPEAKER = re.compile(r'(?:(?<=[.؟﴾] )|(?<=\u2028 ))(?:و?قال|و?يقال|وقيل)(?: [ء-ي]+){0,4} ?: $')


def spells(word, piece):
    k = [c for c in root_key(WORDS.get(word, word)) if c not in WEAK]
    return len(k) > 2 and re.search('[ء-ي]*'.join(k), piece)


def gloss(plain, root, lo, hi, near):
    """Where the words on this root begin, between lo and hi, nearest to its place in the margin."""
    found = [m.start() for m in re.compile(GLOSS + named(root).pattern).finditer(plain, lo, hi)]
    for p in sorted(found, key=lambda p: abs(p - near)):
        before = max(plain.rfind('. ', lo, p - 1) + 2, plain.rfind(NL, lo, p - 1) + 2, lo)
        if plain[:p].rstrip().endswith(':'):                               # 'قال الفراء: | النخة أن يأخذ ...'
            who = SPEAKER.search(plain[:p], max(lo, p - 45))
            p = who.start() if who else before if lo < before and p - before < 200 else None
        elif plain[p] == 'ف' and named(root).search(plain, before, p):     # 'نهى عن بيع المحفلة. | فالمحفلة ...'
            p = before
        if p:
            return p
    return None


def plain_of(text):
    """The text without vowels, and where each of its characters stands in the original."""
    at = [i for i, c in enumerate(text) if not ('\u064b' <= c <= '\u0652' or c in '\u0670ـ')]
    return ''.join(text[i] for i in at), at + [len(text)]


def index():
    """Roots known to several other dictionaries."""
    data = json.loads((Path(__file__).resolve().parent.parent / 'data' / 'roots.json').read_text(encoding='utf-8'))
    known = {root_key(r) for r, w in data.items() if len(set(w) - {'abuubayd'}) >= 4 and 3 <= len(root_key(r)) <= 5}
    out = defaultdict(list, all=known)
    for r in known:
        out[r[0]].append(r)
    return out


EXPLAINED = re.compile(r'(?:قوله|قولها|أما قوله|وأما)[ :]+(?:في |من |لا |ولا |عن |على |إلى |ما )?([ء-ي]{3,})|(?:[.:] |\u2028 )(ال[ء-ي]{3,}) (?:هو|هي|يعني|ال)')
SKIP = set('الحديث النبي الناس الرجل المرأة الله الآخر الأول كذا أتموا غوارها قول رسول العرب الشيء الوجه الذي التي الكسائي الأصمعي الفراء تعالى الأموي الشاعر المعنى الواحد الأحمر القوم'.split())


def guess(text, known):
    """(word, root) for a hadith without marginal words: the word explained, if the hadith itself has it."""
    for m in EXPLAINED.finditer(text, 25):
        w = m[1] or m[2]
        if w in SKIP:
            continue
        r = infer(w, known)
        if r and len(named(r).findall(text)) > 1:
            return w, r
    return None


def settle(plain, h, stop, cuts, body):
    """Give each word to the piece that spells it, and join pieces left without one, or a hadith left without its gloss."""
    for _ in range(3):
        places = sorted(cuts) + [stop]
        piece = {c: plain[body[c]:e] for c, e in zip(places, places[1:])}
        has = lambda w, c: named(w).search(piece[c])
        for c in places[:-1]:
            for w in list(cuts[c]):
                other = [x for x in places[:-1] if x > c and has(w, x)] or [x for x in places[:-1] if x < c and has(w, x)][-1:]
                if not has(w, c) and other:
                    cuts[c].remove(w)
                    cuts[other[0]].append(w)
        for c in places[1:-1]:
            if not cuts[c]:
                del cuts[c]
        rest = sorted(cuts)[1:]
        if rest and rest[0] in piece:
            own, n = [w for w in cuts[h] if has(w, h)], rest[0]
            if not own and any(has(w, h) for w in cuts[n]) or own and len(piece[h]) < 250 and has(own[0], n):
                cuts[h] = own + cuts.pop(n) + [w for w in cuts[h] if w not in own]


def abuubayd(book):
    text = book.text
    plain, at = plain_of(text)
    begin = next(s for s, (vol, _) in zip(book.starts, book.where) if vol != 'المقدمة')
    begin = next(i for i, a in enumerate(at) if a >= begin)
    marks = []                                                             # (place, body, words)
    for m in re.compile(re.escape(MARK)).finditer(plain, begin):
        h = HEAD.match(plain, m.start()) or FIRST.match(plain, m.start())
        words = [{'وبلل': 'بلل', 'وكثر': 'كثر'}.get(w, w) for w in h[1].split() if w not in DEBRIS] if h else []
        if h:                                                              # they become heads; the text goes on without them
            text = text[:at[m.end()]] + ' ' * (at[h.end()] - at[m.end()]) + text[at[h.end()]:]
        marks.append((m.start(), h.end() if h else m.end(), list(dict.fromkeys(words))))
    book.text = text
    titles = [(m.start(1), m.end(1), title(m[1])) for m in TITLE.finditer(plain, begin)]
    unknown = next(t[0] for t in titles if 'لا يعرف' in t[2])
    bodies = {b: s for s, b, _ in marks}
    first = plain.index('في حديث النبي', begin)
    starts = {first: first}                                                # place -> body
    for m in [*HADITH.finditer(plain, first + 20), *OTHER.finditer(plain, unknown)]:
        starts[bodies.get(m.start(), m.start())] = m.start()
    for s, b, _ in marks:                                                  # marginal words straight after a title
        if any(0 <= s - e < 6 for _, e, _ in titles):
            starts[s] = b
    known = index()
    yield entry(at[begin], at[begin], 'بسم الله الرحمن الرحيم')             # the chain through which the book came down
    for s, e, t in titles:
        yield entry(at[s], at[e], None, chapter=t)
        for m in re.compile(rf'[ {NL}]*').finditer(plain, e):              # 'أحاديث أبي بكر ﵁ أبو عبيد: في حديث ...'
            if not any(m.end() <= x < m.end() + 4 for x in [*starts, *(t[0] for t in titles)]):
                starts[m.end()] = m.end()
            break
    order, stops = sorted(starts), sorted([*starts, *(t[0] for t in titles), len(plain)])
    regions = [(h, min(x for x in stops if x > h)) for h in order]
    placed = [[] for _ in regions]                                         # words of each hadith: (word, place, paragraph's end)
    for n, (s, b, words) in enumerate(marks):
        i = next((i for i in range(len(regions) - 1, -1, -1) if regions[i][0] <= s), None)
        end = marks[n + 1][0] if n + 1 < len(marks) else len(plain)
        for w in words:
            j = i
            if i + 1 < len(regions) and regions[i + 1][0] not in bodies.values() and w != words[0] and named(w).search(plain, regions[i + 1][0], min(regions[i + 1][0] + 120, regions[i + 1][1])):
                j = i + 1                                                  # a hadith that has no words of its own
            elif not named(w).search(plain, regions[i][0], regions[i][1]):   # the word stands beside the next or the last hadith
                j = next((k for k in (i - 1, i + 1, *(range(i + 2, i + 9) if s > unknown else ())) if 0 <= k < len(regions) and named(w).search(plain, *regions[k])), i)
            placed[j].append((w, min(max(s, regions[j][0]), regions[j][1]), b, min(end, regions[j][1])))
    chapter = 'حديث النبي ﷺ'
    names = iter(sorted(titles) + [(len(plain) + 1, 0, '')])
    coming = next(names)
    for (h, stop), words in zip(regions, placed):
        while coming[0] <= h:
            chapter, coming = coming[2], next(names)
        cuts = {h: []}
        body = {h: starts[h]}
        top = words[0][1] if words else h
        for w, s, b, end in words:
            here = max(c for c in cuts if c <= max(s, h))
            if w == words[0][0]:
                cuts[h].append(w)
                continue
            p = gloss(plain, w, h + 60, stop, s)
            if p is None and s > top and named(w).search(plain, b, end):
                p, body[s] = s, b
            if p is None:
                cuts[here].append(w)
                continue
            near = [c for c in cuts if abs(c - p) < 25 or 0 <= p - body[c] < 45 or p == s and abs(c - b) < 45]
            p = near[0] if near else p
            cuts.setdefault(p, []).append(w)
            body.setdefault(p, p)
        settle(plain, h, stop, cuts, body)
        places = sorted(cuts) + [stop]
        for c, end in zip(places, places[1:]):
            heads, piece = cuts[c], plain[body[c]:end]
            made = None
            if not heads:
                made = guess(piece, known)
                heads = [made[0]] if made else [' '.join(re.sub(r'^.*?في حديث(?:ه? ?[^ :]* ?[﵇﵁﵀]| النبي \S+|\S*)[ :]*(?:آخر:? )?(?:أنه |حين )?', '', piece[:200]).split()[:6])]
            root = made[1] if made else next((w for find in (lambda w: named(w).search(piece), lambda w: spells(w, piece)) for w in heads if find(w)), None) if cuts[c] else None
            e = entry(at[c], at[body[c]], ' '.join(heads), root and WORDS.get(root, root), chapter)
            if made:
                e['inferred'] = True
            e['also'] = [WORDS.get(w, w) for w in cuts[c] if root and w not in (root, 'فقال') and (named(w).search(piece) or spells(w, piece))]
            yield e
