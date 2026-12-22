"""ديوان الأدب: chapters by pattern (فَعْل, أفْعَل...), inside them groups by letter '(ب)', inside them words in alphabetical order.

The words have no heads. But the book fixes most of each root by itself: the كتاب gives its kind (سالم, مضاعف, مثال, ذوات
الثلاثة = أجوف, ذوات الأربعة = ناقص, مهموز), the group gives one radical, and the words follow each other in the order of the
others. So a sentence opens an entry when one of its first words fits the kind, the pattern and the letter, and stands in order.
Sentences that do not fit stay with the entry before them. Every root is therefore worked out, not quoted.
"""
import bisect
import json
import re
from pathlib import Path

from arabic import HAMZA, RANK, letters, strip
from parsers import AR, DI, MARK, W, entry

DIGITS = '٠-٩0-9'
BR = '\u2028'
STRONG = set('بتثجحخدذرزسشصضطظعغفقكلمنه')
WEAKS = set('اوي')

# a true heading is a bare pattern ('فَعْل (يائي)') or opens with one of these words
PAT = r'و?(?:ال)?[أإاآامنتيفس]{0,4}ف[اوينت]{0,2}ع[اويعنء]{0,3}ل[لعاويةهىءنيتم]{0,6}'
BARE = re.compile(rf'^{PAT}(?: (?:{PAT}|و|ة|ه|ل|ي|ية|ان|انة|يّ|مهموز|العجز|أجوف|يائي))*(?: ?\([^()]*\))?$')
TITLE = re.compile(rf'^[\[(]*(?:[{DIGITS}]+ ?[،_-]? ?)?[\[(]*(?:باب|بابا|وباب|أبواب|وهذا باب|وهذه أبواب|هذه? أبواب|هذ أبواب|ومما|مما|وزمن|ومن|من|كتاب|هذا كتاب|بسم الله|انقضت|اِ?نقضت|القول|قول آخر|القسم|بفتح|بضم|بكسر|بفتح|وهو مما|وهو مم|المد واللين|\(?بفتح|\(?بضم|مفاعلة ومن الهاء|ناقص|بكسر)(?=[ .:)،]|$)')
NUMBER = re.compile(rf'^(\s*[\[(]*)[{DIGITS}]+ ?[،_-]? ?')
GROUP = re.compile(rf'(?<=[{BR}\u200c .\])،:؟])(\[?)(?:\(|(?<={BR} ))(\؟?[{AR}]ـ?؟?)\) ?')


def heading(line):
    """Kind of a marked line: 'label' (bare pattern), 'title' or None (a sentence marked by mistake)."""
    s = re.sub(r'\s+', ' ', strip(line)).strip(' .[]')
    s = s.replace('اِ', 'ا')
    if not s:
        return None
    if BARE.match(NUMBER.sub('', s)):
        return 'label'
    return 'title' if TITLE.match(s) and len(s) < 130 else None


def lines(book):
    """(start, end, text) of the lines of the book."""
    text = book.text
    cuts = {0, len(text)} | {m.end() for m in re.finditer(BR, text)}
    cuts |= {p for p in book.starts if re.match(r'\s*\u200c|\s*\[?\(', text[p:p + 9])}       # a page may open with a heading or a group
    cuts = sorted(cuts)
    for a, b in zip(cuts, cuts[1:]):
        yield a, b, text[a:b].rstrip(BR)


INLINE = re.compile(rf'^\s*({W}{{3,12}}(?: {W}{{3,12}})?)?\s*[{DIGITS}]{{1,4}} ?-? ?(?=باب|بابُ|وم)')


