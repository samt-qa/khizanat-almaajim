"""Find where each article of الفائق begins, from a second copy of the book (result in faiq_cuts.json).

    python tools/align_faiq.py FaiqFiGharib.Masaha003492Vols-ara1

In print the word that a hadith is filed under stands in the margin. Our text lost some of these words and dropped the
others into the middle of a sentence. The second copy, from the OpenITI corpus, prints them in brackets at the opening
of the hadith. The two texts are paired word by word, and the places are carried over; the text itself stays ours.
"""
import bisect
import difflib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import parsers
from arabic import HAMZA, letters, strip
from build import PAGES
from catalog import BOOKS
from parser_faiq import CUTS, NL, blank, letters_of, sections

WORD = re.compile(r'[^\s\u200c.،:؛()\[\]{}/«»!؟?\-]+')
SAME = str.maketrans({'ى': 'ي', 'ة': 'ه', 'ؤ': 'ء', 'ئ': 'ء'})

# printed words that are nouns or verbs: the root is worked out here
DERIVED = dict(p.split('=') for p in (
    'أخ=أخو إجار=أجر صلأ=صلي إحنة=أحن أراك=أرك أروى=أرو آزاه=أزي أسني=أوس مجحجح=جحجح أبو=أبو أضا=أضو ببان=ببن ببة=ببب بحبوحة=بحبح بحنانة=بحن بحثة=بحث بخترى=بختر بذاذة=بذذ بريد=برد برقاء=برق برة=برو '
    'برثمة=برثم براز=برز برزة=برز برىء=برأ برهوت=بره بربرة=بربر البراء=برأ البشام=بشم البضيض=بضض بطاقة=بطق البطة=بطط بظارة=بظر بعال=بعل بعثة=بعث بعليا=بعل البعولة=بعل بغاء=بغي البهلة=بهل '
    'البهار=بهر البياض=بيض تنور=تنر تنوخ=تنخ تومة=توم ثؤاج=ثأج ثبان=ثبن ثدية=ثدي ثغامة=ثغم ثفاء=ثفأ ثفنة=ثفن ثلة=ثلل ثواء=ثوي جحام=جحم جداد=جدد جداء=جدو جديلة=جدل جليب=جلب جلاء=جلو جلحاء=جلح '
    'حبلة=حبل حذاء=حذو حراوة=حرو حزور=حزر حكمة=حكم حلوان=حلو حمرة=حمر حمة=حمم حانوت=حنو حياء=حيي حيهل=حيي زندا=زند سنة=سنه شأشأ=شأشأ شرة=شرر شفرة=شفر شاة=شوه صأصأ=صأصأ ضأضأ=ضأضأ '
    'عثرى=عثر عرة=عرر عرزوم=عرزم عطاء=عطو عماء=عمي فروة=فرو فلاح=فلح فهة=فهه قواء=قوي قوة=قوي كأكأ=كأكأ كبهة=كبه كهكة=كهكه كهة=كهه لمة=لمم لابة=لوب مراء=مري مرأة=مرأ مرة=مرر مليح=ملح '
    'نأنأ=نأنأ نقاب=نقب وحوح=وحوح ولول=ولول هوة=هوو هيعة=هيع جاد=جدد باء=بوأ عنا=عنو عنست=عنس قلن=قلل فلتت=فلت آزت=أزي عصا=عصو غدا=غدو حقا=حقو جفا=جفو رحا=رحي '
    'بابوس=ببس بجباج=بجبج بجاد=بجد بحراني=بحر بخاع=بخع بختري=بختر بدأة=بدأ إبداء=بدو بديع=بدع أبدال=بدل باد=بدد تبديد=بدد بدي=بدأ بذاء=بذو باردة=برد بارقة=برق بردة=برد بريء=برأ وبراء=برأ '
    'بزبزة=بزبز بازل=بزل بازلة=بزل باسنة=بسن انبعاق=بعق بلان=بلل بلغين=بلغ ابتهار=بهر تبين=بين إتآر=تأر تبانة=تبن تبعة=تبع تلان=تلن تولة=تول تتايع=تيع ثفروق=ثفرق ثنية=ثني احبنطى=حبط '
    'حميط=حمط دباء=دبب دعاء=دعو سجلاطي=سجلط عثري=عثر وطوط=وطوط البس=بسس البض=بضض البل=بلل تبشبش=بشبش تبقط=بقط برنس=برنس بزو=بزو نبو=نبو بعثط=بعثط بيض=بيض بيت=بيت بيع=بيع بيغ=بيغ '
    'دال=دأل بال=بول تيا=تيي أل=ألل أم=أمم').split())
