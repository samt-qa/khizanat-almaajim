"""الفائق في غريب الحديث.

A section is named by two letters ('الحاء مع اللام'). Inside it stand the hadiths, each followed by its gloss, and the
root is a word of the printed margin. The export drops that word into the running text: before the hadith
('أرف إذا وقعت الأرف فلا شفعة. هي الحدود'), or, more often in the first two volumes, where the gloss begins
('... أربعة أثواب سند. | سند هو ضرب من البرود'). In the second case the article starts back at its hadith.
"""
import re

from arabic import HAMZA, WEAK, letter_names, letters, spelled, strip
from parsers import DI, entry

NL = '\u2028'
LETTER = {'الحيم': 'الجيم', 'االسين': 'السين'}               # slips in the section titles
TITLES = {'الراء مع الياء': 'رب', 'الباء مع الباء': 'بب'}    # the first of the two 'الراء مع الياء' is the section of رب

HONOR = (r'(?:رض[يى] الله (?:تعال[يى] )?عن|رحم(?:ه|ها|هما|هم|ة) الله|عليه السلام|عليهما السلام|كرم الله|صلوات الله|لعنه الله|[﵀﵁﵂﵃﵄﵇﵈﵉﵊])')
PROPHET = r'(?:ﷺ|﵌|صل[يى] ا?لله|صل[يى] ألله|﵊)'
KIN = r'(?:أبو|أبي|أبى|ابن|بن|بنت|ابنة|أم|عبد|عبيد|آل|ذو|ذي)'
SPEAKER = re.compile(rf'\W*(?:في حديث |وفي حديث |وعن |عن )?((?:{KIN} )?[ء-ي]+(?: (?!قال|أن|إن|كان|في|من)[ء-ي]+){{0,5}}?) ?{HONOR}')
NOT_NAME = set('قال وقال فقال ومنه ومن وعن وروى وروي ويروى وقيل قيل يقال ويقال اي وهو هو وهي هي ثم وكان وان وفي ولا وما يعني والمعني قلت فقلت قالت وقالت فقالت اراد يريد '
               'وانشد حتي فلما ولما فان واما اما اذا واذا فاذا كما كان وانما انما الا قول قوله وقوله كقول ومثله ونحوه عند بين علي ان انه فسال سال وسال فدعا وقد قد لو '
               'اتاه اتي جاء راي دخل مر كتب خطب صلي بعث يا اللهم فجاء'.split()) - {'علي'}
SCHOLAR = re.compile(r'(?:أبو عبيد|أبي عبيد|الأصمع|الزجاج|المبرد|سيبوي|الخليل|أبو زيد|أبي زيد|القتيب|القتبي|الأزهري|شمر|النضر|أبو عمرو|أبو سعيد الضرير|أبي سعيد الضرير|ابن الأعرابي|'
                     r'الفراء|الكسائي|ثعلب|ابن دريد|الليث|أبو علي|أبو حاتم|ابن السكيت|أبو حنيفة|الشافعي ﵀ في)')
VERB = ('نهى نهي كتب سئل خطب بعث لعن أتى أتي أتاه أتته دخل دخلت مر رأى رأي صلى قدم أهدى أهدي توفى توفي خرج ذكر أمر جاء جاءه جاءته استأذن اللهم لعن قضى سأل سألته أقطع '
        'أعطى أكل ضحى احتجم مات كان كانت كانوا كنت إن إنه إنها إنكم إنما إني لا ليس من ما أيما إذا خير يا ثلاث مثل أول لو لعل لأن تكون يكون يأتي يؤتى يخرج يوشك ألا أيها عليكم إياكم '
        'أعطوا خذوا اتقوا احفظوا استعيذوا تزوجوا غيروا نعم بئس كل أربع خمس صوموا رحم أفضل أحب المؤمن المسلم المؤمنون المسلمون الإيمان الناس لتركبن ليس قيل').split()
VERB = {letters(w) for w in VERB}
STRONG = {letters(w) for w in 'نهى كتب سئل خطب بعث لعن أتى أتي أتاه أتته دخل مر رأى صلى قدم أهدى أهدي توفى خرج ذكر أمر جاءه جاءته قضى أقطع ضحى احتجم اللهم إن إياكم أيما'.split()}
GLOSS = {letters(w) for w in ('أي أى اي هو هي هى هما هم هن وهو وهي وهى وهما وهم وهن يقال ويقال قيل وقيل يعني يعنى يريد ويريد أراد أرادت أرادوا وأراد جمع مصدر معناه ومعناه المعنى والمعنى والأصل وأصله أصله '
         'ومنه ومنها ومثله ونحوه ونظيره واحدها واحدته واشتقاقه وقد وقال وعن وروى وروي ويروى وروى وإنما قالوا وقالوا وأما ويجوز وفيه ومن وكان وكأنه كأنه والضمير الضمير وكذلك وذلك وهذا هذا هذه وهذه ومعنى وفلان والواحد الواحد '
         'فعيل فعول فعال مفعل أنشد وأنشد قلبت بمعنى شبه شبهه ضرب عنى كنى جعل جعله ضربه تصغير وتصغيره').split()}

