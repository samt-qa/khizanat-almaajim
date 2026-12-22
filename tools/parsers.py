"""Turn the page text of each dictionary into entries.

Every parser receives a Book (joined text + page map) and yields dicts:
    start, body, head, root (or None), chapter
`start`/`body` are offsets of the entry and of its text in Book.text.
"""
import bisect
import json
import re
from pathlib import Path

from arabic import (HAMZA, LETTER_NAMES, RANK, WEAK, letter_names, letters, root_key, same_letter, sort_rank, spelled, strip)

MARK = '\u200c \u200c'
AR = 'ء-ي'
DI = '\u064b-\u0652\u0670'
W = f'[{AR}{DI}ـ]'
SENT = r'(?:(?<=[.؟!»”"\]\)*…}،؛:]\s)|(?<=^)|(?<=\u200c))'
SECTION = re.compile(r'^[\s\(\[]*(?:هَ?ذَ?ا )?(باب|أبواب|ابواب|فصل|حرف|كتاب|الباب|الثلاثي|الثنائي|الرباعي|الخماسي|انقضى|انتهى|تم|ومن كتاب|من باب|ومن باب|مع)(?=[\s\]\):.،-]|$)')
NOT_ROOT = set('بعضهم وبعضهم غيره وغيره وسلم شمر وكذلك كذلك ليلي وجل قال وقال يقال ويقال قيل وقيل قالوا وقالوا قلت نحو ومنه منه مثل ومثل قوله وقوله تعالي تعالى اي وهو وهي بيت شعر '
               'قالت وقالت فقال انشد وانشد انشدني قول وقول فيقال تقول وتقول نقول يقول ويقول اراد ومعناه معناه '
               'الراجز الشاعر الحديث وفي بعده وبعده وروي ويروي يروي قلنا فقلت فقيل فقالت لقال ذلك كقوله كقولهم قولهم وقولهم'.split())

# real roots among them, accepted when the very next words spell the root
COMMON = set('قول بيت شعر مثل نحو وجل شمر'.split())


class Book:
    def __init__(self, pages, drop=None):
        """pages: (volume, page, text, has_notes)"""
        self.starts, self.where, parts, pos = [], [], [], 0
        for vol, page, text, notes in pages:
            text = clean_page(text, notes, drop)
            text = repair_marks(text)
            self.starts.append(pos)
            self.where.append((vol, page))
            parts.append(text + ' ')
            pos += len(text) + 1
        self.text = ''.join(parts)

    def loc(self, offset):
        return self.where[max(bisect.bisect_right(self.starts, offset) - 1, 0)]

    def segments(self):
        """(start of heading, end) for each piece of text that follows a heading mark."""
        cuts = [m.end() for m in re.finditer(re.escape(MARK), self.text)]
        ends = [c - len(MARK) for c in cuts[1:]] + [len(self.text)]
        return list(zip(cuts, ends))


# the library card may repeat its last line many times, so take everything up to the last one
CARD = re.compile(r'^.{0,9000}النشر بالشاملة ?: ?(?:\d+ [ء-ي\u064b-\u0652 ]+ \d{4})?')


def clean_page(text, has_notes, drop=None):
    text = text.replace('\r', '')
    card = CARD.search(text.replace('\n', ' '))            # same length, so the positions hold
    if card:
        text = text[:card.start()] + ' ' + text[card.end():]
    text = text.replace('\n', ' \u2028 ')                 # a line break survives as a mark of its own
    text = re.sub(r'([هﻫ]) ?ـ(?=[\s\)\]:]|$)', 'ه', text)
    text = re.sub(r' ?⦗ص: ?\d+⦘ ?', ' ', text)              # page turns printed inside the text
    if has_notes:
        text = re.sub(r' ?«\d{1,3}»', '', text)
        text = re.sub(r' ?\(\d{1,3}\)', '', text)
    if drop:
        text = re.sub(drop, '', text)
    return re.sub(r'[ \t\xa0]+', ' ', text)


def repair_marks(text):
    """Heading marks are sometimes planted inside a word that merely contains the root.

    'سَيَ|دْخُلُ ونَ' : restore the word, then mark the real, unvowelled heading on that page.
    """
    out = text
    for m in reversed(list(re.finditer(rf'(?<={W})(?<! [\u064b-\u0652])\u200c \u200c ?({W}+)( ?)({W}*)', text))):
        title = letters(m.group(1))
        before = out[:m.start()]
        after = out[m.end():]
        joined = m.group(1) + (m.group(3) if m.group(2) else '')
        out = before + joined + after
        if len(title) < 2:
            continue
        real = list(re.finditer(rf'(?<=[.؟!»"\]\)…] )(?<!\u200c){title}(?= {W})', out))
        if real:
            p = min((r.start() for r in real), key=lambda x: abs(x - m.start()))
            out = out[:p] + MARK + out[p:]
    return out


def entry(start, body, head, root=None, chapter=None):
    return {'start': start, 'body': body, 'head': head, 'root': root, 'chapter': chapter}


def is_section(seg):
    s = strip(seg[:160]).strip()
    m = SECTION.match(s)
    if m and m.group(1) in ('باب', 'فصل', 'حرف', 'كتاب', 'تم'):
        # these are roots too (بوب، فصل، حرف، كتب): a section names letters or stands alone
        rest = s[m.end():].strip(' ]):.،-')
        first = rest.split()[0] if rest else ''
        return (not rest or first.strip('([])،') in LETTER_NAMES or letter_names(' '.join(rest.split()[:3])) != []
                or first in ('ما', 'من', 'الاختلاف', 'الإختلاف', 'مشكل', 'منه', 'السنين', 'المفردة', 'المفرد', 'الثلاثي', 'الثنائي', 'الرباعي', 'المضاعف', 'في', 'المعتل', 'اللفيف', 'الخماسي', 'كتاب', 'الأسماء'))
    if m:
        return True
    ws = s.strip('([ ').split()
    return bool(ws) and ws[0].strip('،)]') in LETTER_NAMES and (len(ws) < 2 or 'مع' in ws[:3] or len(letter_names(' '.join(ws[:4]))) > 1)


def title_of(seg, limit=60):
    s = re.sub(r'\s+', ' ', strip(seg)).strip(' ()[]')
    s = re.split(r'[\]\)•:.]', s)[0]
    return s[:limit].strip() or None


