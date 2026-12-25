"""Find the phrases that غريب الحديث لابن قتيبة explains, their heads and roots (result in hadithqutayba_cuts.json).

A hadith opens with 'وقال أبو محمد في حديث ...' or 'جاء في الحديث'. Inside it an article begins where a phrase of that
hadith is taken up again: after 'قوله', or at the head of a line or a sentence. The root is that of the word of the phrase
which the gloss repeats and which the parallel dictionaries of hadith have in the same words.
"""
import bisect
import json
import re
from collections import Counter

import parsers
from align_ibnjawzi import COMMON, KNOWN, TEXTS, WEIGHT, forms, norm
from arabic import DIAC, letters, strip
from build import BROKEN, PAGES, rejoin
from parser_hadithqutayba import CUTS, NL, chapters, clean, loose, titles

# words of the first part that stand at the head of a line without a title: the printed words (from the start of the line) -> head, root
LINES = [p.split('=') for p in '''والاستنثار سمي=الاستنثار=نثر|والتيمم بالصعيد=التيمم=أمم|والأذنان حد الرأس=الأذنان=أذن|أصل الصلاة الدعاء=الصلاة=صلو|فالركوع الانحناء=الركوع=ركع
والتحيات الملك=التحيات=حيي|والشفق الثاني=الشفق=شفق|والسبحة الصلاة=السبحة=سبح|الزكاة من الزكاء=الزكاة=زكو|والكسعة التي=الكسعة=كسع|وفي الحديث أيضا لا صدقة في الإبل الجارة=الجارة=جرر
وأصل المضاربة=المضاربة=ضرب|اختلف الناس في الإقراء=الإقراء=قرأ|والمعتق مأخوذ=المعتق=عتق|وعصبة الرجل قرابته=عصبة الرجل=عصب|الكلالة والكلالة=الكلالة=كلل
والغلول في المغنم=الغلول في المغنم=غلل|والفيء خراج=الفيء=فيأ|ومثله اليتيم=اليتيم=يتم|والكهول من الرجال=الكهول=كهل|والمذرعة الضبع=المذرعة=ذرع|والسور التي تعرف بالمئين=المئين=مأي
والمثاني ما ولي=المثاني=ثني|وأما المفصل=المفصل=فصل|بلغني عن الأصمعي أنه قال إنما سميت الرافضة=الرافضة=رفض|والذيخ ذكر الضباع=الذيخ=ذيخ
والقلة التي جعلت=القلة=قلل|وقد اختلف الناس في مقدار المد=المد والصاع=مدد|وقول القائل في افتتاح الصلاة=سبحانك اللهم وبحمدك=سبح|وقوله في صلاة الوتر=نحفد=حفد
السرحان والسرحان=السرحان=سرح|وفرق ما بين الفقير=الفقير والمسكين=فقر|فان قال لعترتي=لعترتي=عتر|وان قال لأختاني=لأختاني=ختن|وان قال لولد فلان=لولد فلان=ولد
ومن قال لأرامل=الأرامل=رمل|وانما قيل للقسم يمين=يمين=يمن|والسبع كل صائد=السبع=سبع|والغراب سبع=الغراب=غرب
وأما الوضوء مما مست النار=الوضوء مما مست النار=وضأ'''.replace('\n', '|').split('|')]
# roots of the printed titles of the first part
TITLED = dict(p.split('=') for p in '''الوضوء=وضأ|والاستنجاء=نجو|والاستجمار أيضا=جمر|والقنوت=قنت|والأذان=أذن|والتثويب=ثوب|والإقعاء=قعو|والسدل=سدل|والاضطباع=ضبع|والتدبيح=دبح|والقطنية=قطن
والقتوبة=قتب|والركاز=ركز|بيع المزابنة=زبن|والمحاقلة=حقل|والمخاضرة=خضر|والمعاومة=عوم|والمخابرة=خبر|والثنياء=ثني|وبيع العربان=عرب|وبيع المواصفة=وصف|والنجش=نجش|والشرك ثلاث=شرك
وأما شركة العنان=عنن|وأما المفاوضة=فوض|وأما بيع الخيار=خير|الشفعة=شفع|الشغار=شغر|العسيلة=عسل|الظهار=ظهر|وكفارة الظهار=كفر|الطلاق=طلق|ومتعة المطلقة=متع|والمحصنة=حصن
الصيام=صوم|الاعتكاف=عكف|الإهلال=هلل|الإحرام=حرم|العمرة=عمر|البدنة=بدن|التلبية=لبب|إشعار الهدي=شعر|استلام الحجر=سلم|الملبد=لبد|الضامر والعاقص=عقص|الرمل=رمل|الحدود=حدد|الغرة=غرر
الدية=عقل|المدبر=دبر|السرية=سري|الغنيمة=غنم|النفل=نفل|الثيب=ثيب|وأما التوراة=وري|وأما الزبور=زبر|فأما الإنجيل=نجل|أما الكافر=كفر|وأما الظالم=ظلم|وأما الفاسق=فسق|أما المنافق=نفق
والداماء=دمم|والراهطاء=رهط|وأما الفاجر=فجر|وأما الملحد=لحد|وأما الخوارج=خرج|وأما الشراة=شري|وأما المرجئة=رجأ|وأما القدرية=قدر'''.replace('\n', '|').split('|'))