# marginal words printed as nouns or verbs: the root is worked out here
DERIVED = dict(p.split('=') for p in (
    'إجار=أجر إحنة=أحن أراك=أرك أروى=أرو آزاه=أزي أسني=أوس أدلم=دلم أبو=أبو أضا=أضو ببان=ببن ببة=ببب بحبوحة=بحبح بحنانة=بحن بحثة=بحث بخترى=بختر بذاذة=بذذ بريد=برد برقاء=برق برة=برو '
    'برثمة=برثم براز=برز برزة=برز برىء=برأ برهوت=بره بربرة=بربر البراء=برأ البشام=بشم البضيض=بضض بطاقة=بطق البطة=بطط بظارة=بظر بعال=بعل بعثة=بعث بعليا=بعل البعولة=بعل بغاء=بغي البهلة=بهل '
    'البهار=بهر البياض=بيض تنور=تنر تنوخ=تنخ تومة=توم ثؤاج=ثأج ثبان=ثبن ثدية=ثدي ثغامة=ثغم ثفاء=ثفأ ثفنة=ثفن ثلة=ثلل ثواء=ثوي جحام=جحم جداد=جدد جداء=جدو جديلة=جدل جليب=جلب جلاء=جلو جلحاء=جلح '
    'حبلة=حبل حذاء=حذو حراوة=حرو حزور=حزر حكمة=حكم حلوان=حلو حمرة=حمر حمة=حمم حانوت=حنو حياء=حيي حيهل=حيي زندا=زند سنة=سنه شأشأ=شأشأ شرة=شرر شفرة=شفر شاة=شوه صأصأ=صأصأ ضأضأ=ضأضأ '
    'عثرى=عثر عرة=عرر عرزوم=عرزم عطاء=عطو عماء=عمي فروة=فرو فلاح=فلح فهة=فهه قواء=قوي قوة=قوي كأكأ=كأكأ كبهة=كبه كهكة=كهكه كهة=كهه لمة=لمم لابة=لوب مراء=مري مرأة=مرأ مرة=مرر مليح=ملح '
    'نأنأ=نأنأ نقاب=نقب وحوح=وحوح ولول=ولول هوة=هوو هيعة=هيع جاد=جدد باء=بوأ عنا=عنو عنست=عنس قلن=قلل فلتت=فلت إصطفل=إصطفل آزت=أزي عصا=عصو غدا=غدو حقا=حقو جفا=جفو رحا=رحي').split())
# marginal words misread in the export, by section
MISREAD = {('جب', 'حبن'): 'جبن', ('جح', 'جحى'): None, ('جز', 'جرز'): 'جزر', ('جز', 'حزر'): 'جزر', ('جم', 'حمل'): 'جمل', ('جن', 'حنب'): 'جنب', ('حب', 'جبل'): 'حبل',
           ('حف', 'خفف'): 'حفف', ('حف', 'خفش'): 'حفش', ('حق', 'حزق'): 'حقب', ('خب', 'حبث'): 'خبث', ('خز', 'حزم'): 'خزم', ('دح', 'دخس'): 'دحس', ('قت', 'فتن'): 'قتن', ('نف', 'نقل'): 'نفل',
           ('ني', 'نبر'): 'نير', ('نش', 'يشنش'): 'نشنش', ('سو', 'سمع'): 'سوأ', ('يس', 'ياسر'): 'يسر', ('خض', 'ضرب'): 'خضر', ('تو', 'ثولة'): 'تول', ('مص', 'المسح'): 'مسح', ('مس', 'المسح'): 'مسح',
           ('ثن', 'ثئد'): None}
MISREAD = {k: v for k, v in MISREAD.items() if v}
# not marginal words, though they look it: ordinary words at a line start, or a second word inside one gloss
SKIP = set(tuple(x.split('/')) for x in ('2/122/زمج 1/40/آزت 1/41/آزت 1/138/البهنس 1/194/جاد 1/429/دفواء 2/10/ذعط 2/57/رصع 2/128/زندا 2/330/ضبث 2/444/عضتهم 3/148/فأقبل 3/381/مقاه 1/90/بذة '
                                         '1/168/ثفاه 1/169/ثفاه 1/175/ثمة 1/154/تلان 4/22/نقاب 2/399/عجرى 1/200/جذعم/أمر 1/131/بنن/أبيني 1/156/تنأ/ابن 2/9/ذرب/الحسن 2/316/صمع/في 2/320/صوى/ابن 2/324/صيء/أنس').split())