def sections(book):
    """Cut the book at its headings: dicts with the pattern label, the titles and the span of the text below them."""
    out, cur = [], None
    for a, b, s in lines(book):
        if cur is None and MARK not in s:
            continue
        t, name = s.replace(MARK, ' ').strip(), None
        kind = heading(t) if MARK in s and s.strip().startswith('\u200c') else None
        end = b
        if not kind and heading(t) == 'label' and len(t) < 40:
            kind = 'label'                                     # 'فعل (يائي)' printed without a mark
        if not kind and INLINE.match(s):
            kind, name = 'title', INLINE.match(s).group(1)     # '٣١٤ ومن الياءِ (ق) الْمُتَفَيْهِقُ: ...' on one line
            g = GROUP.search(s)
            if g:
                end = a + g.start()
                t = s[:g.start()].strip()
            elif len(t) > 90:
                end = a + t.index('.') if '.' in t else b
        if kind:
            if cur is None or cur['text'][1] > cur['text'][0] or kind == 'label' and cur['label']:
                cur = {'start': a, 'label': None, 'titles': [], 'text': [end, end]}
                out.append(cur)
            if kind == 'label':
                cur['label'] = t
            elif name and heading(name) == 'label':
                cur['label'] = name
                cur['titles'].append(t.replace(name, '', 1).strip())
            else:
                cur['titles'].append(t)
            cur['text'] = [end, b if book.text[end:b].strip() else end]
        elif t:
            cur['text'][1] = b
    return out


# --- the kind of root in a section ---------------------------------------------------

KITAB = [('كتاب المضاعف', 'مضاعف'), ('كتاب المثال', 'مثال'), ('كتاب ذوات الثلاثة', 'أجوف'), ('كتاب ذوات الأربعة', 'ناقص'), ('كتاب الهمزة', 'مهموز')]


def flags(s):
    s = strip(s)
    f = set()
    for name, rx in (('ya', r'يائي|يأتي|الياء(?! ومن الهاء)|بالياء'), ('lafif', r'لفيف|النوع الثاني'), ('naqis', r'ناقص|ذوات الأربعة|ذات الأربعة|المعتل العجز|المعتل عجزا'),
                     ('ajwaf', r'أجوف|ذوات الثلاثة'), ('mudaf', r'ضاعف'), ('mithal', r'مثال'), ('ayn', r'العين|الأوسط|عينا'), ('ajz', r'العجز|عجزا|اللام|لاما'), ('hadhf', 'محذوف')):
        if re.search(rx, s):
            f.add(name)
    return f


def shape(kitab, sec, last):
    """(c1, c2, c3, place of the group letter): a radical is a set of letters, or None when it is any strong letter."""
    label = strip(sec['label'] or '')
    paren = ' '.join(re.findall(r'\(([^()]*)\)', label)) + (' أجوف' if 'أجوف' in label else '') + (' العجز' if 'العجز' in label else '')
    title = strip(' '.join(sec['titles']))
    title = re.sub(r'(?:بفتح|بضم|بكسر|وفتح|وكسر|وضم|وتسكين|وتشديد|ضمت|كسرت|فتحت|حركت|بضمش|عينه|العين منه)[^)]*', ' ', title)
    title = re.sub(r'كتاب .*|أبواب .*', ' ', title)
    f = flags(paren) if paren.strip() else flags(re.sub(r'المهموز عجزا|المهموز العجز', 'عجزا', title))
    if kitab == 'مهموز' and f == {'ya'}:
        f |= last                                             # 'ومن الياء' after 'ومن ذوات الثلاثة'
    sec['flags'] = f
    yw = 'ي' if 'ya' in f else sec['weak']
    if kitab == 'سالم':
        return None, None, None, 2
    if kitab == 'مضاعف':
        return None, '=', None, 2
    if kitab == 'مثال':
        if 'mudaf' in f:
            return 'و', '=', None, 2
        if 'naqis' in f:
            return 'و', None, 'ي', 1
        return ('ي' if 'ya' in f and 'naqis' not in f else 'و'), None, None, 2
    if kitab == 'أجوف':
        return None, yw, None, 2
    if kitab == 'ناقص':
        if 'lafif' in f:
            return None, ('ي' if 'ya' in f or 'النوع الثاني' in title else 'و'), 'ي', 0
        return None, None, yw, 1
    if 'ayn' in f:
        if 'mithal' in f:
            return ('ي' if 'ya' in f else 'و'), 'ء', None, 2
        if 'naqis' in f:
            return None, 'ء', ('ي' if 'ya' in f else sec['weak']), 0
        if 'lafif' in f:
            return 'و', 'ء', 'ي', 0
        return None, 'ء', None, 2
    if 'ajz' in f:
        if 'mithal' in f:
            return 'و', None, 'ء', 1
        if 'ajwaf' in f:
            return None, ('ي' if 'ya' in f else sec['weak']), 'ء', 0
        return None, None, 'ء', 1
    if 'mudaf' in f:
        return 'ء', '=', None, 2
    if 'ajwaf' in f:
        return 'ء', yw, None, 2
    if 'naqis' in f:
        return 'ء', None, yw, 1
    return 'ء', None, None, 2


