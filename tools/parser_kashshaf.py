"""كشاف اصطلاحات الفنون: give back the author's own text, then cut it into entries.

The edition of 1996 put a modern Arabic translation in place of the author's Persian and moved the Persian to the
footnotes. Here the translation is taken out and the Persian returns to its place. Where each translated passage
begins was worked out by tools/align_kashshaf.py and is kept in tools/kashshaf_cuts.json.
"""
import json
import re
from pathlib import Path

from arabic import HAMZA, letters
from parsers import MARK, entry

TOOLS = Path(__file__).resolve().parent
FIRST, LAST = '[مقدمة المؤلف]', 'فهرس الفرق والأعلام والقبائل'
NOTES = re.compile(r'\n?_{6,}\s*\n')
DIGITS = str.maketrans('٠١٢٣٤٥٦٧٨٩', '0123456789')
NOTE = re.compile(r'«([٠-٩]{1,2})»')
TAG = r'\[?ف[يى] ال(?:انكليزية|فرنسية) ?\]-?'
BREAK = '\f'                                              # a page turn inside the running text

# words that only Persian uses; two letters are enough to know a note of the author's
PERSIAN = set('است را كه که از در باشد شود كند كنند گويند نيست آن آنكه آنست چون بود اين اند ميشود مى خود نيز پس اگر نزد نام ودر واز '
              'وآن واين آنچه كردن شدن كرده شده آمده بمعني بمعنى خوانند نامند گفته ميان هر دو يك سه وى او ايشان بى شد'.split())
CATALOGUE = re.compile(r'\(-+ ?[٠-٩م]|[٠-٩] هـ|كشف الظنون|معجم المطبوعات|معجم المؤلفين|الأعلام [٠-٩]')


def persian_words(note):
    words = re.findall('[ء-یپچژگ]+', note)
    return sum(w in PERSIAN or bool(re.search('[پچژگ]', w)) for w in words), len(words)


def is_persian(note):
    n, total = persian_words(note)
    if not total:
        return False
    if CATALOGUE.search(note):
        return n / total > 0.2
    return n / total > 0.13 or n / total >= 0.04 and total > 3


# Persian notes too short for the count, and a Turkish catalogue note that looks like one ((page index, number))
ALSO = {(97, 2), (286, 1), (1263, 7)}
NEVER = {(846, 4)}


def authors_note(i, n, note):
    return not re.search(r'\([-+] ?م', note) and (i, n) not in NEVER and ((i, n) in ALSO or is_persian(note))


def without_languages(text):
    """Drop the English and French names, and the page headings that slipped into the text."""
    text = re.sub(r'موسوعة كشاف اصطلاحات الفنون والعلوم ج [٠-٩]+.{0,60}?ص: ?[٠-٩]+', '', text)
    text = re.sub(r'^([^\n]{2,40}:)\s*(?=^\1\s)', '', text, flags=re.M)              # the head stands on both sides of it
    text = re.sub(rf'^([^\n]*[^\n\[])(?={TAG})', r'\1\n', text, flags=re.M)
    text = re.sub(rf'^({TAG})[^ء-ي\n«]*(?=[ء-ي«(])', r'@@\n', text, flags=re.M)   # Arabic text follows on the same line
    text = re.sub(rf'^{TAG}.*$', '@@', text, flags=re.M)
    text = re.sub(r'^([ء-ي\u064b-\u0652پچژگ ]{2,40}:) +[A-Za-z][^\nء-ي]*$', r'\1\n@@', text, flags=re.M)
    return '\n'.join(x for x in text.split('\n') if not re.search('[A-Za-z]', x) or re.search('[ء-ي]', x))


