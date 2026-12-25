"""Repairs of the source text that are more than a missing passage (those are in restored.json).

lost_madda   Tahdhib: the source turned one Quranic sign into ' صلى الله عليه وسلم 1764 - '
requote      Tahdhib: quotations of the Quran that are one or two words off, empty, or another verse
apart        words that the source ran together
Editors      what modern editors wrote between the author's words. labels: the metre of a verse and its running number;
             folios: leaf numbers of the manuscript, and the slashes that show where its lines or pages end;
             NUMBERS: footnote signs, sheet numbers and the like
"""
import re

LOST_SIGN = ' صلى الله عليه وسلم 1764 - '      # what became of '&#1764;', the small high madda
JOINED = re.compile(r'اْ|اءَا|ءَى|ء[\u064b-\u0650](?![ء-ي])|ئ|فٍ|َ|اأ')
LETTERS = re.compile(r'\{(?:ال|ك|ك.?ۤ?هيع|الۤم)$')     # inside the letters that open a sura
NOT_IN_WORD = r'(?<![ء-ي\u064b-\u0652\u0670])', r'(?![ء-ي\u064b-\u0652\u0670])'
BLESSING = re.compile(r'(عليه وسلم)(?=[ء-ي])(?!وا|ا|ن(?![ء-ي]))')


def lost_madda(text):
    """Puts the sign back; a space follows it unless the word goes on after it."""
    out, at = '', 0
    while (i := text.find(LOST_SIGN, at)) >= 0:
        out += text[at:i]
        at = i + len(LOST_SIGN)
        after = text[at:at + 4]
        goes_on = JOINED.match(after) or after[:1] == '}' or LETTERS.search(out) and re.match('ر|م|هيع|ص', after)
        out += 'ۤ' if goes_on else 'ۤ '
    return re.sub('(ۤا|اْ)(?=ءَ)', r'\1 ', out + text[at:])


def requote(pages, table):
    """table: {'volume/page': [[what the source has, the verse], ...]}, in the order of the page."""
    left, out = set(table), []
    for vol, page, text, *rest in pages:
        key = f'{vol}/{page}'
        if key in table:
            left.discard(key)
            done, at = '', 0
            for old, new in table[key]:
                i = text.index(old, at)
                done += text[at:i] + new
                at = i + len(old)
            text = done + text[at:]
        out.append((vol, page, text, *rest))
    if left:
        raise ValueError(f'no such pages: {sorted(left)[:5]}')
    return out


def apart(pages, table):
    """table: {'volume/page': ['two words', ...]}; on that page 'twowords' stands as one."""
    left, out = {(key, words) for key, row in table.items() for words in row}, []
    for vol, page, text, *rest in pages:                 # one printed page can stand in two records
        text = BLESSING.sub(r'\1 ', text)
        key = f'{vol}/{page}'
        for words in table.get(key, ()):
            text, n = re.subn(NOT_IN_WORD[0] + re.escape(words.replace(' ', '')) + NOT_IN_WORD[1], words, text)
            if n:
                left.discard((key, words))
        out.append((vol, page, text, *rest))
    if left:
        raise ValueError(f'not on their pages: {sorted(left)[:5]}')
    return out


V = '[\u064b-\u0652\u0670]*'
METRE = (r'(?:(?:ال)?(?:مجزوء|مجزءو|مخلع|مشطور|منهوك|أحذ) )?(?:ال)?(?:طويل|مديد|بسيط|بسط|وافر|كامل|هزج|هرج|رجز|زجر|راجز|رمل|سريع|منسرح|مسرح|خفيف|تخفيف|مضارع|مقتضب|مجتث|'
         r'متقارب|متدارك)(?: (?:ال)?(?:مرفل|مذيل|مذال|أحذ|مجزوء|مشطور|منهوك|مضمر))*')