# read by hand: the head as found (its first words) = root, and a better head after '>' where the found one is only the opening
FIXED = dict((lambda k, v: (re.sub('[^ء-ي ﵁﵎ﷺ]', '', k), v))(*p.split('=')) for p in '''أبو سفيان=قعد>المقعد|شريح بن هانئ=حصر>حصيرا|سمى الغراب=فسق>فاسقا|لا يستجرينكم=جري|كيما نغير=غور|أريت في المنام=نزع>أنزع|يتبشبش=بشش>تبشبش
أكبوا رواحلهم=كبب|اذا=سمو>هو تكلم يسمو|شثن الكفين=شثن|يدخلون=رود>يدخلون روادا|ولا=ذوق>ولا يتفرقون إلا عن ذواق|ماؤنا=ميع>ماؤنا يميع|لا=متح>لا يقام ماتحها|لنا من=0>لنا من ذلك ما سلموا بالميثاق
التي تنامون=نوم|اخشوشبوا=خشب|إذا أجريت الماء=جري|كان يقول: اغزوا=رمم>رماما|اللبن لا يموت=موت>اللبن لا يموت|يانح ببطنه=أنح|قلدتنا السماء=قلد|فليصطبر=صبر|من أراد البقاء=ردي>وليخفف الرداء
رجلا استخرج معدنا=تبع>متبع|عليكم من النساء الحارقة=حرق>الحارقة|حتى إذا ما ارتوى=أجن>من آجن|فجئت به للقوم=غصب|نكافىء=كفأ|في الوترة ثلث=وتر>الوترة|خشن في الناس=خشش
قفبية آبائه=قفو|كان ارتبط بسلسلة=ربض>بسلسلة ربوض|كان يؤذن على أطم=أطم>أطم|في قضاء رمضان=وتر>يواتره|أقسم لأن أكون=حضن>حضنيات|عامر بن ربيعة=خمر>الخمر|قام يوم اليمامة=وطد>طدني اليك
لرجل: كم عطاؤك=علو>العلاة بين الفودين|واختار الناس أبي=خير|أخرج لسانه=روث>روثة|ايها=أيه|تسحو=سجو|بلغها أن أناسا=أزفل>أزفلة|لقد أوجدت به=وحد|ذكر رجلا أصابه الصفر=صفر>الصفر
ثردتموه من=ثرد>ثردتموه|يفتضخ=فضخ|عليكم فلانا فانه=هيس>اهيس|امراة خاصمت زوجها=شكر>شكرها|يكتاز=كوز|التكبير جزو=جزم>جزم|من نام تحت صدف=صدف>صدف مائل|في رجل آلى=رهن>كفرسى رهان
سئل ملك الموت=أيه>أؤيه بها|أوحى الله الى داود=ضبث>أضباثهم|كان داود=أسر>الأسر|إن الله ﵎ يقيم=رخم>الرخيم|ابراهيم بن متمم=شنخف>لشنخف|أتي بأسير=زبر>أزبر|لامرأة: انك كتون=لفت>لفوت
لا يؤخذ في الصدقة=خرع>الخرع|شعبة قال: سمعته=حسب>ما حسبوا ضيفهم|ذكر معمر=نقع>لشراب بأنقع|إذا وقع العبد=أله>الهانية|جاء في الحديث: اغتربوا=ضوي>لا تضووا|يكون: يفنها=ثفن>يثفنها
عيسى بن عمر قال=غشمر>تغشمرها|لا تزال خفافا=أمم>مؤاما بها|يمتلىء حيث=طفح>طفاح الأرض|لعن من مثل=نمي>بنامية الله|الأئمة كانت=غبط>يغبط|هاجرت الى المدينة=روح>أراحت|وقولهما=نفر>من أنفارنا
يحتجره بالليل=حجر|ظأرناهما على=ظأر|تعلو عنه العين=0|واختلف الإخوان=خلف|لعبد الله بن عمر كيف=0|كثيرة الوذر=وذر|مهرودتين هذا=هرد>مهرودتين|أو تخبط=خبط|تبخلون وتجبنون=بخل>تبخلون وتجبنون وتجهلون
وافية أعينها=وفي|أو موضع قده=قدد|يصبح فيه ليلا=0|عينها هاج=هجج|لا يائس من طول=يأس|ولا تقتحمه عين=قحم|فأصبح صوت=بكك>فأصبح صوت ببكة عاليا|كأن عنقه جيد=دمي|ينظر بمثل=0|يد بحر=0
أنور المتجرد=جرد|إذا مشى فكأنما=حطط|يعظم النعمة=عظم|لا تنثى فلتاته=نثو|يخطو تكفيا=كفأ|سواء البطن=سوي|إذا كان الشأن=وكل|إذا رعى القوم=غفل|أشرفت عليها=0|يطأ أحدكم=حسس|ويقول ربك=0
وهو أقدر على=قدر|خير الماء=شبم|ولا سوداء=عنقفير|كأنه راعي=رعي|حتى رأيت الأرنبة=أرنب|وتحترش به=حرش|أو يركب جناحي=0|وضع يده=0|هذه يدى=يدي|ولا تمنيت=مني|زينت في قلبه=زين|توخ حيث=وخي
تراه مرة=0|جانبه الأيمن=0|لا تهمل الضالة=همل>لا تهمل الضالة|ان حابيا=حبو|اذا اقبلت تمشي=0|كأني نصب=نصب|قد ضرب الله=صمخ|تمشون الركبات=ركب|يخصفون أخفاف=خصف|من عماك=0|من فقرك=0
لا بأس=0|حتى يلحقوا=زرع|انه لمعزز=عزز|يشرحون النساء=شرح|فمص منها=0|وأقام أوده=أود|فقاءت أكلها=أكل|ويرأب شعبها=رأب|يفك عانيها=عنو|واجتهر دفن=جهر|ناصة قلوصا=نصص|وجهت سدافته=سدف
وأطفأ ما حشت=حشش|ورست أوتاده=رسو|فورك الى=ورك|اذا دخلت عدة=دخل|ترشح الا=رشح|علت علت=عول|ان كان اقتضي=0|الباد البصر=بدد|فابذعر النفاق=بذعر|أرم القوم=رمم|ولا تطير في=حسر|لا تقطع في=قطع
ثم قتال على=طعم|قتال على عهد=قتل|لأم ما=لأم|ولا نخول عليك=خول|ضرب الشيطان=روق|شجرها نضيد=نضد|حولناها عنك=حول|لأضربنكم ضرب=غرب|قد لفها الليل بسواق=حطم|لألحونكم=لحو|على العراقين=عرق
أنج سعد=0|لأجزرنك=ضرب|دعا أبي عمك=0|فدعا عمي=0|ولا سبيل عليه=0|وبيت حاطب=0|وله خصني=بضع|لعين نائمة=عين|أنا ابن التاريخ=0|الرجل جبار=جبر|ام حفلت=حفل|لا تنكشف=0|لو نصبت=نصب|دعا بإناء=ربض
وسبائبه تجول=سبب|عن معان عور=عور|لأثين بك=أثو|من يطل=نطق|ثم وضعه=0|غلب الحرام=0|جعلته دبر=دبر|جبار القلوب=جبر|شهيدك يوم=شهد|وثبه وسادة=وثب|كأنها عروق=أرط|نفسا أو نفسين=نفس|إن بيننا وبين=حبل
الاصر=أصر|المتفاج=فجج|فذلك=0|ويقول=0|قاس عينا=عين|مشى اليقدمية=قدم|ولم يغن=غني|اذا التقى الماءآن=لقي|فلا تعتم من=عيم|لا أبسر=بسر|ذا الحممة=حمم|إن أتركه أغرث=غرث|ألا يهيج=هيج|لنا من دفئهم=دفأ
التفاريق=فرق|الدوخلة=دخل|المنهر=نهر|الدادي=دأدأ|الاهالة=أهل|كذاك=0|الأفعو=فعو|الأفعوان=فعو|اليعاقيب=عقب|إنما=خلو>خلايا|يشرب=0|الرحمن=دمك>مد ماكا|ركوبه=بهر>الإبتهار|بعينه=نجأ>نجأة|إلة=0|وقول=صرح>بصريح|القائم=0|فانسبه الى أمه=أمم|بالعنزة=كبش>ابن أبي كبشة|ينكفت=أوب>الاوابين|الجراد=رتج>رتجهم'''.replace('\n', '|').split('|'))


