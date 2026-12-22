"""طلبة الطلبة للنسفي: words of the fiqh books in the order of those books, one paragraph after another.

A paragraph opens with a spaced root, '(ن ج ز): التنجيز ...'. The author did not write these labels. They break his titles
('[كتاب الرجوع] (وه م): عن الشهادات'), some name another word altogether, and 59 paragraphs have none. So every root is
marked inferred, and the head is the first word of the paragraph that fits the root. FIX holds what was set by hand.
"""
import re

from arabic import DIAC, HAMZA, WEAK, letters, root_key, strip
from parsers import DI, MARK, entry, title_of
from roots import stems

TITLE = re.compile(re.escape(MARK) + r'\s*\[([^\]]*)\]')
LABEL = r'\(((?:[ء-ي] ?){2,6})\)'
# a paragraph starts a page or follows an empty line
PARA = re.compile(rf'(?:(?<=\u2028)|(?<=\]))[ \u2028]*(?:{LABEL} ?)?{LABEL} ?:|(?<=\u2028) *\u2028[ :]*(?=[^\s\u2028(:\u200c])')
STOP = set('أن إن أنه إنه إنها أي في من ما لا له لها هو هي قال قالت على عن ابن أبي أبو أو إلى إذا إذ أنا وأنا أتى قوله وقوله وقول فإن فأتي أتي وإن وأن لم لو ولو كان كل وكل ثم به بها'.split())
# prefixes before the word proper: و ف, then ب ل ك
CONJ, PREP = re.compile(f'^[وف][{DI}]*(?=[ء-ي])'), re.compile(f'^[بلك][{DI}]*(?=[ء-ي])')
TAILS = ('', 'ه', 'ها', 'هم', 'ك', 'كم', 'نا', 'ت', 'ته', 'تها', 'تم', 'هما', 'وا', 'ني', 'تك', 'تموهن', 'وهن')

