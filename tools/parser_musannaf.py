"""الغريب المصنف لأبي عبيد: chapters by subject, and in them statements, each explaining a word.

'الأصمعي: البُلْعُومُ مجرى الطعام. أبو زيد: الحُنْجُورُ الحلقوم. والخَطَلُ مثله.' An entry is one explained word with all that is said
of it: it opens where a scholar is named or a sentence begins, if the word there is not of the family treated so far. What
only adds to the word before ('مثله'، 'وجمعه'، 'وقال الأصمعي: هو...', verses) stays with it. The chapters of كتاب الأجناس have no
titles and gather the meanings of one root, so each is one entry. The author names no roots: ours are in musannaf_roots.json,
made by tools/musannaf_roots.py from the articles of the other dictionaries.
"""
import json
import re
from functools import lru_cache
from pathlib import Path

from arabic import HAMZA, letters, root_key, strip
from parsers import AR, DI, MARK, entry
from roots import stems

TABLE = Path(__file__).with_name('musannaf_roots.json')
METER = re.compile(r'\[ ?(?:ال)?(?:مجزوء |مجزوّ |مخلّع |مشطور |منهوك )?(?:ال)?(?:طويل|بسيط|وافر|كامل|رجز|متقارب|خفيف|سريع|رمل|منسرح|مديد|هزج|مجتث|متدارك|مقتضب|مضارع) ?\]')
D = f'[{DI}]*'
NAME = (r'(?:الأصمع[يى]|(?:أب[ويا]|أبى) (?:عمرو الشيباني|عمرو|عمر والشيباني|عمر|جحوش الأعرابي|زيد|عبيدة|عبيد القاسم بن سلام(?: +مولى الأزد)?|عبيد|زياد الكلابي|زياد|الجراح العقيلي|الجراح|الحسن الأعرابي|الحسن|الوليد الكلابي|الوليد|القعقاع|شنبل|طيبة|خيرة|سعيد|العباس|فقعس|محمد)|الكسائ[يى]|الفراء|ا?لأمو[يى]|الآموي|الأحمر|اليزيد[يى]|'
        r'ابن الكلبي|ابن الأعرابي|العدبس الكناني|العدبس|القناني|الكلابي|السلمي|العقيلي|غير واحد|غيرهم|غيرهما|غيره|بعضهم|غير الأصمعي)')