LABELS = {
    'jamhara': [(rf'\s*(?<=[/\s])\({METRE} ?[)}}](?:\s*//)?\s*(?=:\s*\()|\s*//\s*[({{] ?{METRE} ?[)}}](?:\s*//)?|\s*[({{] ?{METRE} ?[)}}]\s*//|\s*//', '')],      # // (رمل) //:
    'umda': [(rf'(?<=:)\s*[\[\]] ?من {METRE}ي? ?[\[\]]?\s*[.:]?(?=\s|$)', ''),                    # وقوله: [من الطويل]. 368 -
             (rf'\s*[\[\]] ?من {METRE}ي?(?: ?[\[\]]\s*(?=[:.])| ?[\[\]]|(?=:)|(?= [ء-ي]))', '')],
    'furuq': [(rf'(?<=[ء-ي\u064b-\u0652] )\(?مِ?ن {''.join(c + V if 'ء' <= c <= 'ي' else c for c in METRE)}\)?(?=\s*[(…]| [ء-ي])', '')],
}
VERSE_NUMBER = re.compile(r'(?<!\S)(\d{1,4}) ?- ?')
FOLIO = re.compile(r'\( ?\(/\d+ ?[أب]\)\)|[\[(] ?/ ?\d+ ?[أب](?: ?-? ?/ ?\d+ ?[أب])? ?[\])]|[\[(]\d{1,3} ?/? ?[أب][\])]|\[/ كت\]')


SURAS = 'الفاتحة|البقرة|آل عمران|النساء|المائدة|الأنعام|الأعراف|الأنفال|التوبة|يونس|هود|يوسف|الرعد|إبراهيم|الحجر|النحل|الإسراء|الكهف|مريم|طه|الأنبياء|الحج|المؤمنون|المؤمنين|النور|الفرقان|الشعراء|النمل|القصص|العنكبوت|الروم|لقمان|السجدة|الأحزاب|سبأ|فاطر|يس|الصافات|ص|الزمر|غافر|فصلت|الشورى|الزخرف|الدخان|الجاثية|الأحقاف|محمد|الفتح|الحجرات|ق|الذاريات|الطور|النجم|القمر|الرحمن|الواقعة|الحديد|المجادلة|الحشر|الممتحنة|الصف|الجمعة|المنافقون|التغابن|الطلاق|التحريم|الملك|القلم|الحاقة|المعارج|نوح|الجن|المزمل|المدثر|القيامة|الإنسان|المرسلات|النبأ|النازعات|عبس|التكوير|الانفطار|المطففين|المطففون|الانشقاق|البروج|الطارق|الأعلى|الغاشية|الفجر|البلد|الشمس|الليل|الضحى|الشرح|التين|العلق|القدر|البينة|الزلزلة|العاديات|القارعة|التكاثر|العصر|الهمزة|الفيل|قريش|الماعون|الكوثر|الكافرون|النصر|المسد|الإخلاص|الفلق|الناس'
SURA = '(?:%s)' % ''.join({'أ': '[اأ]', 'إ': '[اإ]', 'ة': '[ةه]'}.get(c, c) + V if 'ء' <= c <= 'ي' else c for c in SURAS)
# numbers that stand for nothing the author wrote: signs of footnotes, sheets of the printer (74 - صحاح - 2), numbers of
# verses and chapters. The verse of a sura gets the brackets that the other books have: {...} البقرة 50 -> {...} [البقرة: 50]
REFERENCE = [(rf'(?<=[}}…)]) ?[{{(]? ?({SURA}|عَ?مَّ?|تَ?بارَ?كَ?|سَ?بَ?إٍ?)[ :]+(\d{{1,3}}(?:[، ]+\d{{1,3}})*)(?!\d)[ }}]*\)?', r' [\1: \2] '),
             (rf'(?<=[ء-ي\u064b-\u0652…]) ({SURA}) (\d{{1,3}}(?:[، ]+\d{{1,3}})*)(?= |$)', r' [\1: \2]'),
             *[(rf'(?<=\]) ?،? ({SURA}) (\d{{1,3}}(?:[، ]+\d{{1,3}})*)(?!\d)', r' [\1: \2]')] * 3]