INLINE = set(tuple(x.split('/')) for x in '1/425/دعب 1/432/دقر 1/432/دكدك 1/433/دكك 1/435/دلم 1/435/دلج 1/166/ثع 1/168/ثفاء 1/420/دد 1/421/درقل 1/414/دحسم'.split())
# marginal words of volumes 1 and 2 at the gloss, though the words after them do not look like one
GLOSSED = set(tuple(x.split('/')) for x in '''2/53/ردغ 1/233/جمم 1/45/أشش 1/52/ألب 1/61/أنف 1/65/أول 1/87/بدو 1/89/بدح 1/92/بريد 1/93/برا 1/100/برىء 1/103/برى 1/133/بوأ 1/142/البياض 1/162/ثبج 1/169/ثفل 1/183/جئث 1/191/جحام
    1/201/جذل 1/220/جفن 1/219/جفأ 1/222/جفن 1/224/جلس 1/225/جلل 1/253/حبس 1/253/حبب 1/259/حتف 1/262/حجز 1/295/خفف 1/305/حلس 1/306/حل 1/309/حلل 1/310/حلقن 1/310/حلى 1/311/حلف 1/315/حمز 1/323/حنث
    1/362/خرب 1/365/خرج 1/370/خشب 1/409/دبر 1/418/دحل 1/422/درد 1/430/دفع 1/435/دلج 1/435/دلم 2/3/ذأل 2/23/ربا 2/27/ربع 2/35/رتج 2/53/ردب 2/54/رزم 2/67/رعج 2/93/روض 2/93/روغ 2/123/زمخ 2/132/زوج
    2/141/زهى 2/150/سبهلل 2/157/سجح 2/157/سجد 2/168/سدد 2/192/سلم 2/220/شبع 2/257/شقح 2/258/شقص 2/272/شهد 2/283/صبح 2/302/صفق 2/312/صلب 2/320/صوع 2/324/صير 2/360/طرطب 2/366/طلع 2/372/طيب 2/408/عذر
    2/411/عرق 2/416/عرس 2/421/عرو 2/438/عصم 2/443/عضه 2/9/ذرى 1/43/أسني'''.split())
# sections whose first marginal word is lost: (word that follows, page) -> the root its hadith is about, and where the next hadith opens
LOST = dict(p.split('=') for p in '''2/298/صعر=صعد 3/36/عود=عول 3/68/غشمر=غشش 3/72/غلق=غلل 3/79/غور=غوط 3/93/فدد=فدم 3/199/قصص=قصب 3/212/قعى=قعد 3/220/قلس=قلح 3/225/قمن=قمص 3/246/كتم=كتب 3/325/لقس=لقح 3/338/ليس=ليط
    3/400/نبب=نبذ 4/23/نكل=نكف 4/62/وشع=وشق 4/79/ولى=وله 4/88/هبت=هبو 4/92/هجر=هجم 4/109/هلل=هلع 1/105/بازل=بزز:خطب_يوم_فتح 1/116/البضيض=بضع:النخعي_رحمه 1/145/تبع=تبن:إن_مريم_ابنة 1/159/تيا=تيع:عمر_رضي 1/161/ثبان=ثبج:عمررضي
    1/180/ثوب=ثور:إذا_ثوب_بالصلاة 1/193/جدل=جدد:إني_عندالله 1/413/دحض=دحم:كان_﵌_يصلي 1/408/دبح=دبر:نهى 2/316/صنب=صنبر:أتاه_ﷺ_أعرابى 2/318/صوع=صور:قتل_محلم'''.split())
# the gloss repeats the marginal word: '| البس البس: السوق والطرد'
DOUBLED = dict(p.split('=') for p in '''1/29/الأدم=أدم 1/78/البجباج=بجبج 1/79/البجاد=بجد 1/81/البحراني=بحر 1/86/البديع=بدع 1/105/بازل=بزل 1/107/البس=بسس 1/110/التبشبش=بشش 1/116/البض=بضض 1/139/الابتهار=بهر
    1/144/الإتآر=تأر 1/145/التبعة=تبع 1/446/الدهر=دهر 2/318/صوع=صوح'''.split())