def both(words):
    """The words with and without the hamza of their first letter: the print is not steady."""
    ws = {norm(w) for w in words.split()}
    return ws | {re.sub('^([وف]?)ا', r'\1ء', w) for w in ws} | {re.sub('^([وف]?)ء', r'\1ا', w) for w in ws}


WORD = re.compile(r'[ء-ي]+')
OPENS = re.compile(rf'(?:(?<=\n)|(?<=\. )|(?<=\n -))(?:و?قا+ل|ويقال|وقل|قال) ?(?:[أا]بو محمد )?(?:عبد الله بن مسلم بن قتيبة |﵀ )?(?:(?:في )?حديث (?!آخر|له آخر|حدث|فيه)|النبي ﷺ عليكم|علي ﵁|: جاء في الحديث|في قول (?:علي|عمر|عثمان|ابن))|'
                   rf'(?<=\n)[و ]?جاء في الحديث')
CHAIN = re.compile(r'\W*(?:و?(?:حدث|أخبر|خبر|حدثنا)(?:ن|ت|ه)|و?ير?وي|و?يرويه|و?رواه|و?بلغني|و?ذكره|و?سمعت|(?:هو |هذا )?من حديث|و?رويت|و?روى )')
MORE = re.compile(r'\W*و?(?:في (?:حديث|رواية|الرواية|الحديث|وجه)|ومنه حديث)')
SAID = re.compile(r'(?<![ء-ي])[وف]?(?:أما )?قول(?:ه|ها|هم|هما)(?![ء-ي])[ :]*')
NOT_SAID = re.compile(r'\W*(?:تعالى|جل|عز|﷿|تبارك|سبحانه|﴿|في|ﷺ|﵇|أيضا|هذا|لا إله)(?![ء-ي])')
GLOSS = both('اي يعني يريد يراد هو هي هم وهو وهي وهم فانه فان فهو فهي والمعني معناه يقول تقول اراد ارادت فيه يقال ويقال من ومنه مثل وهذا هذا وذلك جمع هما فاني فانها فانما وانما يعنون وقال قال ههنا هاهنا كانه')
AFTER = both('هو هي هم هما جمع واحد واحدها واحدته واحدتها ههنا هاهنا الذي التي الذين ان من مثل اي يعني يريد يقال فيه')
CLOSE = both('اصل واصل اي يعني يريد تريد يراد يقال يقول هو هي هم هكذا فان فقد وهو وهي اراد ارادت')
STOP = both(' '.join(COMMON)) | GLOSS | both('وصلي وكتب ومن واراد واردت وارادت وذكر فذكر ولذلك فذلك ولكن وانه وانها فيقال ويقول فبها فامرها كان كانه كانها انا الاصل اصل الشعر التفسير الانسان الشيخ خالد معاويه عنده عندي الاصمعي الاسود عائشه مالك وروي ويروي واصل واصله واحب الثياب الشيء شيء ايها فيها وفيها وفيه لنا ولنا تكلم الحديث دعا ذو وذو ذا ذي ذات ابا ابو ابي اب ام قوله وقوله فقوله قولها وقولها فقولها قولهم وقولهم فقد وقد كان كانت بن ابن بنت ثم حتي لم لن له لها لهم به بها بهم فيها منه منها عنه عنها عليه عليها اليه اليها هذا هذه ذلك تلك الذي التي قد كل بعض غير بين عند بعد قبل مع او ام بل كما كيف اين متي نعم انه انها انهم انك اني انا انت نحن '
                            'ولا وما فما فلا وان فاذا واذا الا الي لا ليس يا ايها الناس الرجل رجل رجلا امراه يوم اليوم اخر واحد هل فقال فقالت وقال وقالت يقول قلت وكان فكان ولم فلم وقد ولو لو اما فاما واما جاء اتي سئل')