NUMBERS = {
    'asas': [(r'(?<=: )3(?=ك)', '')],
    'ayn': [(r' ?\d+»', '')],
    'diwan': [(r'(?<!\S)[٠-٩]{1,4} (?=\(?باب|ومما|ومِ?مّ?َ?ا)', '')],
    'furuq': [(r' \d$', '')],
    'gharibayn': [(r' ?\(1\)(?= إيلاف)', ''), (r'^0 ', ''), (r'9\*', '')],
    'jamhara': [(r' ?3(?: -(?: \()?)?\s*$', ''), (rf'\s*[03] - \(?(?=[ء-ي]{V} [ء-ي]{V} [ء-ي]{V}\))', '\n('), (r'\s*3 - (?=\()', '\n')],
    'kulliyyat': [(r' 0 (?=وال)', '. ')],
    'lisan': [(r' 1 (?=قَ?ا?لَ?|ال)', ' ')],
    'maqayis': [(r' ?\(\d\}', '}'), (r'^\d\.? ', ''), (r'(\.{9}) 3\.', r'\1'), (r' (?:30[567]|75[24]) ', ' ')],
    'mufradat': [(r'(?<!\S)\d{1,3} ?- (?=\D)', '')],
    'mughith': [(r'\(\d ?(?!\))', ''), (r' ?-?\d\)', '')],
    'mughrib': [(r'^7 ', '')],
    'muhit': [(r'(?:- ?)?(?<!\S)\d{1,2}(?: ?[،,] ?\d{1,2})* ?- ', ''), (r'^\d{1,2} ', ''), (r' 1\}', '}')],
    'muhkam': [(r'(?<!\S)\d - ', ''), *REFERENCE],
    'mujmal': [(r' ?0 ?(?=(?:و )?\[)', '. '), (r'(?<=النبات)0', '. '), (r'(?<=[ء-ي\u064b-\u0652])9(?= )', ')'), (r' \(6 "|(?<=وقنوطكم) 31"| 7،| 1(?= \[)', '')],
    'mukhassas': [(r' 0 ', ' - '), *REFERENCE, (r' \d(?: -)? (?=[(ء-ي])', ' ')],
    'nihaya': [(r'\s*\(?\d{1,3} ?- ?النهاية ?-? ?\d?\)?', '')],
    'shams': [(r'^\)? ?\d[:،.]? ?', ''), (r' \(\d\)(?=:)', '')],
    'sihah': [(r'\s*\(?\d{1,3} ?-? ?صحاح ?-? ?\d?\)?', '')],
    'tahdhib': [(r' ?\([1-9](?=[ :]|$)', ''), (r'(?<=[ء-ي\u064b-\u0652)])(?<!و) [1-9]\)|^[1-9]\)\.? ?', ''), (r'(?<=\)\)) 9(?=:)', ''), (r'(?<=\.) \d(?= [وقت]|$)', ''), (r'205 - ', '')],
    'taj': [(r'\s*\(?\d{0,2} ?ع \d{2,3}\)', ')'), (r'\s*\( ?(?:\d{1,2} ع(?: \d)?|ع \d{1,2})\)', ''), (r'\s*3(?: -)?[\s(]*$|[\s(]+$|(?<=[ء-ي.)]) ?[0-9]$', ''),
            (r'(?<=[^\s:،و])(?<!الآية) [1-9](?=[)،.])', ''), (r'(?<=[.)؛،:]) ?[0-9](?: ?- ?(?=[\w(])|(?= \(| [ء-ي]))(?! و \d)', ''), (r'(?<=فإنكم)3', '')],
    'ubab': [(r' ?["“«] ?\d{1,3} ?- ?[أبا](?: ?["”»]|(?= ))', ''), (r' 0(?=على)', ' ')],
    'tawqif': [(r'(?<=[ء-ي]) [1-5](?=[.:])', '')],
}


