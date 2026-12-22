"""كتاب الجيم لأبي عمرو الشيباني: statements under the first letter of the root, in no order inside the chapter.

'وقال الكلابي: زلَّم السهم: إذا...' : each statement is a line of the source, and the verses after it belong to it.
An entry is one statement, with its whole text (the speaker too); the head is the word it explains. The author names no
roots: ours is the attested root of the chapter's letter that fits the head best, helped by the statement's other words.
"""
import json
import re
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from arabic import DIAC, HAMZA, LETTER_NAMES, WEAK, letters, root_key, strip
from parsers import AR, DI, MARK, entry, without_suffix
from roots import EXPLICIT, stems

ORDERED = EXPLICIT + ('tahdhib', 'ayn', 'jamhara', 'muhit', 'mujmal')
NAMES = '|'.join(sorted(LETTER_NAMES, key=len, reverse=True))
TITLE = re.compile(rf'(?:هذا )?(?:بقية )?(?:ومن )?(?:باب|كتاب) (?:من |حروف )?({NAMES})(?: المعجمة)?(?: أيضا ?:)?(?: من النسخة الثانية| من أصل أبي عمرو(?: نفسه)?)?(?= |$)')
# the copyist's lines between the chapters
COPYIST = re.compile(rf'(?:هذا |ذا )?(?:آخر (?:باب |كتاب )?(?:{NAMES})(?: المعجمة| والحمد.*)?$|آخر ما وجدت|بسم الله الرحمن|جزء من كتاب الجيم|الجزء \S+ من (?:كتاب )?الجيم|تم باب|تمت الياء|فيه الحاء من الأصل|وهذا أول الفاء عند السكري|قوبل به الأصل)')
SAY = r'(?:[وف]?(?:قال|قالت|قالوا|قالا|أنشد|أنشدني|أنشدنا|يقال|يقول|يقولون|تقول|نقول|قيل|يقال له|يقال لها))'
STOP = set('''إذا إذ أن إن أي أو أم ألا إلا إلى أنه إنه أنها إنها أنك إنك إني أني إنهم أنهم أيضا أنا أنت أنتم إنما أيضًا ابن أبو أبي أبا أهل أحد أول آخر الآخر أكثر أشد أبدا إياه أين أما الأرض الإبل إبل
بعد بين بعض بعضهم بعضها بعضه به بها بهم بي بك بل بن بني بنو بلا بما بأن تحت تلك تقول ثم حتى حين حيث حول حسن خير دون ذلك ذاك ذا ذات ذو ذي ذهب رجل الرجل رجلا الرجال شيء شيئا الشيء على عليه عليها عليك
عن عنه عنها عند عنده عليهم علي عنك غير غيره في فيه فيها فلان فلانا فلانة فهو فهي فإذا فقال فما قد قال قوم القوم قول قوله قيل قبل قلت كان كانت كما كل كلها كله كذا كيف كأنه كأن كأنها كذلك كانوا لا لم له لها لهم لي لك ليس ليست لما لو لأن لقد
ما من منه منها منهم مع معه مثل مثله مثلها ما ماء الماء متى مما منك منا نحو نقول نفسه قالت وفيها الناس الناقة هذا هذه هو هي هم هل هؤلاء هذان هنا وهو وهي وذلك وقد وما واحد الواحد الواحدة واحدة واحدتها واحدها وقال ولا ولم ومن وإذا وإنه وأنه يا يكون يقال يوم اليوم يقول والله الله للرجل للناقة'''.split())
TOKEN = re.compile(rf'[{AR}{DI}ـ]+')
CUT = re.compile(r'[:؛.؟!]|(?<=\S)،| (?=(?:إذا|أي) )')
PRON = ('هما', 'كما', 'ها', 'هم', 'هن', 'كم', 'نا', 'ني', 'وا', 'ته', 'تها', 'تهم', 'ت', 'تم', 'ه', 'ك', 'ون', 'تا')
JOIN = {'': 0, 'و': 0.6, 'ف': 0.6, 'ل': 0.7, 'ب': 0.7, 'ك': 1, 'س': 1.2, 'ول': 1, 'فل': 1.2, 'لم': 2, 'وب': 1, 'ن': 1.2}