def bare(w):
    w = norm(w)
    for p in ('وال', 'فال', 'بال', 'كال', 'ولل', 'ال', 'لل'):
        if w.startswith(p) and len(w) - len(p) >= 2:
            return w[len(p):]
    return w


def shapes(w):
    """The word as it may be repeated: without و/ف, ال."""
    k = norm(w)
    out = {bare(k)}
    if k[:1] in 'وفبلك' and len(k) > 3:
        out.add(bare(k[1:]))
    out |= {x[:-1] for x in out if x.endswith('ا') and len(x) > 4}                # وسيما، والوسيم
    return out


def rare(w):
    return norm(w) not in STOP and bare(w) not in STOP and len(bare(w)) > 1 and max((WEIGHT.get(k, 0 if k in TEXTS else 6) for k in (norm(w),)), default=6) > 0


def again(ws, i, j):
    """'كان دمثا الدمث من الرجال': the gloss begins with a word of the phrase."""
    w = norm(ws[j][2])
    return bool(re.match('[وف]?ال', w)) and any(bare(w)[:3] == bare(x)[:3] and (w[0] in 'وف' or not re.match('[وف]?ال', norm(x))) for _, _, x in ws[i:j] if len(bare(x)) > 2)


USED = set()
TOPS = set()                                        # places in the text where a page begins: it may begin a line too