# where the hadith opens, when no stop or name tells it; nothing: the article starts at its marginal word
OPENS = dict(p.split('=') for p in '''1/92/برث=يبعث الله منها|1/123/بقر=نهى عن التبقر|1/136/بهر=سار ليلة|1/150/ترص=وفي الحديث: لو وزن|1/157/تو=الاستجمار تو|1/165/ثرى=دعا في بعض أسفاره|1/261/حجن=توضع الرحم|1/270/حذا=في ليلة الإسراء|1/271/حرس=لا قطع في حريسة|2/5/ذبح=عاد البراء|2/77/رقب=لا رقبى|2/84/رمى=لو أن أحدكم|2/147/سبأ=تسعة أعشراء|2/239/شرى=جمع بنيه|2/246/شظى=يعجب ربك|2/247/شظى=يعجب ربك|1/31/أدلم=|1/55/ألق=|1/92/برقاء=أبرقوا فأن|1/93/براز=انطلق للبراز|1/96/برزة=|1/109/البسر=الأشجع العبدي|1/132/بوك=جاء وهم|1/134/بوص=كان جالسا في ظل|1/136/بهش=قال لرجل: أمن|1/167/ثغر=|1/181/ثواء=عمر ﵁ كتب إليه|1/199/جدا=عطاء قال في|1/221/جفف=عمر ﵁ كيف|1/226/جلز=|1/228/جلل=قد ابي بن خلف|1/232/جمز=وضاة المغيرة|1/239/جنه=علي بن الحسين|1/240/جنق=|1/264/حدد=قال في السنة:|1/278/حزق=كا يرقص الحسن|1/296/حفز=صلى فجاء رجل|1/299/حقق=قال للنساء:|1/307/حلل=أحلوا الله|1/311/حلج=ومه حديث المغيرة|1/105/البزو=في قصيدة أبي طالب|1/338/حول=معاوية بن أبي سفيان|1/343/حيص=ابن عمر ﵄ كان في غزاة|1/352/خبط=أبو عبيدة ﵁ خرج|1/369/خشخش=وروى: ما دخلت|1/375/خصم=قالت أم سلمة|1/382/خطم=تخرج الدابة|1/388/خلل=بعث ﷺ رجلا|1/389/خلص=لا تقوم الساعة|1/391/خلف=ابو بكر ﵁ جاءه|1/399/خنز=لولا بنو إسرائيل|1/434/دلع=امرأة رأت|2/5/ذبر=أهل الجنة خمسة|2/4/ذبر=أهل الجنة خمسة|2/7/ذرأ=|2/7/ذرو=أما أول الثلاثة|2/24/ربض=مثل المنافق مثل الشاة بين|2/50/رحى=علي ﵇ قال سليمان|2/94/رهن=|2/117/زقف=يأخذ الله|2/124/زمر=سعيد بن جبير ﵁ أتى|2/141/زهد=خالد كتب إلى|2/147/سبط=أتى ﷺ سباطة|2/196/سمم=لما قدم المهاجرون|2/210/سوج=أبو هريرة رضي|2/212/سهم=عن مطرف|2/249/شعل=شق المشاعل|2/260/شلشل=|2/267/شوه=بينا أنا نائم|2/274/شيع=قال لعكاف|2/282/صبع=قلب المؤمن|2/299/صعق=|2/320/صوت=العباس رضي|2/335/ضرر=قيل له ﷺ|2/364/طفف=كلكم بنو آدم|2/364/طفى=بضعة المنصب|2/440/عصب=عمرو رضي|3/14/عقل=أبو بكر رضي الله تعالى عنه منعته|3/16/عقر=لا تأكلوا من تعاقر|3/33/عنج=|3/73/غلق=|3/77/غمر=|3/85/فأل=|3/124/فضخ=|3/149/فهة=|3/172/قرس=|3/184/قرش=|3/197/قشب=مر صلى|3/201/قصر=|3/243/كبد=الكباد من|3/332/لابة=|3/357/مرر=|3/370/مصر=|3/384/ملأ=|3/401/نبر=|3/424/نسب=أبو بكر رضي الله تعالى عنه كان|3/428/يشنش=لم يصدق امرأة|3/443/نطف=لا يزال الإسلام|4/48/وحوح=في شعر أبي طالب|4/91/هتم=أبو عبيدة رضي|1/309/حلف=من كان حليفا|2/145/سبر=|1/363/خرف=|2/388/عبرب=|3/247/كتن=|4/24/نكب=|2/397/عجج=لا تقوم الساعة|3/22/علق=قالت أم قيس|4/74/وقى=من سأل|3/26/عماء=|3/103/فرد=|3/153/قبط=|3/180/قرر=|4/18/نقخ=|4/122/هيد=|1/394/خلى=معتمر|2/33/ربع=جمع في متربع|1/89/بدح=بكر بن عبد الله|1/103/برى=على بن الحسين|1/169/ثفل=قال في غزوة|1/219/جفأ=في لحوم الحمر|1/220/جفن=قال عبد الله بن الشخير|1/259/حتف=وقال فيمن خرج|1/295/خفف=إنا لم نشبع|2/23/ربا=في صلح أهل|2/93/روغ=وفى الحديث: إذا|2/443/عضه=قال ألا أنبئكم|2/157/سجح=عائشة رضي|2/272/شهد=أبو أيوب|1/253/حبس=الخيل ثلاثة|1/305/حلس=وفي حديثه: إنه|2/324/صير=ما من أمتي|2/93/روض=|1/315/حمز=قال أنس بن مالك|2/123/زمخ=تلا القرآن|1/207/جرمز=الشعبي|1/84/بخترى=الحجاج أتي|1/414/دحسم=كان ﷺ يبايع|2/53/ردب=في الحديث: منعت|2/53/ردغ=الشعبى رحمه|2/219/شبك=إذا توضأ أحدكم|2/299/صعق=كان ﵁ يصيح|1/233/جمم=قال أبو ذر|1/71/باء=علي ﵁ سلم|1/299/حقب=لا رأى لحازق|2/126/زنن=|1/133/باء=فقال: أخبرني'''.split('|'))