def run_marked(book, match, split=False):
    """Entries sit at heading marks. match(seg) -> (head, root, consumed, ...) or None.

    split: a marked title that is not a root starts a section of its own instead of joining the previous article.
    """
    chapter = None
    for a, b in book.segments():
        seg = book.text[a:b]
        lead = len(seg) - len(seg.lstrip())
        hit = match(seg[lead:lead + 200])
        if hit and not is_section(seg):
            yield entry(a, a + lead + hit[2], hit[0], hit[1], chapter)
        elif is_section(seg):
            t = re.match(r'\s*(?:\([^()]{3,60}\)|[^()\[\]:]{3,60}?(?=[\[(]))\s*', seg)      # '(فصل الراء مع العين) ربع الرَّبْع'
            chapter = title_of(seg[:t.end()] if t else seg)
            yield entry(a, a, None, None, chapter)
            inner = match(seg[t.end():t.end() + 200]) if t else None
            if inner and inner[1]:
                yield entry(a + t.end(), a + t.end() + inner[2], inner[0], inner[1], chapter)
        elif hit:
            yield entry(a, a + lead + hit[2], hit[0], hit[1], chapter)
        elif split and len(seg.strip()) > 40 and not re.match(r'\s*[\[«{]', seg) and book.text[max(0, a - 12):a - len(MARK)].rstrip()[-1:] != ':':
            chapter = title_of(seg)
            yield entry(a, a, None, None, chapter)


def order_key(root, rhyme_order):
    k = [RANK.get('و' if c in 'ايو' and i == len(root_key(root)) - 1 else c, 0) for i, c in enumerate(root_key(root))]
    return ([k[-1]] + k[:-1]) if rhyme_order else k


def rescue(book, found, rx, rhyme_order=False, extra=None):
    """Heads whose mark was lost: accepted only where they fall in order between their two neighbours.

    extra: a stricter pattern for books that do not keep the order; the next word must spell the root.
    """
    found = sorted(found, key=lambda e: e['start'])
    out = list(found)
    rooted = [e for e in found if e['root'] and len(root_key(e['root'])) >= 2]
    for e, nxt in zip(rooted, rooted[1:]):
        prev, stop = order_key(e['root'], rhyme_order), order_key(nxt['root'], rhyme_order)
        for m in re.finditer(rx, book.text[e['body']:nxt['start']]):
            r = letters(m.group(1)).replace(' ', '')
            if not 3 <= len(r) <= 6 or r.translate(HAMZA) in NOT_ROOT:
                continue
            k = order_key(r, rhyme_order)
            after = book.text[e['body'] + m.end():e['body'] + m.end() + 200]
            # the order of the printed book slips a little: there the next words must spell the root themselves
            close = rhyme_order and k[:2] in (prev[:2], stop[:2]) and r != letters(e['root']) and spelled(r, ' '.join(after.split()[:3]))
            if (prev < k < stop or close) and spelled(r, after):
                off = e['body']
                out.append(entry(off + m.start(1) - 1, off + m.end(), m.group(1), r, e['chapter']))
                prev = max(prev, k)
    if extra:
        taken = {e['start'] for e in out}
        out.sort(key=lambda e: e['start'])
        starts = [e['start'] for e in out]
        for m in re.finditer(extra, book.text):
            i = bisect.bisect_right(starts, m.start(m.lastindex)) - 1
            r, at = letters(m.group(m.lastindex)), m.start(m.lastindex) - 1
            if i < 0 or at in taken or not out[i]['root'] or r.translate(HAMZA) in NOT_ROOT:
                continue
            if at - out[i]['body'] > 0 and first_letter(r[0], out[i]['root'][0]) and spelled(r, ' '.join(book.text[m.end():m.end() + 40].split()[:2])):
                out.append(entry(at, m.end(), m.group(m.lastindex), r, out[i]['chapter']))
    return out


OPENING = re.compile(rf'\s*فصل \S+(?: (?:المهملة|المعجمة|المثناة|المثلثة|الموحدة|المشالة|فوقها|تحتها))* ({W}{{3,12}}) ?:+ ?')
NAME_OF = {v: k for k, v in reversed(LETTER_NAMES.items())}


# --- one function per arrangement -------------------------------------------------

def bracket(book, open, close, split=False):
    """[دأث] text   /   (ج ع ر) text"""
    rx = re.compile(rf'\{open} ?([{AR}{DI} ـ،]{{1,24}}?) ?\{close}? ?\{close} ?:?|\{open} ?([{AR}{DI} ـ]{{1,24}}?) ?:')

    def match(s):
        m = rx.match(s)
        if not m:
            return None
        head = (m.group(1) or m.group(2)).strip()
        if not 2 <= len(letters(head)) <= 7 or is_letter_title(head):
            return None
        return head, letters(head), m.end(), True
    return run_marked(book, match, split)


def is_letter_title(head):
    ws = strip(head).split()
    return any(w in LETTER_NAMES for w in ws) or (ws and ws[0] in ('باب', 'فصل', 'حرف') and len(ws) > 1)


NONJOIN = set('اأإآدذرزوؤءة')


def spaced_root(s):
    """Read a root printed as separate letters.

    Allows 'وع ل' where a non-joining letter swallowed the space, and a stray fatha ('خَ ذ ع ل').
    """
    got, end, n = [], 0, 0
    for m in re.finditer(r'\S+', s):
        raw = m.group().rstrip(':')
        tok = raw.replace('\u064e', '')
        colon = m.group() != raw
        joined = all(c in NONJOIN for c in tok[:-1]) or (len(tok) == 2 and tok[-1] == 'ء')
        if tok and re.fullmatch(f'[{AR}]+', tok) and len(tok) <= 3 and joined \
                and (n < 3 or len(tok) == 1) and n + len(tok) <= 7:
            got.append(tok)
            n += len(tok)
            end = m.end()
            if colon:
                break
            continue
        break
    return (''.join(got), end) if n >= 2 and len(got) >= 2 else (None, 0)


def spaced(book, bare=False):
    """ج د ع text   /   ص د ع: text   /   دسر : text   /   (bare) بزز text"""
    def match(s):
        lead = re.match(r'[\(\[ ]*', s).end()
        s0 = s[lead:]
        root, end = spaced_root(re.sub(r'[\)\]]', ' ', s0[:30]))
        if root:
            tail = re.match(r'[\s:\)\]]*', s0[end:]).end()
            return root, root, lead + end + tail, True
        m = re.match(rf'({W}{{2,14}})', s0)
        if m and letters(m.group(1)) in NOT_ROOT - COMMON:
            return None                                   # 'قال شيخنا: ...' under a chapter title
        m = re.match(rf'([{AR}]{{2,7}})\)? ?: ?', s0)
        if m:
            return m.group(1), m.group(1), lead + m.end(), True
        m = re.match(rf'({W}{{2,14}})\)? ?: ', s0)
        if m:
            k = letters(m.group(1))
            stray = len(m.group(1)) - len(k) <= 1 and 3 <= len(k) <= 6
            return m.group(1), k if stray else None, lead + m.end(), True
        if bare:
            m = re.match(rf'([{AR}َ]{{2,7}})\)? ', s0)
            if m and 2 <= len(letters(m.group(1))) <= 6 and not is_section(s):
                return letters(m.group(1)), letters(m.group(1)), lead + m.end(), True
    return run_marked(book, match)


def firstword(book):
    """دأم text : the first, unvowelled word is the root."""
    def match(s):
        m = re.match(rf'[\(\[]?([{AR}{DI}]{{2,9}})[\)\]]?[ :]+', s)
        if not m or is_section(s):
            return None
        head = m.group(1)
        k = letters(head)
        if not 2 <= len(k) <= 6:
            return None
        return head, k, m.end(), True
    return run_marked(book, match)