def stream(raw):
    """(text of the whole book with page turns, [(page index, number, note)], pages)"""
    pages = [p for p in raw['pages'] if p.get('vol') in ('1', '2', 1, 2)]
    pages = pages[:next(i for i, p in enumerate(pages) if LAST in p['text'])]
    texts, notes = [], []
    for i, p in enumerate(pages):
        parts = NOTES.split(p['text'], maxsplit=1)
        texts.append(without_languages(parts[0]))
        if len(parts) > 1:
            bits = re.split(r'^\(([٠-٩]+)\) ?', parts[1], flags=re.M)
            if bits[0].strip() and notes:                 # the last note of the page before goes on
                notes[-1][2] += ' ' + re.sub(r'^- ?', '', bits[0].strip())
            notes += [[i, int(n.translate(DIGITS)), t.strip()] for n, t in zip(bits[1::2], bits[2::2])]
    text = BREAK.join(texts)
    for _ in range(3):
        text = re.sub(r'(?<![^\n\f])<span[^>]*>([^<]*)</span>', lambda m: '§' + re.sub(r'\s+', ' ', m.group(1)).strip() + '\n', text)
        text = re.sub(r'<span[^>]*>([^<]*)</span>', r'\1', text)
    # one mark @@ between the head and its article, whatever stood there
    text = re.sub(r'\s*(?:[-،.()\s]*@@)+(?:[^\S\n\f]*[-،.)][ \n])*', lambda m: '\n' + BREAK * m.group().count(BREAK) + '@@', text)
    return text, notes, pages


def persian_back(text, jobs, cuts):
    """Put the author's Persian in place of every translated passage. jobs: [(key, position of its mark, note)]"""
    out, last = [], 0
    for key, at, note in sorted(jobs, key=lambda j: j[1] + cuts[j[0]][0]):
        a, b = at + cuts[key][0], at + cuts[key][1]
        a, b = max(a, last), max(b, last)
        gap = '' if not a or text[a - 1] in ' \n(' else ' '
        gone = text[a:b]
        out += [text[last:a], gap, note.strip(' .'), BREAK * gone.count(BREAK), '' if re.match(r'[\s.،؛:)»]|$', NOTE.sub('', text[b:b + 9]).lstrip()) else ' ']
        last = b
    return ''.join(out) + text[last:]


# the translator's Arabic beside Persian words of the author that he left standing: 'آزمايش- الاختبار- وعند أهل الشرع'
GLOSS = re.compile(r'(?<=[ء-ی».،)\s])-+ ?([^-\n]{2,90}?) ?-')
SHARED = re.compile('بمعن[يى]|آن|يك')                      # not enough to call a gloss Persian
STAYS = 'وأداء الواجب', 'والإتمام'                         # a list of the author's own
# what the rules above cannot see
ALONE = [('قد سبق.\n\n\n\nسبق.', 'قد سبق.'), ('گشاده- مفتوح وپيدا كردن است- الاكتشاف والتوضيح-', 'گشاده وپيدا كردن است'),
         ('(وذلك لأن شجرة السرو لا ثمرة لها).', ''), ('(وهو الشهر الثاني من شهور الصيف)', '')]


def without_glosses(text):
    for a, b in ALONE:
        assert a in text, a
        text = text.replace(a, b)
    text = re.sub(r'^\(\*\).*$', '', text, flags=re.M)
    for _ in range(2):
        text = GLOSS.sub(lambda m: m[0] if persian_words(SHARED.sub('', m[1]))[0] or m[1].strip() in STAYS else '', text)
    return re.sub(r' +([.،؛])', r'\1', text)