@lru_cache(None)
def attested():
    """root -> number of dictionaries that print it, two at least (one for longer roots)."""
    data = Path(__file__).resolve().parent.parent / 'data' / 'roots.json'
    count = Counter()
    for r, books in json.loads(data.read_text(encoding='utf-8')).items():
        n = sum(b in ORDERED for b in books)
        k = root_key(r)
        if 3 <= len(k) <= 6 and 'ا' not in k and n >= (2 if len(k) == 3 else 1):
            count[k] = max(count[k], n)
    for k in [k for k in count if len(k) == 4 and k[2] in 'وي' and k[:2] + k[3] in count and count[k] < 4]:
        del count[k]                                                          # 'صنيع' is a word of صنع
    return count


@lru_cache(None)
def fits(word, letter):
    """{root: cost} for the attested roots of the letter that the word may come from."""
    w = letters(word).translate(HAMZA)
    out = {}
    if w in PLAIN or len(w) < 2:
        return out
    known = attested()
    for j, jc in JOIN.items():
        if not w.startswith(j) or len(w) - len(j) < 2:
            continue
        x = w[len(j):]
        if x.startswith('ال') and len(x) > 3:
            tries = [(x[2:], jc)]
        elif j in ('ل', 'ول', 'فل') and x.startswith('ل') and len(x) > 3:      # للـ
            tries = [(x[1:], jc), (x, jc + 1)]
        else:
            tries = [(x, jc)] + [(x[:-len(p)], jc + (0.2 if p == 'ت' else 0.5)) for p in PRON if x.endswith(p) and len(x) - len(p) >= 2]
        for t, tc in tries:
            if re.search('\u064b\u0651?ا$', word) and t.endswith('ا'):          # خدًّا
                t = t[:-1]
            t = re.sub('(?<=ا)ء(?=[^اوي]ه?$)', '', t)                             # الرجائز
            hollow = re.fullmatch('[ءام](.)تا(.)', t)                             # الملتاح
            open_end = re.fullmatch('(?:[ءاتيمن]{0,2})(.)ا(.)(?:[اي]ه?)', t)      # المعاناة، الكابية
            for c, r in stems(t):
                if r[0] == letter and r in known:
                    if len(r) > 3 and re.match('[ءام]?' + r[0] + 'ت', t) and r[1] != 'ت':      # ارتجعنا is not from رجعن
                        continue
                    c += tc - 0.7 * (len(r) - 3) - 0.04 * known[r]
                    if len(r) == 3:
                        c -= 0.5 if r in t and (r[1] in 'وي' or r[2] in 'وي') else 0                # الحوساء: the و is there
                        c -= 0.9 if open_end and open_end.groups() == (r[0], r[1]) and r[2] in 'وي' else 0
                        c -= 1.4 if hollow and hollow.groups() == (r[0], r[2]) and r[1] in 'وي' else 0
                    if x[-1:] == 'ه' and word.rstrip('\u064b\u064c\u064d\u064e\u064f\u0650\u0652')[-1:] == 'ة' and r[-1] == 'ه' and x.count('ه') == 1:
                        continue                                              # the ة is no radical
                    if len(r) == 3 and r[1] == r[2]:                          # شدّ
                        c -= 1.0 if r[1] + '\u0651' in DOUBLED.sub(r'\1\2', word) else 0
                    if r[-1] == 'ء' and t.endswith('اء'):                     # دفواء
                        c += 0.8
                    if c < out.get(r, 9):
                        out[r] = c
    return {r: c for r, c in out.items() if c <= 3.2}


