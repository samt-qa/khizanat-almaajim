"""المطلع على ألفاظ المقنع: 'قوله: "كالطحلب": الطحلب: ...', chapter by chapter, then the lives of the persons named in المقنع.

Every line that opens with 'قوله', a quoted word or a defined word starts an entry. The author gives no roots:
ours are in mutli_roots.json, keyed by the head as the book prints it.
"""
import json
import re
from pathlib import Path

from arabic import letters, strip
from parsers import AR, DI, MARK, W, entry

BR = '\u2028'
ROOTS = {h: r for r, hs in json.loads(Path(__file__).with_name('mutli_roots.json').read_text(encoding='utf-8')).items() for h in hs}

METRE = r'(?:طويل|بسيط|كامل|وافر|رجز|خفيف|متقارب|رمل|سريع|منسرح|مديد|هزج|متدارك)'


def prepare(text, notes):
    """Take out what the modern editors added: note numbers, names of metres, 'مدخل', the copyist's closing lines."""
    text = re.sub(' ?[٠-٩]+', '', text)                      # the author writes every number in words
    text = re.sub(rf' ?(?:"من (?:مجزوء )?ال{METRE}"|من "ال{METRE}")', '', text)
    text = re.sub(rf'{MARK}(ك[{DI}]*تاب[^\n]*)\n{MARK}مدخل *\n\.\.\.\n *ك[{DI}]*تاب[^\n]*', MARK + r'\1', text)
    text = text.replace(f'بسم الله الرحمن الرحيم\n"{MARK}مقدمة المؤلف "', f'{MARK}مقدمة المؤلف\nبسم الله الرحمن الرحيم')
    text = re.sub(rf'({MARK}باب ذكر ما في الكتاب من الأسماء *\n)({MARK}النبي ﷺ *)\n\.\.\.\n[^\n]*\n(فنبدأ بذكر:)\n[^\n]*', r'\1\2\n\3 النبي ﷺ', text)
    return re.sub(r'وفرغ من كتابته العبد محمد بن عيسى.*', '', text, flags=re.S)


QUOTED = re.compile(r'[^"﴿﴾]{1,160}')
SAYS = re.compile(rf'[" :]*(?:و?قول(?:هم|ه)|قول|وله|قنا)(?: ﷺ| بعد| هنا)?[: "،]*(?=["﴿ {AR}])')      # 'قول' 'وله' 'قنا' are slips of the edition
# a quoted word on a line of its own: '"والوسيلة": منزلة', 'و"أكبر" أفعل تفضيل', 'وأما "الفرجة" بمعنى'
QUOTE = re.compile(r' *(?:و?أما |فمنها |ومنها |و|- )?" ?(?!فقه اللغة|المستوعب|المشارق|المَشَارِق|ما"|من )([^"]{1,60}?) ?" ?:?')
EXPLAIN = (r'فَبِفَتْحِ|ف?(?:جمع|مصدر|اسم|معروف\w*|واحد\w*|في اللغة|في الأصل|في عرف|في الطلاق|لغة|شرعا|تقدم|هو|هي|وهو|وهي|فهو|فهي|أصل\w*|مقصور\w*|ممدود\w*|مشدد\w*|بوزن|ب?ضم|ب?فتح|ب?كسر|بسكون|بالضم'
           r'|بالفتح|بالكسر|بالمد|بالنون|بالتحريك|بالنصب|بحذف|حيوان|حيث|يطلق|يذكر\w*|يعبدون|مشتق\w*|فعال|لفظ|نبت|قال|فقال|فلفظ|أفعل|مضارع|علم|فوزن|مأمور|في كلام|بالموحدة|على غاربك|السبع)')
PLAIN = re.compile(rf' *"?((?:- )?[وف]?أما |ثم )?([و]?{W}{{2,14}}(?: {W}+){{0,2}}?)(?= *[:،](?! *{BR})| +[-"]?(?:{EXPLAIN})(?![{AR}]))')
ORDINAL = re.compile(rf' *(?:أحدها|أولها|و?ال(?:أول|ثاني|ثالث|رابع|خامس|سادس|سابع|ثامن|تاسع|عاشر)): "?(ال{W}+)"?:?')
LISTED = set('الرواية الوجه التخريج الاحتمال الخواصل الخواسق الخوارق الخواصر الموارق الخوارم الحوابي العذيرة الخرس الوكيرة النقيعة العقيقة الحذاق المأدبة الوضيمة التحفة'.split())
# words that open a line of the running discussion
GO_ON = set('''الأول الثاني الثالث الرابع الخامس السادس السابع الثامن التاسع العاشر الثانية الثالثة القول الصحيح المشهور المراد المحذوف الفرق الجواب الآخر اللغة الأقصى
الثانيه الثالثه الحكم الدليل الاصل الصواب الظاهر السابعه الرابعه الذي التي الله'''.split())
# (page, first word): the line belongs to the article before it
STAY = {(59, 'الحامل'), (368, 'المشرك'), (468, 'السرعة'), (295, 'البراري'), (504, 'الضار'), (350, 'المحب'), (476, 'السين'), (342, 'وقال'),
        (124, 'الأقصى'), (71, 'المقام'), (454, 'أصل')}