def prepared(raw):
    """[(volume, page, text)] of the author's own text; MARK before every title and head"""
    text, notes, pages = stream(raw)
    used, jobs = {}, []
    cuts = json.loads((TOOLS / 'kashshaf_cuts.json').read_text(encoding='utf-8'))
    for i, n, note in notes:
        if authors_note(i, n, note):
            used[i, n] = k = used.get((i, n), 0) + 1
            key = f'{pages[i]["page"]}/{n}' + (f'/{k}' if k > 1 else '')
            assert text[cuts[key][2]] == '«', key             # else the source has changed: run align_kashshaf.py again
            jobs.append((key, cuts[key][2], note))
    text = persian_back(text, jobs, cuts)
    text = without_glosses(re.sub(r' ?«[٠-٩]{1,3}»', '', text))
    text = re.sub(r'\[الجزء (?:الأول|الثاني)\]|^موسوعة المصطلحات$', '', text, flags=re.M)
    text = re.sub(r'(?:^|(?<=\f))§(فائدة|تنبيه):?\n', r'\1:\n', text, flags=re.M)                       # inside a science, not a title
    text = re.sub(r'(?:^|(?<=\f))§([^\n]*)\n+(?:حرف [^\n]{4,20}\n)?(\([^()\n]{1,3}\)\n)?', lambda m: f'{MARK}{m[1].strip(":[] ")}:\n', text, flags=re.M)
    text = text.replace('\n«\n@@\n«\n', '\n')
    # the head is the last line before @@; where a line break was lost it follows the end of a sentence
    text = re.sub(r'([^\n\f@.»)]{1,60}?|\([^()\n]{1,12}\)[^\n\f@.]{1,40}|[^\n\f@.»]{1,60}?\)): ?\n(\f?)@@', lambda m: f'{MARK}{m[1].strip()}:\n{m[2]}', text)
    text = re.sub(r'(?:^|(?<=[\f ]))([^\n\f@.: ]{2,30})\n(\f?)@@', lambda m: f'{MARK}{m[1].strip()}:\n{m[2]}', text, flags=re.M)
    front, terms = text[:text.index(MARK + 'حرف الألف')], text[text.index(MARK + 'حرف الألف'):]
    text = re.sub(r'^(?=علم [^\n:]{3,30}:\n)', MARK, front, flags=re.M) + terms
    return [(p.get('vol'), p.get('page'), t) for p, t in zip(pages, text.split(BREAK))]


def convert(sid):
    """Write .cache/pages/<sid>.jsonl from the raw copy that fetch_turath.download keeps."""
    from fetch_turath import PAGES, card, download
    raw = download(sid)
    PAGES.mkdir(parents=True, exist_ok=True)
    with open(PAGES / f'{sid}.jsonl', 'w', encoding='utf-8') as f:
        f.write(json.dumps({'meta': {'from': 'turath', **card(raw)}}, ensure_ascii=False) + '\n')
        for vol, page, text in prepared(raw):
            f.write(json.dumps({'vol': vol, 'page': page, 'text': text, 'notes': False}, ensure_ascii=False) + '\n')


TITLE = re.compile(r'المقدّمة في|التقسيم$|اجزاء العلوم|الرءوس الثمانية|العلوم (?:العربية|الشرعية|الحقيقية)|فصل في')
# heads that are not Arabic: they get no root. The ones here have no Persian letter to tell by
FOREIGN = set('آب آبان أبيب أبيقي آذر آرام آزاد آشنائى أثور اوترنج آى آي اير ايلول باخون باران بت بندگى بنطاسيا بوسه بيداري بيهوشي پارسائي تاراج تر ترانه ترسا '
              'تشرى تشرين تمز تموز توانگرى توت توث تيره جانان جفا حزيران خرداد خشم خم خواب داغ دست دوستى ديدة ديوانگى ارمينياس روز روى زر زندگى ساغر سخن '
              'سروي سيم سيون شب شباط شهريور شوخي شيدا طوفسنج فاون فنك كانون كباب كرشمه كسليو كلبه كنار كيميا كيهك گبر گرمى لب ماخير ماسوري ماهي مرداد '
              'أوب خواقه التنج ارتماطيقي كلبه مژة مست مستى مهربان مهره مهر موى مي ميان ناز ناي نيسان هثور يار يتنج إيساغوجي ايساغوجي'.split())