DOUBLED = re.compile('([ء-ي])[\u064b-\u0650\u0652]*(\u0651)')
LOG = None
PLAIN = {letters(w).translate(HAMZA) for w in STOP}


def first(term):
    w = re.sub('^و?ال', '', letters(term.split()[0]).translate(HAMZA))
    return 'ء' if w[:1] == 'ا' else w[:1]


def density(s):
    return len(DIAC.findall(s)) / max(len(letters(s)), 1)


def explained(text, letter):
    """(root, offset, end, in the first clause) of the word a statement explains, or None."""
    cut = CUT.search(text, 1)
    while cut and (len(text[:cut.start()].split()) < 1 or re.fullmatch(rf'[ ،:]*(?:{SAY}|هو|هي|قوله)(?: ل\S+)?', strip(text[:cut.start()]))):
        cut = CUT.search(text, cut.end() + 1)
    limit = cut.start() if cut else len(text)
    toks = [(m.start(), m.end(), m.group()) for m in TOKEN.finditer(text)][:45]
    base = density(text)
    best, support, early = {}, defaultdict(set), {}
    for i, (a, b, w) in enumerate(toks):
        for r, c in fits(w, letter).items():
            support[r].add(letters(w))
            c += 0.12 * min(i, 12) + (0 if a < limit else 2.2) - (0.4 if abs(b - limit) < 2 else 0)
            c -= max(-0.6, min(1.2, 1.6 * (density(w) - base)))
            c -= 0.9 if i == 0 and re.match('و?ال', strip(w)) else 0
            if c < best.get(r, (99,))[0]:
                best[r] = (c, a, b, a < limit)
            if a < limit:
                early.setdefault(r, (a, b, letters(w)))
    if not best:
        return None
    rank = sorted((c - 0.6 * min(len(support[r]) - 1, 3), r) for r, (c, *_) in best.items())
    if rank[0][0] > 5:
        return None
    r = rank[0][1]
    _, a, b, near = best[r]
    same = a
    # two roots fit the same word equally well: no root rather than a guess
    rival = [q for s, q in rank[1:] if s - rank[0][0] < 0.12 and best[q][1] == same]
    weak = [i for i in (1, 2) if len(r) == 3 and r[i] in 'وي']
    if len(rival) == 1 and any(rival[0] == r[:i] + ('و' if r[i] == 'ي' else 'ي') + r[i + 1:] for i in weak):
        i = next(i for i in weak if rival[0][i] != r[i])                     # و or ي: build.py settles it from the other books
        r, rival = r[:i] + 'ا' + r[i + 1:], []
    sure = not rival
    if rival and LOG is not None:
        LOG.append((text[a:b], r, rival))
    if near and not text[b:].lstrip().startswith(':'):                    # 'ضنأت المرأة ضنوءًا': the first of its words
        a, b, _ = early.get(r) or early[rank[0][1]]
    return r if sure else None, a, b, near


def speakers(lines):
    """Names that stand often between قال and its colon."""
    count = Counter(strip(m.group(1)) for _, l in lines for m in [re.match(r'و?(?:قال|قالت) ([^:.،؛]{2,40}?) ?:', strip(l))] if m)
    return {s for s, n in count.items() if n >= 3}