# words misread in our text, by the two letters of the section
MISREAD = {('جب', 'حبن'): 'جبن', ('جح', 'جحى'): None, ('جز', 'جرز'): 'جزر', ('جز', 'حزر'): 'جزر', ('جم', 'حمل'): 'جمل', ('جن', 'حنب'): 'جنب', ('حب', 'جبل'): 'حبل',
           ('حف', 'خفف'): 'حفف', ('حف', 'خفش'): 'حفش', ('حق', 'حزق'): 'حقب', ('خب', 'حبث'): 'خبث', ('خز', 'حزم'): 'خزم', ('دح', 'دخس'): 'دحس', ('قت', 'فتن'): 'قتن', ('نف', 'نقل'): 'نفل',
           ('ني', 'نبر'): 'نير', ('نش', 'يشنش'): 'نشنش', ('سو', 'سمع'): 'سوأ', ('يس', 'ياسر'): 'يسر', ('خض', 'ضرب'): 'خضر', ('تو', 'ثولة'): 'تول', ('مص', 'المسح'): 'مسح', ('مس', 'المسح'): 'مسح',
           ('ثن', 'ثئد'): None}
MISREAD = {k: v for k, v in MISREAD.items() if v}
# not the opening of an article, though bracketed there: a list of references, or a second word of one gloss
NOT_HEADS = {('الهمزة مع القاف', 'أقط'), ('الزاي مع الميم', 'زمج'), ('الذال مع العين', 'ذعط'), ('الضاد مع الباء', 'ضبث')}
# a bracket put in the middle of its hadith: the words it stands before -> where the article opens (None: no new article)
MOVED = {'وعمر مقبل من أعلى الوادي': None, 'قال الله تعالى وطفقا يخصفان': 'إذا نش'}
# a gloss that explains a second root, by the page of the article
ALSO = {'1/300 حقن': ['حقب', 'حزق'], '1/363 خرص': ['خرف'], '2/10 ذعت': ['ذعط'], '2/258 شقط': ['شقظ'], '2/122 زمر': ['زمج'], '2/330 ضبن': ['ضبث']}
# heads misprinted in the second copy, by the page of the article
HEADS = {'2/207 سوي': 'سوأ', '1/31 أدلم': 'أدو', '1/426 جهد': 'دعو'}
# short words that only our copy has and that are not from the margin
IN_TEXT = set('الله وروى قال في أي من هو ومنه وفي عن تعالى رضي واحد يقال رجل صيىء'.split())
# single places: a margin word that no rule finds, a first word that belongs to the article after it (page, word, what follows)
MARGIN_TOO = {('1/401', 'خول', 'يخول'), ('2/143', 'ساد', 'سأبه'), ('2/324', 'صيء', 'أنس'), ('3/210', 'قعد', 'النبي'), ('4/23', 'نقا', 'في'), ('1/426', 'دعع', 'أي')}
FIRST_WORD = {('1/132', 'جاء', 'وهم'), ('1/282', 'يا', 'أيها')}
# section titles that our text lost
LOST_TITLES = ('الواو مع النون',)
# articles that only our copy marks: volume/page of the opening, head, first words
ONLY_OURS = [x.split('|') for x in '''1/26|إحنة|في الحديث في صدره
1/38|أرم|كيف تبلغك صلاتنا
1/133|باء|فقال أخبرني ما شر
1/305|حلس|وفي حديثه إنه
1/386|خفق|عبيدة السلماني
1/443|دور|ألا أنبئكم بخير دور
2/324|صيف|إن بني صبية
2/341|ضعف|في الحديث اتقوا الله في الضعيفين
2/343|ضفر|ما على الأرض
3/181|قرر|ذكره ابن عباس
3/285|كوث|قال له رضي الله تعالى عنه رجل أخبرني
3/345|مثل|من سره أن يمثل
3/359|مرط|أتي بمروط
4/88|هبت|عمر رضى الله تعالى عنه قال لمامات
4/89|هبل|كان أبو سفيان حين أراد الخروج
4/128|يمن|ذكر القرآن وصاحبه
4/112|همم|قال لكعب بن عجرة'''.split('\n')]


