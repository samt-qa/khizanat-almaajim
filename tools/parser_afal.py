"""كتاب الأفعال لابن القطاع: the verbs by first letter, each letter in chapters by the form of the verb.

The root stands in the margin of the printed page. The export drops it into the text: at the start of a line
('ركس: ق - و"ركَس"', in the first volume 'دقم ق - و"دَقَم"'), at its end ('و"بلطت" ... أبرمني. بلط') or on a line of
its own, and often a line or two away from the article it names. An article is therefore opened by its first verb, and
the marginal word is attached to the nearest verb that spells it and blanked out of the text.
The sigla are the author's (see his introduction): ق for what Ibn al-Qutiyya had, ع for what he added himself.
"""
import json
import re
from pathlib import Path

from arabic import HAMZA, LETTER_NAMES, letter_names, letters, root_key, spelled, strip
from parsers import AR, DI, MARK, W, entry, without_suffix

NL = '\u2028'
D = '٠-٩'
AFFIX = set('اويتنمهسكل')
STOP = set('قال وقال يقال ويقال ومنه مثل قولهم قوله وانشد قيل وقيل ايضا وايضا كذلك وكذلك الشاعر الراجز العجاج غيره وغيره ومثله لغه'.split())
# most chapter titles stand alone on their line, but the first article may follow
TITLE = re.compile(rf' *(?:باب )?(?:المهموز|المعتَ?ل|(?:الثنا|الر[ُّ]*با|الخُ?ما)[^{NL} ]* [^{NL} ]*)(?: ?\.)?(?= )|[^{NL}]*')
LEAD = r'(?:[وف]|ويقال |ومر |وفلان |وضربه حت[يى] |وضربه |وكذلك |ومثله |ومنه )?'
QUOTE = re.compile(rf'(?:[قع] - ?)?(?:{LEAD} ?" ?(?:ما )?({W}+)|({W}+)")')


def prepare(text, notes):
    """Page text with even sigla, and without note numbers, the quotes that went with them, repeated titles and colophons."""
    text = re.sub(rf'{MARK}(?:المجلد .*|مقدمة *|مدخل *)', '', text)
    text = re.sub(r'(?m)^\.\.\. *$|^_+ *$', '', text)
    text = re.sub(r'(?s)(?:نجز الجزء الأول من كتاب|تم الجزء الثالث وبتمامه).*', '', text)
    text = re.sub(r'بسم الله الرحمن الرحيم\.?\s*(?:وصلى الله على سيدنا محمد وآله وصحبه وسلم\.\s*(?=الراء)|قال الشيخ الجليل الفاضل .*)', '', text)
    if MARK in text:                                          # the title of a letter is printed twice
        text = re.sub(rf'(?m)^(?:باب )?ال[{AR}]+ (?:من الثلاثي الصحيح )?على [{AR}{DI}، ]*وغير[{AR}{DI} ]*[."]*$', '', text)
    text = re.sub(rf'(?m)^([{AR}{DI}]+: |[{AR}{DI}]+ )?[" ]*([قع])(?![{AR}{DI}])(?: ?[-–] ?| )?(?:"(?= ?و))?', lambda m: f'{m.group(1) or ""}{m.group(2)} - ', text)
    num = rf'[-–]? ?[{D}]+ ?(?:[-–](?! ?["و{AR}]))?'
    text = re.sub(rf'(?m)^((?:[{AR}{DI}]+: |[{AR}{DI}]+ )?[قع] - )(?:{num} ?(?:- ?)?"? ?)', r'\1', text)
    text = re.sub(rf'"(ق|ع) ?{num} ?"', r'\1 - ', text)
    # '"كَسَر الفمَ-١"': the quotes mark a reading of one manuscript; those round a single word may be the author's verb
    text = re.sub(rf'(?<![{AR}{DI}])(و?)"([^"\n]*[^"\n ] [{AR}{DI}][^"\n]*?) ?(?:{num} ?"|" ?{num})', r'\1\2 ', text)
    text = re.sub(rf'(?<=[{AR}{DI}] )([^"\n]* [^"\n]*?) ?{num} ?"(?=[\s.،]|$)', r'\1', text)
    text = re.sub(rf' ?{num}(?=["\s.،:]|$)', '', text)
    text = re.sub(rf'[-–]? ?[{D}]+', '', text)
    text = re.sub(rf'((?<![{AR}{DI}])[قع] -)| ?[-–]+(?=["\s.،]|$)', lambda m: m.group(1) or '', text, flags=re.M)
    text = re.sub(r'(?m)((?:^| )[قع] -)[ "]*-(?= )', r'\1', text).replace('""', '"')
    # 'خضع. ق و"خَضَعه"': a marginal word, and a siglum without its dash
    text = re.sub(rf'(?m)^((?:[{AR}]{{2,8}}[،,] ?)?[{AR}]{{2,8}})(?:[.:] ?| )([قع]) (?=و?")', r'\1: \2 - ', text)
    text = re.sub(r'(?m)(^|(?<=[ .]))([قع]) (?=و?")', r'\2 - ', text)
    return re.sub(r'(?m) +$', '', text)


