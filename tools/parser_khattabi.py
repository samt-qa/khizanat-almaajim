"""غريب الحديث للخطابي: hadiths one after another, first the Prophet's, then those of the Companions and the Successors.

'وقال أبو سليمان في حديث عمر أنه قال: ...' opens a hadith, a star does so near the end. Its chain and the first word
explained stay with it; each further phrase of the same hadith that opens a line ('وقوله: ...', 'وأما الصور فإن',
'والوصائل: ثياب') is an entry of its own. The author names no roots: ours come from the word index of the printed
edition, which gives roots with the leaves of the manuscript that the text also marks ('[١٥] /').
"""
import bisect
import json
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from arabic import DIAC, HAMZA, letters, loose_key, root_key, strip
from parsers import MARK, entry
from roots import stems

NL = '\u2028'
NUM = '٠-٩'
END = 'تم الكتاب والحمد لله'
FOLIO = re.compile(rf'\[([{NUM}]{{1,3}})\]|"([{NUM}]{{3}}) ?"|(?<![{NUM}/"\[])([{NUM}]{{3}})(?![{NUM}"\]])')
# what the edition adds to the text: volume titles and closing lines, and the numbers of its own sections
ADDED = re.compile(rf'المجلد (?:الأول|الثاني|الثالث)(?= {NL})|تم الجزء الثاني، ويليه الجزء الثالث {NL} وفيه أحاديث التابعين|(?<={NL} )بسم الله الرحمن الرحيم[ \[\]{NUM}]*(?:{NL} رب يسر )?(?={NL})|(?<={NL} )[{NUM}]+ - (?=حديث)')
SAID = r'(?:[وقف]?قال أبو سليمان:? ?)'
HADITH = re.compile(rf'(?:{SAID}[^ء-ي{NL}]*(?:في[^ء-ي{NL}]*|(?=حديث))(?:حديث|قول)|{SAID}?(?:و?في حديثه|وقال أبو حديث|جاء في الحديث: أن النبي ﵇ أتى)|\*)')
QAWL = re.compile(rf'(?:{SAID}|[وف]?أما |[وف])?(?:فأما |وأما |أما )?[وف]?قول(?:ه|ها|هما)(?![ء-ي])(?! ?(?:تعالى|عز وجل|سبحانه|﷿|[﴿:]+ ?﴿))(?: (?:ﷺ|صلى الله عليه(?: وسلم)?))?[ :]*')
ISNAD = re.compile('و?(?:حدث|أخبر|يروي|يرويه|رواه|من حديث|ذكره|قال أبو|قال ابن|قال الأصمعي|هكذا)')
AMMA = re.compile(r'[وف]?أما (?=ال)')
COLON = re.compile(r'[وف]?(?=[ء-ي]{3,}(?: [ء-ي]+)? ?:)')
STOP = re.compile(r'(?:^| )(?:أي|و?معناه|يريد|يريدون|تريد|معناه|معناها|يعني|تعني|فإن|فإنه|فإنها|فإنهم|فمعناه|فالمعنى|هو|هي|هم|فهو|فهي|إنما|وإنما|فإنما|من قولك|من قولهم|قال|يقال|ويقال|فقد|قد يكون|مأخوذ|كناية|كلمة|كقوله|كقولك|كقولهم|سمعت|أصله|وأصله|أصل|تفسيره|يصف|يقول|غلط|أخبرني|وأخبرني|أنشدني|حدثني|المعنى|والمعنى|أراد|أرادت|والأصل|جمع|تصغير|لغة|هكذا|يدل|يتأول|على معنى|من (?:ال)?[ء-ي]+ وهو)(?= |$)|[:،."؟؛]|\(')
PREFIX = re.compile('^(?:[وفبكل]?ال|لل|[وفبلك](?=...))')
NOT_WORD = set(('انما وانما نحن انت هي اي وحين كيف قال وقال يقال ويقال قيل وقيل الشاعر الراجز فيه وفيه وجه آخر الآخر ومن هذا رسول الله النبي حديث الحديث لا ما من في على إلى عن أن إن كان كانت ثم أو لم إذا حتى هذا غير كل بعض الرجل رجل ليس انه انها فانه فانها كنت ذلك عليه عليها وان فان قوله وقوله الذي التي اذا انا اني بها به له لها منه منها فيها قد وقد ولا وما وهو وهي يكون فلان').translate(HAMZA).replace('ء', 'ا').split())