def norm(word):
    k = letters(word).translate(HAMZA).translate(SAME)
    return re.sub('ء', '', k) or k


def bare(word):
    """The word without its article, for comparing heads."""
    return re.sub('^ال', '', letters(word).translate(HAMZA).translate(SAME))


# --- the second copy -------------------------------------------------------------------------------------------------

def second_copy(path):
    """(words, heads): a head is {i: number of the word it stands before, head: its words, title: the section}."""
    raw = open(path, encoding='utf-8-sig').read().split('#META#Header#End#')[1]
    raw = re.sub(r' ?ms\d+', '', raw).replace('\n~~', ' ')
    raw = raw[raw.index('### ||| حرف الهمزة'):raw.index('### ||| خاتمة')]
    words, heads, title = [], [], None
    for line in filter(None, map(str.strip, raw.split('\n'))):
        if line.startswith('PageV'):
            continue
        core = re.sub(r'\(\d+\)|[#*|]+', ' ', line).strip(' *:.')
        if line.startswith('### |||') and '[' not in core:
            title = core if ' مع ' in core else title
            continue
        found = re.fullmatch(r'\[([^\]()]+)\]|((?:\[[ء-ي]+\]\W*){2})', core)
        found = re.findall('[ء-ي]+', found.group()) if found and ':' not in core else []
        if 0 < len(found) <= 3 and found[0] not in ('آخر', 'أي', 'ويروى', 'القاف', 'شبقة'):
            heads.append({'i': len(words), 'head': found, 'title': title})
            continue
        opened = re.match(r'\[([ء-ي]{2,5})\]:', core) or re.fullmatch(r'([ء-ي]{3,5})', core)
        if opened and title and norm(bare(opened.group(1)))[:1] == norm(letters_of(title))[:1] and opened.group(1) not in ('أجلها', 'وهذا', 'ومنه') and not opened.group(1).startswith('ال'):
            heads.append({'i': len(words), 'head': [opened.group(1)], 'title': title})
            core = core[opened.end():]
        words += filter(None, map(norm, re.sub(r'@\S+|%~%', ' ', core).split()))
    return words, heads


# --- pairing the two texts -------------------------------------------------------------------------------------------

def pair(ours, theirs, n=4):
    """{word of theirs: word of ours}: runs of n words found once in both, in order; then what lies between them."""
    def once(words):
        at = defaultdict(list)
        for i in range(len(words) - n + 1):
            at[tuple(words[i:i + n])].append(i)
        return {k: v[0] for k, v in at.items() if len(v) == 1}
    a, b = once(ours), once(theirs)
    runs = sorted((a[k], b[k]) for k in a.keys() & b.keys())
    tails, last, before = [], [], []
    for x, (_, j) in enumerate(runs):                    # the longest chain that goes forward in both
        p = bisect.bisect_left(tails, j)
        tails[p:p + 1], last[p:p + 1] = [j], [x]
        before.append(last[p - 1] if p else -1)
    x, out = last[-1], {}
    while x >= 0:
        for d in range(n):
            out[runs[x][1] + d] = runs[x][0] + d
        x = before[x]
    known = sorted(out)
    for p, q in zip(known, known[1:]):
        i, k = out[p] + 1, out[q]
        if q - p > 1 and k > i:
            for m in difflib.SequenceMatcher(None, theirs[p + 1:q], ours[i:k], autojunk=False).get_matching_blocks():
                for d in range(m.size):
                    out[p + 1 + m.a + d] = i + m.b + d
    return out