def convert(sid):
    """The first two pages of the chapter of م (3/159) stand 35 pages too late in the export."""
    import fetch_turath as ft
    ft.convert(sid, prepare)
    f = ft.PAGES / f'{sid}.jsonl'
    head, *rows = f.read_text(encoding='utf-8').splitlines()
    rows.sort(key=lambda r: (int(json.loads(r)['vol']), int(json.loads(r)['page'])))
    f.write_text('\n'.join([head, *rows]) + '\n', encoding='utf-8')


def norm(w):
    return letters(w.replace('آ', 'اا')).translate(HAMZA).replace('ء', 'ا')


def spells(verb, root, near=False):
    """The verb is made of the letters of the root and of affixes; near: one letter may be misprinted."""
    v, r = norm(verb), norm(root)
    if r[-2:-1] == r[-1:]:
        r = r[:-1]
    strong = [c for i, c in enumerate(r) if c not in 'اوي' or (i == 0 and c == 'ا')]
    left, i = [], 0
    for c in v:
        if i < len(strong) and c == strong[i]:
            i += 1
        else:
            left.append(c)
    if near:
        return len(strong) > 2 and sum(c in v for c in strong) >= len(strong) - 1
    return i == len(strong) and all(c in AFFIX or c in strong for c in left) and (len(strong) > 1 or len(left) < 6)


# a new line, or a sentence that opens with a siglum, a verb or a marginal word
CUT = re.compile(rf'{NL}|(?<=\.) (?=[قع] - |و?"|(?:[{AR}{DI}]{{3,9}}[،,]? ?){{1,2}}: ?(?:[قع] - |و?"|و)|[{AR}]{{3,6}} (?:[قع] - |و?"))')


def misprint(verb, root):
    return len(norm(root)) > 2 and spells(verb, root, True) and norm(verb).lstrip('ا')[:1] == norm(root).lstrip('ا')[:1]


def lines(book, a, b):
    cuts = sorted({a, *(p for p in book.starts if a < p < b), *(a + m.end() for m in CUT.finditer(book.text[a:b]))})
    for p, q in zip(cuts, cuts[1:] + [b]):
        while p < q and book.text[p] in ' ' + NL:
            p += 1
        while q > p and book.text[q - 1] in ' ' + NL:
            q -= 1
        if q > p:
            yield p, q


ONE = rf'[{AR}{DI}]+'
MANY = rf'{ONE}(?: ?(?:[،,-] ?(?:و(?=[{AR}]))?| ) ?{ONE}){{0,2}}'
COLON = re.compile(rf'[" ]*({MANY})(?: ?[،,"-])? ?:(?! ?﴿)')
BARE = re.compile(rf'({ONE}(?: ?[،,-] ?{ONE}){{0,2}})[ .]*(?=و? ?"|[قع] - )')
TAIL = re.compile(rf'(?:^|(?<=[.،"] )|(?<=[.،"])|(?<= ))({ONE}(?: ?[،,-] ?{ONE}){{0,2}})[ .]*$')


def words(head):
    return [w for w in re.split(rf'[^{AR}{DI}]+', head) if w]


def margins(text, p, q, vol, size, first):
    """(kind, start, end, word) of the marginal words a line may hold."""
    s = text[p:q]
    m = COLON.match(s)
    if m and not any(strip(w).translate(HAMZA) in STOP or len(letters(w)) > 7 or len(letters(w)) < 2 for w in words(m.group(1))):
        yield 'colon', p, p + m.end(), m.group(1)
        return
    m = BARE.match(s)
    if m and all(1 < len(letters(w)) < 8 for w in words(m.group(1))) and (first == 'و' or s[0] != 'و'):
        yield 'bare', p, p + m.end(1), m.group(1)
    elif vol == 1 and (m := re.match(rf'([{AR}]{{3,7}}) (?:و(?=[{AR}]))?({W}+)', s)) and norm(m.group(1))[0] in (first, 'ا') and spells(m.group(2), m.group(1)):
        yield 'bare', p, p + m.end(1), m.group(1)             # 'خرفش واخرَنْفَشَ غضِب'
    m = TAIL.search(s)
    if m and all(1 < len(letters(w)) < 8 for w in words(m.group(1))):
        kind = 'lone' if m.start() == 0 else 'tail'
        short = kind == 'lone' or vol == 1 and all(len(w) <= (size + 1 if size == 4 else size or 9) and (not size or norm(w)[0] == first) for w in words(m.group(1)))
        if short and strip(m.group(1)) == m.group(1) and not m.group(1).startswith('ال'):
            yield kind, p + m.start(1), p + m.end(1), m.group(1)