def key(word):
    k = letters(word).translate(HAMZA)
    return 'ء' + k[1:] if k[:1] == 'ا' else k


def names(title):
    t = strip(title)
    if t in TITLES:
        return TITLES[t]
    return ''.join(letter_names(' '.join(LETTER.get(w, w) for w in t.split())))


def within(word, sec):
    """The word opens with the two letters of the section."""
    k = key(word)
    return 2 <= len(k) <= 7 and k[0] == sec[0] and (k[1] == sec[1] or (k[1] in WEAK and sec[1] in WEAK))


def lines(book):
    """(start, end, at the top of a page) of each printed line."""
    cuts = sorted({0, *book.starts, *(m.end() for m in re.finditer(NL, book.text))})
    tops = set(book.starts)
    for a, b in zip(cuts, cuts[1:] + [len(book.text)]):
        s = book.text[a:b].rstrip(NL + ' ')
        lead = len(s) - len(s.lstrip(' .\u200c'))
        if s.strip(' .\u200c'):
            yield a + lead, a + len(s), a in tops


KNOWN = set()                                                 # names found with a blessing at the start of a hadith
LETTERS = set('ءآأؤإئابةتثجحخدذرزسشصضطظعغفقكلمنهوىي')
BLESSED = f'(?:[رَضِيَى]+ [{DI}ا-ي]+ (?:تَ?عَ?الَ?[ىي] )?عَ?ن|رَ?ح[{DI}]*م|[﵀﵁﵂﵃﵄﵇﵉])'
LINK = {letters(w) for w in ('المؤمنين المؤمنون الإمام الشيخ الحسن الحسين الحسنين عمرو معاوية أبو أبي أبى أبا ابن بن بنت أم عبد عن حديث قال قالت قول أن إن علي على إلى لعن مع بين عند سأل بعث كان رأى رأيت أتى جاء دخل إمرة خلافة زمن أيام عهد مثل يا يد كتاب وبين كلام خطبة قتل '
                             'لقي ولى بايع زوج رأي مولى أخت أخو أخي ابنة سمع سمعت لقيت أتيت سألت كتب خطب من في له لها أصحاب قراءة مذهب عمل بيت صاحب امرأة').split()}


def first(s, n=1):
    return [w.strip('.،:؛()[]{}﴿﴾/-') for w in strip(s).split()[:n] if w.strip('.،:؛()[]{}﴿﴾/-')]


def speaker(s, known=()):
    """'عمر ﵁ ...', 'النخعي ﵀ ...', 'أنس: ...': the companion or follower who opens a hadith."""
    t = strip(s[:160]).lstrip(' .[/' + NL)
    m = SPEAKER.match(t)
    if m:
        ws = m.group(1).split()
        return letters(ws[0]).translate(HAMZA) not in NOT_NAME_K and not SCHOLAR.match(m.group(1))
    ws = [w.strip(':،') for w in t.split()[:4]]
    return any(' '.join(ws[:n]) in known for n in (3, 2, 1))


NOT_NAME_K = {letters(w).translate(HAMZA) for w in NOT_NAME}


def opens(s, known=()):
    """2: surely the opening of a hadith; 1: perhaps; 0: no."""
    t = re.sub(r'\bفى\b', 'في', strip(s[:200]).lstrip(' .[/' + NL))
    t = re.sub(r'^أمير المؤمنين ', '', t)
    ws = t.split()
    if not ws:
        return 0
    w = letters(ws[0])
    head = ' '.join(ws[:6])
    if re.match(rf'\W*(?:النب[يىث]|الني|رسول الله) {PROPHET}|\W*في (?:الحديث|حديثه?|ذكر|قصة|ليلة|الدعاء|صفة|كتاب|وصيته|خطبته|قوله تعالى)|\W*(?:كان من دعائه|قال في خطبته)', t):
        return 2
    if speaker(s, known):
        return 2
    if w[:1] in 'وف' and len(w) > 3 and w not in VERB:
        return 0
    if re.search(PROPHET, ' '.join(ws[:4])) and w not in GLOSS:
        return 2
    if w in STRONG:
        return 1.5
    return 1 if w in VERB else 0