def pattern(sec, before):
    """Skeletons of the pattern: 'مَفْعول' -> ('م', '', 'و'), and how many radicals it has."""
    s = sec['label'] or ''
    if not s:
        m = re.search(rf'(?:باب|بابُ|بابَ|على|بابِ) ?\(?({W}*ف{W}*ع{W}*ل{W}*(?: ي{W}+)?)', ' '.join(sec['titles']))
        s = m.group(1) if m else ''
    s = strip(re.sub(r'\([^()]*\)', '', s)).translate(HAMZA)
    forms = []
    for w in re.sub(r'(?<=\S) (?=[هةي](?: |$))', '', s).split():
        w = re.sub('^ال(?=[ءاتمف])', '', w)
        if re.fullmatch('فعلعله?', w):
            forms.append(('', '', '', 'فعلعل', ''))
            continue
        if w == 'فعلوت':                                      # خَلَبوت, from خلب
            forms.append(('', '', '', 'فعلوت', ''))
            continue
        if re.fullmatch('ا?فع[وي]عا?ل', w):                  # احْدَوْدَبَ, قَطَوْطَى
            forms.append(('ا' if w[0] == 'ا' else '', '', 'وع', 3, ''))
            continue
        m = re.fullmatch(r'([^ف]*)ف([^ع]*)ع([^ل]*)ل(.*)', w)
        if m:
            forms.append((m.group(1).replace('ء', 'ا'), m.group(2), m.group(3), 3 + m.group(4).count('ل'), ''))
    return forms or before


# --- fitting a word to a root ---------------------------------------------------------

PRE = sorted(['', 'ا', 'م', 'ت', 'ي', 'ن', 'ان', 'من', 'ين', 'مت', 'يت', 'ات', 'است', 'مست', 'يست', 'تست', 'ء'], key=len)
INF1 = ['', 'ا', 'و', 'ي', 'ت', 'ن', 'ط', 'د', 'وا', 'يا', 'تا', 'ءا', 'اي']
INF2 = ['', 'ا', 'و', 'ي', 'ن', 'اء', 'اي', 'وي', 'يا', 'اا']
SUF = set('ه ت ا ن ي ك ه ان ات ون ين وا نا ها هم هن هما كم ني يه اء ا ته تها تهم تني تك تنا تا تما تم تن اه اها اهم اني ناه نها ونها انه انا ونه يون اوه اء اءه وه وها اوي اءي اوات تان هما وهم ك نه تي اي يات ايا تكم ى تموه وان ياء اهن ناها يا وهي و نهم اته'.split()) | {''}
CLITIC = re.compile(r'^(?:[وف]?(?:ال|لل|بال|كال)|[وفبلك])')


def cores(word):
    """The bare word, with its possible clitics taken off: (cost, letters, conjunction taken off)"""
    w = letters(word).translate(HAMZA)
    seen = {w: 0}
    m = re.match(r'^[وف](?=...)', w)
    if m:
        seen[w[1:]] = 0
    for x in list(seen):
        if x.startswith('ال') and len(x) > 4 or x.startswith('ال') and len(x) == 4:
            seen[x[2:]] = 0
            seen[x] += 1
        elif x.startswith('لل') and len(x) > 4:
            seen[x[2:]] = 0.3
        elif x[:1] in 'بلك' and len(x) > 3:
            seen.setdefault(x[3:] if x[1:3] == 'ال' else x[1:], 0.9)
    return seen


def radical(given, ch):
    """Can the letter ch stand for the radical wanted (None: any strong letter)?"""
    if given is None:
        return ch in STRONG
    if ch == given:
        return True
    if given == 'ء':
        return ch in 'اوي'
    if given in 'اوي':
        return ch in 'اويء'
    return False


