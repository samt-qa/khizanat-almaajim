"""Find the statements of غريب الحديث لابن الجوزي, the word each one explains and its root (result in ibnjawzi_cuts.json).

A line is a statement. Its root is chosen among the roots of the chapter's two letters: one of its words must be a form
of it, the parallel dictionaries should have the same hadith or gloss under it, and the third letters should not go back.
A line that only goes on (a scholar's gloss, 'ومنه ...') stays with the statement before it.
"""
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

import parsers
from arabic import HAMZA, RANK, WEAK, letters, root_key, same_letter, strip
from build import PAGES, RESTORED, mend
from parser_ibnjawzi import CUTS, NL, chapters, clean
from roots import stems

DATA = Path(__file__).resolve().parent.parent / 'data'
PARALLEL = ('nihaya', 'gharibayn', 'faiq', 'mughith', 'bihar')
SCHOLAR = (r'(?:ابن (?:الأعرابي|قتيبة|الأنباري|السكيت|فارس|دريد|شميل|جرير)|أبو (?:عبيدة?|عمرو|زيد|سليمان|حاتم|الهيثم|سعيد الضرير|منصور|موسى|إسحاق|العباس)|'
           r'الأصمعي|الليث|شمر|الأزهري|القتيبي|الخطابي|الفراء|الكسائي|ثعلب|المبرد|الزجاج|النضر|الخليل|الحربي|إبراهيم الحربي|الهروي|الأموي|اليزيدي|أحمد بن يحيى|غيره|آخرون|قوم|بعضهم|اللغويون|الشافعي)')
GOES_ON = re.compile(rf'\W*(?:و?قال {SCHOLAR}(?= |$)|قال و?(?:يقال|قال|قيل|روي) |و?(?:يقال|قيل|يروى|روي|المعنى|معناه|المراد|أراد|أصله|أصل|الأصل|كذلك|مثله|منه|من هذا|من ذلك|أحدهما|الثاني|الثالث|الرابع)(?= |$)|'
                     r'وفي (?:لفظ|رواية|حديث آخر|معناه)|و?رواه|قاله|سبب قول|و?(?:يعني|أي|هذا|هو|هي|هما|هم|بعضهم|حكى|أنشد|أنشدوا|أحدها|كل|قد|واحدها|واحدتها|جمعها|ذكره|الأول|الخامس|أرادت|يريد|تقول|يقول|فيه|قوله تعالى)(?= |$)|فهو |فأما |فإن |فكأن|و?ال(?!لهم|له|إيمان|مؤمن|مسلمون)|\()')
OPENS = re.compile(r'\W*(?:و?في (?:ال)?(?:حديث|صفة|صفته|ذكر|خطبة|قصة)|و?قوله|و?قال|و?قالت|و?نهى|و?سئل|و?كتب|و?كان|و?ذكر|ومنه|اللهم)(?= |$)')
INSIDE = re.compile(rf'(?:(و?في (?:ال)?حديث|و?في صفة|و?قوله|و?نهى)|و?(?:قال|قالت|كان|سئل|كتب)) (?!{SCHOLAR}|تعالى)')
NOT_BEFORE = re.compile(r'(?:^| )(?:ومنه|و?قال|و?مثل|و?كذلك|ومن هذا|و|جاء|و?مثله|معنى|من|في|إن|أن|إنه|أنه|ما|لو|إذا|حين|لما|فلما|كما|و?قد|و?لو|يوم|الذي|من|حتى|ثم|لا|هذا|و?يقال|أي|هو|وهو) $')
GLOSS = set('اي يعني وهو وهي يريد يقال هو هي وهم يراد والمعني واراد معناه المعني'.split())
BEFORE = ('', 'و', 'ف', 'ب', 'ل', 'ك', 'س', 'ال', 'وال', 'فال', 'بال', 'كال', 'لل', 'ولل', 'فل', 'وب', 'ول', 'ولي', 'وسي', 'ء')
AFTER = ('', 'ه', 'ها', 'هم', 'كم', 'هن', 'نا', 'ني', 'ك', 'تم', 'وا', 'وه', 'وها', 'ت', 'ته', 'تها', 'تهم', 'هما', 'ن', 'تني', 'نه', 'نها', 'نهم', 'كما', 'تا', 'وني', 'كن', 'يه', 'تما', 'نك', 'تك', 'تت', 'يا', 'تن', 'يها', 'يهم')
COMMON = set('قال قالت كان الله رسول النبي الحديث حديث علي عن من في الي ان ما لا ابو ابي ابن عبد اذا'.split())


def norm(w):
    return letters(w).translate(HAMZA)


