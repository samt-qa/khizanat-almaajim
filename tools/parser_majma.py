"""مجمع الغرائب ومنبع الرغائب.

Chapters by first letter, sections by the first two ('فصل السين مع الهاء'), and in them the roots as the manuscripts head them:
'• (سهو) في الحديث ...'. The library's title marks are often planted inside a word, so convert() ignores them
and marks the lines that begin with a printed root or a section title.
"""
import json
import re
from pathlib import Path

from arabic import letters, root_key, strip
from parsers import MARK, entry

FIRST, LAST = 143, 3442                    # the author's preface ... the end of his closing words
CLOSE = 'شَاهَدْتُ فِي نُسْخَةٍ'                 # after it a copyist describes the certificate of a reading
TITLE = re.compile(r'(?:باب|فصل) (?:حرف )?ال')
OVER = re.compile(r'\W*(?:هذا |وقد )?(?:آخر|تم)(?: ما وجد من)? (?:باب|حرو?ف)')      # '(آخر حرف الظاء)'
HEAD = re.compile(r'[•*\- ]*[(«]([ء-ي\u064b-\u0652]{2,14})[)»] ?')
OPENS = re.compile(r'\W*(?:\(هل\) )?(?:و?في|و?من|قيل) ')

# heads that print a word, or a root short of a letter
WORDS = {'أخشب': 'خشب', 'بابوس': 'ببس', 'ذفيف': 'ذفف', 'سفساف': 'سفسف', 'سمحاق': 'سمحق', 'عسلوج': 'عسلج', 'عيشوم': 'عشم',
         'عصفور': 'عصفر', 'عطبول': 'عطبل', 'عمروس': 'عمرس', 'عنجوج': 'عنج', 'عنقفير': 'عقفر', 'فياء': 'فيأ', 'سه': 'سته',
         'بحب': 'بحح', 'جعث': 'جعثل', 'حرأ': 'حري', 'رهه': 'رهره', 'صطف': 'أصطفل', 'ضأض': 'ضأضأ', 'لأل': 'لألأ', 'ولل': 'ولول', 'ونأ': 'وني'}
# the author heads a longer root by its first three letters and says 'من رباعيه'
LONGER = {r[:3]: r for r in ('بلقع جحمرش جرثم جرجم حزأل حنظب خردل خشرم خندف دركل درمك دعثر دغفق ردخل زخرف سنبك شبدع شرأب شنخف شنظر '
                             'صعنب ضغبس طحرب طلفح عثكل علند غشمر غطرف فلهم قعبر لعثم').split()}
# misprinted heads, known by a word of their hadith
SLIPS = {'أرز': ('آزرتم', 'أزر'), 'بحث': ('مباحتة', 'بحت'), 'نسخ': ('التساخين', 'تسخن'), 'غفق': ('تغق', 'غقق'), 'قتل': ('يفتل', 'فتل'),
         'فرع': ('فزع', 'فزع'), 'قضو': ('القصواء', 'قصو'), 'كنت': ('كتيت', 'كتت'), 'كتب': ('كثب', 'كثب'), 'فلح': ('قلحا', 'قلح'),
         'كمع': ('متكمكمة', 'كمم'), 'لزر': ('اللزاز', 'لزز')}

CHAPTERS = {'رحب': 'فصل الراء مع الحاء', 'عذب': 'فصل العين مع الذال'}      # titles printed with the wrong letter


def clean(text, notes):
    """The author's words without the editors' note numbers, verse numbers, brackets and folio strokes."""
    for n in re.findall(r'\((\^[٠-٩]+)\) ?ما بين القوسين', notes):      # words missing from one manuscript
        text = re.sub(rf'\(([^()]*)\) ?(?=\({re.escape(n)}\))', r'\1', text)
    text = re.sub(r' ?\(\^[٠-٩]+\)?', '', text)
    text = re.sub(r' ?\([٠-٩]+\)| ?\[[ء-ي ]+:? ?[٠-٩][٠-٩،, -]*\]', '', text)
    text = re.sub(r' ?[٠-٩]+/ [أب](?= )| ?[/¬]|\(\*\)|\*|[\[\]]', '', text)
    return text


def convert(sid):
    from fetch_turath import PAGES, card, download, NOTES
    book, last = download(sid), None
    with open(PAGES / f'{sid}.jsonl', 'w', encoding='utf-8') as f:
        f.write(json.dumps({'meta': {'from': 'turath', **card(book)}}, ensure_ascii=False) + '\n')
        for p in book['pages'][FIRST - 1:LAST]:
            text, notes = (NOTES.split(p['text'], maxsplit=1) + [''])[:2]
            text = re.sub(r'<[^>]+>', '', text).split(CLOSE)[0]
            lines = []
            for line in text.split('\n'):
                line = clean(line, notes).strip()
                plain, m = strip(line), HEAD.match(line)
                if TITLE.match(plain):
                    if plain.startswith('باب') and plain == last:
                        continue                   # 'باب اللام' is printed again inside an article
                    last = plain if plain.startswith('باب') else last
                    line = MARK + line
                elif OVER.match(plain) or plain.startswith('تم الكتاب بحمد'):
                    line = MARK + line
                elif m and (line[0] == '•' and line[m.end():][:1] not in ':،' or line[0] == '(' and len(letters(m[1])) > 2 and OPENS.match(strip(line[m.end():]))):
                    line = f'{MARK}({m[1]}) {line[m.end():]}'
                else:
                    line = re.sub(r'^[•\- ]+', '', line)
                lines.append(line)
            f.write(json.dumps({'vol': p.get('vol'), 'page': p.get('page'), 'text': '\n'.join(lines).strip(), 'notes': False}, ensure_ascii=False) + '\n')


def spelling(head, text, known):
    """(root, ours) in the usual spelling. ours: the printed head is not itself the root."""
    k, text = letters(head), strip(text)
    if k in WORDS:
        return WORDS[k], True
    if k in SLIPS and SLIPS[k][0] in text[:300]:
        return SLIPS[k][1], True
    if k in LONGER and 'رباعي' in text[:40]:
        return LONGER[k], True
    if len(k) == 3 and k[2] in 'ىا':           # a final ى or ا becomes the و or ي that the other dictionaries give it
        count = {w: known.get(root_key(k[:2] + w), 0) for w in 'يو'}
        return k[:2] + max(count, key=count.get), False
    return k, False


def majma(book):
    path = Path(__file__).resolve().parent.parent / 'data' / 'roots.json'
    known = {root_key(r): len(set(d) - {'majma'}) for r, d in json.loads(path.read_text(encoding='utf-8')).items()}
    chapter = None
    yield dict(entry(0, 0, 'مقدمة المؤلف', None, 'مقدمة المؤلف'), section=True)
    for a, b in book.segments():
        seg = book.text[a:b]
        m = HEAD.match(seg)
        plain = strip(seg).strip()
        if m:
            root, ours = spelling(m[1], seg[m.end():m.end() + 800], known)
            chapter = CHAPTERS.get(root, chapter)
            yield dict(entry(a, a + m.end(), m[1], root, chapter), inferred=ours)
        elif TITLE.match(plain):
            chapter = re.split(r' ثم | \u2028|\u2028| مع سائر| وسائر| بعد', plain)[0].strip()
            yield entry(a, a, None, None, chapter)
        elif OVER.match(plain):
            yield entry(a, a, None, None, chapter)
        else:
            yield dict(entry(a, a, 'خاتمة المؤلف', None, 'خاتمة المؤلف'), section=True)