def fit(word, form, letter, forms):
    """Best readings of a word: {root: score}."""
    c1, c2, c3, place = form
    want = [c1, None if c2 == '=' else c2, c3]
    want[place] = letter
    out = {}
    for w, extra in cores(word).items():
        for p in PRE:
            if not w.startswith(p) or len(w) - len(p) < 2:
                continue
            rest = w[len(p):]
            for a1, i in heads(rest, want[0], p):
                for x in INF1:
                    if not rest.startswith(x, i) or i + len(x) >= len(rest):
                        continue
                    j = i + len(x)
                    if c2 == '=':
                        if rest[j] != letter:
                            continue
                        cost2, k = 0, j + 1
                        y = next((y for y in ('ا', 'و', 'ي', 'اء', '') if rest.startswith(y + letter, k)), None)
                        if y is not None:
                            k, z = k + len(y) + 1, y
                        else:
                            z = ''
                        tail = rest[k:]
                        if tail in SUF:
                            add(out, a1 + letter + letter, extra, p, x, z, tail, forms, 0)
                        continue
                    for b1, j2, cb in mids(rest, j, want[1]):
                        cb += 1 if form[:3] == (None, None, None) and b1 == letter else 0       # doubled roots have their own book
                        for z in INF2 + ['و' + b1] * any('وع' in f[2] for f in forms) + ['وا'] * any('و' in f[2] for f in forms):
                            if not rest.startswith(z, j2):
                                continue
                            for d1, k, cd in ends(rest, j2 + len(z), want[2]):
                                tail = rest[k:]
                                if tail in SUF:
                                    add(out, a1 + b1 + d1, extra + cb + cd, p, x, z, tail, forms, 0)
    return out


def heads(rest, given, before):
    if given is None:
        return [(rest[0], 1)] if rest[0] in STRONG else []
    got = [(given, 1)] if radical(given, rest[0]) else []
    if given == 'و' and (before.endswith('ت') or rest[-1] == 'ه'):
        got += [('و', 0)]                                    # عِدة, اتَّعد
    return got


def mids(rest, j, given):
    if given is None:
        return [(rest[j], j + 1, 0)] if j < len(rest) and rest[j] in STRONG else []
    got = [(given, j + 1, 0 if rest[j] == given else 0.2)] if j < len(rest) and radical(given, rest[j]) else []
    if given in 'اوي':
        got.append((given, j, 0.7))
    return got


def ends(rest, k, given):
    if given is None:
        return []
    if given in 'اوي' or given == 'ء':
        got = [(given, k + 1, 0 if rest[k] == given else 0.15)] if k < len(rest) and radical(given, rest[k]) else []
        if given != 'ء':
            got.append((given, k, 0.5))
        return got
    return [(given, k + 1, 0)] if k < len(rest) and rest[k] == given else []


def add(out, root, extra, p, x, z, tail, forms, cost):
    best = 9
    for f in forms:
        if isinstance(f[3], str):
            continue
        pre, i1, i2 = f[:3]
        p = 'ا' if p == 'ء' else p
        c = 0.5 * (p != pre) + 0.4 * (x != i1) + 0.3 * (z != i2)
        if p != pre and p not in ('', 'م', 'ي', 'ت', 'ا') and not p.endswith(pre):
            c += 0.5
        best = min(best, c)
    if best == 9:
        best = 0.4 * bool(p) + 0.4 * bool(x) + 0.3 * bool(z)
    c = extra + best + 0.12 * len(tail) * (tail not in ('ه', 'ت', ''))
    if x in ('ط', 'د'):
        c += 0.6 if not (root[0] in 'صضط' and x == 'ط' or root[0] in 'زدذ' and x == 'د') else 0
    if 3 - c > out.get(root, 0):
        out[root] = 3 - c


def fit_long(word, n, letter, forms, first=None):
    """Four radicals and more; repeated ones are read as the book reads them (صَمَحْمَح is صمح)."""
    out = {}
    for w, extra in cores(word).items():
        for p in ('', 'ا', 'م', 'ت', 'مت', 'ي', 'يت'):
            if not w.startswith(p):
                continue
            for cut in range(len(w), max(len(w) - 4, len(p) + 2), -1):
                if w[cut:] not in SUF or w[cut - 1] != letter:
                    continue
                core = w[len(p):cut]
                if not core or not radical(first, core[0]):
                    continue
                r = core[0] + ''.join(c for c in core[1:-1] if c not in 'اوي') + core[-1]
                if isinstance(n, str):
                    r = core
                    if n.endswith('فعلعل') and len(r) == 5 and r[1:3] == r[3:5]:
                        r = r[:3]
                    elif n == 'فعلوت' and len(r) == 5 and r.endswith('وت'):
                        r = r[:3]
                    else:
                        continue
                    m = 3
                else:
                    m = n
                    if len(r) == n + 1 and r[2] == 'ن':
                        r = r[:2] + r[3:]
                    if len(r) == n - 1 and len(core) == n and n == 4:
                        r = core                             # a و or ي counted as a radical (جَدْوَل)
                    if len(core.replace('ا', '')) == n:
                        r = core.replace('ا', '')            # وَسْواس, جِرْيال
                if len(r) != m:
                    continue
                if n != 'فعلعل' and m > 3 and r[-1] == r[-2]:
                    r = r[:-1]                               # المكرر: زُحْلول
                c = extra + 0.3 * (p != forms[0][0]) + 0.12 * (len(w) - cut) * (w[cut:] not in ('ه', 'ت'))
                if 3 - c > out.get(r, 0):
                    out[r] = 3 - c
    return out


