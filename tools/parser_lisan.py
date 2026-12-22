"""لسان العرب.

The whole book is one order: last letter, first letter, then the letters between. The marks of the source are few and some
titles are lost, so every word followed by a colon is weighed (does the article spell it, do other dictionaries know it), and
the heaviest chain that keeps the order of the book gives the heads.
"""
import json
import re
from bisect import bisect_left

from arabic import HAMZA, LETTER_NAMES, RANK, letters, root_key, spelled, strip
from parsers import AR, DI, NOT_ROOT, entry
from roots import DATA_ROOTS

NAMES = {'ء': 'الهمزة', 'ز': 'الزاي', 'ي': 'الياء', **{v: k for k, v in reversed(LETTER_NAMES.items()) if v not in 'ءزي'}}
HEAD = re.compile(rf'(?<![{AR}{DI}ـ])([{AR}][{AR}{DI}]{{1,13}}) ?: ?')
TITLE = re.compile(r'(?:^|(?<=[ \u200c]))\[?(?:فصل|حرف|باب|كتاب|فرف) ?ال[ء-ي]{2,6}(?: (?:المهملة|المعجمة|المثناة|المثلثة|الموحدة|المشالة|فوقها|تحتها|من|التحتية|الفوقية|فوق|تحت))*[ :\]؛.]*$')
STOP = set('.؟!»…)]:؛*"”}/\u2028\u200c')
SOFT = set('من عن ما لا ان او اي اذا هو هي هم له به لم لن قد كان ابن بن ابي ابو اخر آخر غير بعد قبل كل بعض ثم منها فيه فيها عنه عليه اليه هذا هذه ذلك تلك الذي التي وفي'.split())
# heads whose article neither spells them nor is known elsewhere, checked by eye
RARE = set('جلظأ جلنب جلحد جلند جعه ومع حوكل زيغم سعفق أصبهبذ شأنيز أنقلس أنكلس وقز سرفج ظور أصطبل أصطفل أسمعل أبريسم كهكه نرد أخاذ كنفش جعفلن ونب'.split())
# (head, first letters of its article): checked against a second digital copy of the book, which is divided into articles
SURE = {('جزع', 'قالالله'), ('قنفش', 'القنفشة'), ('كنفش', 'الكنفشة'), ('نرد', 'الأزهري'), ('ولول', 'الولوال'), ('جعثل', 'فيحديثابنعباس'),
        ('جلفق', 'أتانجلنفق'), ('جلنبلق', 'الصحاح'), ('جلقع', 'قالابنسيده'), ('حوكل', 'الرباعي'), ('خهفع', 'حكىالأزهري'), ('دوط', 'الفراءطاد'),
        ('زيغم', 'التهذيب'), ('سعفق', 'قالالأزهري'), ('شرمح', 'الشرمح'), ('شئنيز', 'الشئنيز'), ('ظور', 'التهذيب'), ('ومك', 'ابنالأعرابي'),
        ('كشخن', 'قالفيالكشمخ')}
FALSE = {('وجد', 'حظ'), ('قيل', 'جدهعظمته'), ('بري', 'وصوابإنشاده'), ('جدد', 'مثلسرير'), ('والتليد', 'التيولدت'), ('جسر', 'جسيمجسور'),
         ('وجل', 'تبرجالجاهلية'), ('فعم', 'سقاءمفعم'), ('جلي', 'واضح'), ('صفي', 'كثيرةالحمل'), ('شحشح', 'كثيرالصوت')}
ALIF = ('ا', 'إذا', 'إلى', 'ألا', 'إلا', 'أنى', 'أيا', 'با', 'تا', 'حا', 'خا', 'ذا', 'ظا', 'فا', 'كذا', 'كلا', 'لا', 'لو', 'ما', 'متى', 'ها', 'هلا', 'هنا', 'هيا', 'وا', 'يا')


def order(root):
    k = root_key(root)
    rank = [RANK.get('ء' if c == 'ا' else c, 0) for c in k]
    return (RANK['ي'] if k[-1] in 'ايو' else rank[-1], rank[0], *rank[1:-1])