def prepare(text, notes):
    """Marks stay only at line starts; the contents page that the export prints before '...' goes (the text repeats it)."""
    lines = text.split('\n')
    dots = [i for i, l in enumerate(lines) if l.strip() == '...']
    for i in dots:
        j = i
        while j and (MARK in lines[j - 1] or not lines[j - 1].strip()):
            j -= 1
        if j < i:                                          # keep the titles of persons and parts, not that of the hadith
            titles = [l for l in lines[j:i] if l.strip()]
            for k in range(j, i + 1):
                lines[k] = ''
            lines[j] = ' '.join(l.strip() for l in titles if TITLE.match(plain(l)))
    text = '\n'.join(lines)
    return re.sub(rf'(?<=[^\n]){MARK}(?! ?\S*فهرس)', ' ', text).replace(' z ', '').replace('z', '').replace('`', '').replace('\\', '').replace(' سورة فصلت: "٢٢"', '')


TITLE = re.compile(r'(?!.*(?: أن | أنه | أنها | قال | قالت |:))(?:أحاديث|حديث|مقطعات)[^:]{3,70}$')


def plain(s):
    return re.sub(r'\s+', ' ', strip(s).replace(MARK, '')).strip()


def blank(text, spans):
    out, at = [], 0
    for a, b in spans:
        a = max(a, at)
        out += [text[at:a], re.sub(f'[^{NL}]', ' ', text[a:b])]
        at = max(a, b)
    return ''.join(out) + text[at:]


def key(w):
    return letters(w).translate(HAMZA)


def fold(w):
    return key(w).replace('ء', 'ا')


def bare(w):
    """Letters of a word without article and particles."""
    w = letters(w).translate(HAMZA)
    return PREFIX.sub('', w) if len(w) > 3 else w


def spells(root, word):
    """The strong letters of the root stand in the word, in order."""
    it = iter(word)
    k = [c for c in root_key(root) if c not in 'اويء']
    return all(c in it for i, c in enumerate(k) if not i or c != k[i - 1])


def forms(words):
    return {bare(w) for w in words} | {letters(w).translate(HAMZA) for w in words}


def word_index(text):
    """The edition's index: (volume, leaf) -> [(root, forms of its words there)]"""
    table, root = defaultdict(list), None
    a = text.index(MARK + 'فهرس الألفاظ اللغوية')
    b = text.index(MARK + 'فهرس الشعر', a)
    for line in text[a:b].split(NL):
        line = line.strip()
        m = re.match(r'([ء-ي]{2,6}) ?:', strip(line))
        if m:
            root = m.group(1)
        at = re.search(rf'[{NUM}]', line)
        if not root or not at:
            continue
        words = {w for w in forms(re.split(r'[\s،.:\-]+', line[:at.start()].split(':', 1)[-1])) if len(w) > 1}
        leaves, vol = [], None
        for leaf, v in re.findall(rf'([{NUM}]+)(?:/ ?([{NUM}]))?', line[at.start():]):
            vol = v or vol
            if vol:
                leaves += [(int(vol), int(leaf))]
        for x in leaves:
            table[x].append((root, words))
    return table


def leaves(page, end, volume):
    """(offset, volume, leaf) in order; numbers out of order are misprints and give nothing."""
    out, vol, last = [], None, 0
    for m in FOLIO.finditer(page, 0, end):
        v, n = volume(m.start()), int(next(filter(None, m.groups())))
        if v != vol:
            vol, last = v, {1: 12, 2: 1, 3: 215}[v]
        if m.group(1) and last <= n <= last + 6 or not m.group(1) and v == 3 and last < n <= last + 4:
            out.append((m.start(), v, n))
            last = n
    return out


