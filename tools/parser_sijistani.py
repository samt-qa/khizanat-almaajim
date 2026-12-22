"""نزهة القلوب للسجستاني: Quranic words in chapters by their first letter and its vowel, in the order of the suras.

'head: gloss. head: gloss.' runs on in one line. A head opens a sentence, ends in a colon and starts with the letter
of its chapter; the few that do not are listed in MORE. The author names no roots: ours are in sijistani_roots.json.
"""
import json
import re
from pathlib import Path

from arabic import HAMZA, letter_names, letters, strip
from parsers import DI, MARK, entry

ROOTS = {h: r for r, hs in json.loads(Path(__file__).with_name('sijistani_roots.json').read_text(encoding='utf-8')).items() for h in hs}
CHAPTER = re.compile(r'\s*\[فصل\] ([^)]*)\)')
HEAD = re.compile(r'(?<=[.\u2028)﴾؟])[ \[]*([^.\u2028)﴾:؛،﴿«»؟]*(?:؟(?=:))?) ?:')
# sentences that end in a colon and start with the letter of the chapter, but are not heads
TALK = re.compile(r'(?:[وف]?(?:ك?قول|ك?قولهم|ك?قوله|قال|قالوا|قيل|قرئت|قرئ|يقال|يقول|تقول|قولك|معناه|المعنى|معناها|أصله|أصلها|أي|من قولك|من قوله|من قولهم|واحده|واحدها|واحدهم|'
                  r'واحدتها|كما|كذلك|مثله|منه|أنشد|أنشدني)|يفتعل من قولك|وقد يجمع الوفد|الواو|والتقدير|وهو مثل|وفي التفسير|ومخلدون)(?= |$)')
# heads without a colon, or not under their own letter (الحج أشهر معلومات, among the words in أ), or joined to the gloss before
MORE = '''الحج أشهر معلومات|أركسهم|من أجل ذلك|اللات والعزى ومناة|اللائي|أتوا به متشابها|فاستفتهم|الغوا فيه|التفت الساق بالساق|وما تفعلوا من خير فلن تكفروه
ويوم التغابن|ولا تنابزوا بالألقاب|وترزق من تشاء بغير حساب|والتين والزيتون|والصاحب بالجنب|السماء ذات الرجع|وشاهد ومشهود|لا صريخ لهم|والصافات صفا
للفقراء الذين أحصروا|وقدمنا إلى ما عملوا من عمل|ق|ثلاثة قروء|من كل زوج كريم|وكأن تحته كنز لهما|باللغو في أيمانكم|لكم فيها منافع إلى أجل مسمى
والمؤتفكة أهوى|فنردها على أدبارها|لننسفنه في اليم|والنجم إذا هوى|ونقدس لك|وليطوفوا بالبيت العتيق|غاسق إذا وقب
أقطارها وأقتارها|أوحى لها وأوحى إليها|اتسق القمر|برزخ|بروج مشيدة|تلقف وتلقم وتلهم|جبلة الأولين|جذوة وجذوة وجذوة|حاشى لله وحاش لله|ذا النون
رفاتا وفتاتا|ركاما|رجت الأرض رجا|الصدفين والصدفين|عمر وعمرك|علقة|عتت عن أمر ربها|العهن|عسعس (الليل)|الغائط|القناطير|قيعة وقاع|مرفق ومرتفق
نسبح بحمدك|لإيلاف قريش|دلل'''.replace('\n', '|').split('|')
START = r'(?:(?<=[.\u2028)﴾؟] )|(?<=[.\u2028)﴾؟])|(?<=[.\u2028)﴾؟] \[)|(?<=\[و\] )|(?<=وتحدثوا بِهِ )|(?<=واحدهم سَافر )|(?<=نمثل ))'


def printed(phrase):
    """The phrase as the page may print it: vowelled, with [ ] around any word."""
    words = (''.join(re.escape(c) + f'[{DI}]*' for c in w) for w in phrase.split())
    return r'[\]\[ ]+'.join(words)


MORE = re.compile(START + '(' + '|'.join(sorted(map(printed, MORE), key=len, reverse=True)) + r')(?=[\] :.،])\]?(?: ?[:.])?')


def prepare(text, notes):
    """Page text without the marks of the manuscript's leaves, the copyist's closing lines and [ ] opened before a head."""
    text = re.sub(r' ?(?:[٠-٩]+ ?)?/(?: ?[٠-٩]+ ?/)?(?: ب(?= ))?', '', text)
    text = re.sub(r'^تمّ الْكتاب وَصلى الله.*', '', text, flags=re.S)
    return re.sub(r'(?:^|(?<=[.\n)﴾؟] )|(?<=[\n]))\[([^\[\]:]+:(?:[^\[\]]|\[[^\[\]]*\])*)(?:\]|$)',
                  lambda m: m.group() if TALK.match(strip(m.group(1))) else m.group(1), text)


def first(head):
    w = letters(head.split(' ')[0]).translate(HAMZA)
    w = w[2:] if w.startswith('ال') and len(w) > 3 else w
    return 'ء' if w[:1] == 'ا' else w[:1]


def heads(text, letter):
    """(start, end, head) in one chapter."""
    found = {}
    for m in HEAD.finditer(text):
        h = m.group(1)
        if h and first(h) == letter and not TALK.match(strip(h)):
            cut = re.search(r' \[?فِي قَوْله| من\] قَوْله| قيل$', h)           # 'إِنَاثًا فِي قَوْله: ﴿...﴾'
            found[m.start(1)] = (m.start(1), m.start(1) + cut.start(), h[:cut.start()]) if cut else (m.start(1), m.end(), h)
    for m in MORE.finditer(text):
        found[m.start(1)] = (m.start(1), m.end(), m.group(1))
    return [found[k] for k in sorted(found)]


def key(head):
    return ' '.join(re.sub('[^ء-ي ]', '', strip(head)).split())


def sijistani(book):
    m = re.search(rf'{printed("مقدمة المصنف")} \u2028 ', book.text)
    yield entry(m.start(), m.end(), 'مقدمة المصنف')
    for a, b in book.segments():
        t = CHAPTER.match(book.text[a:b])
        chapter = 'فصل ' + strip(t.group(1)) if t else None
        yield entry(a - len(MARK) - bool(t), a, None, None, chapter)       # a title ends the entry before it
        if not t:                                                          # '(باب الباء)' only announces its chapters
            continue
        o = a + t.end() - 1
        letter = 'ل' if 'ألف' in chapter else letter_names(t.group(1))[0]
        for s, e, h in heads(book.text[o:b], letter) or [(2, 2, chapter)]:
            r = ROOTS.get(key(h))
            s -= book.text[o + s - 1] == '['                            # '[العهن] صوف': the bracket belongs to the head
            yield dict(entry(o + s, o + e, h.replace('[', '').replace(']', ''), r, chapter), inferred=bool(r))