# --- cutting a group into entries -----------------------------------------------------

LEADS = set('يقال ويقال هو وهو هي وهي هذا وهذا هذه وهذه منه ومنه قولهم وقولهم يقولون ويقولون تقول وتقول رجل ورجل وامراه امراه ناقه وناقه بعير وبعير '
            'جمل وجمل ماء وماء شيء وشيء ارض وارض فرس وفرس قوم وقوم وبنو بنو وابو ابو ابن وابن ام وام ذو وذو انه وانه له وله في وفي قد وقد '
            'كان وكان جاء وجاء ما وما لا ولا يوم ويوم وتقول القوم وانت هما وهما هم وهم '
            'ءمراه وءمراه ءرض وءرض وءبو ءبو ءبن وءبن ءم وءم ءنه وءنه ءن وءن ءنت'.split())
STOP = set('ءي ءنشد وءنشد وءراد ءراد تعالي قال وقال قوله وقوله اي يعني يريد واراد اراد قالت وقالت انشد وانشد فقال يقول تعالي عز وجل الله قوله'.split())
START = re.compile(rf'(?<=[.؟!؛\]"”»،:{BR}])[ {BR}\u200c\]).،:؛"”»]*(?=[^ {BR}\u200c\]).،:؛"”»])|(?<= )(?=\[?و{W}{{2,}})')
WORD = re.compile(rf'{W}+')


def verses(text, pages=()):
    """Spans of quoted verse: a line with '...', and the line right after an empty line, up to the page end or the next group."""
    out = []
    parts = [(m.start(), m.end()) for m in re.finditer(f'[^{BR}]+', text)]
    empty = False
    for a, b in parts:
        s = text[a:b]
        if not s.strip():
            empty = True
            continue
        if not re.match(r'\s*\[?\(', s) and (empty or ' ... ' in s):
            g = GROUP.search(text, a, b)
            ends_at = [p for p in pages if a + 5 < p < b] + ([g.start()] if g else []) + [b]
            out.append((a, min(ends_at)))
        empty = False
    return out


def clauses(text, a, b, poems):
    """(start, how sure the cut is, words) for each place where a new word may be introduced."""
    seen = set()
    for p in [a] + [m.end() for m in START.finditer(text, a, b)]:
        if p in seen or p >= b or any(x <= p < y for x, y in poems):
            continue
        seen.add(p)
        prev = re.sub(r'[\])"”»]+(?=[.،])|(?<=[.؟!،:])[ \])"”»]+$', '', text[max(a, p - 9):p].rstrip(f' {BR}\u200c'))[-1:]
        broke = BR in text[max(a, p - 4):p]
        first = letters((WORD.match(text, p + (text[p] in '[("')) or WORD.match('ا')).group())
        joined = first.startswith('و')
        sure = 0 if not prev or prev in '.؟!]؛' or broke else -0.6 if joined and prev in '،:"”»' else -1.2
        if prev and prev in '،:"' and not joined:
            sure = -2
        ws = []
        for w in WORD.finditer(text, p, min(b, p + 90)):
            gap = text[ws[-1][1]:w.start()] if ws else ''
            if ws and re.search(rf'[.؟!؛{BR}]', gap) or len(ws) > 7:
                break
            ws.append((w.start(), w.end(), text[w.end():w.end() + 14]))
            if letters(w.group()) in ('اي', 'أي') or letters(w.group()).translate(HAMZA) in STOP:
                ws.pop()
                break
        if ws:
            yield p, sure, ws