def colon(book, words=False):
    """word: text at a heading mark. words: the heads are words, not roots."""
    def match(s):
        m = re.match(rf'([^:\u200c]{{2,60}}?) ?: ?', s)
        if m and not is_section(s) and len(m.group(1).split()) <= 7:
            h = m.group(1).strip()
            k = letters(h)
            return h, (k if not words and ' ' not in h and not k.startswith('ال') and strip(h) == h and 2 <= len(k) <= 5 else None), m.end(), True
    return run_marked(book, match)


def in_order(k):
    """'درف' names letters in the order of the alphabet: the title of a set of permutations."""
    r = [RANK.get(c, 0) for c in k.translate(HAMZA).replace('ه', 'ي')]
    return all(x <= y for x, y in zip(r, r[1:]))


def first_treated(names, text):
    """(root, others) of an article headed by its letters only: '(درف) الدَّفْر: ... والرِّدْف: ...' treats دفر, then ردف."""
    s = strip(text)
    s = re.sub(r'^\W*(?:استعمل\w* (?:من|منه)[^:.]{0,30}: ?)?', '', s)
    s = re.sub(r'^\W*(?:يقال|أما|فأما قولهم|من قولهم|رجل|شاة|مكان|شيء|أمر|يوم|ناقة)\b\W*', '', s)

    def read(w):
        k = letters(w)
        core = re.sub('^و?ال', '', k)
        if 'ه' in names and re.fullmatch('[ء-ي]{2}ة', core) and set(core[:2]) <= set(names):
            return core[:2] + core[1]              # 'الغُصّة' under (صغه) is غصص
        return order_from_word(names, w, 4) if 3 <= len(core) <= 7 else None
    root = next((r for r in map(read, s.split()[:2]) if r), None)
    if not root:
        return None, []
    more = []
    for m in re.finditer(r'(?<=[.\d)] )و((?:ال)?[ء-ي]{3,6})\b', s):
        r = read(m.group(1))
        core = re.sub('^ال', '', m.group(1)).replace('ة', '')
        sure = r in (core, core.replace('ا', '')) if r and any(c in WEAK for c in r) else r and not spelled(root, m.group(1)) and spelled(r, m.group(1))
        if sure and r != root and r not in more:
            more.append(r)
    return root, more


def jamhara(book):
    """(ث ر ك) opens a set of permutations; [كثر] marks each permutation inside it.

    From the letter dal on the title only names the letters, '(درف)', and the articles follow without a mark.
    """
    group = re.compile(rf'\(((?:[{AR}]َ? ?){{2,7}})\)|(?:\[|(?<=[.)] ))([{AR}{DI}]{{3,10}})\] |\[([{AR}]{{3}} [{AR}]{{3}})\] ')
    chapter, found = None, []
    for a, b in book.segments():
        seg = book.text[a:b]
        if is_section(seg):
            chapter = title_of(seg)
            found.append(entry(a, a, None, None, chapter))
        o = re.match(rf'\s*\(?([{AR}]{{2,6}})\)[\s)]*', seg)
        if o and not spaced_root(o.group(1))[0]:
            found.append(dict(entry(a, a + o.end(), o.group(1), o.group(1), chapter), named=True))
        for m in group.finditer(seg):
            if m.group(3):                     # '[مقت قتو]' marks two
                one, two = m.group(3).split()
                found.append(dict(entry(a + m.start(), a + m.end(), one, one, chapter), also=[two]))
                continue
            if m.group(2):
                k = letters(m.group(2))
                plain = m.group(0)[0] == '[' and k == m.group(2)
                if 3 <= len(k) <= 6 and (plain or k != 'يقال' and not k.startswith('وال') and (
                        m.group(0)[0] == '[' or spelled(k, seg[m.end():].split(' ')[0]))):
                    found.append(entry(a + m.start(), a + m.end(), k, k, chapter))
                continue
            root, end = spaced_root(m.group(1))
            if root and end >= len(m.group(1).rstrip()):
                found.append(entry(a + m.start(), a + m.end(), root, root, chapter))
                continue
            k, rest = letters(m.group(1)), seg[m.end():m.end() + 60]
            if m.start() > 3 and len(k) == 3 and ' ' not in m.group(1) and in_order(k) and '/' not in rest[:4] and (
                    re.match(r'[\W]*(?:أهمل|استعمل|مواضع|مضى|أهملت)', strip(rest)) or first_treated(list(k), rest)[0]):
                body = m.end() + re.match(r'[\s)]*', seg[m.end():]).end()
                found.append(dict(entry(a + m.start(), a + body, k, k, chapter), named=True))
    found.sort(key=lambda e: e['start'])
    for i, e in enumerate(found):
        if e.pop('named', None) and len(e['root']) == 3 and in_order(e['root']):
            end = found[i + 1]['start'] if i + 1 < len(found) else len(book.text)
            root, more = first_treated(list(e['root'].translate(HAMZA)), book.text[e['body']:end])
            if root:
                e = dict(e, root=root, head=root, **({'also': more} if more else {}))
        yield e


MISSPELT = {'والجم': 'والجيم', 'والللام': 'واللام', 'والباب': 'والباء'}


def second(s, pos, root):
    """'(ش د ق) و (ش د ق م) الشِّدْقان' announces two roots."""
    m = re.match(rf'\(((?:[{AR}]{{1,2}} )+[{AR}]{{1,2}})\)', s[pos:pos + 20])
    other = letters(m.group(1)) if m else root
    return {'also': [other]} if other != root and other != root[:2] * 2 else {}