def attested():
    try:
        index = json.loads(DATA_ROOTS.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {}
    good = {'sihah', 'taj', 'qamus', 'muhkam', 'maqayis', 'jamhara', 'takmila', 'ayn', 'mujmal', 'mukhtar', 'nihaya', 'asas'}
    out = {}
    for r, d in index.items():
        k = root_key(r)
        out[k] = max(out.get(k, 0), len(good & d.keys()))
    return out


def weigh(text, lo, hi):
    """(start, end, head, root, order, weight) of each possible head."""
    known = attested()
    for m in HEAD.finditer(text, lo, hi):
        word = m.group(1)
        k = letters(word)
        if not 2 <= len(k) <= 7 or k.startswith('ال') and len(k) > 4:
            continue
        before = text[max(lo, m.start() - 60):m.start()].rstrip(' ')
        titled = TITLE.search(strip(before))
        after = text[m.end():m.end() + 260].split()
        opening = letters(text[m.end():m.end() + 60])
        if any(k == h and opening.startswith(o) for h, o in FALSE):
            continue
        sure = any(k == h and opening.startswith(o) for h, o in SURE)
        plain = word == k or bool(titled)                      # the first head under a title is often vowelled
        lead = 1.2 if titled or before[-1:] in STOP or not before else -0.4
        options = ['ضيج' if k == 'ضاج' else k[0] + 'أ' + k[2] if len(k) == 3 and k[1] == 'ا' else k]      # 'باج' stands for بأج: hollow roots are printed with their letter
        if k[-1] in 'اويى' and len(k) > 2:
            options.append(options[0][:-1] + 'أ')                       # 'فتا: ما فَتِئْت' stands in the chapter of hamza
        for r in options:
            key = root_key(r)
            if len(key) < 3:
                continue
            near, far = spelled(r, ' '.join(after[:4])), spelled(r, ' '.join(after[:22]))
            n = max(known.get(key, 0), *(known.get(key[:-1] + c, 0) for c in 'وي')) if key[-1] in 'ايو' else known.get(key, 0)
            weight = -1.5 + (2 if near else 1 if far else -0.5) + (1 if n > 2 else 0.6 if n else 0) + lead + (0.9 if plain else -2.5 if 'ا' in k or len(k) > 3 and set(k[1:]) & set('وي') else -1 if n < 3 and near and lead > 0 else -2.5 if n < 3 else -0.2 if near else -1.2)
            if k.translate(HAMZA) in NOT_ROOT or k in SOFT or k.translate(HAMZA) in SOFT:
                weight -= 0.5 if near else 3
            if k in RARE and lead > 0:
                weight += 3
            if r != k:
                weight -= 0.1
            if sure:
                weight = 30
            if weight > 0:
                yield m.start(1), m.end(), k, r, order(r), weight, 1.2 if plain and lead > 0 else 3


def chain(cand):
    """The heaviest run in the order of the book. A slip inside a chapter costs little, a step back to an earlier one much."""
    keys = sorted({c[4] for c in cand})
    tree = [(0, -1)] * (len(keys) + 1)
    best, prev, chapter, top = [], [], {}, (0, -1)

    for i, c in enumerate(cand):
        # both readings of one word are judged on what precedes the word
        at = bisect_left(keys, c[4])
        got, j = (0, -1), at
        while j > 0:
            got = max(got, tree[j])
            j -= j & -j
        a, b = chapter.get(c[4][:2], (0, -1)), top
        got = max(got, (a[0] - c[6], a[1]), (b[0] - 6, b[1]))
        if got[1] >= 0 and cand[got[1]][0] == c[0]:
            got = (got[0] - cand[got[1]][5], prev[got[1]])     # never both readings
        best.append(got[0] + c[5])
        prev.append(got[1])
        here = (best[i], i)
        j = at + 1
        while j <= len(keys):
            tree[j] = max(tree[j], here)
            j += j & -j
        chapter[c[4][:2]] = max(chapter.get(c[4][:2], (0, -1)), here)
        top = max(top, here)
    out, i = [], top[1]
    while i >= 0:
        out.append(cand[i])
        i = prev[i]
    return out[::-1]


def soft_alif(text, lo):
    """The last chapter, on the soft alif, has its own short list of heads."""
    chapter = 'حرف الألف اللينة'
    yield entry(lo, lo, None, None, chapter)
    n = 0
    for m in HEAD.finditer(text, lo):
        w = strip(m.group(1))
        if w in ALIF[n:n + 6] and (w == m.group(1) or text[m.start() - 2:m.start()].strip()[-1:] in STOP):
            yield entry(m.start(1) - 1, m.end(), w, w, chapter)
            n = ALIF.index(w, n) + 1


def lisan(book):
    text = book.text
    lo = re.search(r'\u200c \u200c *فصل الهمزة', text).start()
    hi = next(m.start() for m in re.finditer(r'\u200c \u200c', text) if 'اللينة' in strip(text[m.end():m.end() + 60]))
    last = None
    for a, b in book.segments():                               # the titles that carry a mark, with the prose under them
        if lo <= a < hi and re.match(r'\s*\[?(?:فصل|حرف|باب|كتاب|فرف) ', strip(text[a:a + 40])):
            yield entry(a, a, None, None, 'حرف ' + strip(text[a:b]).split()[1])
    for start, end, head, root, key, *_ in chain(list(weigh(text, lo, hi))):
        tail = 'ي' if key[0] == RANK['ي'] else root_key(root)[-1]
        first = root_key(root)[0].replace('ا', 'ء')
        chapter = f"حرف {'الواو والياء' if tail == 'ي' else NAMES[tail]}، فصل {NAMES[first]}"
        t = TITLE.search(strip(text[max(lo, start - 60):start]).rstrip(' ')) if chapter != last else None
        if t:                                                  # a title without a mark
            cut = text.rfind(t.group().split()[0].strip('['), lo, start)
            if cut >= 0 and start - cut < 90:
                yield entry(cut, cut, None, None, chapter)
        last = chapter
        yield entry(start - 1, end, head, root, chapter)
    yield from soft_alif(text, hi)