def fitted(pages, index, page, leaf):
    """Volume 1 marks its leaves only as far as the 43rd: the others are set where the words of the index occur, in order.

    pages: {printed page: set of its words}. Yields (page, leaf); a leaf fills one to five pages.
    """
    count = defaultdict(int)
    for ws in pages.values():
        for w in ws:
            count[w] += 1
    last, final = max(pages), max(n for v, n in index if v == 1 and n < 400)
    rare = {n: {w for _, ws in index.get((1, n), ()) for w in ws if len(w) > 3 and 0 < count[w] <= 4} for n in range(leaf, final + 1)}
    score = lambda n, p: sum(any(w in pages.get(q, ()) for q in (p, p + 1, p + 2)) for w in rare[n])
    best, back = {page: 0}, {}
    for n in range(leaf + 1, final + 1):
        new = {}
        for p, c in best.items():
            for q in range(p + 1, min(p + 6, last + 1)):
                k = c + score(n, q) - 0.2 * abs(q - p - 2.4)
                if k > new.get(q, -1e9):
                    new[q] = k
                    back[n, q] = p
        if not new:
            break
        best, top = new, n
    p, out = max(best, key=best.get), []
    for n in range(top, leaf, -1):
        out.append((p, n))
        p = back[n, p]
    return out[::-1]


def phrase(text, a, e):
    """The words explained, as a span: up to 'أي', 'يريد', a colon ..."""
    s = re.sub(f'["{NL}\\[\\]*]', ' ', text[a:min(e, a + 300)])
    a += len(s) - len(s.lstrip(' :'))
    s = s.lstrip(' :')
    real = lambda w: len(bare(w)) > 2 and fold(w) not in NOT_WORD
    m = next((m for m in STOP.finditer(s) if any(map(real, s[:m.start()].split()))), None)
    words = list(re.finditer(r'\S+', s[:m.start()] if m else s))
    n = len(words) if m and len(words) <= 9 else 4
    return a, a + (words[:n][-1].end() if words else 0)


def pick(head, gloss, rows):
    """Root of the word of the head that the index lists on these leaves; the one the gloss repeats most, else none."""
    said = [letters(w).translate(HAMZA) for w in gloss.split()[:60]]
    best = defaultdict(float)
    for i, w in enumerate(head.split()):
        f = forms([w])
        if len(letters(w)) < 2 or fold(w) in NOT_WORD:
            continue
        cost = {}
        for x in f | {re.sub('(?<=..)(?:ها|هما|هم|هن|كم|نا|وا)$', '', x) for x in f}:
            for c, r in stems(x):
                if spells(r, x):
                    k = loose_key(r)
                    cost[k] = min(c, cost.get(k, 9))
        for root, words in rows:
            c = 0 if f & words and any(spells(root, x) for x in f) else cost.get(loose_key(root), 9)
            if c <= 2.2:
                k = [x for x in root_key(root) if x not in 'اويء']
                again = sum(all(x in s for x in k) for s in said) if k else 0
                best[root] = max(best[root], 4 - c + min(again, 4) * 0.7 - i * 0.05)
    return max(best, key=best.get) if best else guess(head, said[:40])


def guess(head, said):
    """Without the index: a root of the other books of hadith that is plain in the word and that the gloss spells twice more."""
    best = None
    for w in head.split():
        if len(bare(w)) < 3 or fold(w) in NOT_WORD:
            continue
        for x in {bare(w), key(w)}:
            for c, r in stems(x):
                again = sum(spells(r, y) and len(y) < len(r) + 5 for y in said) if c <= 2 and r in attested() and len([k for k in r if k not in 'اويء']) > 1 else 0
                if again > 2 and (best is None or (again - 2 * c, r) > best):
                    best = again - 2 * c, r
    return best[1] if best else None