def muhkam(book):
    """'الْعين وَالْهَاء وَالْقَاف (ع ه ق)', its permutations 'مقلوبه: (ه ق ع)', and quadriliterals '(غ ر ض ف)'.

    Some volumes name the letters only ('الْعين والطاء وَالدَّال العَطْدُ...'): the order is then read off the first word.
    """
    chapter, double = None, False
    di = f'[{DI}ـ]*'
    turned = re.compile(rf'(?:[(\[]?{di.join("مقلوب")}{di}[هة]{di}[)\] :]*|(?<=[.)] ))(?=[(\[](?:[{AR}]{{1,3}} ){{1,4}}[{AR}]{{1,3}}[)\]] ?({W}{{3,}}))')
    pieces = []
    for a, b in book.segments():         # some volumes print 'مقلوبه: (م ع ض)' and '[ف ر ط م]' within the paragraph
        cuts = [a]
        for m in turned.finditer(book.text, a + 30, b):
            root = after_root(book.text[m.end():m.end() + 40], 0)[0]
            if root and len(root) <= 5 and (letters(m.group()) or spelled(root, m.group(1))) and strip(book.text[a:m.start()]).strip(' \u200c'):
                cuts.append(m.start())
        pieces += zip(cuts, [*cuts[1:], b])
    for a, b in pieces:
        seg = book.text[a:b]
        s = seg.lstrip()
        told = re.search('ثنائي|ثلاثي|رباعي|خماسي|لفيف|تم حرف', strip(s[:120]))
        if told:
            double = told.group() == 'ثنائي'
        off = a + len(seg) - len(s)
        m = re.match(rf'\(?({W}+)[\) :]*', s)
        if m and letters(m.group(1)) in ('مقلوبه', 'مقلوبة'):
            root, end = after_root(s, m.end())
            if root:
                yield dict(entry(a, off + end, root, root, chapter), **second(s, end, root))
                continue
        toks = list(re.finditer(r'\S+', s[:160]))
        names, pos = [], 0
        for t in toks:
            got = letter_names(MISSPELT.get(strip(t.group()), t.group()).strip('()،:.[]'))
            if not got or len(names) >= 4:
                break
            names += got
            pos = t.end()
        if len(names) >= 2:
            root, end = after_root(s, pos)
            if root:
                yield dict(entry(a, off + end, root, root, chapter), **second(s, end, root))
                continue
            rest = s[pos:pos + 40].split()
            if not rest:
                chapter = title_of(s[:pos])
                yield entry(a, a, None, None, chapter)
                continue
            root = order_from_word(names, rest[0], 0 if len(set(names)) == 2 else 4)
            if not root and double and len(names) == 2:      # 'العين والضاد العَضُّ: ...' in the chapter of doubled roots
                root = root_key(''.join(names))
            if root:
                yield entry(a, off + pos, root, root, chapter)
            else:
                chapter = title_of(s[:pos])
                yield entry(a, a, None, None, chapter)
            continue
        root, end = after_root(s, 0)
        if root and len(root) >= 3 and not is_section(seg):
            yield entry(a, off + end, root, root, chapter)
        elif is_section(seg):
            chapter = title_of(seg)
            yield entry(a, a, None, None, chapter)


def order_from_word(names, word, limit=4):
    """Letters {ح ك ذ} + 'كَذَحَتْه' -> كذح ; {ع ج} + 'عَجَّ' -> عجج."""
    from itertools import permutations
    w = letters(word).translate(HAMZA)
    w = w[2:] if w.startswith('ال') and len(w) > 4 else w
    best = None
    for perm_ in sorted(set(permutations(names))):
        i, cost, ok, lost = 0, 0, True, 9
        for at, c in enumerate(perm_):
            j = i
            while j < len(w) and not same_letter(w[j], c):
                j += 1
            if j == len(w):
                if c in WEAK:
                    cost += 3
                    lost = min(lost, at)
                    continue
                ok = False
                break
            cost += j - i
            i = j + 1
        # equal costs: the letters as they stand in the word, not a verb's prefix ت, and a lost weak letter last (خَبَتْ > خبو)
        word_ = ''.join(perm_)
        rank = (cost, root_key(word_) not in root_key(w), w[:1] == 'ت' == perm_[0] and 'ت' in w[1:-1],
                w[-1:] == 'ء' != perm_[-1].translate(HAMZA), -lost, word_)
        if ok and (best is None or rank < best):
            best = rank
    return root_key(best[-1]).replace('ء', 'أ') if best and best[0] <= limit else None


def after_root(s, pos):
    t = s[pos:]
    lead = re.match(r'[\s\(\[:]*', t).end()
    root, end = spaced_root(re.split(r'[\)\]]', t[lead:lead + 30])[0] if re.match(rf'(?:[{AR}َ]{{1,4}} )+[{AR}]{{1,3}} ?[\)\]]', t[lead:lead + 30]) else re.sub(r'[\)\]]', ' ', t[lead:lead + 30]))
    if not root:
        m = re.match(rf'([{AR}]{{3,5}})[\)\]]', t[lead:])
        if not m:
            return None, 0
        root, end = m.group(1), m.end(1)
    tail = re.match(r'[\s\)\]:]*(?:و ?(?=\((?:[ء-ي]{1,2} )+[ء-ي]{1,2}\)))?', t[lead + end:]).end()
    return root, pos + lead + end + tail


LEAD = re.compile(rf'(?<=[\s\u200c])[\(\[]?([{AR}]{{2,6}})((?:، ?[\(\[]?[{AR}]{{2,6}}[\)\]]?){{0,5}})[\)\]]? ?: ')


VOWELLED = re.compile(rf'(?<=[.؟!»)،] )({W}{{3,12}}) ?: ')
SPACED = re.compile(rf'(?<![{AR}{DI}])((?:[{AR}]َ? ){{2,3}})(?=[{AR}]{{3}})')


def announced(seg):
    """(offset, letters) wherever the author announces a group: 'ح ش ن' or 'حشن، شحن، نشح: مستعملات'."""
    for m in SPACED.finditer(seg):
        yield m.start(), letters(m.group(1))
    for m in re.finditer('مستعم', seg):
        words = seg[max(0, m.start() - 40):m.start()].rstrip(' :([').split()
        if words and re.fullmatch(rf'[(\[]?{W}{{2,9}}[)\]]?', words[-1]):
            yield m.start(), letters(words[-1])


def candidates(text, vowelled=False):
    for m in LEAD.finditer(text):
        k = letters(m.group(1))
        if k in COMMON and spelled(k, ' '.join(text[m.end():m.end() + 40].split()[:2])):
            yield m                        # 'قول: القَوْل: ...' is the article, 'مثل: ...' in running text is not
            continue
        if m.group(1) == 'وفى' and spelled('وفي', text[m.end():m.end() + 12]):
            yield m
            continue
        if k.translate(HAMZA) in NOT_ROOT or k in NOT_ROOT or (k.startswith('ال') and len(k) > 4) or 'أي' in (m.group(2) or ''):
            continue
        yield m
    if vowelled:
        for m in VOWELLED.finditer(text):
            k = letters(m.group(1))
            if len(k) != len(m.group(1)) and 3 <= len(k) <= 5 and not re.match('و[اأءو]|ال', k) and k not in NOT_ROOT and k.translate(HAMZA) not in NOT_ROOT:
                nxt = letters(' '.join(text[m.end():m.end() + 50].split()[:3]))
                if all(c in nxt for c in k if c not in WEAK) or (
                        m.group(1)[-1] == '\u064e' and spelled(k, ' '.join(text[m.end():m.end() + 160].split()[:16]))):
                    yield m


def first_letter(a, b):
    """Stricter than same_letter: a و never opens the hamza chapter."""
    a, b = a.translate(HAMZA), b.translate(HAMZA)
    return a == b or (a in 'اء' and b in 'اء')


def covers(root, allowed):
    """Is `root` built from exactly the chapter's letters (weak letters interchangeable, gemination allowed)?"""
    k = root_key(root)
    if not allowed:
        return False
    strong = [c for c in allowed if c not in WEAK]
    ok = all(any(same_letter(c, x) for x in allowed) or (c in WEAK and len(allowed) < 3) for c in k)
    return ok and all(any(same_letter(c, x) for c in k) for x in strong)