def spoken(line, names, letter):
    """Length of 'وقال فلان:' at the start of the line, and whether it was there."""
    m = re.match(rf'[ ،]*(?:[وف]?[ق][{DI}]*ا[{DI}]*ل[{DI}]*(?:ت[{DI}]*|وا)?|[وف]?[أا][{DI}]*ن[{DI}]*ش[{DI}]*د[{DI}]*(?:ني|نا)?)(?= |:|$)', line)
    if not m:
        n = re.match(rf'[ ،]*{SAY}(?= |:)', line)
        return (n.end(), True) if n else (0, False)
    end = m.end()
    topic = re.match(rf' (?:[^:]* )?ف[{DI}]*ي[{DI}]* (?=["« ]*[^ :]+["» ]*:$)', line[end:])      # 'وقال كعب في الرجم:'
    if topic:
        return end + topic.end(), True
    name = re.match(r' ([^:.؛]{2,60}?) ?:', line[end:])
    if name:
        s = strip(name.group(1)).strip()
        first = s.split()[0].strip('،')
        nisba = re.fullmatch(r'ال\S+(?:ي|ية)|\S+ي', first) and len(s.split()) <= 4
        if s in names or first in ('أبو', 'ابن', 'أبي', 'بعض', 'بعضهم', 'غيره', 'الآخر', 'آخر', 'أيضا', 'رجل', 'الشاعر', 'الراجز') or (nisba and (letters(first)[2:3].translate(HAMZA) != letter or len(s.split()) > 1)):
            end += name.end()
    return end, True


def opening(rest, off):
    """The first clause as a head when no word of the chapter's letter is found: (offset, end)."""
    m = re.match(rf'[ :،]*(?:(?:{SAY}|قد|هذا|هذه)[ :]+)*', rest)
    a = m.end()
    cut = CUT.search(rest, a + 1)
    words = list(re.finditer(r'\S+', rest[a:cut.start() if cut else len(rest)]))[:4]
    return (off + a, off + a + words[-1].end()) if words else (off, off + len(rest))


def pieces(text, a, b):
    """Offsets inside a line where another statement may begin."""
    return [a + m.end() for m in re.finditer(rf'[.؟!] (?=و?(?:{SAY})[ :]|و?ال[{AR}{DI}]+[ :،])', text[a:b])]


NEXT = re.compile(rf'(?<=\S) (?=وقال(?: [^ :.]+){{0,2}} ?: ?ال[{AR}]+(?: [^ :.]+){{0,3}} ?[:.])|(?<=\S) (?=وقال(?: [^ :.]+){{1,3}} في ال[{AR}]+ ?:)|(?<=[^\s:؛.،]) (?=وقال: ?[^ ]+ [^ ]+(?!.* \.\.\. ))')      # 'وقال: الصعف: ...'
TERM = re.compile(rf'و?ال[{AR}]+(?:،? [^ :.،]+){{0,4}} ?:|و?[{AR}]+ ?:')


def glued(text, a, line):
    """Places inside a line where 'وقال: الكلمة:' plainly opens another statement."""
    plain, at = strip(line), [i for i, c in enumerate(line) if not DIAC.match(c)]
    return [a + at[m.end()] for m in NEXT.finditer(plain)]