@lru_cache
def attested():
    table = json.loads(Path(__file__).parent.parent.joinpath('data', 'roots.json').read_text(encoding='utf-8'))
    return {root_key(r) for r, books in table.items() if len(books.keys() & {'nihaya', 'mughith', 'gharibayn', 'faiq', 'lisan'}) > 2}


def khattabi(book):
    # everything is found in a copy without vowels; at[i] leads back to the text itself
    at = [i for i, c in enumerate(book.text) if not DIAC.match(c)]
    text = ''.join(book.text[i] for i in at)
    volume = lambda i: int(book.loc(at[i])[0])
    index = word_index(text)
    end = text.index(END)
    where = leaves(text, end, volume)
    pages, begin = defaultdict(set), {}
    for x, y, (v, p) in zip(book.starts, book.starts[1:], book.where):
        if v == '1':
            begin.setdefault(int(p), bisect.bisect_left(at, x))
            pages[int(p)] |= forms(strip(book.text[x:y]).split())
    x, _, leaf = max(w for w in where if w[1] == 1)
    where = sorted(where + [(begin[p], 1, n) for p, n in fitted(pages, index, int(book.loc(at[x])[1]), leaf)])
    spots = [w[0] for w in where]
    spans = [m.span() for rx in (FOLIO, ADDED, re.compile(rf'[{NUM}]+|/')) for m in rx.finditer(text, 0, end)] + [(end, len(text) - 1)]
    spans = sorted(spans)
    book.text = blank(book.text, [(at[a], at[b]) for a, b in spans])
    text = blank(text, spans)
    spans = [m.span() for m in re.finditer(r'\[(?=[^\]]*(?:\[|$))', text)]              # brackets that are never closed
    book.text, text = blank(book.text, [(at[a], at[b]) for a, b in spans]), blank(text, spans)
    raw = lambda a, b: book.text[at[a]:at[b]]

    def rows(a, b):
        i, j = bisect.bisect_right(spots, a) - 1, bisect.bisect_right(spots, b) - 1
        got, vol = [], volume(a)
        lo = where[i][2] if i >= 0 and where[i][1] == vol else {1: 13, 2: 2, 3: 216}[vol]
        hi = where[j][2] if j >= 0 and where[j][1] == vol else lo
        for n in range(lo - 1, hi + 2):
            got += index.get((vol, n), ())
        return got

    turns = {bisect.bisect_left(at, x) for x in book.starts}
    turns = {x + len(text[x:x + 200]) - len(text[x:x + 200].lstrip(f' {NL}')) for x in turns}
    starts = {m.end() for m in re.finditer(f'{NL}|{re.escape(MARK)}', text[:end])} | {bisect.bisect_left(at, x) for x in book.starts}
    starts = sorted({x + len(text[x:x + 200]) - len(text[x:x + 200].lstrip(' ')) for x in starts if x < end})
    starts = [x for x in starts if x < end and text[x] not in NL + '\u200c']
    first = next(x for x in starts if HADITH.match(text, x))
    yield entry(0, 0, 'مقدمة المؤلف')
    chapter, found, now = None, [], None
    for s, e in zip(starts, starts[1:] + [end]):
        line = text[s:e]
        t = plain(line.replace(NL, ' '))
        if s < first:
            if text[:s].endswith(MARK) and 'مقدمة' not in t:
                yield entry(at[s], at[s], None, None, t if len(t) < 90 else None)
            continue
        lead = len(line) - len(line.lstrip(' []"-.'))
        opens = HADITH.match(text, s + lead)
        if not opens and TITLE.match(t) and not re.search(r' (?:الذي|الآخر|عن) ', t) and len(t) < 75:
            chapter, now = t, None
            yield entry(at[s], at[s], None, None, chapter)
            continue
        if t.startswith('وهذه ألفاظ من الحديث يرويها'):
            chapter, now = 'ألفاظ من الحديث يرويها أكثر الرواة والمحدثين ملحونة ومحرفة', None
            yield entry(at[s], at[s], 'ألفاظ يرويها المحدثون ملحونة', None, chapter)
            continue
        if opens or now is None:
            now = {'start': s, 'chapter': chapter or 'حديث النبي ﷺ', 'matn': s, 'end': e, 'head': None, 'open': True}
            found.append(now)
            continue
        q, m, c = QAWL.match(line, lead), AMMA.match(line, lead), COLON.match(line, lead)
        span = None
        if q:
            a, b = phrase(text, s + q.end(), e)
            before = forms(text[now['matn']:s].split())
            ok = [w for w in text[a:b].split() if len(bare(w)) > 2 and fold(w) not in NOT_WORD]
            if any(forms([w]) & before for w in ok[:4]):
                span = a, b
        elif (m or c) and '...' not in line:
            a = s + (m or c).end()
            b = a + (re.match(r'[^ :]+', text[a:e]) if m else re.match('[^:]+?(?= ?:)', text[a:e])).end()
            before = forms(text[now['matn']:now['end']].split())
            w = text[a:b].split()
            if not text[max(0, s - 12):s].replace(NL, '').rstrip().endswith(':') and all(
                    fold(x) not in NOT_WORD and len(bare(x)) > 2 and forms([x]) & before for x in w):
                span = a, b
        if not span:
            if now['open'] and not ISNAD.match(line, lead) and (s in turns or re.match(r'(?:[وف]?قال(?:ت|وا)?|قلت|فلما|ثم) ', t)):
                now['end'] = e                             # the hadith itself goes on
            else:
                now['open'] = False
            continue
        if now['head'] is None:
            now['head'], now['gloss'] = span, s
        else:
            now = dict(now, start=s, head=span, gloss=s)
            found.append(now)
    for x, nxt in zip(found, found[1:] + [None]):
        b = nxt['start'] if nxt else end
        near = rows(x['start'], b)
        if x['head']:
            head, root = raw(*x['head']), pick(text[slice(*x['head'])], text[x['gloss']:b], near)
        else:
            (i, j), root = plainly(text, x, b, near)
            head = raw(i, j)
        head = re.sub(rf'[{NL}\s"\[\]*]+', ' ', head).strip(' :،.؛()-')
        yield dict(entry(at[x['start']], at[x['start']], head, root, x['chapter']), inferred=bool(root))