LOOSE = re.compile(rf'(?<=[.؟!)،}}] )[(\[]?({W}{{3,9}})()[)\]]? ?: ')


# how an article of تهذيب اللغة begins
SCHOLAR = r'[(\[]?(قال الليث|الليث|أبو |أبي |ابن |ثعلب|شمر|الحراني|سلمة|عمرو عن|الأصمعي|اللحياني|أخبرني المنذري|قال الله|قال أبو|قال ابن|روي |في الحديث|وفي الحديث)'


NEGLECTED = re.compile(r'[ (\[]*مهمل\W+(?:أيضا\W+)?(?:(?:عند الخليل|عنده|عندهما)\W+)?(?:أيضا\W+)?(?![ء-ي]{3,4} ?:)[ء-ي]+')


def perm(book, vowelled=False, neglected=False):
    """العين / تهذيب اللغة / المحيط: letters are announced (chapter title, 'ح ش ن', 'حشن، شحن: مستعملات'),
    then each permutation is treated: 'شقد: ... شدق: ...'.

    neglected: 'عقش: مهمل عند الخليل. الخارزنجي: ...' is an article, al-Khalil neglected the root and others did not."""
    chapter, names, quad = None, [], False
    for a, b in book.segments():
        seg = book.text[a:b]
        plain = strip(seg[:140])
        got = letter_names(' '.join(re.split(r'[:.]', plain)[0].split()[:9]))
        sect = is_section(seg) or len(got) >= 2
        if 'رباعي' in plain or 'خماسي' in plain:
            quad = True
        elif any(x in plain for x in ('ثلاثي', 'ثنائي', 'مضاعف', 'معتل', 'لفيف')) or re.match(r'\W*(حرف|كتاب)', plain):
            quad = False
        if sect:
            chapter = title_of(seg)
            names = got or names
            yield entry(a, a, None, None, chapter)
        events = [(m.start(), 1, m) for m in candidates(seg)]
        if vowelled:
            events += [(m.start(), 1, m) for m in LOOSE.finditer(seg) if letters(m.group(1)) != m.group(1) and letters(m.group(1)) not in NOT_ROOT]
        for pos, ls in announced(seg):
            if 2 <= len(ls) <= 4:
                events.append((pos, 0, root_key(ls)))
        near = names
        for pos, kind, m in sorted(events, key=lambda x: x[:2]):
            if kind and re.match(r'[ (\[]*(مستعم|مهمل)', strip(seg[m.end():m.end() + 24])) \
                    and not (neglected and NEGLECTED.match(strip(seg[m.end():m.end() + 200]))):
                continue
            if kind == 0:
                near = list(m)
                continue
            r = letters(m.group(1))
            if len(r) < 2:
                continue
            k = root_key(r)
            strong = {c for c in k if c not in WEAK}
            if len(seg) > 15000 and len(strong) == 1 and 3 <= len(k) <= 4 and strong & set('لنفبم') \
                    and re.search(r'[.)!؟}] ?[(\[]?$', seg[max(0, m.start() - 3):m.start() + 1].rstrip() + ' ') \
                    and (re.match(r'(ال|قال|وقال|أبو|ابن|ثعلب|شمر|روى)', strip(seg[m.end():m.end() + 30]))):
                yield entry(a + m.start(), a + m.end(), m.group(1), r, chapter)
                continue
            if len(k) <= 4 and (covers(r, near) or covers(r, names)) or (len(k) in (4, 5) and quad and names
                                                      and all(any(same_letter(c, x) for c in k) for x in names)):
                yield entry(a + m.start(), a + m.end(), m.group(1) + (m.group(2) or ''), r, chapter)
            elif len(k) == 3 and r == m.group(1) and not m.group(2) and re.search(r'[.)!؟}:»] ?[(\[]?$', seg[max(0, m.start() - 3):m.start(1)]) \
                    and any(len(x) > 1 and sum(any(same_letter(c, y) for c in k) for y in dict.fromkeys(x))
                            >= (1 if re.match(SCHOLAR, strip(seg[m.end():m.end() + 30])) else 2) for x in (names, near)) \
                    and spelled(r, ' '.join(seg[m.end():m.end() + 300].split()[:40])):
                # the letters were announced wrongly or not at all, but the chapter fits and the article spells the root
                yield entry(a + m.start(), a + m.end(), m.group(1), r, chapter)


def pair(book):
    """مجمل اللغة: 'باب الدال والخاء' fixes the first two letters of every root that follows."""
    chapter, names = None, []
    for a, b in book.segments():
        seg = book.text[a:b]
        got = letter_names(' '.join(strip(seg[:120]).split()[:7]))
        if is_section(seg) or got:
            chapter, names = title_of(seg), got or names
            yield entry(a, a, None, None, chapter)
        twin, many = 'المضاعف' in strip(seg[:90]), 'أكثر من ثلاث' in strip(seg[:90])
        found = []
        for m in candidates(seg):
            k = root_key(m.group(1))
            if twin and not (k[1:2] == k[2:3] or k[:2] == k[2:]) or many and len(k) < 4 or not many and len(k) > 4 \
                    or m.group(1)[-1] == 'ة':
                continue
            if names and first_letter(k[0], names[0]) and (len(names) < 2 or same_letter(k[1], names[1]) or len(k) > 3):
                found.append(m)
        for m in ordered(found, seg):
            yield entry(a + m.start(), a + m.end(), m.group(1), m.group(1), chapter)


