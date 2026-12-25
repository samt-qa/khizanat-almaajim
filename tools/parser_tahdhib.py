"""تهذيب اللغة: the letters are announced, then each arrangement of them is an article: 'رذل: قال الليث: ...'.

Built on parsers.perm. What perm misses are the chapters of weak letters and hamza (لفيف), the doubled roots, heads of two
or three words ('لين لون لان: الليث'), and every chapter whose title carries no heading mark. The text is vowelled while the
heads are not, which tells a head from a word that merely stands before a colon.
"""
import bisect
import json
import re

import parsers
from arabic import HAMZA, LETTER_NAMES, WEAK, letter_names, letters, root_key, same_letter, spelled, strip
from roots import canonical

L = 'ء-ي'
KINDS = r'(?:ال)?(?:مضاعف|ثنائي|ثلاثي|رباعي|خماسي|لفيف|المعتل|الصحيح|معتل)'
TITLE = re.compile(rf'(?<![{L}])(?:هذا )?(?:(?:باب|أبواب|كتاب)\)? (?:حروف )?(?:{KINDS} ?)*|(?:{KINDS} )+)(?:(?:من )?(?:حرف|حروف) |من |باب |مع )*[(]?(?=(?:ال[{L}]+))')
SPACES = re.compile(rf'(?<![{L}])((?:[{L}] ){{1,20}}[{L}])(?![{L}])')
OPENER = re.compile(r'[(\[_ ]*(?:و?قال[ :]|الليث|أبو |أبي |ابن |ثعلب|شمر|الحراني|سلمة|عمرو|الأصمعي|اللحياني|و?أخبرني|و?أخبرنا|و?روي|روى|وروى|و?(?:جاء )?في (?:ال)?حديث|و?قول الله|ذكر |جاء في|قرأ |حرف واحد|يروى|وأما|وي?قال|و?قولهم|ووجدت|ومن كلام|و?أنشدن|يقال|أهمل|الفراء|'
                    r'الكسائي|النضر|أما|سمعت|العرب|تقول|المزني|ابو |حدثنا|ومن مهموزه|وفي "|في "|في \(|وفي \()')
STRONG = re.compile(r'[(\[_ ]*(?:و?قال (?:الليث|أبو|ابن|الله|الفراء|الأصمعي|غيره|شمر|اللحياني|الكسائي|النضر|الزجاج|بعض)|الليث|أبو |ابن |ثعلب|شمر|الحراني|سلمة|عمرو عن|الأصمعي|اللحياني|و?أخبرني|و?روي |و?روى |المزني|يروى|أهمله|الفراء|و?في (?:ال)?حديث)')
RIGHT = re.compile(r'[ (\[)}\]]*(?:مستعم|مهمل|استعم|أهملت(?! ال| غير)|أهمله? وجوه)')
NOT_HEAD = parsers.NOT_ROOT - parsers.COMMON | {'أي', 'وأي', 'وجوهه', 'وجوهها', 'وجهه', 'منه'}
# roots that are also the names of scholars or words of the author: the article must begin with the root itself
SCHOLARS = {'شمر', 'ثعلب', 'سلمة', 'زيد', 'حمزة', 'هشام', 'النضر'}
NAMES = parsers.COMMON | set('وعز ثعلب سلمة عمرو عمر زيد الليث نضر حمزة هشام هذا هذه كان جمع واحد أما وأما ليث أبو ابن عبيد أيضا'.split())


LONE = re.compile(rf'[ (\[]*مستعملة?[)\] ]*\.? {STRONG.pattern}')            # 'شصب: مستعمل. ابن هانىء: ...' is the article


STOPPED = re.compile(r'(?:[.!؟?…)\]}»*\u200c]|مستعمل(?:ة|ات|ان)?)[ (\[{_"\u2028]*$')


class Plain:
    """The text without its vowels, and the way back to the printed positions."""
    def __init__(self, text):
        self.at = [i for i, c in enumerate(text) if not ('\u064b' <= c <= '\u065f' or c in '\u0670\u0640')]
        self.text = ''.join(text[i] for i in self.at)
        self.at.append(len(text))