SPEAKER = re.compile(rf'(?<![{AR}])(?:(?:و?(?:قال|عن)|وزاد|سمعت|أخبرنا|هكذا رواه) +)*و?{NAME}(?: +و(?:عن )?{NAME}| +عن {NAME}| +قال {NAME})*(?: +(?:قالا?|قالوا|أيضا|يقول|يقولون))?(?P<colon> *:)?')
SAY = re.compile(r'[ :،\u2028]*(?:(?:[وف]?(?:قال|قالوا|قالا|يقال|تقول|يقول|يقولون|قيل|نقول|العرب تقول)(?: +(?:أيضا|منه|من هذا|له|لها|لهم|فيه|لهما))?(?: +قد)?|يقال من هذا كله|عنه|منه|قد)(?![ء-ي])[ :،\u2028]*)*')
# the sentence goes on with the word before it
GOES_ON = set('''مثله مثلها نحوه أيضا هو هي هم هن هما وهو وهي وهم وهن وهما فهو فهي هذا هذه وهذا وهذه وذلك ذلك وكذلك كذلك فكذلك فذلك أي يعني ويعني يريد أراد يروى ويروى ومنه منه ومنها ومنهم ومن من في وفي وفيه وفيها فيه فيها
جمع وجمعه وجمعها جمعه جمعها وجمع والجمع الجمع والجميع الجميع وواحده وواحدها وواحدته وواحدتها واحدها واحدته واحده واحدتها واحدتهم والواحد الواحد والواحدة الواحدة وواحدهم واحد وواحد والاثنان والأنثى الأنثى والذكر الذكر والاسم الاسم والمصدر المصدر والرجل والمرأة وامرأته وأصله أصله وأصلها وأصل
وأنشد وأنشدنا وأنشدني أنشدنا أنشد أنشدني قال وقال قالت وقالت قوله وقوله قول وقول وقولهم والقول لا ولا لم ولم ليس وليس ليست وليست ما وما بل ولكن لكن إن وإن أن وأن إنما وإنما كأنه كأنها وكأنه كان وكان كانت وكانت يكون تكون ويكون وتكون وقد وقلت قلت فقلت فقال ثم حتى حين كل وكل كله وكله كلها
كلاهما وكلاهما كلتاهما جميعا كما ومثله ومثلها مثل ومثل ونحوه ونحو نحو على وعلى عن وعن إلى وإلى مع ومع عند وعند بفتح بكسر بضم بالضم بالفتح بالكسر والكسر والفتح والضم بالهمز بغير غير وغير وإذا فإذا فإن وإذ إذ لأن لأنه لأنها وله ولها ولهم لها له لهم بها به وبها وبه
التي الذي والتي والذي اللذان الذين والأول والآخر والأولى الأول والآخرى بعض وبعض وبعضهم وغيره وزعم هكذا وهكذا والحديث الحديث وحديث وأما فأما أما والعامة وبعده وتصغيره وتصغيرها واسم وأهل وبنو وتميم والعرب ويجوز يجوز أو وبه وأحسب أحسبه لعله ولعله وصدره الشك شك والتخفيف والتشديد مهموز مقصور ممدود
وهنا هاهنا وثم وقولك تقديره وتقديره مثال ومثال وفعل وتفسير وتفسيره فلان وفلان فلانا وفلانا بلا ولو لو لولا فلما ولما لما وكلها وذاك ذاك وتلك تلك وهؤلاء وأنا أنا وأنت انتهى والمعنى ومعناه معناه وهن وكنت كنا والله سألت وسألت وسمعت ورأيت سمعت وأخبرني قوم وقوم واحدا ثلاث وثلاثة وجاء وجاءت جاء'''.split())
# words that only carry the explained one: 'رجلٌ مَحْظُوظٌ'
CARRIER = set('''رجل الرجل والرجل رجلا رجال قوم القوم قوما امرأة المرأة نساء أرض الأرض ناقة الناقة بعير البعير بعيرا إبل الإبل جمل فرس الفرس شاة الشاة غنم الغنم ثوب الثوب ماء الماء سقاء السقاء قوس سهم السهم سيف السيف رمح دلو قربة عين العين يوم ليلة ليل عنز
نعجة نخلة النخلة شجرة شيء الشيء الشّيء شيئا كلأ الكلأ لحم اللحم لبن اللبن طعام الطعام حديث الحديث أمر الأمر ريح الريح سحاب السماء سماء مطر خبز رأس درع قدر مكان موضع طريق حمار كلب غلام صبي جارية حجر بئر البئر حبل الحبل جاء جاءنا جاءت جاءني رأيت مررت أخذ أخذت أخذه أخذني وقع وقعت أتيته أتيت أتانا أتاني لقيته لقيت
ضربه ضربته ضرب رماه ذهب ذهبت خرج خرجت هذا هذه هو هي هم فيه فيها به بها له لها لهم في من على عن عليه عليها إليه إلى مع بين منه منها عنه بينهم بيننا عندي عندنا كان كانت كنت إنه إني إنها لفي لذو ذو ذات ذا بني بنو ابن بنت أم أبو أبا أهل فلان فلانا فلانة قد لا ما لم ليس ليست كل بعض غير مثل أول آخر كذا أيضا يقال قال ومن وفي وما ولا التي الذي إذا كانت وإذا نعم جعل جعلت الناس العرب للرجل للمرأة
من أسماء نعت نعوت وأنه الله بات باتت صار مازال زال ظل يا هل نحن أنت أنا هما لك لي بك بي عندك فعل فعلت فلم الدابة دابة الإنسان إنسان الولد ولد الليل النهار القدر النساء الشمس الجبل الشجر نبت النبت شجر بها لنا علينا عليهم بعيرك عنده كلمته كلمت سمعت سمع شربت أكلت أكل مال المال ما بالدار بيت البيت الطعنة أصابهم أصابه أصابته أصابتهم أصابني لقد إني يوما ليلتنا يومنا ليلتهم نزلنا نزلت نزل بات مضى دخل دخلت سرنا سار عليهم أرضا ماؤها ما بالدار صار عندهم هؤلاء اللتان اللذان اللواتي'''.split())
# a condition, and the word it leads to
IF = re.compile(r'[ \u2028]*و?ف?(?:إذا|إن|ما|كل|من|لل?[ء-ي]+|أول|أقل|يقال ل|التي|الذي)(?![ء-ي])')
SO = re.compile(r'(?<![ء-ي])(?:فهو|فهي|فهم|فهن|فهما|فذلك|فتلك|قيل|فقيل|قلت|قال|قالوا|فيقال|يقال|يقال له|يقال لها|يسمى|تسمى|اسمه|هو|هي)(?: +(?:قد|له|لها|لهم|فيه|منه|هو|هي|هم|ال))*[ :\u2028]')
TOKEN = re.compile(rf'[{AR}{DI}ـ]+')