def load():
    """root -> words of its articles in each parallel dictionary; word -> weight."""
    known, texts = Counter(), defaultdict(lambda: defaultdict(set))
    for r, books in json.loads((DATA / 'roots.json').read_text(encoding='utf-8')).items():
        k = root_key(r)
        if 3 <= len(k) <= 6 and (len(books) >= 2 or 'nihaya' in books):
            known[k] = len(books)
    df, n = Counter(), 0
    for b in PARALLEL:
        for f in sorted((DATA / b).glob('[0-9]*.json')):
            for e in json.loads(f.read_text(encoding='utf-8')):
                if e['root']:
                    ws = [norm(w) for w in e['text'].split()]
                    grams = set(ws) | {a + ' ' + b for a, b in zip(ws, ws[1:])}
                    texts[root_key(e['root'])][b] |= grams
                    for w in grams:
                        df[w] += 1
                    n += 1
    return known, texts, {w: math.log(n / c) for w, c in df.items() if c < n / 25}


KNOWN, TEXTS, WEIGHT = load()
MEMO = {}


def forms(word):
    """root -> cost, for every known root the word may come from."""
    if word not in MEMO:
        spelling = word
        word = word.replace('اء', 'اي') if re.search('اء.', word) else word                      # ترائك
        best = {}
        for p in BEFORE:
            for x in AFTER:
                if word.startswith(p) and word.endswith(x) and len(word) - len(p) - len(x) >= 2:
                    core = word[len(p):len(word) - len(x)]
                    for c, r in stems(core):
                        r = root_key(r)
                        c += (0.3 if p else 0) + (0.3 if x else 0) - 0.9 * (len(r) - 3)
                        if r in KNOWN and c < best.get(r, 9):
                            best[r] = c
        asked = re.sub('^([وف]?)[يتنء](?=(?:ست|ت)..)', r'\1ا', word)          # يستبضع -> استبضع, يتكفء -> اتكفء
        eighth = re.match('[وف]?(?:ال)?[ايتنمء]*?ت(..)(?:$|[اهونيت])', word)                        # اتصل, متهم
        for other in {asked, re.sub('^([وف]?)ء', r'\1ا', word), re.sub('^([وف]?(?:ال)?)[يتنء]ن(?=...)', r'\1ان', word),
                      re.sub('^([وف]?(?:ال)?)[يتناء]?تم(?=...)', r'\1م', word), 'و' + eighth.group(1) if eighth else word,
                      re.sub('^((?:و|ف|ال|وال)?[ايتنمء])(.)[تطد](.)$', r'\1\2\3\3', word)} - {word}:          # ارتج
            MEMO.setdefault(spelling, best)
            for r, c in forms(other).items():
                best[r] = min(c + 0.3, best.get(r, 9))
        MEMO[spelling] = best
        return best
    return MEMO[word]


def fits(root, two):
    """0 when the root has the chapter's letters, more when only weak letters differ, None when it is of another chapter."""
    k = root.replace('ا', 'ء', 1) if root[0] == 'ا' else root
    if k[:2] == two:
        return 0
    if same_letter(k[0], two[0]) and same_letter(k[1], two[1:] or k[1]):
        return 0.8
    return None


def candidates(unit, two):
    """root -> (score, head)"""
    words = unit['words']
    keys = [norm(w) for w in words]
    seen = defaultdict(list)
    for i, w in enumerate(keys):
        if w in COMMON or w in GLOSS or len(w) < 2:
            continue
        for r, c in forms(w).items():
            if c <= 5:
                seen[r].append((c, i))
    grams = set(keys) | {a + ' ' + b for a, b in zip(keys, keys[1:])}
    total = sum(WEIGHT.get(g, 0) for g in grams) or 1
    out = {}
    for r, hits in seen.items():
        off = fits(r, two)
        best, scored = None, []
        for c, i in hits:
            nxt = keys[i + 1] if i + 1 < len(keys) else ''
            s = 1.7 - 0.5 * c + (0.8 if nxt in GLOSS else 0) - 0.01 * min(i, 40)
            s += 0.35 * min(3, sum(keys[i] in t for t in TEXTS.get(r, {}).values()))       # the word stands in the parallel articles
            scored.append((s, i))
        best = max(scored, key=lambda x: (x[0], -x[1]))
        best = best[0], min(i for s, i in scored if s >= best[0] - 1.2)       # the word stands in the hadith before its gloss
        again = 0.7 if len({i for _, i in hits}) > 1 else 0
        same = max((sum(WEIGHT.get(g, 0) for g in grams & t) / total for t in TEXTS.get(r, {}).values()), default=0)
        score = best[0] + again + 5 * same + 0.03 * min(KNOWN[r], 20)
        if off is None:
            # another chapter: only on strong evidence, and only under a first letter that agrees
            word = keys[best[1]]
            word = word[2:] if word.startswith('ال') else word
            if same < 0.45 or not (two[0] == 'ء' and word[:1] in 'اء' and word[1:2] == two[1:2] or r[0] == two[0]):
                continue
            score -= 2.5
        else:
            score -= off
        if r[2] in 'وي' and 'nihaya' not in TEXTS.get(r, {}) and 'nihaya' in TEXTS.get(r[:2] + ('و' if r[2] == 'ي' else 'ي'), {}):
            score -= 1                                    # صفو, not صفي
        if len(r) == 3 and r[1] == r[2] and re.search(f'{r[1]}[وي](?!{r[1]})', keys[best[1]]):
            score -= 0.8                                  # قافيه is not from قفف
        if score > 0.7:
            out[r] = (score, best[1])
    return out