L = '([ء-ي])'
SHAPES = [(re.compile(p), w) for p, w in (                  # which letters of the word are the root: (first, last, second)
    (f'است{L}{L}ا{L}(?:ي|يه)?', (1, 3, 2)), (f'ا{L}ت{L}ا{L}(?:ي|يه)?', (1, 3, 2)), (f'ان{L}{L}ا{L}(?:ي|يه)?', (1, 3, 2)),
    (f'ا{L}{L}ا{L}(?:ات|ي|يه)?', (1, 3, 2)), (f'ا{L}ا{L}ه', (1, 2, 'و')), (f'است{L}ا{L}ه', (1, 2, 'و')), (f'ت{L}{L}ي{L}', (1, 3, 2)),
    (f'م?ت{L}ا{L}{L}(?:ه|ين|ان)?', (1, 3, 2)), (f'م{L}ا{L}{L}ه', (1, 3, 2)), (f'مست{L}{L}{L}ه?', (1, 3, 2)), (f'م{L}ت{L}{L}ه?', (1, 3, 2)),
    (f'م{L}{L}و{L}(?:ه|ات|يه)?', (1, 3, 2)), (f'من{L}{L}{L}ه?', (1, 3, 2)), (f'{L}ا{L}{L}(?:ه|يه|ي)?', (1, 3, 2)), (f'{L}{L}[اوي]{L}ه', (1, 3, 2)))]