# page, opening words = head | root. '-' no root; '+' the paragraph goes on with the one before it
FIX = '''
8 ولقيط بن = لقيط بن صبرة|لقط
11 وقول علي إذا قعدت = تحتفز|حفز
12 وعبد الله ابن = عبد الله ابن بحينة|-
14 وكان على حمزة = نمرة|نمر
25 رجل هجم = هجم|هجم
25 حتى أتى = قديدا|قدد
25 وقوله ليس من البر الصيام = ليس من البر الصيام في السفر|-
27 والمناسك = المناسك|نسك
29 وفي حديث طواف = قعيقعان|قعقع
29 على هينتك = هينتك|هون
30 ويوم عرفة = يوم عرفة|عرف
40 وعن ابن عباس = وراثة النكاح|ورث
45 أم كلثوم = أم كلثوم|-
49 وعن عمر = تقدمت|قدم
53 وفي حديث المطلقة = عبد الله بن الزبير|-
58 ويروون في مسألة = إذا|-
62 وقوله المتلاعنان = المتلاعنان|لعن
66 وقال النبي الولاء للكبر = الولاء للكبر|كبر
70 وإن حلف لا يأكل خبزا = جوزينجا|-
71 ولو حلف لا يركب هذا السرج = الصفة|صفف
75 ولو قال يا زانئ = زانئ|زني
77 وقول علي = يستودع السجن|ودع
84 وروي أن مشركا = جيفته|جيف
90 بعث النبي = دحية الكلبي|-
91 وإذا أجر = أجر عبده|ءجر
100 وعن علي = الوضيعة|وضع
111 ولا بأس بمسح = قشاشاريين|-
114 وكره ابن سيرين = السيف المحلى|حلي
115 وعن أنس قال = عارض به|عرض
115 وعن أبي رافع قال سألت = المصوغ|صوغ
113 وروي عن أنس بن مالك = إناء خسرواني|ءني
117 وروي أن عمر أقرض = تعجل|عجل
117 وأقرض = عرضة|عرض
117 وعن جبلة = مطير|مطر
118 وقال كل ربا = موضوع|وضع
119 قال فدعاني = +
119 وروي عن المسور = الخليط|خلط
121 وعن محمد بن إسحاق = قسم غنائم خيبر|قسم
121 وحجة = +
122 وروى أحاديث = أقرع|قرع
124 وروي أن رجلا أتى = حططت|حطط
125 وعن أبي الهيثم = ابتعت كاذيا|-
126 ثم في الحديث = +
127 الميزاب = الميزاب|ءزب
127 وكتب ابن سماعة = سكنى دار بسكنى دار|سكن
129 وإذا استأجر مائة = مكسرة|كسر
129 وروى توبة = لا خصاء|خصي
130 قال فإن الله = السرائر|سرر
130 وقال في آخره = ثواب|ثوب
131 وعن ابن مسعود في حديث آخر = ليجتهد|جهد
131 في بيته = في بيته يؤتى الحكم|حكم
132 وينسب = الفخذ|فخذ
134 وإذا اختلفا في حائط = اتصال تربيع|ربع
136 ولو قال لي عليك = اتزنها|وزن
136 ولو كتب = من قام بذكر هذا الحق|-
136 ولو أقر له بكذا من الدراهم ثم = وزن خمسة|وزن
138 قال فألقى = الصفير|صفر
138 وعن شريح أنه كان = بيع كل مجيز|جوز
138 وعن شريح أنه قال من = الخلاص|خلص
141 قال وإذا كفل = كفل|كفل
141 ولو قال لشريكه = خليطه|خلط
144 وعن عائشة أن بريرة = عددتها|عدد
145 رجل بعث = بديلا|بدل
147 وقوله في آخر = غنمه|غنم
148 وإذا دفع إليه غزلا = سبعا في أربع|سبع
149 ولو قال للمضارب = الأنبجانيات|نبج
149 ولو أراد العاشر = صانعه|صنع
150 وناقة زبون = زبون|زبن
150 وعن طاوس = المزارعة|زرع
158 والبختج = البختج|-
54 ويذرون = يذرون|وذر
81 وعن النبي أنه أغار = غارون|غرر
102 وفي حديث تحريم = ألبتة|بتت
102 وسئل علي = وحية|وحي
131 وفي أول حديث = آلك|ءلو
133 عن الشهادات = وهمنا|وهم
136 ولو قال في جوابه = يستقل|قلل
143 وقال النبي أقيلوا = أقيلوا|قيل
147 ولو قال قد أبق = يستأني|ءني
164 فيه مائة = شبه العمد|شبه
166 والشلل = الشلل|شلل
'''
# the label on the page is another word's root, or not the root the dictionaries use: page, label = root
WRONG = {(p, a): b for p, a, b in (x.split() for x in '''27 ءرنب رنب|73 لحو لحي|104 لحو لحي|160 روب ريب|171 حيل حول|15 ءزر وزر|59 ضنو ضني|63 حرو حرر|64 رقي رقق|79 كرر كور|87 نطط نطو|87 لطي ملط|87 جير جور
90 وطط وطء|90 حرو حري|98 عري عور|108 عري عور|112 خلو خلي|154 كرو كري|129 كوو كوي|159 جعع جعو|111 ثألل ثءل'''.replace('\n', '|').split('|'))}


def loose(k):
    return ''.join('و' if c in 'اويء' else c for c in k)


def cost(key, word):
    """How far the word is from the root (0 is the bare root), None if it cannot come from it."""
    w = letters(word).translate(HAMZA)
    best = None
    for art in ('ال', 'لل', ''):
        for tail in TAILS:
            x = w[len(art):len(w) - len(tail)]
            if not w.startswith(art) or not w.endswith(tail) or len(x) < 2:
                continue
            for c, r in stems(x):
                if len(r) == len(key) and loose(r) == loose(key):
                    c += (0.5 if tail else 0) + (0 if r == key else 0.3)
                    best = c if best is None else min(best, c)
    return best if best is not None and best <= 4 else None