def rhyme(book):
    """لسان العرب: حرف = last letter, فصل = first letter, alphabetical inside.

    The titles of some letters are lost in the source, so the last letter is voted by the roots of the section.
    """
    last, free, chapter = None, False, None
    for a, b in book.segments():
        seg = book.text[a:b]
        plain = [w.strip('[]ـ') for w in strip(seg[:80]).split()]
        named = letter_names(' '.join(plain[1:3])) if plain else []
        first = None
        if plain and 'اللينة' in plain[:8]:
            chapter = 'حرف الألف اللينة'
            yield entry(a, a, None, None, chapter)
            free = True
        if free:
            for m in ordered([m for m in candidates(' ' + seg) if len(root_key(m.group(1))) <= 5], ' ' + seg):
                yield entry(a + m.start(1) - 1, a + m.end() - 1, m.group(1), m.group(1), chapter)
            continue
        lone = re.match(rf'\S+ \S+(?: (?:المهملة|المعجمة|المثناة|المثلثة|الموحدة|فوقها))* ([{AR}]{{3,6}}) ?:', strip(seg.strip()))
        if plain and plain[0] == 'باب' and lone and last:
            plain[0] = 'فصل'                                # «باب الكاف كبر:» stands for «فصل الكاف»
        if plain and plain[0] in ('حرف', 'باب', 'كتاب', 'فرف') and named:
            last = named[0]
            yield entry(a, a, None, None, f'حرف {plain[1]}')
        elif plain and plain[0] == 'فصل':
            if named:
                first = named[0]
            else:
                tops = [root_key(m.group(1))[0] for m in candidates(seg)]
                first = max(set(tops), key=tops.count).replace('ا', 'ء') if tops else None
        elif 'المعتل' in plain[:8]:
            last = 'و'
        else:
            continue
        # the article printed right after the title is the surest witness of the section's first letter
        opening = OPENING.match(seg) if plain[0] == 'فصل' else None
        if opening and len(letters(opening.group(1))) > 2:
            first = root_key(letters(opening.group(1)))[0].replace('ا', 'ء')
        else:
            opening = None
        cand = [m for m in candidates(seg, True) if first is None or first_letter(root_key(m.group(1))[0], first)]
        cand = sorted({m.start(): m for m in cand}.values(), key=lambda m: m.start())
        if first and cand:
            votes = {}
            for m in cand:
                c = root_key(m.group(1))[-1]
                c = 'و' if c in 'ايو' else c
                votes[c] = votes.get(c, 0) + 1
            top = max(votes, key=lambda c: (votes[c], last is not None and same_letter(c, last)))
            if last is None or votes[top] > votes.get('و' if last in 'ايو' else last.translate(HAMZA), 0):
                last = top
        if first:
            chapter = f'حرف {NAME_OF[last]}، فصل {plain[1]}' if last else None
            yield entry(a, a, None, None, chapter)
        else:
            chapter = f'حرف {plain[1]}'
        want = 'و' if last in 'ايو' else last.translate(HAMZA)
        cand = [m for m in cand if ('و' if root_key(m.group(1))[-1] in 'ايو' else root_key(m.group(1))[-1]) == want]
        kept = ordered(cand, seg)
        if opening and all(m.start(1) != opening.start(1) for m in kept):
            kept.insert(0, opening)
        for m in kept:
            yield entry(a + max(m.start(1) - 1, 1), a + m.end(), letters(m.group(1)), letters(m.group(1)), chapter)
        # a following «فصل» whose title is lost: its roots form their own ordered run
        if first and kept:
            order = 'ءبتثجحخدذرزسشصضطظعغفقكلمنهوي'
            tail = kept[-1].end()
            for g in order[order.index(first.translate(HAMZA)) + 1:]:
                more = [m for m in candidates(seg) if m.start() > tail and first_letter(root_key(m.group(1))[0], g)
                        and ('و' if root_key(m.group(1))[-1] in 'ايو' else root_key(m.group(1))[-1]) == want
                        and all(c in letters(seg[m.end():m.end() + 60]) for c in root_key(m.group(1)) if c not in WEAK)]
                run = ordered(more, seg)
                if len(run) < 4:
                    continue
                name = f'حرف {NAME_OF[last]}، فصل {NAME_OF[g]}'
                yield entry(a + run[0].start() - 1, a + run[0].start() - 1, None, None, name)
                for m in run:
                    yield entry(a + m.start(), a + m.end(), letters(m.group(1)), letters(m.group(1)), name)
                tail = run[-1].end()


def ordered(cand, seg):
    """Keep the longest alphabetically increasing run; rescue the rest only if the article clearly starts with that root."""
    keys = [sort_rank(m.group(1)) for m in cand]
    n = len(keys)
    best, prev = [1] * n, [-1] * n
    for i in range(n):
        for j in range(max(0, i - 80), i):
            if keys[j] <= keys[i] and best[j] + 1 > best[i]:
                best[i], prev[i] = best[j] + 1, j
    keep = set()
    if n:
        i = max(range(n), key=lambda x: best[x])
        while i >= 0:
            keep.add(i)
            i = prev[i]
    out, seen = [], set()
    for i, m in enumerate(cand):
        nxt = letters(' '.join(seg[m.end():m.end() + 60].split()[:4]))
        k = root_key(m.group(1))
        strong = [c for c in k if c not in WEAK]
        near = [keys[j][:2] for j in (max((x for x in keep if x < i), default=i), min((x for x in keep if x > i), default=i)) if j != i]
        placed = keys[i][:2] in near and m.group(1) == letters(m.group(1)) and spelled(k, ' '.join(seg[m.end():m.end() + 200].split()[:25]))
        if i in keep or ((all(c in nxt for c in strong) or placed) and k not in seen):
            if k in seen and i in keep and not all(c in nxt for c in strong):
                continue
            out.append(m)
            seen.add(k)
    return out


def bullet(book, lost=()):
    """القاموس المحيط: every article opens with •, under باب (last letter) and فصل (first letter).

    lost: (opening, letter, name) of the articles before which the source lacks the title of a فصل.
    """
    chapter = last = first = None
    for a, b in book.segments():
        seg = book.text[a:b]
        plain = strip(seg[:60]).replace('•', ' • ').split()
        if plain and plain[0] in ('باب', 'فصل'):
            nm = letter_names(' '.join(plain[1:4]))
            if plain[0] == 'باب':
                last, first, chapter = (nm or [None])[0], None, ' '.join(plain[:2])
            else:
                first = (nm or [None])[0]
                chapter = f"{(chapter or '').split('،')[0]}، {' '.join(plain[:2])}".strip('، ')
            yield entry(a, a, None, None, chapter)
        for m in re.finditer(r'• ?', seg):
            z = re.match(r'\(?([ويى])\)?[ :]+', seg[m.end():])
            body = m.end() + (z.end() if z else 0)
            h = re.match(r'\(?([^\s:،,.()]+)', seg[body:body + 40])
            for opening, letter, name in lost:
                if letters(seg[body:body + 60]).startswith(opening):
                    first, chapter = letter, f"{(chapter or '').split('،')[0]}، فصل {name}"
            e = entry(a + m.start(), a + body, h.group(1) if h else None, None, chapter)
            e['hint'] = (first, z.group(1).replace('ى', 'ي') if z else last)
            e['exact'] = bool(z)
            yield e