def units(text, a, b, starts):
    """Lines of a chapter, and the pieces of a line that may be statements of their own."""
    cuts = {a: 'line'}
    for m in re.finditer(NL, text[a:b]):
        cuts[a + m.end()] = 'line'
    for s in starts:
        if a < s < b:
            head = strip(text[s:s + 60])
            if OPENS.match(head) and s not in cuts:
                cuts[s] = 'line'
    for m in re.finditer(r'(?<= )[وفقنسك]', text[a:b]):
        s = a + m.start()
        opener = INSIDE.match(strip(text[s:s + 60]))
        if opener and letters(text[max(x for x in cuts if x <= s):s]) and not NOT_BEFORE.search(strip(text[max(a, s - 14):s])):
            cuts.setdefault(s, 'inside' if opener.group(1) else 'weak')
    at = sorted(cuts)
    out = []
    for s, e in zip(at, at[1:] + [b]):
        body = text[s:e]
        if not letters(body):
            continue
        s += len(body) - len(body.lstrip(' ' + NL))
        kind = cuts.get(s) or cuts[max(x for x in at if x <= s)]
        if kind == 'line' and GOES_ON.match(strip(text[s:e])):
            kind = 'on'
        words = [w for w in re.findall(r'[ء-ي\u064b-\u0652\u0670]+', text[s:e]) if letters(w)]
        out.append({'at': s, 'kind': kind, 'words': words})
    return out


def rank(root):
    c = root[2]
    return RANK['ي'] - 0.5 if c in 'اوي' else RANK.get(c, 0)


def choose(us, two):
    """The best row of roots for a chapter (None is allowed anywhere)."""
    table = []
    for u in us:
        c = candidates(u, two) if two else {}
        top = sorted(c.items(), key=lambda x: -x[1][0])[:12]
        table.append([(None, 0.6, None)] + [(r, s, i) for r, (s, i) in top])
    paths = {None: (0, [])}                         # last root -> (score, choices)
    for u, row in zip(us, table):
        new = {}
        for r, s, i in row:
            for last, (t, way) in paths.items():
                v = t + s
                if r and last and fits(r, two) is not None and fits(last, two) is not None:
                    v += 0.9 if r == last else -1.6 if rank(r) < rank(last) else 0
                if r and u['kind'] != 'line' and r != last:
                    v -= 2.2 if u['kind'] == 'weak' else 1.2
                keep = r or last
                if keep not in new or v > new[keep][0]:
                    new[keep] = (v, way + [(r, i)])
        paths = new
    return max(paths.values(), key=lambda x: x[0])[1]


def guess(u):
    """No root: the word before the gloss, else the opening words."""
    keys = [norm(w) for w in u['words']]
    for i, w in enumerate(keys[1:25], 1):
        if (w in GLOSS or w == 'قال' and i > 2) and keys[i - 1] not in COMMON:
            return u['words'][i - 1]
    return ' '.join(u['words'][:4])


def main():
    pages = []
    with open(PAGES / '2911.jsonl', encoding='utf-8') as f:
        for p in map(json.loads, f):
            if 'meta' not in p:
                pages.append((p['vol'], p['page'], p['text'], p['notes']))
    book = parsers.Book(mend(pages, RESTORED['ibnjawzi']))
    clean(book)
    found = []
    for _, a, b, _title, two in chapters(book):
        us = units(book.text, a, b, book.starts)
        last, first = None, True
        for u, (r, i) in zip(us, choose(us, two)):
            goes_on = u['kind'] != 'line'
            if not first and goes_on and (r is None or r == last):
                continue
            head = u['words'][i] if r else guess(u)
            if r and letters(head)[0] in 'وف' and r[0] != letters(head)[0]:
                head = re.sub('^.[\u064b-\u0652]*', '', head)
            opens = OPENS.match(strip(book.text[u['at']:u['at'] + 40]))
            if not first and last is None and not found[-1][2] and (goes_on or not opens and not found[-1][3]):
                found[-1][1:3] = (head, r) if r else found[-1][1:3]       # the hadith on one line, its gloss on the next
                last = r
                continue
            found.append([u['at'], head, r, any(norm(w) in GLOSS for w in u['words'])])
            last, first = r, False
    CUTS.write_text('{"length": %d, "entries": [\n%s\n]}\n' % (len(book.text), ',\n'.join(json.dumps(x[:3], ensure_ascii=False) for x in found)), encoding='utf-8')
    print(len(found), 'entries,', sum(1 for x in found if x[2]), 'with root')


if __name__ == '__main__':
    main()