# words whose root the shape of the word hides; None: not from a root
KNOWN = '''
أجزاء:جزأ إخالة:خيل إختلاف:خلف إخفاء:خفي إدراك:درك أقران:قرن أوبة:أوب استحذام:خدم مؤانسة:أنس
آراء:رأي آل:أول آلة:أول أئمة:أمم آن:أون آية:أيي إباحة:بوح إباحية:بوح ابتلاء:بلو ابنة:بنو ابن:بنو بنت:بنو اتحاد:وحد اتساع:وسع اتصال:وصل اتفاق:وفق
اتفاقية:وفق إثبات:ثبت اثنينية:ثني إجازة:جوز اجتباء:جبي إحالة:حول إحصاء:حصي إحياء:حيي إخبار:خبر إخبارية:خبر إخوان:أخو أخيار:خير أداء:أدي إذالة:ذيل
إرادة:رود ارتقاء:رقي استحاضة:حيض استخذام:خدم استخدام:خدم استعارة:عور استفتاء:فتو استقراء:قري استيفاء:وفي استيلاء:ولي استيلاد:ولد إسقاط:سقط إسماعيلية:-
اسم:سمو إسوارية:- إشارة:شور اصطفاء:صفو إضافة:ضيف أطوار:طور إعادة:عود اعتياد:عود إغارة:غور إغماء:غمي إقالة:قيل إقامة:قوم إقواء:قوي اكتفاء:كفي إكراه:كره
إكفاء:كفأ اتقاء:وقي التواء:لوي امتلاء:ملأ إمالة:ميل أمناء:أمن أمهات:أمم إنابة:نوب أنانية:- إنباء:نبأ أنحاء:نحو إهانة:هون أولوية:ولي أوليائية:ولي
أوليات:أول إيجاب:وجب إيجاز:وجز إيداع:ودع إيراد:ورد إيضاح:وضح إيطاء:وطأ إيغال:وغل إيلاء:ألو إيماء:ومأ إيهام:وهم إبراز:برز إبردة:برد باب:بوب بابكية:-
بقاء:بقي بنية:بني بواده:بده بولتان:بول بينات:بين بيهشية:- بهشمية:- بنانية:- تال:تلو تام:تمم تأويل:أول تثنية:ثني تجارة:تجر تجلي:جلو تخلخل:خلخل
تذكية:ذكو تراويح:روح تربل:ربل ترجي:رجو ترجمة:ترجم تضاد:ضدد تعدية:عدو تعرية:عري تغير:غير تفاهة:تفه تفرق:فرق تقدم:قدم تقوى:وقي تلاوة:تلو توراة:-
تورية:وري تولية:ولي توأم:تأم توجيه:وجه تاريخ:أرخ توبة:توب ثومنية:- ثوبانية:- ثناء:ثني ثني:ثني جار:جور جبائية:- جزاء:جزي جلاء:جلو جنائب:جنب جنة:جنن
جهات:وجه جهة:وجه جودة:جود جوارش:- جريان:جري حاجة:حوج حال:حول حالية:حول حساب:حسب حسيات:حسس حسي:حسس حصاء:حصي حطاط:حطط حشوية:حشو حورية:حور حياة:حيي
حيوان:حيي حمى:حمم خاص:خصص خاصية:خصص خال:خول خلاء:خلو خيالات:خيل خيالي:خيل خيفاء:خيف داء:دوأ دائمة:دوم دابة:دبب دار:دور دال:دلل دواء:دوي دوائر:دور
دوالي:دلو دوران:دور دية:ودي ذات:- ذو:- ذاتي:- ذخائر:ذخر ذمة:ذمم ذوبان:ذوب رحاء:- رجاء:رجو رضاء:رضو رباني:ربب رياء:رأي رياضي:روض ريحان:روح ركة:ركك
روحاني:روح زائد:زيد زائل:زول زاوية:زوي زلة:زلل زنا:زني زكاة:زكو زعفرانية:- سائمة:سوم ساعة:سوع ساقي:سقي ستائر:ستر سدة:سدد سرائر:سرر سرمدي:سرمد سنون:سنو
سياسة:سوس سوداء:سود سيلان:سيل سواء:سوي سور:سور شاب:شبب شاذ:شذذ شراء:شري شفتان:شفه شلجمي:- شمائل:شمل شهوة:شهو شيبانية:- سليمانية:- شفة:شفه صفي:صفو
صفة:وصف صلة:وصل صداء:صدأ صبائي:صبأ ضال:ضلل ضنائن:ضنن طائر:طير طاعة:طوع طامات:طمم طامة:طمم طلاء:طلي طمأنينة:طمأن طوبى:طيب عادة:عود عارية:عور عالي:علو
عامة:عمم عدة:عدد علوية:علو عبادلة:عبد عند:- عنقاء:عنق غارة:غور غاية:غيي غرائز:غرز غيرية:غير فاء:- فائدة:فيد فتوة:فتي فرائد:فرد فرائض:فرض فناء:فني
غسانية:- قرآن:قرأ قراءة:قرأ قضاء:قضي قانون:قنن قوباء:قوب قيمة:قوم قيمي:قوم قامت:- كبائس:كبس كرة:كرو كنية:كني كلي:كلل كليات:كلل لغة:لغو لاهوت:-
لقاء:لقي متعادلان:عدل ماء:موه مائل:ميل ماهية:- مبتدع:بدع مبارأة:برأ متصل:وصل متفق:وفق متلون:لون متولدات:ولد متوعر:وعر متى:- مثاني:ثني مجاراة:جري
مجاز:جوز مجتث:جثث مجسمية:جسم مجرى:جري مجالى:جلو محل:حلل محق:حقق محاق:محق محكمية:حكم محور:حور محيط:حوط مخيلات:خيل مدار:دور مدور:دور مدير:دور مدة:مدد
مرتبة:رتب مراكز:ركز مراعاة:رعي مرتد:ردد مرخي:رخو مريد:رود مزورة:زور مزيد:زيد مزدارية:- مزدوج:زوج مساواة:سوي مسام:سمم مسامير:سمر مستحب:حبب مستعلية:علو
مستفيض:فيض مستنبط:نبط مسطح:سطح مسكين:سكن مستريح:روح مشيئة:شيأ مشيد:شيد مشتهاة:شهو مصوتة:صوت مضاف:ضيف مضاهاة:ضهي معاد:عود معاني:عني معتل:علل معد:عدد
معرى:عري معلى:- معصية:عصي معمرية:- معنعن:عنعن معنى:عني معونة:عون معيار:عير معين:عين معية:- مغيرية:- مغيرة:- مفوضة:فوض مفيد:فيد مقتدي:قدو مقولة:قول
مقول:قول مقوي:قوي مقياس:قيس مقيس:قيس مقطوع:قطع مكتومون:كتم مكالفة:كلف ملكوت:ملك مماسة:مسس مناط:نوط مناسك:نسك منزلة:نزل منصف:نصف منطقة:نطق مناولة:نول
مهتوت:هتت موارية:وري مواربة:ورب موالاة:ولي مولى:ولي مواساة:أسو موشى:وشي ميزان:وزن ميقات:وقت ميدان:ميد ميمونية:- معجم:عجم مال:مول مانعة:منع ملة:ملل
مستور:ستر مستزاد:زيد مفتوح:فتح مرة:مرر نائبة:نوب نائرة:نور نداء:ندو نية:نوي نوبة:نوب نظائر:نظر نوروز:- ناسوت:- نبيرة:- نبي:نبأ هبة:وهب هدية:هدي هل:-
هلاس:هلس هوهو:- هوية:- هيولى:- وباء:وبأ ياقوت:- يدان:يدي يرقان:يرق يزيدية:- يونسية:- يقينيات:يقن وعاء:وعي مؤقت:وقت مؤنن:أنن مؤتلف:ألف عيافة:عيف كف:كفف
دانق:- قلندريات:- جوهر:- جواهر:- بختج:- هندسة:- سفاتج:- راعي:رعي صلصلة:صلصل رواتب:رتب حطابية:- مجهولية:جهل مرحشوان:-
'''
KNOWN = {w.translate(HAMZA): r.translate(HAMZA).strip('-') for w, r in (x.split(':') for x in KNOWN.split())}