def umda(book):
    """عمدة الحفاظ: 'فصل الصاد والنون' then 'ص ن ع: ...'."""
    chapter, names = None, []
    rx = re.compile(rf'(?<=[\s\u200c\[])((?:[{AR}]{{1,3}} ){{1,4}}[{AR}]{{1,3}}|[{AR}]{{3,5}})(?:\]? ?[:؛] |\] ?| (?=قوله|قال تعالى)|(?<= [{AR}] [{AR}]) (?=ال))')
    for a, b in book.segments():
        seg = book.text[a:b]
        plain = strip(seg[:70])
        got = letter_names(' '.join(plain.split()[:4]))
        if is_section(seg):
            chapter = title_of(' '.join(plain.split()[:3]))
            names = got
            yield entry(a, a, None, None, chapter)
        for m in rx.finditer(seg):
            toks = m.group(1).split()
            best = None
            whole = ''.join(['ف' if toks[0] == 'في' else toks[0]] + toks[1:])
            if len(toks) > 1 and 3 <= len(whole) <= 5 and len(names) > 1 and first_letter(whole[0], names[0]) \
                    and same_letter(root_key(whole)[1], names[1]) and spelled(whole, seg[m.end():m.end() + 250]):
                best = (whole, 0)                 # 'غ بر', 'في ر ش': spacing slips that the title resolves
            elif len(toks) == 2 and [len(x) for x in toks] == [1, 2] and spaced_root(m.group(1))[0] is None and spelled(whole, seg[m.end():m.end() + 250]):
                best = (whole, 0)                 # 'و ني'
            for i in range(len(toks) if not best else 0):            # the root is the longest valid tail of the match
                r, end = spaced_root(' '.join(toks[i:]))
                if r is None and i == len(toks) - 1 and len(toks[i]) == 3 and all(c in NONJOIN for c in toks[i][:2]):
                    r, end = toks[0], len(toks[0])
                if not r or end != len(' '.join(toks[i:])) or not 2 <= len(r) <= 6:
                    continue
                titled = names and first_letter(r[0], names[0]) and (len(names) < 2 or same_letter(root_key(r)[1], names[1]) or len(r) > 3)
                # a title may be lost or misprinted: separate letters that the article then spells out are proof enough
                if not titled and len(r) == 3 and len(names) > 1 and sorted(r[:3]) == sorted(names[0] + names[1] + (set(r) - set(names) or {r[2]}).pop()):
                    r = names[0] + names[1] + (set(r) - set(names) or {r[2]}).pop()          # 'ض ف ع' printed under الضاد والعين
                    titled = True
                if not titled and len(r) == 3 and len(names) > 1 and m.start() < 60 and spelled(names[0] + names[1] + r[2], seg[m.end():m.end() + 250]):
                    r, titled = names[0] + names[1] + r[2], True          # 'ع ب ر' printed under الغين والباء
                if titled or (len(toks) - i >= 2 and spelled(r, seg[m.end():m.end() + 250])):
                    best = (r, i)
                    break
            if best and (len(toks) - best[1] > 1 or best[0] not in NOT_ROOT):
                skip = len(' '.join(toks[:best[1]])) + (1 if best[1] else 0)
                yield entry(a + m.start(1) + skip, a + m.end(), best[0], best[0], chapter)


def basair(book):
    """بصائر: 'بصيرة فى وتن ووتد ووتر' ; the opening part treats the surahs one by one."""
    chapter = None
    stop = {'وهو', 'وهى', 'وهي', 'وقد', 'ويرد', 'وهم', 'وهما', 'ورد', 'ومنه', 'وفيه', 'وذلك', 'والواو', 'وله', 'وفى', 'وما', 'ومعناه', 'واحد', 'وجاء', 'وجه', 'وذكر', 'وأصله'}
    for a, b in book.segments():
        seg = book.text[a:b]
        s = seg.lstrip()
        off = a + len(seg) - len(s)
        m = re.match(r'بصيرة\s*(\.\.)?\s*ف[ىي]\s*(\.\.)?\s*', s)
        if not m:
            if re.match(r'الباب', s):
                chapter = title_of(s.split('بصيرة')[0], 90)
                yield entry(a, a, None, None, chapter)
            continue
        rest = s[m.end():]
        if 'الباب الأول' in (chapter or 'الباب الأول'):
            h = re.match(rf'((?:{W}+ ?){{1,6}}?)(?=ال{W}*س{W}*و{W}*ر{W}*ة|هذه|سورة|اعلم|[\.،:])', rest)
            head = (h.group(1) if h else ' '.join(rest.split()[:2])).strip()
            yield entry(a, off + m.end() + len(head), 'سورة ' + strip(head), None, chapter)
            continue
        toks = list(re.finditer(r'\S+', rest))
        end, heads = 0, []
        for i, t in enumerate(toks[:9]):
            w = t.group().strip('()،.:')
            if i == 1 and heads[0] == 'ذكر':
                heads[0] = 'ذكر ' + strip(w)
                end = t.end()
                continue
            if i and (not strip(w).startswith('و') or strip(w) in stop or strip(w) != w):
                break
            heads.append(w)
            end = t.end()
        e = entry(a, off + m.end() + end, ' '.join(heads), None, chapter)
        e['heads'] = [heads[0]] + [w[1:] for w in heads[1:]] if heads else []
        yield e


def parens_inline(book):
    """المغرب: '(ث ق ب): ...' anywhere, sections in square brackets."""
    chapter = None
    for a, b in book.segments():
        seg = book.text[a:b]
        if is_section(seg):
            chapter = title_of(seg)
            yield entry(a, a, None, None, chapter)
        for m in re.finditer(rf'\(((?:[{AR}]{{1,3}} ){{1,4}}[{AR}]{{1,3}}|[{AR}]{{3,5}})\) ?: ?', seg):
            r = letters(m.group(1))
            if 2 <= len(r) <= 6:
                yield entry(a + m.start(), a + m.end(), m.group(1), r, chapter)


def square_inline(book):
    """الكليات: '[الهنيء] : ...' and, within a chapter's letters, 'الْأَزَل: ...'."""
    chapter, names = None, []
    rx = re.compile(rf'\[([^\]\[]{{2,60}})\] ?: ?|(?<=[.؟!»"\]\)}}] )((?:{W}+ ){{0,3}}{W}+) ?: ')
    for a, b in book.segments():
        seg = book.text[a:b]
        if is_section(seg):
            chapter = title_of(seg)
            names = letter_names(' '.join(strip(seg[:60]).split()[:4]))
            yield entry(a, a, None, None, chapter)
        for m in rx.finditer(seg):
            if m.group(1):
                yield entry(a + m.start(), a + m.end(), m.group(1).strip(), None, chapter)
                continue
            k = letters(m.group(2).split()[0])
            if not names or not k.startswith('ال') or len(k) < 4:
                continue
            k = k[2:]
            if first_letter(k[0], names[0]) and (len(names) < 2 or same_letter(k[1], names[1])):
                yield entry(a + m.start(), a + m.end(), m.group(2).strip(), None, chapter)


def terms(book):
    """التعريفات: 'الصلح: ...' where every term of the chapter begins with the same letter."""
    chapter, name = None, None
    for a, b in book.segments():
        seg = book.text[a:b]
        got = letter_names(' '.join(strip(seg[:40]).split()[:3]))
        if is_section(seg):
            chapter, name = title_of(seg), (got or [None])[0]
            yield entry(a, a, None, None, chapter)
        if not name:
            continue
        for m in re.finditer(rf'(?:(?<=[.؟!:»"\]\)] )|(?<=\u200c ))((?:{W}+ ?){{1,5}}?): ', seg):
            k = letters(m.group(1).split()[0])
            k = k[2:] if k.startswith('ال') and len(k) > 3 else k
            if k and same_letter(k[0], name) and letters(m.group(1).split()[0]) not in NOT_ROOT and not (k[0] in WEAK and name not in WEAK):
                yield entry(a + m.start(), a + m.end(), m.group(1).strip(), None, chapter)