def glosses(s, before=''):
    """The sentence explains a word: 'أي ...', 'هو ...', 'السدف: الضوء'."""
    t = strip(s).lstrip(' .[/' + NL)
    ws = t.split()
    if not ws:
        return False
    w = letters(ws[0])
    if w in GLOSS and not (w == letters('وعن') and speaker(s)):
        return True
    if w in ('قال', 'وقال') and (SCHOLAR.search(' '.join(ws[1:6])) or t.rstrip().endswith(':') or '...' in t[:30]):
        return True
    if SCHOLAR.match(t):
        return True
    m = re.match(r'[^:]{2,40}?:', t)
    if m and w not in VERB and w not in ('قال', 'فقال', 'قالت', 'فقالت', 'وقال', 'قالوا', 'فقالوا') and len(m.group().split()) <= 4:
        return True
    core = key(w[2:] if w.startswith('ال') else w)
    return w.startswith('ال') and len(core) > 2 and spelled(core, strip(before)[-900:])


def sentences(text, a, b):
    """Offsets of the sentences between a and b; a companion named with his blessing opens one even without a stop."""
    out, at = [], a
    cuts = {a + m.end() for m in re.finditer(rf'[.؟!](?=[ {NL}])|\.\.\.|[{NL}/]', text[a:b])}
    for m in re.finditer(rf'(?<= )(?=((?:\S+ ){{1,4}}?){BLESSED})', text[a:b]):
        name = strip(m.group(1)).strip()
        w = strip(text[max(a, a + m.start() - 30):a + m.start()]).split()[-1:]
        if name in KNOWN and w and w[0][-1] in LETTERS and letters(w[0]).lstrip('وف') not in LINK:
            cuts.add(a + m.start())
    for e in sorted(cuts):
        if strip(text[at:e]).strip(' ./' + NL):
            out.append((at, e))
            at = e
    if strip(text[at:b]).strip(' ./' + NL):
        out.append((at, b))
    return out


PLAIN = {letters(w) for w in 'أي أى اي هو هي هى هما هم هن وهو وهي يقال ويقال قيل وقيل يعني يعنى يريد أراد أرادت جمع والمعنى والأصل وأصله ومنه'.split()}


CARRIES = re.compile(r'[\s.]*(?:قال ?:|فقال|فقلت|فقالت|قالوا ?:|قالت ?:|وروى|وروي|ويروى|فلما)')      # goes on with the hadith before it


def hadith_before(text, lo, at, known, sure):
    """Start of the hadith whose gloss begins at `at`: go back to its opening, but not past the gloss of another one."""
    best, passed, weak, n = None, False, None, 0
    parts = sentences(text, lo, at)
    for i in range(len(parts) - 1, -1, -1):
        a, b = parts[i]
        s = text[a:b]
        o = opens(s, known)
        # what stands right before a gloss is the end of the hadith, unless it speaks like a gloss itself
        glossy = letters(first(s)[0]) in PLAIN if sure and i == len(parts) - 1 and first(s) else glosses(s, text[max(lo, a - 900):a])
        if o < 2 and glossy:
            if best is not None or weak is not None:
                break
            passed = True
            continue
        if i == 0 and lo and not o:
            break                                # the tail of what the previous marginal word opened
        if o >= 1.5:
            best = a
            if passed or o == 2 and speaker(s, known):
                break
        elif o == 1 or weak is None:
            weak = a
        elif not passed and best is None:
            weak = a if opens(text[weak:weak + 200], known) == 0 else weak
    if best is not None:
        i = next((i for i, (a, b) in enumerate(parts) if a == best), 0)
        while i and CARRIES.match(strip(text[best:best + 40])) and not glosses(text[slice(*parts[i - 1])], text[max(lo, parts[i - 1][0] - 900):parts[i - 1][0]]):
            i -= 1
            best = parts[i][0]
    if best is None and weak is not None:
        if passed and opens(text[weak:weak + 200], known) == 0:
            return None                              # one more word of the same hadith
        verse = text.rfind('...', weak, at - 3)
        if verse > 0 and len(strip(text[verse:at])) > 25:
            weak = verse + 3
    return best if best is not None else weak