# defined words that have no article
ALSO = set('''ويلملم وقرن ومحسر وبزر وطبرية أكاف ووكاف وفرقعة وتشبيك ومصر ويوم يوم وقنى وتهود وحالة وقاية ومروي باضعتك وقربتك وبائن وخليتك واستبري
وحبلك صداق وأمهات وأكيلة'''.split())
NOT_AMMA = set('بعد معناه غيره غير شهد شروطه سباع ابن إذا إن من ما قوله هذا'.split())


def norm(w):
    return re.sub('^و?ال', '', letters(w)).replace('ة', 'ه').replace('أ', 'ا').replace('إ', 'ا').replace('آ', 'ا')


def head_of(line):
    """(head, length consumed) of an article that starts on this line, or None."""
    m = SAYS.match(line)
    if m:
        rest = line[m.end():]
        verse = re.match(r'﴿([^﴾]*)﴾ *:?', rest)
        q = verse or re.match(r' ?([^":][^"]{0,150}?) ?"[ :،]*', rest) or re.match(r' ?([^:،]{1,60}?) *[:،]', rest)
        return (q.group(1), m.end() + q.end(), 'says') if q else None
    m = ORDINAL.match(line)
    if m and strip(m.group(1)) in LISTED:
        return m.group(1), m.end(), 'ordinal'
    m = QUOTE.match(line)
    if m:
        return m.group(1), m.end(), 'quote'
    m = PLAIN.match(line)
    if m:
        first = strip(m.group(2)).split()[0]
        bare = re.sub('^و(?=ال)', '', first)
        about = m.group(1) and m.group(1).strip() != 'ثم' and bare not in NOT_AMMA
        if (first in ALSO or about or m.group(2) == 'أَيُّ' or bare.startswith('ال')) and bare not in GO_ON:
            head = re.sub(r' (?:شرعا|شرعًا|أيضا|أيضًا|إذا)$', '', m.group(2))
            if first != bare or first in ALSO and first not in ('وقاية', 'وقذ'):
                head = re.sub(rf'^و[{DI}]*', '', head)
            return head, m.end() + len(re.match(r' *:?', line[m.end():]).group()), 'plain'
    return None


def mutli(book, report=None):          # 'until' in catalog.py stops before the editors' closing pages
    text, pages = book.text, set(book.starts)
    begin = text.index(MARK + 'مقدمة المؤلف')
    end = text.index(MARK + 'خاتمة الكتاب والتحقيق')
    lines = sorted({begin} | {m.end() for m in re.finditer(BR, text)} | pages | {m.start() for m in re.finditer(r'(?<=[.،] )قوله: "(?:أَوْ حِكَّةٍ|تتمة الواجب|وانتفاخ البطن)', text)})
    lines = [p for p in lines if begin <= p < end]
    kitab = bab = None
    title, last, lives, before = None, '', False, begin
    for at, stop in zip(lines, lines[1:] + [end]):
        line = text[at:stop].rstrip(BR + ' ')
        ends = strip(text[max(begin, at - 40):at]).rstrip(BR + ' ')[-1:]
        shift = len(line) - len(line.lstrip())
        plain = strip(line).strip(' "')
        if line.lstrip().startswith(MARK) or re.fullmatch(r'فصل(?: في الإمامة)?|(?:باب|كتاب) [^:،."]{3,60}', plain):
            if letters(line) == letters((bab if bab else kitab) or ''):          # the page prints the title twice
                continue
            title = re.sub(r'\s+', ' ', line.replace(MARK, '')).strip(' "')
            if title == 'مقدمة المؤلف':
                yield dict(entry(at, at + len(line), title, None, title), section=True)
                kitab = title
                title = None
            elif lives:
                yield entry(at, at + len(line), title, None, bab)
                title = None
            else:
                if strip(title).startswith('كتاب'):
                    kitab, bab = title, None
                elif strip(title).startswith('باب'):
                    bab = title
                    lives = 'من الأسماء' in title
                else:
                    bab = title
                yield entry(at, at + len(line), None, None, bab or kitab)
            last = ''
            continue
        if not line.strip(' .') or lives:
            if 'فهذا آخر ما تهيأ' in line:
                yield dict(entry(at, at, 'خاتمة المؤلف', None, None), section=True)
            continue
        if title and letters(title).endswith(letters(line)):         # 'كتاب الرضاع' and again 'الرضاع'
            continue
        chapter = ': '.join(filter(None, (kitab, bab)))
        got = head_of(line)
        kind = got[2] if got else None
        at_page = at in pages and text[at - 2:at - 1] != BR
        if got and kind != 'says' and (at_page or kind == 'quote') and ends not in list('.؟!:﴾"') and not title:
            got = None
        if got and kind in ('plain', 'quote') and norm(got[0]) == last and not title:
            got = None
        if got and (book.loc(at)[1], strip(got[0]).split()[0]) in STAY:
            got = None
        if title and not got:                      # the chapter opens without naming its word
            got = title, 0, 'title'
        if report is not None:
            report.append((book.loc(at)[1], kind if got else '-', got[0] if got else None, line[:70]))
        if got:
            head = got[0].strip(' "،:')
            cut = got[1] + len(re.match(r'(?:[ :،]|\.(?=[ :،]*[^ :،.]))*', line[got[1]:]).group())
            e = entry(at, at + cut, head, ROOTS.get(strip(head)), chapter)
            if e['root']:
                e['inferred'] = True
            yield e
            first = re.match(rf'[ "]*({W}+)', text[at + got[1]:])
            last = norm(got[0]) if kind != 'says' else norm(first.group(1)) if first else ''
        title = None