def furuq(book):
    """الفروق اللغوية: 'الفرق بين الشهوة واللذة أن ...'."""
    chapter = None
    rx = re.compile(r'الفرق بين ')
    for a, b in book.segments():
        seg = book.text[a:b]
        if strip(seg[:14]).strip().startswith('الباب'):
            chapter = title_of(seg, 90)
            yield entry(a, a, None, None, chapter)
        toks = list(re.finditer(r'\S+', seg))
        plain = [strip(t.group()) for t in toks]
        for i in range(len(toks) - 3):
            if plain[i] in ('الفرق', 'والفرق') and plain[i + 1] in ('بين', 'بينهما'):
                j = i + 2
                while j < min(len(toks), i + 16) and plain[j] not in ('أن', 'أنه', 'إن', 'هو', 'قال', 'ان', 'أنك', 'أنا') and not (j > i + 3 and plain[j - 1][-1:] in '.:'):
                    j += 1
                if j < i + 16 and j > i + 2 and j < len(toks):
                    head = 'الفرق بين ' + ' '.join(t.group() for t in toks[i + 2:j]).strip(' .:،')
                    yield entry(a + toks[i].start(), a + toks[j].start(), head, None, chapter)


def theme(book):
    """المخصص: topical sections headed '(…)'."""
    chapter = None
    for a, b in book.segments():
        seg = book.text[a:b]
        s = seg.lstrip(' -0123456789')
        off = a + len(seg) - len(s)
        m = re.match(r'\(([^()]{3,140})\)', s) or re.match(rf'((?:{W}+ ?){{1,8}}?)(?=[-\d.:]| أَبُو | ابْن | صَاحب | الْأَصْمَعِي)', s)
        if m:
            head = m.group(1).strip()
            if re.match(r'(كتاب|السفر)', strip(head)):
                chapter = strip(head)
            yield entry(a, off + m.end(), head, None, chapter)


PATTERN = re.compile(r'(?:و )?[\[ ]*(?:ال)?[ءاأإآمتينسو]{0,4}ف[اعوينتأ]{0,3}[عل][اعلوينتىءةهأ]{0,7}[\]،:. ]*')
TITLES = re.compile(r'(?:و )?\[?(?:باب|الأسماء|الأفعال|الزيادة|همزة|المجرد|الرباعي|الخماسي|السداسي|الملحق|ومن المنسوب|من المنسوب|المنسوب|ومما|مما|مقلوب|وبالهمز|بالهمز|بالهاء|'
                    r'مثقل|اللفيف|حرف|كتاب|شرح|المضاعف|ومن الملحق|والملحق|ومن الرباعي|المهموز|المنحوت|ومن الأسماء|ومن الأفعال|المصدر|النسبة)(?![ء-ي])')


def shams(book):
    """شمس العلوم: 'باب الصاد والياء' (first two letters) ; a lone letter (the last) ; '[الصَّيْدن]:'.

    The source also sets a heading mark on the first letter of a line ('ق ال رؤبة'): that is not a heading, the article goes on.
    """
    chapter, names, last = None, [], None
    text, segs = list(book.text), list(book.segments())

    def blank(i, j, by=''):
        text[i:j] = (' ' * (j - i - len(by)) + by) if by else ' ' * (j - i)

    out, begun, coming = [], False, None
    for n, (a, b) in enumerate(segs):
        seg = book.text[a:b]
        s = seg.lstrip()
        off = a + len(seg) - len(s)
        plain = strip(s[:80]).strip()
        tail = re.search(rf'(?<=[ \n.])([{AR}])\s*$', seg) if len(plain) > 3 else None
        if tail:                                      # the letter that announces the next article
            blank(a + tail.start(1), a + tail.end(1))
        last, coming = coming or last, tail and tail.group(1)
        m = re.match(rf'(?:([{AR}])[{DI}]* )?\[([^\]\[]{{2,40}})\] ?(?:\(?\d+\)? ?(?=[:،]))?:?،? ?', s)
        if m and not (PATTERN.fullmatch(strip(m.group(2))) and len(strip(s)) < 90 and 'فعل' in re.sub('[^فعل]', '', strip(m.group(2)))):
            if m.group(1) and m.group(1) != 'و':
                last = m.group(1)
            e = entry(a, off + m.end(), m.group(2).strip(), None, chapter)
            e['hint'] = (names[0] if names else None, last, names[1] if len(names) > 1 else None)
            out.append(e)
            begun = True
        elif re.fullmatch(rf'(?:[{AR}]{{1,2}}|همزة|الهمزة)(?: و)?', plain):
            last = 'ء' if 'همزة' in plain else plain.split()[0][-1]
            out.append(entry(a, a, None, None, chapter))
        elif plain.startswith('باب') and letter_names(' '.join(plain.split()[:4])):
            names, last, chapter = letter_names(' '.join(plain.split()[:4])), None, title_of(s)
            out.append(entry(a, a, None, None, chapter))
            begun = False
        elif not plain or not begun or TITLES.match(plain) or PATTERN.match(plain) and (len(plain) < 70 or re.search('[،,] ?ب(?:فتح|كسر|ضم|ال)', plain)):
            last = None                               # each pattern announces its letters anew
            out.append(entry(a, a, None, None, chapter))      # patterns: «فَعْلٌ، بفتح الفاء»
        else:
            one = re.match(rf'و ((?:{W}+)):', s)
            if one and letters(one.group(1)) not in ('قال', 'يقال', 'يقول', 'قوله', 'قيل', 'الجميع', 'الجمع', 'المصدر', 'النسبة'):
                e = entry(a, off + one.end(), one.group(1), None, chapter)
                e['hint'] = (names[0] if names else None, last if last else 'و', names[1] if len(names) > 1 else None)
                out.append(e)
                continue
            blank(a - len(MARK), off)
            cap = re.match(rf'([^{AR}\s]*[{AR}][{DI}]*) (?=[{AR}{DI}])', s)
            if cap and not re.match(r'\W*و$', strip(cap.group(1))):
                blank(off, off + cap.end(), cap.group(1))
            if out and out[-1]['head'] is None and re.fullmatch(rf'[{AR}]', strip(book.text[out[-1]['start']:a - len(MARK)]).strip()):
                out.pop()                             # 'ق' alone, then the rest of its line
    book.text = ''.join(text)
    yield from out


FOUR = ('علضه', 'عضله', 'علفت', 'خلصت')      # real roots of four letters


def without_suffix(entries, extra='ت'):
    """'وَعُسَتِ الأرض', 'لَكَزَه': a verb taken with its suffix for a root of four letters. The three before it are the root."""
    path = Path(__file__).resolve().parent.parent / 'data' / 'roots.json'
    known = {r for r, d in json.loads(path.read_text(encoding='utf-8')).items() if {'lisan', 'taj', 'qamus', 'sihah'} & set(d)}
    for e in entries:
        r = (e['root'] or '').replace('ء', 'أ')
        if len(r) == 4 and r[-1] in extra and r[:2] != r[2:] and r not in FOUR and r[:3] in known:
            e['root'], e['inferred'] = r[:3], True
        yield e