def covers(k, names, kind):
    """Do the letters of the head answer the chapter?"""
    strong = [c for c in names if c not in WEAK]
    has = [c for c in k if c not in WEAK]
    if kind == 'four':
        return 4 <= len(k) <= 6 and all(any(same_letter(c, x) for c in k) for x in names)
    if not 2 <= len(k) <= 4:
        return False
    if kind == 'lafif':
        return set(has) == set(strong) and (len(has) < len(k) or k[:2] == k[2:])
    if kind == 'weak':
        return set(has) == set(strong) and (len(has) < len(k) or k[1:2] == k[2:3]) and len(k) - len(has) <= 2
    return parsers.covers(k, names)


def titles(p):
    """(position, end, letters, kind) of each announcement; kind: None, weak, lafif, four."""
    out, kind, main = [], None, None
    for m in TITLE.finditer(p):
        before = p[max(0, m.start() - 12):m.start()]
        rest = re.split(r'[.:؛\u200c]', p[m.end():m.end() + 70])[0]
        got, end = [], m.end()
        for i, z in enumerate([*re.finditer(r'\S+', rest)][:8]):
            w = z.group()
            one = letter_names(w)
            if one:
                got += one
                end = m.end() + z.end()
            elif i and w.strip('()') not in ('مع', 'و', 'من', 'حرف'):
                break
            elif not i:
                break
        marked = '\u200c' in before[-3:]
        if not got or not marked and (re.search(r'(?:في|من|عن|آخر|انتهى|إلى|هذا|تفسير)[ (]*$', before) or not re.search(r'[^ء-ي][ (\[{]*$', before)):
            continue
        t = m.group()
        if not marked and re.match('(?:هذا )?ال|(?:هذا )?[مثرخل]', t) and not re.search(r'(?:[.):}]|(?<!في) أول)[ (\[{]*$', before):
            continue                                            # 'وقد مر في أول مضاعف الخاء' only refers to a chapter
        if not marked and not re.search(r'لفيف|رباعي|خماسي|ثلاثي|مضاعف|معتل', t) and len(got) < 2:
            continue
        if 'لفيف' in t:
            kind = 'lafif'
        elif 'رباعي' in t or 'خماسي' in t:
            kind = 'four'
        elif re.search('ثلاثي|ثنائي|مضاعف|معتل', t):
            kind = None
        elif kind == 'lafif' or got[0] != main:
            kind = None
        main = got[0]
        got = got[:1] if kind == 'lafif' else got[:3]
        out.append((m.start(), end, got, kind, True))
    return out


def announcements(p):
    """Titles and the letters set out one by one ('ث ر ل'), in the order of the text."""
    out = titles(p)
    for m in re.finditer(r'\(أبنية أفعالها', p):              # the closing chapter: roots of weak letters only
        out.append((m.start(), m.end(), list('اوي'), 'lafif', True))
    for m in re.finditer(r'(?<=[.)] )حرف (الفاء|الباء) (?=ابن المظفر|قال ابن المظفر)', p):      # 'أحرف قليلة من المعتل، وهي: فم، فأم، فوم'
        out.append((m.start(), m.end(), [LETTER_NAMES[m.group(1)], 'م'], 'weak', True))
    for m in SPACES.finditer(p):
        ls = letters(m.group(1))
        weak = re.match(r'\)? ?\(?و ?ا ?ي ?ء', p[m.end():m.end() + 9])
        if weak:
            ls = ''.join(c for c in ls if c not in WEAK) or ls
        elif len(ls) == 2 and not re.match(r' ?[)(:]', p[m.end():m.end() + 2]):
            continue
        if len(ls) > 3:                                       # 'ه ش ظ ه ش ذ ه ش ث': the last group counts
            ls = ls[-2:] if weak else ls[-3:]
        out.append((m.start(), m.end(), list(ls), 'weak' if weak else 'group', False))
    out.sort()
    kept, chapter = [], None
    for a, b, got, kind, titled in out:
        if titled:
            chapter = kind
        elif chapter == 'four':
            kind = 'four'
        kept.append((a, b, [c.translate(HAMZA) for c in got], kind, titled))
    return kept