def boundaries(text, a, b):
    """Words of the hadith text[a:b], and [(position, first word, word after the last)] of its explained phrases."""
    ws = [(a + m.start(), a + m.end(), m.group()) for m in WORD.finditer(text[a:b])]
    known, free = {}, True                          # the words of the hadith itself -> the place of the first one
    x = a
    for line in text[a:b].split('\n'):
        said = re.match(r'\W*[وف]?(?:أما )?قول(?:ه|ها|هم) ', line)
        if x > a and (CHAIN.match(line) or said):
            free = False
        if free or MORE.match(line):
            for m in WORD.finditer(line):
                for k in shapes(m.group()):
                    known.setdefault(k, x + m.start())
        x += len(line) + 1
    at = [w[0] for w in ws]

    def quoted(i):
        return any(known.get(k, b) < ws[i][0] for k in shapes(ws[i][2]))

    out = []
    for m in SAID.finditer(text, a, b):
        i = bisect.bisect_left(at, m.end())
        if NOT_SAID.match(text[m.end():m.end() + 40]) or i >= len(ws):
            continue
        j = i + 1
        while j < min(len(ws), i + 9) and quoted(j) and not re.search(r'[:.\n]', text[ws[j - 1][1]:ws[j][0]]) and norm(ws[j][2]) not in CLOSE and not again(ws, i, j):
            j += 1
        top = text[m.start() - 1] == '\n' and '..' not in text[m.start() - 5:m.start()]
        verse = {bare(w) for v in re.findall(r'\.\.\.([^\n]*)', text[max(a, m.start() - 400):m.start()]) for w in WORD.findall(v)}
        if top and not any(bare(ws[k][2]) in verse and rare(ws[k][2]) for k in range(i, min(i + 3, len(ws)))):
            stop = re.search(r'[:.\n]| (?:أي|يعني|يريد|فإن|فان|هو|من) ', text[m.end():m.end() + 90])
            last = bisect.bisect_left(at, m.end() + (stop.start() if stop else 1))
            while j < min(last, i + 7) and stop and norm(ws[j][2]) not in CLOSE and not again(ws, i, j) \
                    and (quoted(j) or not ws[j][2].startswith('وال')):
                j += 1
            out.append((m.start(), i, max(j, i + 1)))
        elif any(quoted(k) and rare(ws[k][2]) for k in range(i, j)) or sum(quoted(k) for k in range(i, j)) > 2:
            out.append((m.start(), i, j))
    for i in range(1, len(ws) - 1):
        s, gap = ws[i][0], text[ws[i - 1][1]:ws[i][0]]
        w = norm(ws[i][2])
        k = i + 1 if w in both('اما واما فاما') else i
        if k + 1 >= len(ws) or not quoted(k) or not rare(ws[k][2]):
            continue
        nxt, after = norm(ws[k + 1][2]), text[ws[k][1]:ws[k + 1][0]]
        article, joined = re.match('[وف]?ال', norm(ws[k][2])), w[0] == 'و'
        if '\n' in after or CHAIN.match(text[s:s + 40]):
            continue
        if '\n' in gap or s in TOPS:
            ok = '..' not in gap and ('\n' in gap or ':' in after or nxt in AFTER or article and joined)
        elif re.search(r'[.)]', gap):
            ok = '..' not in gap and (':' in after or nxt in AFTER or article and joined)
        else:
            ok = joined and article and (nxt in AFTER - {'من', 'ان', 'فيه'} or ':' in after)
        if ok:
            out.append((s, k, k + 1))
    return ws, sorted(out)