def tail(text, a, b):
    """The list of references that closes a section: 'مأبورة في (سك) . إبان في (قح) .'"""
    cut, odd = b, 0
    parts = [m for m in re.finditer(r'[^.]*(?:\.|$)', text[a:b]) if strip(m.group()).strip(' ./[]' + NL)]
    for m in reversed(parts):
        s = strip(m.group()).replace(NL, ' ')
        if re.search(r'(?:^|[\s\[(])ف[يى] ?\(? ?[ء-ي](?: ?[ء-ي]){0,4}(?: ?\)? ?و ?\([ء-ي ]+)? ?[)\]:/ .]*$', s.strip()) and len(s.split()) < 10:
            cut, odd = a + m.start(), 0
        elif odd or len(s.split()) > 4:
            break
        else:
            odd = 1
    return cut


def faiq(book):
    text = book.text
    known = set()
    for m in re.finditer(rf'[.؟!{NL}] ?((?:{KIN} )?[ء-ي]+(?: (?!قال|أن|إن|كان|في|من)[ء-ي]+){{0,3}}?) ?{HONOR}', strip(text)):
        w = m.group(1)
        if letters(w.split()[0]).translate(HAMZA) not in NOT_NAME_K and not SCHOLAR.match(w):
            known.add(w)
    known = {w for w in known if len(w) > 2} - {'النبي', 'الله', 'رسول الله', 'الحديث', 'سلام', 'إبراهيم', 'موسى', 'عيسى', 'آدم', 'داود', 'جبريل', 'جبرائيل'}
    KNOWN.clear()
    KNOWN.update(known)
    titles, marks, sec, chap = [], [], None, None
    for a, b, top in lines(book):
        s = text[a:b]
        t = re.sub(r'\s+', ' ', strip(s)).strip(' .')
        if '\u200c' in text[max(a - 5, 0):a]:
            titles.append((a, b, None))
            sec = None
            continue
        if re.fullmatch(r'\S+ مع \S+', t) and len(names(t)) == 2:
            sec, chap = names(t), t
            if sec == 'رب' and any(x[2] == t for x in titles):     # the second 'الراء مع الياء' is what it says
                sec = 'ري'
            titles.append((a, b, chap))
            continue
        if not sec:
            continue
        m = re.match(rf'\[?([ء-ي{DI}]+)(:?)(?=\s|$)', s)
        page = book.loc(a)
        if m and marginal(m.group(1), m.group(2), s[m.end():], sec, page, top, text[:a]):
            marks.append((a, a + m.end(), m.group(1), chap, sec, 'line'))
        for m in re.finditer(rf'(?<=\s)([ء-ي{DI}]+)(?=\s)', s):
            w = m.group(1)
            if (page[0], str(page[1]), strip(w)) in INLINE or inline(w, s[:m.start()], s[m.end():], sec, page):
                marks.append((a + m.start(), a + m.end(), w, chap, sec, 'inline'))
    marks.sort()
    ends = [t[0] for t in titles[1:]] + [len(text)]
    opening_words = 'بسم الله الرحمن الرحيم'
    yield dict(entry(0, re.match(r'(?:\S+\s+){3}\S+', text.lstrip()).end() + len(text) - len(text.lstrip()), opening_words), section=True)
    for (a, b, chapter), end in zip(titles, ends):
        if chapter is None:
            yield entry(a, b, None)                       # 'حرف الباء'
            continue
        yield entry(a, b, None, None, chapter)
        stop = tail(text, b, end)
        prev, clear = b, b
        mine = [m for m in marks if b <= m[0] < stop]
        if stop < end and strip(text[stop:end]).strip(' .[]' + NL):
            yield dict(entry(stop, stop, chapter, None, chapter), section=True)
        for n, (p, q, word, _, sec, how) in enumerate(mine):
            vol = book.loc(p)[0]
            kind = 'A' if before_hadith(text, prev, p, q, word, known, how, vol, (vol, str(book.loc(p)[1]), strip(word))) else 'B'
            if kind == 'A':
                start, body = p, q
            else:
                start = b if n == 0 else opening(text, clear, p, (*book.loc(p), strip(word))) or hadith_before(text, clear, p, known, glosses(text[q:q + 200], word))
                if start is None:
                    if marks_root(mine, n) or vol < '3' and cuts(text, prev, p) and glosses(text[q:q + 200], word):
                        continue                          # still inside the gloss of the word before
                    start, kind = p, 'B?'
                body = start if start < p else q
            lost, _, opened = LOST.get('/'.join(map(str, book.loc(p))) + '/' + strip(word), '').partition(':')
            if n == 0 and opened:
                start = body = phrase(text, b, p, opened.replace('_', ' '))
            if n == 0 and start > b and strip(text[b:start]).strip(' .' + NL):
                if lost:
                    yield dict(entry(b, b, lost, lost, chapter), inferred=True, kind='L', mark=b)
                else:
                    start = body = b
            prev, clear = q, q
            head = re.sub(rf'[:{DI}]', '', word)
            r, sure = root_of(head, sec)
            here = '/'.join(map(str, book.loc(p))) + '/' + strip(word)
            if here in DOUBLED:
                r, sure = DOUBLED[here], False
            yield dict(entry(start, body, head, r, chapter), inferred=not sure, kind=kind, mark=p)
        if not mine and strip(text[b:stop]).strip(' .' + NL):
            yield dict(entry(b, b, chapter, None, chapter), section=True)