def run_before(p, colon):
    """The words that stand right before a colon, nearest first: (start, end, word)."""
    out, end = [], colon
    while len(out) < 6:
        m = re.search(rf'(?:^|(?<=[^{L}]))([(\[{{]*)([{L}]{{2,9}})[)\]}}]*[،_ ]*$', p[max(0, end - 24):end])
        if not m:
            break
        base = max(0, end - 24)
        out.append((base + m.start(), base + m.end(2), m.group(2)))
        end = base + m.start()
    return out


def heads(book, plain):
    """Every place where unvowelled words that answer the announced letters stand before a colon."""
    p, at = plain.text, plain.at
    marks = announcements(p)
    here, i = (0, 0, [], None, True), 0
    title, seen, listed, skip = here, set(), set(), 0
    for c in re.finditer(r' ?:+ ?', p):
        while i < len(marks) and marks[i][0] < c.start():
            here = marks[i]
            if here[4]:
                title, seen = here, set()
            listed = {root_key(w) for w in re.findall(rf'[{L}]{{2,6}}', re.split('[.:]', p[here[1]:here[1] + 260])[0])}
            i += 1
        if c.end() <= skip:
            continue
        right = RIGHT.match(p, c.end())
        if right and not (LONE.match(p, c.end()) and not re.search(r'[،:] ?[(\[]*\S+$', p[max(0, c.start() - 14):c.start()].rstrip(') '))):
            continue
        run = []
        for a, b, word in run_before(p, c.start()):
            if a < here[1] - 1 or word in NOT_HEAD or word in LETTER_NAMES or word[:2] == 'ال' \
                    or not any(x[2] and covers(root_key(w), x[2], x[3]) for x in (here, title) for w in (word, word[1:] if word[0] == 'و' and p[a - 2:a] in ('، ', '، (') else word)):
                break
            run.insert(0, (a, b, word))
        firm = STRONG.match(p, c.end())
        if not run and firm:
            some = run_before(p, c.start())[:3]
            words = [w for _, _, w in some]
            if some and p[max(0, some[-1][0] - 3):some[-1][0]].rstrip(' ([{')[-1:] == '.' and not set(words) & (NOT_HEAD | NAMES):
                k = root_key(words[-1])
                if len(some) > 1 and here[2] and covers(k, here[2], here[3]) and at[some[0][1]] - at[some[-1][0]] == some[0][1] - some[-1][0]:
                    run = some[::-1]                          # 'دب ديدبون: ثعلب'
                elif len(some) == 1 and k[:2] == 'ال' and not seen and here[2] and covers(root_key(k[2:]), here[2], here[3]):
                    run = [(some[0][0], some[0][1], words[0][2:])]          # '(مستعملان) . الشر: قال الليث'
        off = not run
        if off and here[2]:                                    # the letters were announced wrongly or not at all
            for a, b, word in run_before(p, c.start())[:3]:
                k = root_key(word)
                if not 3 <= len(k) <= (5 if here[3] == 'four' else 4) or k in NOT_HEAD or word in NOT_HEAD or word[:2] == 'ال' \
                        or not any(same_letter(x, y) for x in k for y in here[2] + title[2]) \
                        or run and sorted(x for x in k if x not in WEAK) != sorted(x for x in root_key(run[-1][2]) if x not in WEAK):
                    break
                run.insert(0, (a, b, word))
        words = [w for _, _, w in run]
        after = len(run) > 1 and words[-1] in words[:-1]       # the list of the chapter, then its first article
        if after or len(run) > 4:
            run = run[-1:]
        if len(run) > 1 and not after and not STOPPED.search(p[max(0, run[0][0] - 12):run[0][0]]) and run[0][0] - here[1] > 3:
            strong = [[x for x in root_key(w) if x not in WEAK] for _, _, w in run]
            known = all(root_key(w) in listed for _, _, w in run)
            if here[3] == 'four' or not known and (here[3] == 'group' or strong[0] != strong[-1] or any(len(w) != 3 for _, _, w in run)):
                run = run[-1:]                                 # the word before the head ends a verse: 'العفاهم عفهم: قال'
        end = c.end()
        twice = run and re.match(rf'[(\[]?{run[-1][2]}[)\]]? ?: ', p[end:end + 14])          # 'فضج: فضج: قال الليث'
        if twice:
            end += twice.end()
        while run and not accept(p, at, run, c, here, seen, off, listed, after):
            run = run[1:]
        if run:
            seen.add(root_key(run[-1][2]))
            skip = end
            yield run, end, here, title, off