def whole_book(book):
    text = book.text
    lines = []
    pages = set(book.starts)
    for m in re.finditer(r'[^\u2028]+', text):
        a, end = m.start(), m.end()
        for p in [q for q in book.starts if a < q < end] if end - a > 1 else ():      # a page turn is a line break too
            lines.append((a, text[a:p]))
            a = p
        lines.append((a, text[a:end]))
    lines = [(a + len(l) - len(l.lstrip(' \u200c')), l.strip(' \u200c')) for a, l in lines if l.strip(' \u200c')]
    split = []
    for a, line in lines:
        marks = [a, *glued(text, a, line), a + len(line)]
        split += [(p, text[p:q].rstrip()) for p, q in zip(marks, marks[1:])]
    lines = split
    names = speakers(lines)
    chapter = letter = None
    fresh, verse, before, prose = True, False, '', ''

    for n, (a, line) in enumerate(lines):
        plain = strip(line)
        t = TITLE.match(plain)
        if t:
            letter = LETTER_NAMES[t.group(1)].translate(HAMZA)
            chapter = 'باب ' + t.group(1)
            yield entry(a, a, None, None, chapter)
            skip = re.match(r'(?:\S+\s*){%d}' % len(t.group().split()), line).end()
            a, line, fresh, before, prose, verse = a + skip, line[skip:], True, '', '', False
            if not line:
                continue
        elif COPYIST.match(plain):
            yield entry(a, a, None, None, chapter)
            fresh, before, verse = True, '', False
            continue
        said, says = spoken(line, names, letter)
        broken = a in pages and before and not says and not TERM.match(plain) and not re.search(r'[.:؟!"]$', before)   # the page cut the sentence
        rest = line[said:]
        poem = ' ... ' in rest and not re.search(r':.* \.\.\. ', rest)
        if verse and not says and ':' not in line and not line.endswith('.'):
            poem = True
        joined = not fresh and (before.endswith(':') or broken or poem or len(letters(rest)) < 2)
        after_verse = verse
        verse = poem or (before.endswith(':') and not re.search('[.:]$', line))
        before = line
        if joined:
            prose += ' ' + line
            continue
        found = explained(rest, letter)
        names_only = says and re.search(r'^[^:]*[:.]$', plain) and (line.endswith(':') or n + 1 < len(lines) and ' ... ' in lines[n + 1][1])
        if names_only and not fresh and len(letters(rest)) and not re.search(r' في ["« ]*[^ :]+["» ]*:$', plain) and re.match('و?(?:قال|أنشد)', plain) and (not found or line.endswith(':') and len(rest[:found[1]].split()) > 5 or len(rest.split()) <= 3 and ' في ' not in plain and not re.search(' ال', plain)):
            prose += ' ' + line                                                         # 'وقال بشر بن أبي خازم:' and his verse
            continue
        if not says and not fresh:
            # a line without 'قال' opens a statement only when it names its word at once
            term = TERM.match(plain)
            new = term and (plain.startswith('وال') or plain.startswith('ال') and not after_verse or first(term.group()) == letter)
            ok = new or found and found[3] and len(rest[:found[1]].split()) <= 2 and CUT.search(rest) and not re.match('و?(?:هو|هي|هم|أي|يعني|ذلك|ذاك|قوله|كذلك|منه|لا|لم|ليس|يريد)[ :،]', plain)
            word = letters(rest[found[1]:found[2]]) if found else letters(plain.split()[0])
            word = re.sub('^و?ال', '', word)
            if ok and after_verse and (word in letters(prose) and not re.match('و', plain) or re.match('أي|يعني|يريد|قوله|الواحد|واحد', plain)):
                ok = False                                                              # glosses a word of the verse
            if not ok:
                prose += ' ' + line
                continue
        elif not fresh and after_verse and not found and re.match('(?:قال|يقول|يقال)[ :]', plain):
            prose += ' ' + line                                                         # 'قال: ...' explains the verse
            continue
        fresh, prose = False, line
        cuts = [a]
        seen = {found and found[0]}
        for p in pieces(text, a, a + len(line)):                                        # more statements in the same line
            part = line[p - a:]
            s, _ = spoken(part, names, letter)
            f = explained(re.split(r'(?<=[.]) ', part[s:])[0], letter)
            if f and f[0] and f[0] not in seen and f[3] and len(part[s:s + f[1]].split()) <= 2 and re.match(r'[^:.]{0,30}: *\S', part[s + f[1]:]):
                seen.add(f[0])
                cuts.append(p)
        for i, c in enumerate(cuts):
            stop = cuts[i + 1] if i + 1 < len(cuts) else a + len(line)
            s, _ = spoken(text[c:stop], names, letter)
            o = c + s
            f = explained(text[o:stop], letter)
            term = TERM.match(strip(text[o:stop]).lstrip(' :'))
            if f and not f[3] and term and first(term.group()) == letter:                   # a word we cannot place, before the colon
                f = None
            h = (o + f[1], o + f[2]) if f else opening(text[o:stop], o)
            r = f and f[0]
            head = re.sub(rf'^و[{DI}]*(?=ال)', '', text[h[0]:h[1]].strip(' :،.؛"'))
            yield dict(entry(c, c, head or line[:20], r, chapter), inferred=bool(r))


def jim(book):
    return without_suffix(whole_book(book), 'ت')