def prepare(text, notes):
    """Marks of the footnotes that were typed badly, the ends of the printed volumes and the dedication."""
    if text.startswith('الإهداء'):
        return ''
    text = re.sub(r'\s*تم[ّ]? الجزء (?:الأو|الثاني)[\s\S]*$', '', text)
    text = re.sub(r'\s*\(\^[٠-٩]+[»)]', '', text)
    text = re.sub(r' ?\((?:¬\*|¬?[٠-٩]+|!)\)| ?\(¬[٠-٩]+(?=﴾)| ?\[؟\]', '', text)
    return re.sub(rf'([{AR}][{DI}]*) (ء[{DI}]*)(?![{AR}{DI}])', r'\1\2', text)          # شَيْ ءٌ


def plain(text):
    """The text without vowels, and the place of each letter in it."""
    at = [i for i, c in enumerate(text) if not ('\u064b' <= c <= '\u0652' or c in 'ـ\u0670')]
    return ''.join(text[i] for i in at), at + [len(text)]


def bare(word):
    w = letters(word)
    return re.sub('^[وف]?ال(?=..)', '', w)


def vowelled(word):
    """Share of the consonants that carry a vowel, leaving out the article."""
    w = re.sub(rf'^[وف]?{D}ا{D}ل{D}(?=..)', '', word)
    n = len(re.findall(rf'(?:[^اآىةوي{DI}ـ]|[وي](?=[{DI}]))', w))
    return min(1, len(re.findall(rf'[{AR}][{DI}]+', w)) / max(n, 1))


@lru_cache(None)
def attested():
    data = json.loads((Path(__file__).resolve().parent.parent / 'data' / 'roots.json').read_text(encoding='utf-8'))
    main = {'lisan', 'taj', 'sihah', 'muhkam', 'maqayis', 'qamus', 'tahdhib', 'jamhara'}
    return {root_key(r) for r, d in data.items() if len(main & set(d)) >= (2 if len(root_key(r)) == 3 else 1)}


@lru_cache(None)
def family(word):
    """The likeliest roots of a word."""
    best = {}
    w = letters(word).translate(HAMZA)
    for x in {w, re.sub('^[وف](?=...)', '', w)}:
        x = re.sub('^ال(?=..)', '', x)
        for y in {x, re.sub('(?<=..)(?:ته|تها|ها|هم|ت|نا|ني|ه|وا|تهم)$', '', x)}:
            for c, r in stems(y) if len(y) > 1 else ():
                if r in attested():
                    best[r] = min(best.get(r, 9), c)
    low = min(best.values(), default=0)
    return frozenset(r for r, c in best.items() if c <= low + 0.4)