def accept(p, at, run, colon, here, seen, off, listed, after):
    a, b, word = run[0]
    k = root_key(run[-1][2])
    vowels = max(at[y] - at[x] - (y - x) for x, y, _ in run)
    body = p[colon.end():colon.end() + 120]
    before = p[max(0, a - 30):a].rstrip(' ([{_"\u2028')
    opener = bool(OPENER.match(body))
    near = spelled(k, ' '.join(body.split()[:2]))
    firm = bool(STRONG.match(body))
    if re.search(r'(?<![ء-ي])(?:أبو|أبي|أبا|ابن|بن|بنو|بني|أم|عن)$', before):
        return False
    first6 = ' '.join(body.split()[:14 if firm else 6])
    if before[-1:] in ':،؛':
        start = bool(re.search(r'(?:وجوهه?ا?|وجهيه|وجهه|مستعمل\S*|منه|مهمل\S*|واحد|وهو|مهموزه?)[ :،]*$', before)) and (opener or near) \
            or before[-1:] == ':' and (vowels == 0 or root_key(word) in listed and before[-5:] != 'قال :' and not before.endswith('قال:')) and firm and spelled(k, first6)
    else:
        start = before[-1:] in '.!؟?…)]}»*\u200c' or a - here[1] < 4 or after or bool(re.search(r'مستعمل(?:ة|ات|ان)?\)?$', before))
    if not start and re.search(r'(?<![ء-ي])[وف]?قال$', before) or {w for _, _, w in run} & SCHOLARS and not spelled(k, ' '.join(body.split()[:6])):
        return False
    if {w for _, _, w in run} & NAMES and not (near or opener and spelled(k, ' '.join(body.split()[:20]))):
        return False
    if len(word) == 2 and here[3] in ('lafif', 'weak') and not opener and not (start and root_key(word) in listed):
        return False
    if off:
        if not start:
            return vowels == 0 and firm and spelled(k, first6 if len(k) == 3 else ' '.join(body.split()[:16]))
        return (vowels <= 1 or near and len(k) > 3) and (opener or near and here[3] == 'four' and word[0] not in 'أو') and spelled(k, ' '.join(body.split()[:14 if len(run) == 1 else 60]))
    if start:
        if k in seen and not (opener or near and vowels == 0):
            return False
        if word[0] == 'و' and not (firm or near or root_key(word) in listed) and covers(root_key(word[1:]), here[2], here[3]):
            return False                                       # '. وباض: إذا أقام بالمكان' goes on with the article
        return vowels <= 1 or opener or near and word[0] != 'و' or root_key(word) in listed
    if before[-1:] in ':،؛':
        return False
    if word[0] == 'و' and not firm and here[3] == 'four':
        return False
    near = near and re.match(rf'[(\[ ]*(?:و?ال|و?قال|و?ا?{run[-1][2]}ة?(?![{L}]))', body)      # not 'ولسان كليل: ذو كلة'
    if opener and root_key(word) in listed and spelled(k, ' '.join(body.split()[:6])):
        return True
    return vowels == 0 and bool(opener or near) or firm and spelled(k, first6)


ONLY = re.compile(rf'استعمل[^:.()]{{0,22}}: ?[(\[]?(?:ال)?([{L}]{{2,5}})[)\]]? ?\. ?(?={STRONG.pattern})')            # 'استعمل منه: الحظ. قال الليث: الحظ ...'