def root_of(ws, i, j, gloss, context):
    """(root, score, index) of the word of ws[i:j] which the gloss explains. gloss: words after it; context: the hadith's words."""
    near = [norm(w) for w in context]
    grams = set(near) | {x + ' ' + y for x, y in zip(near, near[1:])}
    total = sum(WEIGHT.get(g, 0) for g in grams) or 1
    said = Counter()
    for n, g in enumerate(gloss[:45]):
        if norm(g) in STOP:
            continue
        for r, c in forms(norm(g)).items():
            if c <= 2.4:
                said[r] += (1 if c <= 1.3 else 0.5) * (1 if n < 20 else 0.5)
    best = []
    for k in range(i, j):
        w = norm(ws[k][2])
        if w in STOP and j - i > 1:
            continue
        hamza = re.sub('^((?:[وف]?ال)?)ا', r'\1ء', w)                 # الاصر for الإصر
        for r, c in forms(w).items():
            if c > 5:
                continue
            books = TEXTS.get(r, {})
            s = 1.7 - 0.5 * c + 0.3 * min(3, sum(w in t or hamza in t for t in books.values()))
            s += 0.45 * min(4, said[r]) + 5 * max((sum(WEIGHT.get(g, 0) for g in grams & t) / total for t in books.values()), default=0)
            s += 0.02 * min(KNOWN[r], 20) + 0.3 * (WEIGHT.get(w, 0 if w in STOP else 7) - 5)
            if len(r) == 3 and r[1] == r[2] and (re.search(f'{r[1]}[وي](?!{r[1]})', w) or w.endswith(r[1] + 'ا')):
                s -= 1.2
            if r[2] in 'وي' and 'nihaya' not in books and 'nihaya' in TEXTS.get(r[:2] + ('و' if r[2] == 'ي' else 'ي'), {}):
                s -= 1
            best.append((s, r, k))
    if not best:
        return None, 0, None
    best.sort(reverse=True)
    s, r, k = best[0]
    other = next((x for x in best if x[1] != r and x[2] == k), (-9,))
    return (r if s >= LOW and s - other[0] >= 0.15 else None), s, k