def mirrored(text):
    """The Umda: quotations between braces turned about, '} verse {] sura:9 [' or '} verse {[sura: 9]'. Read from the start: a
    closing brace while none is open is an opening one, and the opening brace after it closes."""
    at = [m.start() for m in re.finditer('[{}]', text)]
    out, done, i = [], 0, 0
    while i < len(at):
        a, z = at[i], at[i + 1] if i + 1 < len(at) else None
        if text[a] == '}' and z and text[z] == '{':
            before = text[done:a]
            out += [before, '' if not before or before[-1] in ' \n([«"' else ' ', '{', text[a + 1:z].strip(), '}']
            done = z + 1
            out.append('' if re.match(r'\s|[،؛.:)»"]|$', text[done:]) else ' ')
            i += 2
        else:
            i += 2 if text[a] == '{' and z and text[z] == '}' else 1
    text = ''.join(out) + text[done:]
    return re.sub(rf'\}}(\s*)\]\s*({SURA})\s*:\s*(\d+(?:\s*[-،]\s*\d+)*)\s*\[ ?', r'}\1[\2: \3] ', text)


def paired(text, marks='[]'):
    """Leave out the square brackets that have no partner. The editors set them around what they added from another copy,
    and the partner stood around a heading or was lost; the words stay."""
    alone = set()
    for opening, closing in zip(marks[::2], marks[1::2]):
        still_open = []
        for i, c in enumerate(text):
            if c == opening:
                still_open.append(i)
            elif c == closing:
                if still_open:
                    still_open.pop()
                else:
                    alone.add(i)
        alone.update(still_open)
    return ''.join((' ' if c in marks[::2] else '') if i in alone else c for i, c in enumerate(text)) if alone else text


def signs(text):
    """Signs that no printed dictionary has: the underscore that stands for a dash (or, inside a word, for a space), the
    marks that the copyists' keyboards left, the small recitation sign on a Quranic word, the marks around the name of a part, and long rows of dots."""
    text = re.sub(r'ـ\[([^\]]*)\]ـ', r'\1:', text)
    text = re.sub(r'(?<=[ء-ي\u064b-\u0652])_(?=[ء-ي])', ' ', text).replace('_', '-')
    text = re.sub(r'[\\~\u06e4]', '', text).replace('?', '؟').replace(';', '؛')
    text = re.sub(r'(?:…|\.{3,})(?: *(?:…|\.{2,}))+|\.{4,}|…\.+', '…', text)      # one sign for the words the author left out
    text = re.sub(r'(?<!-) - -(?= )', ' -', text)
    return re.sub(r' ([.،؛:؟!])', r'\1', re.sub(' {2,}', ' ', text)).strip(' -*\n').rstrip(' -(*\n')


class Editors:
    """Takes out of the entries, in their order, what is not the author's."""
    def __init__(self, book, labels=False, folios=False):
        self.book, self.labels, self.folios, self.last = book, [*(LABELS[book] if labels else ()), *NUMBERS.get(book, ())], folios, 0
        self.numbered = book == 'umda' and labels

    def clean(self, text):
        text = re.sub(r'(?: ?\u200c ?)+', ' ', text).rstrip()
        if self.book == 'umda':
            text = mirrored(text)
        if self.numbered:                    # its editors numbered the verses 1, 2, 3 ... through the book
            text = VERSE_NUMBER.sub(lambda m: '' if self.verse(int(m[1]), text[:m.start()].rstrip()) else m[0], text)
        for pattern, new in self.labels:
            text = re.sub(pattern, new, text)
        text = re.sub(r'\s*\[(?:\]|\s*$)', '', text)       # an empty bracket, and the one that opens the next head
        if self.folios:
            text = FOLIO.sub('', text)
            text = re.sub(r': ?/(?: ?/)+(?= *(?:$|[^\s(]))', '.', text)                 # 'أي زاد: / /'
            text = re.sub(r'(?<=[^\s/])/+(?=[^\s/،؛:.])', ' ', re.sub(r'(?<!\S)/+(?: ?/)*(?=\s|$)', '', re.sub('///؟', '', text)))
            text = text.replace('/', '')
        return text

    def verse(self, n, before):
        """Is n the number of a verse? 'ثلاثة: 1 - أن يتصدر' and '[الحجر: 30 - 31]' are not."""
        metre = re.search(rf'[\[\]] ?من {METRE}ي? ?[\[\]]?[.:]?$', before)
        inside = re.search(r'\[[^\]]{0,25}$', before)
        if not (metre or not inside and (n > 10 or n == self.last + 1 and self.last)):
            return False
        self.last = max(self.last, n)
        return True