# the same without a colon, or with the letters of the chapter as its head: 'وجوهه: ضغز. (ضغز) قال الليث: الضغز', 'ز ر د: قال الليث: الزرد'
BARE = re.compile(rf'(?<=[.] )([{L}]{{3}}) (?=قال الليث)|(?<=[.:] )[(\[]([{L}]{{3,5}})[)\]] (?={STRONG.pattern})|(?<=[.:] )((?:[{L}] ){{2}}[{L}])\)? ?:? (?=قال (?:الليث|أبو|ابن))')


def root_of(word, weak):
    """'آم' stands for أوم or أيم: written with its alif, roots.canonical settles which."""
    k = letters(word)
    if weak and len(k) == 4 and k[0] in 'أا' and k[1] not in WEAK and k[3] in 'ىايوأ':
        return k[1:]                                           # 'أملى' stands for ملي
    if k == 'مجرئش':
        return 'جرأش'
    if len(k) == 5 and k[-1] == 'ة':
        return k[:-1]
    if len(k) > 5 and k[-1] == 'ة':
        return k[:-1].rstrip('ي')
    return 'أا' + k[1] if len(k) == 2 and k[0] == 'آ' else k


def alone(p):
    """A chapter of one root whose article begins right after the announcement, with no head of its own."""
    marks = announcements(p)
    for m in ONLY.finditer(p):
        i = bisect.bisect_right([a for a, *_ in marks], m.start()) - 1
        _, _, got, kind, _ = marks[i]
        k = root_key(m.group(1))
        if got and covers(k, got, kind) and spelled(k, ' '.join(p[m.end():m.end() + 160].split()[:12])):
            yield [(m.start(1), m.end(1), m.group(1))], m.end(), None, None, False


    for before, head, after in BY_HAND:
        m = re.search(rf'{apart(before)}[\W_]*({head})[\W_]*{apart(after)}', p)
        words = [(m.start(1) + w.start(), m.start(1) + w.end(), w.group()) for w in re.finditer(rf'[{L}]{{3,}}', m.group(1))]
        yield words, m.end(), None, None, False
    for name, after in UNNAMED:
        m = re.search(rf'(?<![{L}])({" ".join(name)})[\W_]*{apart(after)}', p)
        yield [(m.start(1), m.end(1), name)], m.end(1), None, None, False
    for m in BARE.finditer(p):
        word = letters(m.group(1) or m.group(2) or m.group(3))
        i = bisect.bisect_right([a for a, *_ in marks], m.start()) - 1
        _, _, got, kind, _ = marks[i]
        if got and covers(root_key(word), got, kind) and spelled(word, ' '.join(p[m.end():m.end() + 160].split()[:10])):
            g = m.lastindex
            yield [(m.start(g), m.end(g), word)], m.end(), None, None, False


# short articles that open in the author's own words, too few for a rule: (what stands before, the head, what follows)
BY_HAND = [('ابن من هو؟.', 'قول قيل', ':'), ('وقد قال بعضهم: (', 'ثحج', ') :'), ('أهمل إلا قولهم: (', 'شكص', ') :'), ('منها ما روى أبو العباس قال. (', 'صطب', ') :'),
           ('صلب الأرزن) (', 'رنز', ') :'), ('وأهمل الليث:', 'خفل', ': أيضا:'), ('أهملت وجوهه، وأما:', 'تجه', ':'), ('ترتع إبلنا:', 'تعر', ':'),
           ('في فنون شتى. (', 'طبج', ') :'), ('فيصيب وأما:', 'علش', ':'), ('إذا كان خفيفا. وأما:', 'شلع', ':'), ('خلط بجلجلان', 'جلج', ':'), ('وهو العسقل. (', 'بلقع عقبل', ') :'), ('وجوهه: طنز زنط. ال', 'طنز', ':')]
# articles that follow the letters of their chapter without a head: (the letters, what stands after them)
UNNAMED = [('عضت', 'أهملت وجوهها غير حرف واحد'), ('هذف', 'أهمله الليث وأنشد'), ('كجث', 'أهمله الليث. وقال أبو عمرو'), ('جتف', 'استعمل منه: جفت. وأما'), ('ضلب', 'أهمله الليث. (ضأبل)'),
           ('زطل', 'أهمل، إلا'), ('زرت', 'أهمله الليث. وقال غيره')]