LOW = 2.0


def plain(text):
    """The text without vowels and runs of spaces, and the place of each of its letters in the text."""
    out, at = ['\n'], [0]
    for i, c in enumerate(text):
        c = '\n' if c == NL else c
        if DIAC.match(c) or c == ' ' and out[-1] in ' \n' or c == '\u200c':
            continue
        if c == '\n' and out[-1] == ' ':
            out[-1], at[-1] = c, i
            continue
        out.append(c)
        at.append(i)
    return ''.join(out), at + [len(text)]


def hadiths(text, a, b):
    """(start, end) of each hadith of a chapter."""
    starts = [m.start() for m in OPENS.finditer(text, a, b)]
    starts = [s for s in starts if len(letters(text[a:s])) > 3] if not starts or len(letters(text[a:starts[0]])) > 60 else starts
    first = a
    out = [first] + [s for s in starts if len(letters(text[first:s])) > 60]
    return list(zip(out, out[1:] + [b]))


def words_of(ws, i, j):
    return [w for _, _, w in ws[max(i, 0):j]]


def articles(text, a, b):
    """[position, first and last word of the head (places), root, score] for one hadith."""
    ws, found = boundaries(text, a, b)
    clean_ = []
    for f in found:                                   # 'قوله: لأعصبنكم عصب السلمة. والسلمة: شجرة' : one phrase, its gloss begins after it
        if clean_ and f[1] - clean_[-1][2] < 4:
            continue
        clean_.append(f)
    out = []
    for n, (s, i, j) in enumerate(clean_):
        stop = clean_[n + 1][1] if n + 1 < len(clean_) else len(ws)
        root, score, k = root_of(ws, i, j, words_of(ws, j, stop), context(ws, i, j))
        if out and root and root == out[-1][3]:
            continue
        said = SAID.match(text, s)
        if not said and (not root or score < 3 and not re.match('[وف]?ال', ws[i][2])):
            continue                                   # a word of the hadith by chance
        head = ws[i][0]
        if j == i + 1 and re.match('[وف]ال', ws[i][2]) and not (root and root[0] == 'و' and root[1] in 'ءال'):
            head += 1
        out.append([s, head, ws[j - 1][1], root, score])
    # what stands before the first phrase: the hadith, its chain, and sometimes a gloss of its own
    lines, x, gloss = text[a:(out[0][0] if out else b)].split('\n'), a, None
    chain = next((n for n, line in enumerate(lines) if n and CHAIN.match(line)), 0)
    for n, line in enumerate(lines):
        if n > chain and len(letters(line)) > 25 and not CHAIN.match(line) and gloss is None:
            gloss = x
        x += len(line) + 1
    if out and (gloss is None or len(letters(text[gloss:out[0][0]])) < 60):
        out[0][0] = a
        return out
    end = bisect.bisect_left([w[0] for w in ws], gloss) if gloss else len(ws)
    return [[a, *lead(text, ws, end, bisect.bisect_left([w[0] for w in ws], out[0][0]) if out else len(ws))]] + out