def key(root, place):
    return tuple(RANK.get('ء' if c == 'ا' else c, 0) for i, c in enumerate(root) if i != place or len(root) != 3)


def read_group(text, a, b, form, letter, forms, poems):
    """[(start, word span, root)] : the best chain of words that fit and stand in order. Also its score."""
    long = [f for f in forms if isinstance(f[3], str) or f[3] > 3]
    short = [f for f in forms if not isinstance(f[3], str) and f[3] == 3]
    items = []
    for p, sure, ws in clauses(text, a, b, poems):
        got = {}
        far = 0
        for x, y, after in ws:
            w = text[x:y]
            plain = letters(w).translate(HAMZA)
            colon = re.match(r'\s*:', after) is not None
            s0 = sure - 0.35 * far + (0.6 if colon else 0.4 if re.match(r'[\])]*[،,]? ?(?:أَ?يْ?:?|إذا)', after) else 0) \
                + (0.3 if far == 0 else 0)
            fits = {}
            if short or not long:
                fits.update(fit(w, form, letter, short or forms))
            for f in long:
                for r, s in fit_long(w, f[3], letter, [f], form[0]).items():
                    fits[r] = max(fits.get(r, 0), s)
            for r, s in fits.items():
                s += s0
                if plain in LEADS:
                    s -= 2
                if s > 0.9 and s > got.get(r, (0,))[0]:
                    got[r] = (s, x, y)
            if plain not in LEADS:
                far += 1
            if colon and plain not in LEADS and 'قال' not in plain:
                break
        if got:
            items.append((p, got))
    place = form[3]
    states = [(0.0, None, None, None)]                         # score, root, link, item
    for p, got in items:
        new = []
        for r, (s, x, y) in got.items():
            k = key(r, place)
            best = None
            for st in states:
                if st[1] is None:
                    step = 0
                elif st[1] == r:
                    step = -0.1
                else:
                    q = key(st[1], place)
                    step = 0 if k > q else -1.6 if k[0] == q[0] else -3.2
                t = st[0] + s + step - 0.9
                if best is None or t > best[0]:
                    best = (t, r, st, (p, x, y))
            new.append(best)
        states += new
        states.sort(key=lambda t: -t[0])
        seen, keep = set(), []
        for t in states:
            if t[1] not in seen:
                seen.add(t[1])
                keep.append(t)
        states = keep[:60]
    top = states[0]
    chain, st = [], top
    while st and st[3]:
        chain.append((*st[3], st[1]))
        st = st[2]
    chain.reverse()
    out = []
    for c in chain:
        if not out or out[-1][3] != c[3]:
            out.append(c)
    return top[0], out


TABLE = json.loads((Path(__file__).parent / 'weak_roots.json').read_text(encoding='utf-8'))


def settle(root, form, word, text):
    """Finish a root: doubled ones, and و or ي where the chapter does not tell them apart."""
    if len(root) == 4 and root[:2] == root[2:]:
        return root[:2] + root[1]                             # المكرر: the book counts جَبْجَبَ as جبب with one ب turned into ج
    if len(root) != 3:
        return root
    at = next((i for i, c in enumerate(form[:3]) if c and c in 'اوي' and i != form[3] and i > 0 and not (i == 2 and form[1] == 'و')), None)
    if at is None:
        return root
    said = re.search(r'(?:هو|هي|هذا|وهو|وهي)،? من (?:بنات )?(الياء|الواو)', strip(text))
    if said:
        return root[:at] + said.group(1)[2] + root[at + 1:]
    if 'ا' not in root:
        return root
    known = [c for c in 'وي' if TABLE.get(root.replace('ا', c))]
    if not known:
        known = [c for c in 'وي' if c in letters(word).translate(HAMZA)[1:]]
        return root.replace('ا', known[0]) if len(known) == 1 else None
    return root                                               # roots.canonical chooses, and keeps the other as root_alt


def clean(title):
    s = NUMBER.sub(r'\1', re.sub(r'\s+', ' ', title)).strip(' .')
    return re.sub(rf'(?<={W}) (?=[ةهي]{DI and "["}{DI}]*(?: |$|\())', '', s).strip()