WRONG = {'سفسير'}                                              # 'وسفسير:' goes on with سفسر


def apart(s):
    return r'[\W_]+'.join(re.findall(rf'[{L}]+', s)) + (r'[\W_]*:' if s.endswith(':') and re.match(rf'\W*$', s) else '')


def siblings(entries, text):
    """The author explains بدأ under بدا and كبكب under كب: such a root stands in 'also' when its own form is there."""
    index = json.loads((parsers.Path(__file__).resolve().parent.parent / 'data' / 'roots.json').read_text(encoding='utf-8'))
    table = json.loads(parsers.Path(__file__).with_name('weak_roots.json').read_text(encoding='utf-8'))
    known = {r for r, d in index.items() if len({'lisan', 'sihah', 'taj', 'qamus'} & set(d)) > 2}
    for e, after in zip(entries, entries[1:] + [None]):
        yield e
        if not e['root']:
            continue
        r = canonical(e['root'], table)[0]
        if len(r) != 3:
            continue
        x, y, z = r
        words = strip(text[e['body']:after['start'] if after else len(text)])
        words = re.sub('[إآؤئء]', 'أ', words)
        count = lambda form: len(re.findall(rf'(?<![{L}])[وفبلكاأتنيسم]{{0,4}}{form}', words))
        more = []
        if z in 'وي' and count(f'{x}{y}[اوي]?أ') > 2:
            more.append(x + y + 'أ')
        if y == z and count(f'{x}{y}{x}[اوي]?{y}') > 1:
            more.append(x + y + x + y)
        if y in 'وي':
            # an alif in the head leaves both open: test both, so that the result does not lean on the table
            for other in 'وي' if root_key(e['root'])[1:2] == 'ا' else 'ي' if y == 'و' else 'و':
                if count(f'{x}{other}ا?{z}') > 2:
                    more.append(x + other + z)
            if count(f'{x}أ{z}') > 2:
                more.append(x + 'أ' + z)
        if z == 'أ' and count(f'{x}{y}[ىي]') > 2:
            more.append(x + y + 'ا')
        e['also'] = [*e.get('also', ()), *(k for k in more if k[2] == 'ا' or k in known)]


TALK = r'(?:أبو|ثعلب|الليث|عمرو|ابن|الأصمعي|الأصعمي|الفراء|شمر|المازني|وحكى|وروى|روى|وقال|قال|أبي|الأموي|في|وفي|و|وكذلك|وبلد|ورجل|رجل|وامرأة|ناقة|وناقة|كبش|أفعى|يقال|حدثنا|سمعت|أخبرنا|ما|وما|وحكي)'


def fives(p, at, a, b, chapter):
    """The chapters of five-letter words have no headings: the edition brackets each word where it is explained."""
    plainer = {'اسلنطاح': 'سلنطح', 'الاسلنطاح': 'سلنطح', 'مقرنشع': 'قرنشع', 'محرنفش': 'حرنفش', 'مدرنفق': 'درنفق', 'درنفقا': 'درنفق', 'دلنفقا': 'دلنفق', 'قرعبلانة': 'قرعبل'}
    index = json.loads((parsers.Path(__file__).resolve().parent.parent / 'data' / 'roots.json').read_text(encoding='utf-8'))
    run, seen = [], set()
    for m in re.finditer(r'\(((?:ال|وال)?)([ء-ي]{4,10})\)(?= ?[:،]| )', p[a:b]):
        word = m[2]
        if word in ('النوادر', 'نوادره', 'النوادر', 'مشنق') or m[1] + word in ('النوادر',) or re.search(r'(?:وأما|مثل|لوافد) $', p[a + m.start() - 6:a + m.start()]):
            continue
        root = re.sub('ة$', '', word)
        root = plainer.get(word, root)
        root = root[1:] if root[0] == 'ا' and len(root) == 6 else root
        short = root[:2] + root[3:]                           # اقرنشع stands under قرشع in the other dictionaries
        if len(root) == 5 and root[2] == 'ن' and len({'lisan', 'qamus', 'taj'} & set(index.get(short, ()))) > 1:
            root = short
        if run and p[run[-1][1]:a + m.start()].strip() == 'و':
            run[-1][3].append(root)
            run[-1][1] = a + m.end()
            seen.add(root)
            continue
        if root in seen or re.search(r'(?:وأما|مثل) \([ء-ي]+\) و $', p[a + m.start() - 30:a + m.start()]):
            continue
        seen.add(root)
        start = a + m.start()
        lead = re.search(rf'(?:(?<=[.؟!:] )|(?<= )(?=(?:وقال|قال|أبو عبيد|أبو|ثعلب|عمرو|وروى) )){TALK}(?: [ء-ي]+){{0,7}}:? (?:و )?$|(?<= )و $', p[max(a, start - 70):start])
        run.append([start - (len(lead[0]) if lead else 0), a + m.end(), m[1].lstrip('و') + word, [root]])
    for start, _, word, roots in run:
        e = parsers.entry(at[start], at[start], word, roots[0], chapter)
        e['inferred'] = True
        if roots[1:]:
            e['also'] = roots[1:]
        yield e