def verses(text):
    """(start, end) of the lines of verse."""
    out, after = [], False
    for m in re.finditer(r'[^\u2028]+', text):
        line = m.group()
        if not letters(line):
            after = after or bool(METER.search(line))
            continue
        poem = ' … ' in line or (after and not re.search('[.:]', line)
                                 and len(re.findall(f'[{DI}]', line)) > 0.5 * len(letters(line)))
        if poem:
            flat, at = plain(line)
            talk = next((x for x in SPEAKER.finditer(flat) if x.group('colon')), None)        # prose on the line of the verse
            out.append((m.start(), m.start() + at[talk.start()] if talk else m.end()))
        after = poem or bool(METER.search(line[-22:]))
    return out


def lemma(text, a, b, title=()):
    """(start, end) of the word explained in text[a:b]; words of the chapter's title only carry it."""
    flat, at = plain(text[a:b])
    cut = re.search(r'[.؛]', flat)
    clause = flat[:cut.start()] if cut else flat
    lo = SAY.match(clause).end()
    talk = SPEAKER.match(clause, lo)
    if talk:                                                                          # 'قال أبو عبيد: سمعت الأصمعي يقول في ...'
        lo = SAY.match(clause, talk.end()).end()
    late = re.match(r'(\S+) (?:التي|الذي|اللتان|اللذان) .*? (?:هي|هو|هما|فهو|فهي) ', clause[lo:])
    first = TOKEN.search(text, a + at[lo], b)
    if late and first and vowelled(first.group()) < 0.5:
        lo += late.end()
    elif IF.match(clause[lo:]) or re.search(r'(?:يقال|تقول|قيل) +ل[ء-ي]+ ', clause[:lo + 25]):
        so = SO.search(clause, lo + 3) or re.search(':', clause[lo:]) and re.compile(':').search(clause, lo)
        lo = so.end() if so and so.end() < len(clause) - 2 else lo
    words = [m for m in TOKEN.finditer(text, a + at[lo], b) if len(letters(m.group())) > 1][:9]
    if words and re.search('\u064f\u0651?$|\u0651\u064f$', words[0].group()) and vowelled(words[0].group()) >= 0.6:
        w = re.sub('^[وف](?=ال)', '', strip(words[0].group()))
        if w.startswith('ال') and w not in GOES_ON and w not in ('الرجل', 'المرأة', 'الطعنة', 'الناقة', 'القوم', 'الشيء', 'الناس', 'العرب'):
            return words[0].start(), words[0].end()                                   # 'والعَيْنُ المطر...'
    for need, skip in ((0.6, title), (0.6, ()), (0.45, ())):
        for m in words:
            w = strip(m.group())
            if not w.startswith('لل') and w not in CARRIER and w not in GOES_ON and not (w[0] in 'وفبل' and w[1:] in CARRIER) and vowelled(m.group()) >= need and len(bare(w)) > 1 and bare(w) not in skip:
                return m.start(), m.end()
    for m in words:
        if strip(m.group()) not in CARRIER | GOES_ON:
            return m.start(), m.end()
    return None