def plainly(text, x, b, near):
    """A hadith without 'قوله': the word of it explained below that the index lists; else its first words, without root."""
    said = [bare(w) for w in text[x['end']:b].split()]
    opening = {bare(w) for w in re.findall(rf'(?:{NL} |[.:،] )(?:[وف]?أما |قال أبو سليمان:? )?([ء-ي]+)', text[x['end']:b])}
    best = None
    for m in re.finditer(r'[ء-ي]+', text[x['matn']:x['end']]):
        w = bare(m.group())
        if len(w) < 3 or fold(w) in NOT_WORD:
            continue
        for root, words in near:
            n = said.count(w) + 5 * (w in opening) if w in words and spells(root, w) else 0
            if n and (best is None or n > best[0]):
                best = n, m.span(), root
    if best:
        return tuple(x['matn'] + i for i in best[1]), best[2]
    s = text[x['matn']:min(b, x['matn'] + 400)]
    o = HADITH.match(s) or re.match('', s)
    t = re.match(r'(?:(?! أن | أنه | أنها | قال ).){0,60} (?=أن |أنه |أنها |قال )|[^:]{0,60}:', s[o.end():])
    a = o.end() + (t.end() if t else 0)
    a += re.match(r'[ "\[]*(?:(?:أنه|أنها) )?(?:(?:كان يقول|قال|قالت)(?![ء-ي]))?[ :،"\[]*', s[a:]).end()
    words = list(re.finditer(r'\S+', re.split(rf'(?<=[ء-ي"])[ "]*[.{NL}]|﴾', s[a:])[0]))[:7]
    return ((x['matn'] + a, x['matn'] + a + words[-1].end()) if words else (x['matn'], x['matn'] + len(s))), None