def cuts(text, prev, p):
    """The marginal word fell in the middle of a sentence."""
    back = strip(text[max(prev, p - 60):p]).rstrip(' ' + NL)
    return bool(back) and back[-1] not in '.؟!)]﴾/:'


def phrase(text, lo, hi, said):
    """Last place between lo and hi where these words stand."""
    said = r'\s+'.join(''.join(re.escape(c) + f'[{DI}]*' for c in w) for w in said.split())
    at = [m.start() for m in re.finditer(r'(?<!\w)' + said, text[lo:hi])]
    return lo + at[-1] if at else None


def opening(text, lo, p, where):
    said = OPENS.get('/'.join(map(str, where)))
    return p if said == '' else phrase(text, lo, p, said) if said else None


def marks_root(mine, n):
    return letters(mine[n][2]) == letters(mine[n - 1][2])


def before_hadith(text, prev, p, q, word, known, how, vol, where):
    """The marginal word stands before its hadith, not before the gloss."""
    after = text[q:q + 260].lstrip(' :' + NL)
    if where in GLOSSED:
        return False
    if vol >= '3':                                     # there it does nearly always, and full stops are often missing
        return not glosses(after, word) or opens(after, known) == 2
    if text[q - 1] == ':' or text[q:q + 2].strip() == ':':
        return False
    if how == 'line' and cuts(text, prev, p):
        return False                                   # the word cuts a sentence in two
    o = opens(after, known)
    if o == 2:
        return how == 'line' or spelled(word, ' '.join(after.split()[:40]))
    if glosses(after, word) or first(after)[:1] and spelled(letters(word), first(after)[0]) and first(after)[0].startswith('ال'):
        return False
    if o >= 1:
        return True
    parts = sentences(text, prev, p)
    if parts and opens(text[parts[-1][0]:parts[-1][1]], known) == 2:
        return False
    return True


def marginal(word, colon, after, sec, page, top, before):
    if (page[0], str(page[1]), strip(word)) in SKIP or (page[0], str(page[1]), strip(word), first(after)[0] if first(after) else '') in SKIP:
        return False
    if f'{page[0]}/{page[1]}/{strip(word)}' in DOUBLED:
        return True
    k = letters(word)
    if (sec, k) in MISREAD or k in DERIVED and within(k, sec):
        return True
    if k in ('النبي', 'النبى', 'أي', 'أى', 'إن', 'أن', 'أو', 'إلى', 'ألا', 'أنا', 'إذا', 'قال', 'قالت', 'وقال'):
        return False
    d = k[2:] if k.startswith('ال') and len(k) > 4 else k
    nxt = ' '.join(first(after, 3))
    if colon and not (page[0] == '1' and 107 <= int(page[1]) <= 144):
        return False
    if d != k:
        return page[0] == '1' and 100 <= int(page[1]) <= 144 and within(d, sec) and spelled(d, nxt)
    if within(k, sec):
        return True
    # a section whose title was lost, or named by mistake
    return len(k) == 3 and key(k)[0] == sec[0] and len(word) == 3 and not top and (spelled(k, nxt) or opens(after) == 2)


def inline(word, before, after, sec, page):
    """In parts of the first volume the marginal words are not at the start of a line."""
    n = int(page[1])
    if page[0] != '1' or not (124 <= n <= 204 or 394 <= n <= 451) or (page[0], str(page[1]), strip(word)) in SKIP or (page[0], str(page[1]), strip(word), first(after)[0] if first(after) else '') in SKIP:
        return False
    k = letters(word)
    if len(k) < 3 or k.startswith('ال') or key(word)[:2] != sec or len(word) - len(k) > 1 or before.rstrip()[-1:] not in '.؟!/':
        return False
    return not re.match(r'\s*(?:\S+ ){0,3}ف[يى] ?\(', strip(after))


def root_of(head, sec):
    """(root, given by the book)"""
    k = letters(head)
    if (sec, k) in MISREAD:
        return MISREAD[sec, k], False
    if k in DERIVED:
        return DERIVED[k], DERIVED[k] == k
    if k.startswith('ال') and len(k) > 4:
        return root_of(k[2:], sec)
    if len(key(k)) == 2 or len(k) == 3 and k[2] != 'ة':
        return k, True
    if len(k) >= 4 and not set(k[1:]) & set('اويىءأإآؤئة'):
        return k, True
    return None, False