def verb(text, p, q):
    """The verb that opens the line, if it opens with one."""
    s = text[p:q]
    s = s.lstrip()
    m = QUOTE.match(s)
    if m:
        return m.group(1) or m.group(2)
    m = re.match(rf'(?:[قع] - ?)?"?({W}+)', s)
    return m.group(1) if m else ''


def quoted(text, p, q):
    return bool(QUOTE.match(text[p:q].lstrip()))


def whole_book(book):
    known = json.loads((Path(__file__).resolve().parent.parent / 'data' / 'roots.json').read_text(encoding='utf-8'))
    known = {root_key(r) for r, w in known.items() if set(w) - {'afal'}}
    yield entry(0, 0, 'مقدمة المؤلف')
    first = None
    for a, b in book.segments():
        t = TITLE.match(book.text[a:b])
        title = strip(re.sub(r'[ .]+$', '', t.group())).strip()
        kind = title
        big = re.match(r'(\S+) (?:من الثلاثي الصحيح )?عل[يى] فع', title)
        if big:
            first = norm(letter_names(big.group(1))[0])
            kind = 'الثلاثي الصحيح'
        chapter = f'{letter_name(first)}: {kind.removeprefix("باب ")}'
        o = a + t.end()
        yield entry(a - len(MARK), a, None, None, chapter)
        yield from articles(book, o, b, first, chapter, known)


def letter_name(c):
    c = 'ء' if c == 'ا' else c
    return 'حرف ' + next(n for n, x in LETTER_NAMES.items() if x == c)


def articles(book, a, b, first, chapter, known):
    ls = list(lines(book, a, b))
    vol = int(book.loc(a)[0])
    size = {'الث': 3, 'الم': 3, 'الر': 4}.get(chapter.split(': ')[1][:3], 0)
    form = chapter.split(': ')[1]
    size = 4 if 'المكرر' in chapter else size
    heads = [(n, *m) for n, (p, q) in enumerate(ls) for m in margins(book.text, p, q, vol, size, first)]
    # verbs are read without the marginal word before them
    skip = {n: e for n, k, s, e, w in heads if k == 'colon'}
    bare = {n: e for n, k, s, e, w in heads if k == 'bare'}
    v = [verb(book.text, skip.get(n, bare.get(n, p)), q) for n, (p, q) in enumerate(ls)]
    isq = [quoted(book.text, skip.get(n, bare.get(n, p)), q) for n, (p, q) in enumerate(ls)]
    isq[:1] = [True]                        # a chapter opens with an article
    inner = {}                              # article -> its offset, when it opens inside a line
    starts, blank = [], []                  # starts: (line, words)
    last, root = -1, None
    for n, kind, s, e, w in heads:
        ws = words(w)
        fit = lambda i: any(spells(v[i], x) for x in ws)
        own = lambda i: root and any(spells(v[i], x) for x in root)
        if any(norm(x)[:1] not in (first, 'ا', 'ت', 'م', 'و') for x in ws) and kind != 'colon':
            continue
        back = [i for i in range(max(last + 1, n - 8), n + 1) if (isq[i] or i == n and kind == 'tail') and fit(i) and not own(i)]
        ahead = [i for i in range(n + 1, min(n + 3, len(ls))) if isq[i] and fit(i) and not own(i) and i > last]
        run = kind == 'colon' and not back and n > last and own(n) and not fit(n) and next(
            (m.start() for m in re.finditer(rf'و?"({W}+)', book.text[e:ls[n][1]]) if any(spells(m.group(1), x) for x in ws)), None)
        if back:
            at = back[0]
        elif run:                                             # 'زَهَق: ق - و"زَجِل" الصوت ... و"زَهَق" فلان'
            at, inner[n] = n, e + run
        elif ahead and not (kind == 'colon' and (fit(n) or isq[n] and not own(n))):
            at = ahead[0]
        elif kind == 'colon' or kind == 'bare' and (fit(n) or norm(ws[0])[:1] == first and strip(w) == w and s not in book.starts):
            at = n
            near = [i for i in range(max(last + 1, n - 2), n) if isq[i] and any(spells(v[i], x, True) for x in ws) and not own(i)]
            if near and not fit(n) or near and near[0] == n - 1 and not own(n - 1) and root and last < n - 1:
                at = near[0]
        elif kind in ('tail', 'bare', 'lone') and isq[n] and not own(n) and n > last and any(misprint(v[n], x) for x in ws):
            at = n                                            # '"بغَزَ" ... بعر'
        else:
            continue
        if at <= last:
            continue
        starts.append((at, ws, kind, s, w))
        blank.append((s, e, kind))
        last, root = at, ws
    # articles that lost their marginal word
    cur, extra = None, []
    order = {x[0]: x for x in starts}
    for i in range(len(ls)):
        if i in order:
            cur = order[i][1]
        elif isq[i] and norm(v[i]) and not (cur and any(spells(v[i], x) for x in cur)):
            r = guess(v[i], first, known, size, form) if size != 3 or not v[i].startswith('ال') else None
            if i == 0 or r and not (cur and any(loose(r) == loose(x) for x in cur)):
                extra.append((i, [r], None, None, v[i]))
                cur = [r] if r else None
    text = book.text
    for s, e, kind in blank:
        text = text[:s] + ' ' * (e - s) + text[e:]
    book.text = text
    before = None
    for at, ws, kind, s, w in sorted(starts + extra, key=lambda x: x[0]):
        p = inner.get(at, ls[at][0])
        if kind is None and before and ws[0] and loose(before) == loose(ws[0]):
            continue
        if kind is None:
            before = ws[0]
            yield dict(entry(p, p, strip(w), ws[0], chapter), inferred=bool(ws[0]), kind=None)
            continue
        if w[0] == 'و' and first != 'و':
            w, ws = w[1:].strip(), [ws[0].removeprefix('و') or ws[-1], *ws[1:]]
        r, sure = root_from(ws, v[at], first, known, size, form)
        if sure and not any(spells(v[at], x) for x in ws) and not any(spelled(x, text[p:p + 200]) for x in ws):
            better = guess(v[at], first, known, size, form)         # the margin is misprinted: 'رزخ: و"رزَح"'
            r, sure = (better, False) if better else (r if r in known else None, sure)
        before = r
        yield dict(entry(p, p, re.sub(r'^[،, ]+', '', w).strip(), r, chapter), inferred=bool(r) and not sure, kind=kind, fit=any(spells(v[at], x) for x in ws))