def root_hint(head):
    """(first, last, second) root letters for roots.infer, as far as the shape of the first word tells them, and the root if KNOWN"""
    word = re.sub('^وال|^ل?ال|^ل(?=إ)', '', head.split()[0].strip('،'))
    plain = letters(word).translate(HAMZA)
    if plain in KNOWN:
        r = KNOWN[plain]
        return (r[0], r[-1], r[1], r) if r else ('-', None, None)
    doubled = re.sub('[\u064b-\u0650\u0652]', '', word)
    if m := re.fullmatch(r'([ء-ي])ا?([ء-ي])ّ(?:ه|ة|ية)?', doubled):         # العلّة، المادّة
        return m[1].translate(HAMZA), m[2].translate(HAMZA), m[2].translate(HAMZA)
    for shape, where in SHAPES:
        if m := shape.fullmatch(plain):
            return tuple(None if (x := m[i] if isinstance(i, int) else i) in 'ءا' else x for i in where)
    return None


def is_foreign(head):
    words = re.sub('[\u064b-\u0652]', '', head).split()
    return bool(re.search('[پچژگ]', head)) or words[0] in FOREIGN or len(words) > 1 and words[1] in ('ماه', 'آي')


def kashshaf(book):
    """The introduction describes the sciences one by one; then the terms, letter by letter."""
    chapter, terms = None, False
    for a, b in book.segments():
        k = book.text.index(':', a)
        head = book.text[a:k].strip()
        if head.startswith('حرف ') and (head.startswith('حرف الألف') or terms) or not terms and TITLE.match(head):
            chapter, terms = head, head.startswith('حرف')
            yield entry(a, k + 1, None, None, chapter)
        else:
            chapter = chapter if terms else 'مقدمة المؤلف'
            e = entry(a, k + 1, head, None, chapter)
            if is_foreign(head):
                e['hint'] = '-', None, None                # no root begins so
            elif hint := root_hint(head):
                e['hint'] = hint
            yield e


if __name__ == '__main__':
    convert(2573)