def spells(key, word):
    """The strong letters stand in the word in order and little else does: يتهافت for هفت."""
    strong, w = [c for c in key if c not in WEAK], letters(word).translate(HAMZA)
    it = iter(w)
    return len(strong) > 1 and len(strong) >= len(key) - 1 and len(w) <= len(key) + 6 and all(c in it for c in strong)


def forms(word):
    """The word, then without و / ف, then without ب ل ك."""
    out = [word]
    for rx in (CONJ, PREP):
        out += [y for x in out[-2:] for y in [rx.sub('', x)] if y != x and len(letters(y)) > 1]
    return out


def find_head(root, text):
    """The first word of the paragraph that comes from the root."""
    key = root_key(root)
    words = [re.sub(rf'^[^ء-ي]+|[^ء-ي{DI}]+$', '', w) for w in re.sub(r'\[[^\]]*\]', ' ', text).split()]
    words = [w for w in words if letters(w) and strip(w) not in STOP]
    for w in words:
        good = [(c + 0.2 * i + 3 * (i > 0 and letters(w)[0] == key[0] and letters(w)[1] != key[0]), i, x) for i, x in enumerate(forms(w)) for c in [cost(key, x)] if c is not None]
        if good:
            head = min(good)[2]
            return re.sub(rf'^ل[{DI}]*(?=ل)', 'ا', head) if head.startswith('ل') and strip(w).lstrip('وف').startswith('لل') and key[:1] != 'ل' else head
    return next((CONJ.sub('', w) if key[0] not in 'وف' else w for w in words if spells(key, w)), None)


def printed(head, text):
    """The head as it stands in the paragraph, with its vowels."""
    m = re.search(' ?'.join(f'{c}[{DI}ـ]*' if c != ' ' else r'\s+' for c in head).replace(r' ?\s+ ?', r'\s+'), text)
    return m.group() if m else head


def opening(text):
    """The first words without vowels, honorifics or marks."""
    return ' '.join(re.sub(r'[^ء-ي ]', ' ', strip(text)).split())


def talaba(book):
    text, chapter = book.text, None
    fix = [(k.split(' ', 1), v.strip()) for k, v in (x.split(' = ') for x in FIX.strip().splitlines())]
    titles = {m.end(): m for m in TITLE.finditer(text)}
    marks = [(m.start(), 'title', m) for m in titles.values()] + [(m.start(), 'para', m) for m in PARA.finditer(text)]
    marks.sort(key=lambda x: (x[0], x[1] == 'para'))
    for i, (at, kind, m) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        if kind == 'title':
            chapter = title_of(m.group(1))
            if chapter == 'كتاب الرجوع':
                chapter += ' عن الشهادات'          # the label cut the title in two
            if 'مقدمة' in chapter:
                yield dict(entry(at, m.end(), chapter, None, chapter), section=True)
            else:
                yield entry(at, m.end(), None, None, chapter)
            continue
        if chapter and 'مقدمة' in chapter:
            continue
        body = text[m.end():end]
        start = m.start() + len(m.group()) - len(m.group().lstrip(' \u2028'))
        page, label = str(book.loc(start)[1]), letters(m.group(1) or m.group(2) or '')      # of two labels the first is right
        first = opening(body)
        hand = next((v for (p, w), v in fix if p == page and (first + ' ').startswith(w.strip() + ' ')), None)
        if hand == '+':
            continue
        if hand:
            head, root = hand.split('|')
            head, root = printed(head, body), None if root == '-' else root
        else:
            root = WRONG.get((page, label), label) or None
            head = root and find_head(root, body) or printed(' '.join(first.split()[:3]), body)
        yield dict(entry(start, m.end() + len(re.match(r'[ .\u2028]*', body).group()), head, root, chapter), inferred=bool(root))


def prepare(text, notes):
    """Two labels lost their brackets, and one page its quotation marks."""
    text = re.sub(r'^ع ف و\):', '\n(ع ف و):', text.replace('&quot;', '"').lstrip())
    return re.sub(rf'^س[{DI}]*ل[{DI}]*ع[{DI}]*:', '\n(س ل ع):', text, flags=re.M)