def bare_word(w, root):
    """The word without the conjunction before it."""
    w = w.lstrip('\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652ـ')
    m = re.match(rf'[وف][{DI}]*(?=(?:ال|{W}{{3}}))', w)
    rest = letters(w[m.end():]).translate(HAMZA) if m else ''
    if m and (root[0] not in 'وف' or root[0] in rest[:max(rest.find(root[1]), 0)] or rest.startswith('ال') and root[0] != 'ف'):
        return w[m.end():]
    return w


GREATER = re.compile(r'[\[(]*(هذه? أبواب|وهذه أبواب|هذ أبواب|أبواب|كتاب|بسم الله|اِ?نقض|انقض|القسم|هذا كتاب)')
# the author closes many chapters with a remark on the whole pattern, not on the last word
REMARK = re.compile(r'(?:و?الأمر? (?:من هذا|منه)|و?هذا ?الباب|هذا أحد الأبواب|و?المصدر من هذا الباب|ومصدر هذا الباب|و?إذا أمرت من|والمصادر من هذا|وإذا ثنيت فعلاء|'
                    r'وبناء (?:مصادر )?هذا|وهذا مذهب يفرد|أصل (?:هذا الباب|الياء في|هذه الأحرف)|وأصل الألف في|صارت (?:الياء|الواو|ذوات)|ذوات الثلاثة معتلة|'
                    r'علة ذوات|إنما (?:ظهرت الواو|أدخلت الهاء)|وكان الأصل في هذا|وكل باب من|اختلطت ذوات|وهذا النوع|وهذا المثال من|وبعض هذا الباب|'
                    r'وإنما لم يدغم|وهذه الأسماء التي|والموضع من هذا|انقض|وكمل الكتاب)')
REMARK_INSIDE = re.compile('(?:لئلا يجمع بين ساكنين|وهذا الباب|الأمر من هذا الباب|و?إذا أمرت من هذا الباب)')


def remarks(text, a, b):
    """Where a remark on the chapter begins (one per run), and where 'انقضت أبواب ...' does."""
    note = False
    for m in re.compile(rf'(?:{BR}|(?<=[.\]]) )[ {BR}\[]*').finditer(text, a, b):
        s = strip(text[m.end():m.end() + 60]).replace('اِ', 'ا')
        hit = (REMARK if BR in m.group() else REMARK_INSIDE).match(s)
        done = re.match('انقض|وكمل', s)
        if hit and (done or not note):
            note = True
            yield m.end() if not text[m.start():m.end()].endswith('[') else m.end() - 1


ALIKE = ('جحخ', 'دذ', 'رز', 'سش', 'صض', 'طظ', 'عغ', 'فق', 'بتثن')


def diwan(book, debug=None):
    kitab, name, forms = 'سالم', 'كتاب السالم', []
    secs = sections(book)
    for i, sec in enumerate(secs):
        plain = [strip(t) for t in sec['titles']]
        nxt = secs[i + 1] if i + 1 < len(secs) else None
        after = flags(((nxt['label'] or '') + ' '.join(nxt['titles'])) if nxt else '')
        same = nxt and letters(re.sub(r'\(.*', '', nxt['label'] or '')) == letters(re.sub(r'\(.*', '', sec['label'] or ''))
        t = strip(' '.join(sec['titles']))
        voc = ' '.join([sec['label'] or ''] + sec['titles'])
        sec['weak'] = 'و' if 'الواو' in t or 'ya' in after and same and 'لفيف' not in (nxt['label'] or '') or re.search('يَ?فْ?عُل', voc) \
            else 'ي' if re.search('يَ?فْ?عِل', voc) else 'ا'
        for t in plain:
            for k, v in KITAB:
                if k in t:
                    kitab, name = v, k
        forms = pattern(sec, forms)
        yield from cut(book, sec, kitab, name, forms, secs[i - 1].get('flags', set()) if i else set(), debug)


def tails(text, body, chain):
    """Give a definition cut off from its word back to it: 'الخَشِنُ:' | 'الأخْشَنُ، والدَّحِنُ: الخَبُّ'."""
    out = []
    for p, x, y, root in chain:
        before = strip(text[out[-1][0] if out else body:p]).strip(f' {BR}\u200c([')
        between = text[p:x]
        if out and before[-1:] in ':،' and not re.match(r'[\[( ]*(?:و|يقال|هو |هي |قال)', strip(between or text[x:y])):
            if re.search(W, between) and re.match('و', text[x:y]) and root[0] != 'و' and (before[-1] == ':' or between.rstrip()[-1:] in '،.:؛'):
                p = x
            elif before[-1] == ':' and not re.search(W, between) and (len(before.split()) < 3 or before.endswith('أي:')):
                continue
        out.append((p, x, y, root))
    return out