# --- roots -----------------------------------------------------------------------------------------------------------

def root_of(word, sec):
    """(root, given by the book)"""
    k = letters(word)
    k = k[2:] if k.startswith('ال') and k[2:] in DERIVED else k
    if (sec, k) in MISREAD:
        return MISREAD[sec, k], False
    if k in DERIVED:
        return DERIVED[k], DERIVED[k] == k
    if k.startswith('ال') and len(k) > 4:
        return root_of(k[2:], sec)
    if len(k) == 2 or len(k) == 3 and k[2] != 'ة':
        return k, True
    if len(k) >= 4 and not set(k[1:]) & set('اويىءأإآؤئة'):
        return k, True
    return None, False


def main():
    pages = [json.loads(line) for line in (PAGES / f'{BOOKS["faiq"][0]}.jsonl').open(encoding='utf-8')]
    book = parsers.Book([(p['vol'], p['page'], p['text'], p['notes']) for p in pages if 'meta' not in p], BOOKS['faiq'][-1].get('drop'))
    text = book.text
    spans = [(m.start(), m.end()) for m in WORD.finditer(text) if norm(m.group())]
    ours = [norm(text[a:b]) for a, b in spans]
    theirs, heads = second_copy(sys.argv[1])
    where = pair(ours, theirs)
    back = {i: j for j, i in where.items()}
    print(f'{len(ours)} words, {len(where)} of them paired; {len(heads)} heads')

    def gap(i):
        """What stands between the word before and word i."""
        return text[spans[i - 1][1]:spans[i][0]]

    def opens(i):
        """Word i opens a line or a sentence."""
        return NL in gap(i) or gap(i).strip().endswith('.') and not gap(i).strip().endswith('...')

    def place(i):
        return '{}/{}'.format(*book.loc(spans[i][0])), say(i, 1), say(i + 1, 1)

    def misread(i):
        """A margin word that is no head: it opens or closes a line, between two words that are neighbours in the other copy."""
        if 0 < i < len(ours) - 1 and place(i) in MARGIN_TOO:
            return True
        return (0 < i < len(ours) - 1 and i not in back and i - 1 in back and i + 1 in back and back[i + 1] == back[i - 1] + 1
                and (opens(i) or NL in gap(i + 1)) and 2 <= len(say(i, 1)) <= 5 and say(i, 1) not in IN_TEXT)

    titles = [(a, b) for a, b, _ in sections(book)]

    def alone(i, names):
        """The margin word: a head of the article that only our copy has at this place."""
        a = spans[i][0]
        k = bisect.bisect_right(titles, (a, len(text))) - 1
        if i in back or bare(text[slice(*spans[i])]) not in names or k >= 0 and a < titles[k][1]:
            return False
        left = next((x for x in range(i - 1, i - 5, -1) if x in back), None)
        right = next((x for x in range(i + 1, i + 5) if x in back), None)
        if left is None or right is None:
            return True
        between = [w for j, w in enumerate(theirs[back[left] + 1:back[right]], back[left] + 1) if j not in where]
        if opens(i) and not ('.' in gap(i) and say(i, 1).startswith('ال')):
            return True
        return not any(difflib.SequenceMatcher(None, w, ours[i]).ratio() > .65 for w in between)        # the same word, spelt otherwise

    def say(i, n):
        return strip(' '.join(text[slice(*s)] for s in spans[i:i + n]))

    def find(words, lo, hi):
        want = [norm(w) for w in words.split()]
        return next((i for i in range(lo, hi) if ours[i:i + len(want)] == want), None)

    found = []
    for h in heads:
        if (h['title'], h['head'][0]) in NOT_HEADS:
            continue
        d = next((d for d in range(12) if h['i'] + d in where), None)
        if d is None:
            print('not in our text:', h['head'], h['title'], ' '.join(theirs[h['i']:h['i'] + 8]))
            continue
        i = where[h['i'] + d]
        names = {bare(w) for w in h['head']}
        moved = next((m for m in MOVED if say(i, len(m.split())) == strip(m)), 0)
        if moved:
            i = MOVED[moved] and find(MOVED[moved], i, i + 40)
            if i is None:
                continue
        while d and i - 1 not in back and not alone(i - 1, names) and not misread(i - 1) and NL not in gap(i):      # words that differ in the two copies
            i, d = i - 1, d - 1
        if place(i - 1) in FIRST_WORD or not d and i - 1 not in back and alone(i - 2, names):                             # 'غرر عمر | رضي الله عنه'
            i -= 1
        for k in (1, 2):                                                                    # 'وفي | الحديث', 'يا أيها | الناس'
            if d and NL in gap(i - k) and NL not in ''.join(gap(i - x) for x in range(k)) and not alone(i - k, names):
                i -= k
                break
        page = '{}/{}'.format(*book.loc(spans[i][0]))
        names = [HEADS.get(f'{page} {w}', w) for w in h['head']]
        found.append({'i': i, 'names': names, 'title': h['title']})
    for page, head, opening in ONLY_OURS:
        start = next(s for s, w in zip(book.starts, book.where) if f'{w[0]}/{w[1]}' == page)
        lo = bisect.bisect_left(spans, (start, 0))
        i = find(opening, lo - 60, lo + 700)
        if i is None:
            raise SystemExit(f'not found: {page} {opening}')
        found.append({'i': i, 'names': [head], 'title': None, 'ours': True})
    found.sort(key=lambda h: h['i'])
    entries, margin = [], []
    for h, nxt in zip(found, found[1:] + [{'i': len(ours)}]):
        h['title'] = h['title'] or entries[-1][-1]
        sec, names = letters_of(h['title']), {bare(w) for w in h['names']}
        roots = [root_of(w, sec) for w in h['names']]
        mine = [i for i in range(max(h['i'] - 2, 0), nxt['i']) if alone(i, names | {bare(r) for r, _ in roots if r}) or misread(i)]
        margin += mine
        also = [r for r, _ in roots[1:] if r and r != roots[0][0]] + ALSO.get('{}/{} {}'.format(*book.loc(spans[h['i']][0]), h['names'][0]), [])
        entries.append([spans[h['i']][0], '، '.join(h['names']), roots[0][0], roots[0][1], also, h['title']])
    lost = [next((e[0], e[5]) for e in entries if e[5] == t) for t in LOST_TITLES]
    check(book, entries, lost)
    CUTS.write_text(as_json(len(text), lost, [e[:4] + e[4] for e in entries], [list(spans[i]) for i in sorted(set(margin))]), encoding='utf-8')
    print(f'{len(entries)} articles, {len(set(margin))} margin words taken out of the text')


def check(book, entries, lost):
    """Report what does not fit: an article outside the section the second copy has it in, text before the first article."""
    found = sections(book, lost)
    ends = [s[0] for s in found[1:]] + [len(book.text)]
    for (a, b, title), end in zip(found, ends):
        mine = [e for e in entries if a <= e[0] < end]
        for e in mine:
            if e[5] != title and title != 'القاف مع الصاد':                     # a slip in the second copy
                print('section:', book.loc(e[0]), e[1], '| ours', title, '| theirs', e[5])
        if title and mine and not blank(book.text[b:mine[0][0]]):
            print('before the first article:', book.loc(b), title, strip(book.text[b:mine[0][0]])[:90])


def as_json(length, titles, entries, margin):
    row = lambda x: json.dumps(x, ensure_ascii=False)
    return ('{"length": %d,\n"titles": %s,\n"entries": [\n%s\n],\n"margin": %s}\n' % (length, row(titles), ',\n'.join(map(row, entries)), row(margin)))


if __name__ == '__main__':
    main()
