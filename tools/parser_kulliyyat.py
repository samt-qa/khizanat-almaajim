"""الكليات لأبي البقاء الكفوي.

Three signs open an article: '[الهنيء] : ...', a word of the chapter's letters before a colon ('الأزل: هو اسم لما ...'),
and such a word with its vowels ('الحيال، بالكسر: ...'). The colon also follows words inside the articles ('وقال بعضهم:
الأبد: ...'), so a word is refused after the particles in LEADS and after punctuation that leaves the sentence open.
tools/kulliyyat_heads.json holds what the rule gets wrong, from a reading of all the candidates: `inside` are words of
the article they stand in, `also` are heads that the rule does not see, such as the particles (إذ، حتى، كيف).

Each chapter ends with a list of words of the Quran under '[نوع]'; the author names it in the first one.
"""
import json
import re
from pathlib import Path

from arabic import letter_names, letters, strip
from parsers import W, entry, first_letter, same_letter

TABLE = json.loads(Path(__file__).with_name('kulliyyat_heads.json').read_text(encoding='utf-8'))
INSIDE = {tuple(row) for row in TABLE['inside']}
ALSO = {(before, word): head for before, word, head in TABLE['also']}

LEADS = set('''من في إلى على عن أما وأما فأما ومن وفي وعلى وعن هو هي وهو وهي أن إن بين وبين معنى ومعنى بمعنى لفظ ولفظ لفظة
ولفظة معاني ومعاني أنواع أداة وأدوات يسمى تسمى ويسمى وتسمى تعريف اسم باب قولهم قولك مثل ومثل نحو ونحو كان لأن أي يقال
ويقال قال وقال قيل وقيل حرف مع عند وعند بعد قبل كل وكل غير حق مسألة أقسام يكون لا ما إما وإما سمي أحد هذا هذه وهذا ذلك
أهل حد علم صاحب قوله ثم أو جنس ضد أصل وأصل مطلق ومطلق حيث إذا وإذا لكن بل حتى المراد هنا كأن'''.split())
D = '[\u064b-\u0652]*'
QURAN = 'نوع في بيان لغات ألفاظ النظم الجليل'
GLOSSES = re.compile(rf'(?<!\S)[\[(]ن{D}و{D}ع{D}(?: ف{D}ي [^:)]{{0,160}})?[\])]')
SQUARE = re.compile(r'\[([^\]\[]{2,60}?)(?:\] ?: ?|: ?\] ?)')
AFTER_STOP = re.compile(rf'(?<=[.؟!»"\]\)}}] )((?:{W}+ ){{0,3}}{W}+) ?: ')
COLON = re.compile(rf'(?<!{W})((?:{W}+ )?{W}+) ?: ')
VOWELS = re.compile(rf'(?<!{W})({W}+)، ب{W}+(?: {W}+){{0,6}} ?: ')
VOWEL_NAMES = re.compile('الكسر|الفتح|الضم|بفتح|بكسر|بضم|التحريك|التشديد|التخفيف|السكون|المد|القصر')
TITLE = re.compile(rf'\s*(?:\([^()]{{3,60}}\)|فصل ل{D}ا{D}(?= )|فصل ف{D}ي{D} \S+|[^()\[\]:]{{3,20}}?(?=[\[(])|\S+)\s*')
COLOPHON = 'الحمد لله الذي أتم على هذا العبد'        # the copyist of the manuscript speaks from here on


def before(book, at):
    """The bare text just before a word, without the bracket or quotation that opens at the word itself."""
    return strip(book.text[max(0, at - 90):at]).replace('\u2028', ' ').replace('\u200c', ' ').rstrip(' "«([')


def key(text):
    """The letters of the last three words: the place of a word in kulliyyat_heads.json."""
    return letters(' '.join(text.split()[-3:]))