ABOUT = re.compile(r'و?(?:[اأ]?ستعمل|[اأ]هملت?|(?:ال)?م?مستعم(?:ا|ل(?:ة|ات|تا|ا|ى)?)ن?|م?مهمل(?:ة|ات|ان)?|أهمله(?:ما|ن|ا)?|الليث|من|منها?|منهما|وجوهه(?:ا|ما|ن)?|وجهيه|وجهها?|غير|إلا|فقط|وحده|كله|كلها|كلمتان|حرفان|مع|باب|حرف|قد|'
                   r'في|الثلاثي|الثنائي|الصحيح|التكرير|المكرر|أيضا|هذا|هذه|الباب|بابها|حروفها?|الحروف|وجه|واحد|الوجوه|سائر|باقي|بقية|جميع|انتهى|والله|أعلم)')


def listed_only(words):
    """Do the words only announce the letters of a chapter and the roots in use: 'ح ج ن حجن، حنج، جنح: مستعملات'?"""
    names = set()
    for w in words:
        if len(w) == 1:
            names.add(w)
        elif len(w) == 2 and w[0] in names:                   # 'ه زظ'
            names.add(w[1])
        elif not ABOUT.fullmatch(w):
            k = letters(w)
            fit = sum(c in WEAK or c in 'ةل' or any(same_letter(c, x) for x in names) for c in k)
            if not 2 <= len(k) <= 8 or fit < len(k) - (3 <= len(k) <= 5):
                return False
    return True


CLOSING = re.compile(r'(?:انتهى\W+)?(?:و?هذا )?(?:آخر|تم) (?:كتاب|حرف) (?:حرف )?ال[ء-ي]+(?=[\W_]+(?:وال|هذا كتاب|كتاب|من \W?تهذيب|لله|ويتلوه))')


def closing_lists(p, starts, marks):
    """{end: start} of the lists that stand between two articles."""
    out, done = {}, 0
    for a, _, _, _, titled in marks:
        i = bisect.bisect_right(starts, a)
        end = starts[i] if i < len(starts) else len(p)
        if not titled and a >= done and end - a < 400 and listed_only(re.findall(rf'[{L}]+', p[a:end])):
            while a and p[a - 1] in '([{_- ':
                a -= 1
            out[end] = a
            done = end
    for m in CLOSING.finditer(p):                              # 'آخر كتاب الهاء والمنة لله. كتاب حرف الخاء من تهذيب اللغة'
        i = bisect.bisect_right(starts, m.start())
        end = starts[i] if i < len(starts) else len(p)
        if end - m.start() < 200:
            out[end] = min(m.start(), out.get(end, m.start()))
    return out


LETTERS_AFTER = re.compile(rf'[ (\[]*(?<![{L}])(?:[{L}] )+[{L}][^{L}]*$')


def under(mark):
    """The name of the letters set out one by one: 'ح ج ن'."""
    _, _, got, kind, titled = mark
    return None if titled else ' '.join(got) + (' (و ا ي ء)' if kind == 'weak' and not set(got) & WEAK else '')


