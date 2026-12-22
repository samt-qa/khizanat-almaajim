"""غريب القرآن لابن قتيبة: Quranic phrases sura by sura, one line per phrase: '٤٢- ﴿الشُّقَّةُ﴾ السَّفَر.'

A phrase is a head when it opens a line, in ﴿ ﴾ or ( ); the verse is kept in the chapter: 'سورة التوبة: 42'. A line in
﴿ ﴾ without a number goes on with the verse above it; one in ( ) often belongs to the next verse, so it names the sura alone. A quotation that a line before announces ('ومنه قوله:') is evidence, not a head.
Two opening chapters, on God's names and on common words, number their articles instead; that number is not kept.
The author names no roots: ours are in qutayba_roots.json.
"""
import json
import re
from pathlib import Path

from arabic import strip
from parsers import MARK, entry

TABLE = Path(__file__).with_name('qutayba_roots.json')
ROOTS = {h: r for r, hs in json.loads(TABLE.read_text(encoding='utf-8')).items() for h in hs} if TABLE.exists() else {}
NUMBER = r'[٠-٩]+(?: ?[-،و]+ ?[٠-٩]+)*'
PHRASE = r'(?:﴿([^﴾]*)﴾|\(([^()]*)\))'
LEAD = r'(?:(?:ثم|وأما|وكذلك|وكذا)?،? ?(?:و?قوله|قال|ابتدأ فقال|استأنف، فقال|وكذلك)?(?: تعالى| ﷿)?:? ?)'
NUMBERED = re.compile(rf'({NUMBER}) ?-? ?([^﴿(]{{0,70}}?){PHRASE}')
PLAIN = re.compile(rf'()(\[?و?|{LEAD}){PHRASE}')
EMPTY = re.compile(r'[\[ ]*(?:و|و?\[?قوله\]?(?: تعالى| ﷿)?)?[: ]*')      # nothing is lost with these words
ASIDE = re.compile(r'و?\((?:قال|أحدهما|الآخر|أي)\b|و?\([^()]*\) \[?أيضا')
# quotations that open a line but only serve the phrase before them
EVIDENCE = '''لم يتسنه|انظر كيف ضربوا لك الأمثال|ولما بلغ أشده واستوى|في البحر|من قبل أن يتماسا|في|السماوات والأرض يمرون عليها وهم عنها معرضون
ورجلا سالما لرجل'''.replace('\n', '|').split('|')
# phrases explained in the same line as the one before them
SECOND = set('''وطعامه|وللسيارة|غزى|خلالكم|إن صلاتك سكن لهم|درجة|وطمعا|وفرادى|وآثارهم|فكان من المدحضين|المنشآت|يبصرونهم|وحقت|عرفا|صرحا|وقيل من راق
حبل من مسد|وقلن قولا معروفا|إلا سنت الأولين|حتى أنسوكم ذكري|تبينت الجن|قالوا أنؤمن كما آمن السفهاء|لم يذهبوا حتى يستأذنوه|أن كذبوا بآيات الله|كان مقداره'''.replace('\n', '|').split('|'))
OPENING = re.compile(r'[٠-٩]+ ?- (?:(?:ومن صفاته|ومِثلُ البارئ):? |و(?=["ا]))?(ما جاء على "[^"]*"(?: بمعنى "[^"]*")?|"[^"]*"|الإلحادُ في أسمائه|[^:]*)')
WESTERN = str.maketrans('٠١٢٣٤٥٦٧٨٩', '0123456789')


def prepare(text, notes):
    """Page text without the rows of stars, the copyist's closing line, a page number and a verse number left inside the text."""
    text = text.replace('كثيرٍ". ٥٤١ وأحسَِبُهُ', 'كثيرٍ". وأحسَِبُهُ').replace(' [٢٤]﴾', '﴾')
    text = re.sub(r'^ ?\* \* \* ?$\n?', '', text, flags=re.M)
    return re.sub(r'\s*والحمد لله وحده\.\s*﴿تم الكتاب.*', '', text, flags=re.S)


def key(head):
    return ' '.join(re.sub('[^ء-ي ]', '', strip(head)).split())


def verse(number):
    return re.sub(r' ?[،و] ?', '، ', number.translate(WESTERN)).replace(' -', '-').replace('- ', '-')


def lines(book, a, b):
    """(start, end) of each printed line; a page turn also starts one."""
    cuts = sorted({a, *(a + m.end() for m in re.finditer(r'\u2028 ?', book.text[a:b])), *(s for s in book.starts if a < s < b)})
    return list(zip(cuts, cuts[1:] + [b]))


def found(m, at):
    """(start, body, head) of a match: words before the phrase stay in the text unless they say nothing."""
    head = m.group(3) if m.group(3) is not None else m.group(4)
    body = m.end() if EMPTY.fullmatch(m.group(2)) and '[' not in m.group(2) else m.start(2)
    return at + m.start(), at + body, head


def qutayba(book):
    book.where = [(v, 284 if i and p == 234 and book.where[i - 1][1] > 234 else p) for i, (v, p) in enumerate(book.where)]     # misprint
    text = book.text
    for n, (a, b) in enumerate(book.segments()):
        eol = text.index('\u2028', a)
        title = ' '.join(strip(re.sub(r'\([^)]*\)', '', text[a:eol])).split())
        top = a - len(MARK)
        if n == 0:
            yield entry(top, eol, 'مقدمة المصنف')
            continue
        if n == 1:                                                  # أسماء الله
            yield entry(top, eol, None, None, title)
            for s, e in lines(book, eol, b):
                m = OPENING.match(text[s:e])
                if m:
                    h = re.sub(r'^"([^"]*)"$', r'\1', m.group(1).strip())
                    yield rooted(entry(s, s + re.match(r'[٠-٩]+ ?- ', m.group()).end(), h, None, title))
            continue
        hits, now, before, bare = [], None, '', False
        for s, e in lines(book, eol, b):
            line = text[s:e]
            m = NUMBERED.match(line)
            if not m and not bare and not re.search(r'(?::|قوله|قال) *$', before) and not ASIDE.match(line):
                m = PLAIN.match(line)
                if m and (n == 2 or key(m.group(3) or m.group(4)) in EVIDENCE or not strip(line[m.end():]).strip(' .\u2028') and text[e:e + 3] != 'أي'):
                    m = None
            if m:
                now = verse(m.group(1)) if m.group(1) else now
                hits.append((*found(m, s), now if m.group(1) or m.group(4) is None else None))
                if n > 2:
                    hits += [(s + x.start(), s + x.end(), x.group(1), now) for x in re.finditer(r'و?﴿([^﴾]*)﴾', line) if x.start() >= m.end() and key(x.group(1)) in SECOND]
            bare = bool(m) and not strip(line[m.end():]).strip(' .\u2028') and text[e:e + 3] == 'ثم '
            before = line.rstrip(' \u2028') or before
        first = hits[0][0] if hits else b
        lead = text[eol:first].strip(' \u2028')
        yield entry(top, eol, title if lead else None, None, title)      # 'مدنية كلها'
        for s, body, h, v in hits:
            body += len(re.match(r'[ :؛،.؟!]*', text[body:]).group())
            yield rooted(entry(s, body, h, None, f'{title}: {v}' if v and n > 2 else title))
    m = re.search(r'\(قال أبو محمد\): ', text[a:])
    yield entry(a + m.start(), a + m.start(), 'خاتمة')


def rooted(e):
    r = ROOTS.get(key(e['head']))
    return dict(e, root=r, inferred=bool(r))