def of_chapter(word, names):
    """'الأزل' belongs to the chapter of ا and ز; the other chapters look at the first letter only."""
    k = letters(word)
    return bool(names) and k.startswith('ال') and len(k) > 3 and first_letter(k[2], names[0]) and (len(names) < 2 or same_letter(k[3], names[1]))


def opens_sentence(text):
    last = (text.split() or [''])[-1]
    return text[-1:] not in tuple(':،؛') and last.strip('،') not in LEADS and not re.match('و(?:قال|قيل)', last)


def spelled_out(text, head, end):
    """Where a head of kulliyyat_heads.json stands before the colon at `end`: 'الملك المطلق: ', 'داود عليه السلام: '."""
    m = list(re.finditer(D.join(head) + D, text[end - 120:end]))[-1]
    rest = text[end - 120 + m.end():end]
    return end - 120 + m.start(), end if not letters(rest) else end - len(rest)


def heads(book, a, b, names):
    """{start: (end of the head, head)} of the articles from a to b."""
    text, out = book.text, {}
    glosses = GLOSSES.search(text, a, b)
    limit = glosses.start() if glosses else b
    def bracketed(rx, until):
        """The heads of one sign, without those that kulliyyat_heads.json puts inside an article or words otherwise."""
        for m in rx.finditer(text, a, until):
            head = m.group(1).strip()
            lead = before(book, m.start())
            place = key(lead), letters(head)
            if ALSO.get(place):
                yield *spelled_out(text, ALSO[place], m.end()), ALSO[place]
            elif place not in INSIDE and (rx is SQUARE or of_chapter(head.split()[0], names)):
                yield m.start(), m.end(), head

    for start, end, head in (*bracketed(SQUARE, b), *bracketed(AFTER_STOP, limit)):
        out[start] = (end, head)
    taken = set(out)
    near = lambda at: any(at - 40 < s <= at for s in taken)
    for m in COLON.finditer(text, a, b):
        for word in reversed(list(re.finditer(r'\S+', m.group(1)))):
            at, head = m.start() + word.start(), m.group(1)[word.start():]
            lead = before(book, at)
            place = key(lead), letters(head)
            if place in ALSO:
                start, end = spelled_out(text, ALSO[place], m.end()) if ALSO[place] else (at, m.end())
                out[start] = (end, ALSO[place] or head)
                break
            if at < limit and of_chapter(word.group(), names):
                if place not in INSIDE and opens_sentence(lead) and not near(at):
                    out[at] = (m.end(), head)
                break
    for m in VOWELS.finditer(text, a, limit):
        lead = before(book, m.start())
        if VOWEL_NAMES.search(strip(m.group())) and of_chapter(m.group(1), names) and opens_sentence(lead) \
                and (key(lead), letters(m.group(1))) not in INSIDE and not near(m.start()):
            out[m.start()] = (m.end(1) + 2, m.group(1))
    if glosses:
        out[glosses.start()] = (glosses.end(), QURAN)
    return out


def kulliyyat(book):
    chapter, names = None, []
    for a, b in book.segments():
        seg = book.text[a:b]
        bare = strip(seg[:160]).strip()
        if bare.lstrip('([ ').startswith('فصل'):
            title = TITLE.match(seg)
            chapter = strip(title.group()).strip(' ()')
            names = letter_names(chapter)
            loose = chapter in ('فصل', 'فصل في المتفرقات')          # two closing chapters of rules, without articles
            yield dict(entry(a, a + title.end(), chapter if loose else None, None, chapter), none=loose or None)
        for start, (end, head) in sorted(heads(book, a, b, names).items()):
            # '[الإرادة: هي من ...]' is an addition from another manuscript; 'و [الأصيل] : ما بعد العصر'
            start -= len(re.search(r'(?:[\[(]|(?<= )و ?)?$', book.text[start - 3:start]).group())
            yield dict(entry(start, end, head, None, chapter), none=head == QURAN or None)
    copyist = re.search(D.join(COLOPHON) + D, book.text)
    if copyist:
        yield dict(entry(copyist.start(), copyist.start(), None), cut=True)