def openings(text, a, b, poems):
    """(start, start of the words, named) of each place in text[a:b] where a statement may begin."""
    seg = text[a:b]
    flat, at = plain(seg)
    inside = lambda p: any(x <= p < y for x, y in poems)
    out = {}
    for m in SPEAKER.finditer(flat):
        s, e = a + at[m.start()], a + at[m.end()]
        before = flat[:m.start()].rstrip(' \u2028[')
        if inside(s) or re.search(r'(?:قول|أنشدني|أنشدنا|أنشد|قاله|ورواه|رواه|رواية|عند|وكان|كان|رواها|ورواها|شك|قاله|رجع|و|إلى|فيه|حديث|غير|بن|وروى|روى|لنا|هو)$', before):
            continue
        first = not before or before[-1] in '.؟!' or inside(a + at[max(len(before) - 1, 0)])
        nxt = TOKEN.search(text, e, b)
        if m.group('colon') or first and nxt and not re.match(r' *[،.\]]', text[e:e + 3]) and vowelled(nxt.group()) >= 0.6 and strip(nxt.group()) not in GOES_ON:
            out[s] = (s, e, True)
    taken = [(s, e) for s, e, _ in out.values()]
    stops = [m.end() for m in re.finditer(r'[.؟!][ \u2028\]\[»)"]*', seg)] + [y - a for x, y in poems if a <= y < b] + [m.start() for m in re.finditer('•', seg)]
    for p in [0, *stops]:
        s = a + p + len(seg[p:]) - len(seg[p:].lstrip(' \u2028]»•'))
        if s < b and not inside(s) and not any(x <= s < y for x, y in taken):
            out.setdefault(s, (s, s, False))
    for m in re.finditer(r'[،؛] *\u2028? *(?=\[? ?وال[ء-ي]+ )', flat):                  # '، والمُقَامِقُ الذي...'
        s = a + at[m.end()]
        w = TOKEN.search(text, s, b)
        nxt = TOKEN.search(text, w.end(), b)
        if not inside(s) and nxt and re.search('[\u064f]\u0651?$|\u0651\u064f$', w.group()) and vowelled(w.group()) >= 0.6 and not strip(nxt.group()).startswith('و') and not re.match(r' *[.،:؛]', text[w.end():]):
            out.setdefault(s, (s, s, False))
    return sorted(out.values())


def statements(text, a, b, poems, title):
    """(start, lemma start, lemma end) of the entries in text[a:b]."""
    cur, found, wait = None, [], None
    title = {bare(w) for w in title.split()}
    marks = openings(text, a, b, poems)
    for i, (s, e, named) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else b
        flat, at = plain(text[e:end])
        head = flat[SAY.match(flat).end():]
        if named and not re.search('[ء-ي]', head) or cur is None and not re.search('[ء-ي]', head) or SPEAKER.fullmatch(flat.strip(' .\u2028')):                                    # 'قال أبو عبيد: الأصمعي: ...'
            wait = s if wait is None else wait
            continue
        named, s, wait = named or wait is not None, s if wait is None else wait, None
        first = re.search('[ء-ي]+', head)
        got = lemma(text, e, end, title) if first else None
        if cur is not None:
            if not got:
                continue
            w = first.group()
            if not named and re.match(r'و?(?:قال|أنشد|أنشدنا) [ء-ي]', flat) and vowelled(TOKEN.search(text, e + at[flat.index(' ')], b).group()) < 0.6:
                continue                                                              # 'قال النابغة ...'
            if not named and re.match(f'ف[{AR}]', text[s:]) and not re.match('فال', flat):
                continue                                                              # 'فدعا الله أن...'
            verse = [p for p in poems if p[1] <= s]
            if not named and verse and not text[verse[-1][1]:s].strip(' \u2028') and family(text[got[0]:got[1]]) & {
                    r for v in verse[-3:] if s - v[0] < 300 for t in TOKEN.findall(text[v[0]:v[1]]) for r in family(t)}:
                continue                                                              # explains a word of the verse
            if not named and bare(text[got[0]:got[1]]) in {bare(t) for v in verse if v[0] >= found[-1][0] and s - v[0] < 500 for t in TOKEN.findall(text[v[0]:v[1]])}:
                continue
            if re.match(r'و?ف?(?:قال|قالت|أنشدنا|أنشدني|أنشد) [^:.]{2,60}(?:[:.][ \u2028]*)?$', flat) and any(end <= p[0] <= end + 4 or s < p[0] < end for p in poems):
                continue                                                              # 'وقال لبيد:' and his verse
            quote = re.match(r'و?ف?(?:قال|قالت|أنشدنا|أنشدني|أنشد)(?: [^:. ]+){1,7}[:.]? *(?=\u2028)', flat)
            if not named and quote and any(0 <= p[0] - (e + at[quote.end()]) < 5 for p in poems):
                continue
            if w in GOES_ON and not (named and re.match(r'(?:إذا|من|كل|ما|في|إن|لا|هو|هي|هذا|كان)$', w) and not re.search('مثله|مثلها|نحوه', head[:60])):
                continue
            if named and w in ('هو', 'هي', 'هذا') and not re.match(r'(?:هو|هي|هذا) [^ ]+ *:', head):
                continue
            if vowelled(text[got[0]:got[1]]) < 0.6:
                continue
            word = text[got[0]:got[1]]
            if family(word) & cur['roots']:
                continue
        elif not got:
            m = TOKEN.search(text, e, b)
            got = (m.start(), m.end()) if m else (s, s + 1)
        cur = {'roots': set()}
        x, y = got
        if text[x] == 'و' and y - x > 3 and (text[x + 1] in 'ءآأؤإئبتثجحخدذرزسشصضطظعغفقكلمنهوي' or not named and x - s < 2 and text[x + 1] == '\u064e' and text[x + 2] != '\u0651' and not re.match(f'[{AR}][{DI}][{AR}]\u0652ت', text[x + 2:])):
            x += 1 if text[x + 1] != '\u064e' else 2                                  # 'وهُبَلٌ': the و joins
        found.append((s, x, y))
        cur['roots'] |= family(text[x:y])
    if not found and letters(text[a:b]):
        m = TOKEN.search(text, a, b)
        found.append((a, m.start(), m.end()))
    return found