def tahdhib(book):
    """The articles, without the lists between them; the letters of a list go to the chapter of the articles under it."""
    entries = sorted(articles(book), key=lambda e: (e['start'], e['head'] is not None))
    plain = Plain(book.text)
    marks = announcements(plain.text)
    starts, places = [bisect.bisect_left(plain.at, e['start']) for e in entries], [m[0] for m in marks]
    lists, out, title = closing_lists(plain.text, starts, marks), [], 0
    for e, start in zip(entries, starts):
        if start in lists:
            at = plain.at[lists.pop(start)]
            out.append(dict(parsers.entry(at, at, None, None, e['chapter']), cut=True))
        title = start if e['head'] is None else title
        near = bisect.bisect_left(places, start) - 1
        base = LETTERS_AFTER.sub('', e['chapter'] or '')
        if e['head'] is not None and near >= 0 and places[near] >= title and under(marks[near]):
            if covers(root_key(e['root'] or ''), marks[near][2], marks[near][3]):
                e['chapter'] = f'{base}: {under(marks[near])}' if base else under(marks[near])
            elif base:                                        # the letters of the chapter before it do not fit either
                e['chapter'] = base
        out.append(e)
    yield from siblings(out, book.text)


def articles(book):
    plain = Plain(book.text)
    p, at = plain.text, plain.at
    found = {e['start']: (e['chapter'], e) for e in parsers.perm(book) if e['head'] is None}
    taken = sorted(found)
    for a, _, _, _, titled in announcements(p):                # chapters whose title carries no mark
        start = at[a]
        i = bisect.bisect(taken, start)
        if titled and all(abs(start - x) > 12 for x in taken[max(i - 1, 0):i + 1]):
            name = parsers.title_of(p[a:a + 90])
            found[start] = (name, parsers.entry(start, start, None, None, name))
    last = p.rfind('(أبنية أفعالها')                          # then the book closes with prose: the kinds of alif, hamza and so on
    for m in re.finditer(r'(?<=[.ه] )(?:باب|أبواب):? (?:[^ ]+ )+?(?=(?:قال|روي|روى|الياء|الواو|ألف|اللحياني|اعلم|لهما)[: ])|\(خاتمة الكتاب\)', p[last:]):
        start = at[last + m.start()]
        found[start] = (m.group().strip('() '), parsers.entry(start, start, None, None, m.group().strip('() ')))
    closing = min((x for x in found if x > at[last] + 20), default=at[-1])
    sections = sorted(found)
    for a, b in zip(sections, sections[1:] + [closing]):
        yield found[a][1]
        i, j = bisect.bisect_left(at, a), bisect.bisect_left(at, b)
        if re.match(r'\W*باب (?:ال)?خماسي (?:من )?حرف (?:العين|الحاء|القاف)', p[i:i + 40]):
            yield from fives(p, at, i, j, found[a][0])
    done = set()
    for run, end, here, _, _ in sorted([*heads(book, plain), *alone(p)], key=lambda x: x[1]):
        start = run[0][0]
        while start and (p[start - 1] in '([{' or p[start - 2:start] == 'ال'):
            start -= 1 if p[start - 1] in '([{' else 2
        if at[start] > closing or start in done or letters(run[0][2]).lstrip('و') in WRONG:
            continue
        done.add(start)
        words = [w for _, _, w in run]
        weak = bool(here) and here[3] in ('weak', 'lafif')
        roots = list(dict.fromkeys(root_of(w, weak) for w in [words[0]] + [w[1:] if w[0] == 'و' and len(w) > 3 and w[1:] != words[0] else w for w in words[1:]]))
        i = bisect.bisect_right(sections, at[start]) - 1
        e = parsers.entry(at[start], at[end], ' '.join(words), roots[0], found[sections[i]][0] if i >= 0 else None)
        if roots[0] not in (letters(words[0]), 'أا' + words[0][-1]):
            e['inferred'] = True
        if len(roots) > 1:
            e['also'] = [r for r in roots[1:] if len(r) < 5]          # 'روس ريس رأس' stands under all three
        yield e