def loose(root):
    return re.sub('[اوي]', 'ا', norm(root))


def root_of(w):
    k = letters(w)
    k = 'أا' + k[1:] if k[0] == 'آ' else k
    return root_key(k)


def root_from(ws, verb, first, known, size, kind):
    """(root, whether the margin itself gives it)"""
    for w in ws:
        k = root_of(w)
        if len(k) == 3 and k[0].replace('ء', 'ا') == first or len(k) == 4 and (k in known or k[0].replace('ء', 'ا') == first != 'ا'):
            return k, True
    for w in ws + [verb]:
        r = guess(w, first, known, size, kind)
        if r:
            return r, False
    return None, False


def guess(verb, first, known, size, kind):
    """The attested root of a verb, when only one of its letters' readings is a root of this chapter."""
    v = norm(verb)
    if first is None or first not in v:
        return None
    if not set(v[:v.index(first)]) <= set('اوتيمنلس'):
        return None
    v = v[v.index(first):]
    if re.match('ازد|اصط|اضط|اظط|است', norm(verb)):
        return None
    def good(k):
        if size and len(k) != size or k[0].replace('ء', 'ا') != first:
            return False
        if size == 3:                                         # the chapter tells the kind of root
            weak = k[1] in 'اوي' or k[2] in 'اوي'
            fit = {'الث': k[1] == k[2] if 'المضاع' in kind else not weak and k[1] != k[2], 'المع': weak, 'الم': 'ء' in k[1:]}
            if not next(v for p, v in fit.items() if kind.startswith(p)):
                return False
        return k in known or 'ا' in k[1:] and any(k[:1] + k[1:].replace('ا', w) in known for w in 'وي')
    found = []
    def add(x):
        x = root_key(x)
        x = 'ء' + x[1:] if x[0] == 'ا' else x
        if good(x) and x not in found:
            found.append(x)
    for end in ('', 'ت', 'ه', 'ته', 'تك', 'تها', 'ها', 'وا', 'تا', 'ني', 'ك', 'تني'):
        if not v.endswith(end) or len(v) - len(end) < 2:
            continue
        c = v[:len(v) - len(end)]
        for x in {c, c[:1] + c[2:] if len(c) > 3 and c[1] in 'تاو' else c}:
            if len(x) == 2 and kind.startswith('المعتل'):
                add(x + 'ا')
            elif len(x) in (2, 3, 4):
                add(x)
            if len(x) == 4 and x[2] == x[3]:
                add(x[:3])
            if len(x) > 4:
                y = x[:-1] if x[-1] == x[-2] else x
                add(y[:-1] if y[-1] in 'اي' else y)
                for j in range(1, len(y)):
                    if y[j] in 'ناويت':
                        add(y[:j] + y[j + 1:])
        if found:
            break
    return found[0] if len(found) == 1 else None


def afal(book):
    return without_suffix(whole_book(book), 'ته')