def lead(text, ws, end, stop):
    """A hadith whose explained word does not stand at the head of a line: head (places), root, score."""
    n = next((i for i, w in enumerate(ws[:30]) if norm(w[2]) in both('انه ان انها')), -1) + 1      # after 'وقال أبو محمد في حديث النبي أنه قال'
    n = min(n + (n < len(ws) and norm(ws[n][2]) in ('قال', 'قالت')), len(ws) - 1)
    opening = [ws[n][0], ws[min(n + 4, len(ws) - 1)][1], None, 0]
    if stop < len(ws) and ws[stop][0] - ws[0][0] > 700:
        return opening                             # a long hadith, whose phrases are explained after it
    line = bisect.bisect_left([w[0] for w in ws], text.find('\n', ws[n][0]) % (1 << 40))
    if line < n + 3:
        line = len(ws)
    quote = min(line, end)
    # the word at the head of the gloss: 'الأوابون: التوابون' for 'صلاة الاوابين'
    glossed = forms(norm(ws[end][2])) if end < len(ws) and re.match('[وف]?ال', norm(ws[end][2])) and rare(ws[end][2]) else {}
    best, best_i = (LOW + 0.4, None), None
    for i in range(n, quote):
        if not rare(ws[i][2]):
            continue
        rest = words_of(ws, max(i + 1, quote if quote < stop else i + 1), stop)
        root, score, _ = root_of(ws, i, i + 1, rest, context(ws, i, i + 1))
        again = [k for k, w in enumerate(rest) if bare(w) == bare(ws[i][2])]
        score += (0.8 if again else 0) + (0.8 if any(k + 1 < len(rest) and norm(rest[k + 1]) in AFTER for k in again) else 0)
        score += 1.2 if root and glossed.get(root, 9) <= 2 else 0
        if len(bare(ws[i][2])) == 2:
            score -= 1.5
        if root and score > best[0]:
            best, best_i = (score, root), i
    return [ws[best_i][0], ws[best_i][1], best[1], best[0]] if best[1] else opening


def context(ws, i, j):
    return words_of(ws, i - 4, j + 4)


def main():
    pages = []
    with open(PAGES / '7012.jsonl', encoding='utf-8') as f:
        for p in map(json.loads, f):
            if 'meta' not in p:
                pages.append((p['vol'], p['page'], p['text'], p['notes']))
    book = parsers.Book(rejoin(pages, BROKEN['hadithqutayba']))
    clean(book)
    text, at = plain(book.text)
    place = lambda x: bisect.bisect_left(at, x, 1)
    TOPS.update(map(place, book.starts))
    for i in sorted(TOPS):
        if text[i - 1:i] == ' ' and OPENS.match('\n' + text[i:i + 90], 1):
            text = text[:i - 1] + '\n' + text[i:]
    found = []
    printed = {x[0]: x for x in titles(book)}
    parts = chapters(book)
    for a, end, b, _title, first in parts:
        if first:
            rows = [(s, e, t) for s, e, t in printed.values() if a < s < b]
            for s, e, t in rows:
                root = next((r for k, r in TITLED.items() if t.startswith(k)), None)
                found.append([s, re.sub('^(?:[وف]?أما |و(?=ال|بيع|كفار|متع|من |منه ))', '', t), root, 9])
        else:
            for s, e in hadiths(text, place(end), place(b)) if len(letters(text[place(end):place(b)])) > 20 else ():
                for x, h, hh, root, score in articles(text, s, e):
                    head = re.sub(r'\s+', ' ', book.text[at[h]:at[hh - 1] + 1]).strip()
                    found.append([at[x], head, root, score])
    for opening, head, root in LINES:
        rx = r'(?<=[\n ])' + r'[ \n:]+'.join(opening.split())
        m = re.search(rx, text)
        if not m:
            print('not found:', opening)
            continue
        found.append([at[m.start()], head, root, 9])
    for x in found:
        words = re.sub('[^ء-ي ﵁﵎ﷺ]', '', strip(x[1]))
        key = next((k for k in sorted(FIXED, key=len, reverse=True) if words == k or words.startswith(k + ' ') and ' ' in k), None)
        if key and x[3] != 9:
            root, _, head = FIXED[key].partition('>')
            x[2], x[3] = None if root == '0' else root, 8
            m = head and re.search(' ?'.join(loose(w) for w in head.split()), book.text[x[0]:x[0] + 3000])
            x[1] = re.sub(r'\s+', ' ', m.group()) if m else head or x[1]
            USED.add(key)
    print('not used:', [k for k in FIXED if k not in USED])
    found.sort(key=lambda x: x[0])
    CUTS.write_text('{"length": %d, "entries": [\n%s\n]}\n' % (len(book.text), ',\n'.join(json.dumps(x[:3], ensure_ascii=False) for x in found)), encoding='utf-8')
    print(len(found), 'entries,', sum(1 for x in found if x[2]), 'with root')
    return found


if __name__ == '__main__':
    main()