def cut(book, sec, kitab, name, forms, last, debug):
    text = book.text
    a, b = sec['text']
    titles = []
    for t in map(clean, sec['titles']):                       # 'بفتح الفاء وتسكين العين' continues the line above it
        if titles and re.match(r'[\[(]*(بفتح|بضم|بكسر|وهو مم|المد|مما فتح)', strip(t)):
            titles[-1] += ' ' + t
        else:
            titles.append(t)
    label = clean(sec['label']) if sec['label'] else ''
    own = next((t for t in reversed(titles) if not GREATER.match(strip(t))), titles[-1] if titles else '')
    chapter = own if re.match('القول|قول|هذا كتاب', strip(own)) else f"{name}: {label + '، ' if label and own else label}{own}"
    chapter = re.sub(r'\s+', ' ', chapter).strip()
    for t in titles:
        if t != own:
            e = entry(sec['start'], sec['start'], t, None, chapter)
            e['section'], e['title'] = True, True
            yield e
    groups = [(g.start(), g.end(), re.sub('[^ء-ي]', '', g.group(2)).translate(HAMZA)[:1]) for g in GROUP.finditer(text, a, b)]
    first = groups[0][0] if groups else b
    intro = clean(text[a:first].replace(BR, ' ')).strip(' :[]')
    if groups and intro and len(intro) < 90 and not re.search('[:.]', intro):
        chapter, intro = f'{chapter} {intro}', ''               # the title runs on: 'باب فُعْل' / 'بضم الفاء وتسكين العين'
    yield entry(sec['start'], sec['start'], None, None, chapter)
    if not text[a:b].strip():
        return
    if not groups and re.match('ومن|ومما|مفاعلة', strip(own)):
        groups, intro = [(a, a, '')], ''                        # one word under its own title, with no letter
    if intro:
        e = entry(a, a, own or label or chapter, None, chapter)
        e['section'] = True
        yield e
    poems = verses(text[a:b], [p - a for p in book.starts[bisect.bisect(book.starts, a):bisect.bisect(book.starts, b)]])
    poems = [(x + a, y + a) for x, y in poems]
    form = shape(kitab, sec, last)
    for (g, body, letter), nx in zip(groups, groups[1:] + [None]):
        end = nx[0] if nx else b
        for at in sorted(set(remarks(text, body, end)), reverse=True):
            e = entry(at, at, ' '.join(text[at:end].split()[:4]), None, chapter)
            e['section'] = True
            yield e
            end = at
        score, chain = read_group(text, body, end, form, letter, forms, poems) if letter else (0, [])
        if not chain or re.search(rf'{W}', text[body:chain[0][0]]):       # '(ع) الطَّغْيَة': the letter may be a misprint
            for other in sorted(STRONG - {letter}):
                s2, c2 = read_group(text, body, end, form, other, forms, poems)
                near = any(letter in c and other in c for c in ALIKE)
                if s2 > (2 if near else 3) * score + (1 if near else 1.4) and not re.search(rf'{W}', text[body:c2[0][0]]):
                    score, chain = s2, c2
        chain = tails(text, body, chain)
        if debug is not None:
            debug.append((book.loc(g), chapter, form, letter, forms, score, chain, text[g:end], g, body, end))
        if not re.search(W, text[body:end]):
            continue
        lead = chain[0][0] if chain else end
        if not chain or re.search(rf'{W}', text[body:lead]):
            ws = [w.group() for w in WORD.finditer(text, body, lead)]
            word = next((w for w in ws if letters(w).translate(HAMZA) not in LEADS), ws[0] if ws else chapter)
            yield entry(g, body, word, None, chapter)
        for n, (p, x, y, root) in enumerate(chain):
            at = g if n == 0 and lead == p and not re.search(rf'{W}', text[body:lead]) else p
            e = entry(at, body if at == g else p, bare_word(text[x:y], root), root, chapter)
            stop = chain[n + 1][0] if n + 1 < len(chain) else end
            e['root'] = settle(root, form, text[x:y], text[p:stop])
            e['inferred'] = True if e['root'] else None
            yield e