def roots():
    """'page head' -> root"""
    return {w: r for r, ws in json.loads(TABLE.read_text(encoding='utf-8')).items() for w in ws} if TABLE.exists() else {}


def musannaf(book):
    poems = verses(book.text)
    book.text = METER.sub(lambda m: ' ' * len(m.group()), book.text)                  # the editor's: the metre
    book.text = re.sub(r'[\[\]•﴿]|﴾', lambda m: ' ' if m.group() in '[]•' else m.group(), book.text)
    text, table = book.text, roots()
    chapter, races = '', False
    for a, b in book.segments():
        line = text.find('\u2028', a, b)
        line = b if line < 0 else line
        title = re.sub(r'\s+', ' ', strip(text[a:line])).strip(' :.')
        body = line
        if not re.match('باب|أبواب|كتاب', title):
            title, body = chapter, a
        if title.startswith('كتاب'):
            races = 'الأجناس' in title
        chapter = 'كتاب الأجناس' if races and title in ('باب', 'كتاب الأجناس') else title
        yield entry(a - len(MARK), a - len(MARK), None, None, chapter)
        close = re.search(rf'﴿? *ب{D}س{D}م{D} ا{D}ل{D}ل[^.]{{0,60}}$|آخر كتاب[\s\S]*$', text[body:b].rstrip(' \u2028\u200c'))
        stop = body + close.start() if close else b
        if not letters(text[body:stop]):
            continue
        found = statements(text, body, stop, [p for p in poems if body <= p[0] < stop], title)
        for s, x, y in found[:1] if chapter == 'كتاب الأجناس' else found:
            s = body if s == found[0][0] else s
            head = re.sub(rf'^[وف]{D}(?=ا{D}ل)', '', text[x:y])
            r = table.get(f'{book.loc(s)[1]} {head}')
            yield dict(entry(s, s, head, r, chapter), inferred=bool(r))
        if close:
            yield entry(stop, stop, None, None, chapter)
