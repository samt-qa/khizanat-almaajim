"""مشارق الأنوار على صحاح الآثار للقاضي عياض.

The marks of the source stand before four kinds of text:

    MARK الجيم مع الباء                                      a chapter: two letters
    MARK (ج ب ب) قوله: ...                                  an article
    MARK فصل الاختلاف والوهم قوله في حديث ...                a section: how the narrators differed, names, places, tribes
    MARK ومما يشكل من ذلك ... / MARK ليس عندهم سواه ...      nothing: a phrase in the middle of an article

Only the titles the author names in his introduction open a chapter or a section; every other mark is left out. He closes
the book with three chapters on whole phrases. They run on for a hundred and thirty pages with hardly a mark, but each
passage opens with its place in the hadith books, 'وفي (باب نفخ الصور): ...', so they are divided there.
"""
import re

from arabic import LETTER_NAMES, letters, strip
from parsers import AR, DI, entry

ROOT = re.compile(rf'\s*\( ?([{AR}{DI} ـ،]{{1,24}}?) ?\)? ?\) ?:?|\s*\( ?([{AR}{DI} ـ]{{1,24}}?) ?:')
LETTER = '(?:' + '|'.join(sorted((n for n in LETTER_NAMES if n.startswith('ال')), key=len, reverse=True)) + ')'
CHAPTER = re.compile(rf'\s*[(\[]?((?:حرف )?{LETTER}(?: (?:المفردة|المزيدة)| مع سائر الحروف|(?: و?مع {LETTER}| و{LETTER})+)?)(?![ء-ي])')
SECTION = re.compile(r'\s*[(\[]?(?:فصل|باب|مشكل|مشتبه|في بقية الاختلاف)(?![ء-ي])')

# where the title of a section ends: after the longest of these openings, else before the first words of the article
TITLES = sorted((
    'فصل منه', 'فصل آخر', 'فصل آخر منه', 'فصل الوهم', 'فصل الوهم والتغيير', 'فصل الأنساب', 'فصل ماء', 'فصل (ما)', 'فصل في (لم)',
    'فصل الوهم في هذا', 'فصل عباس وعياش', 'فصل عمر وعمرو', 'فصل في معنى (حتى)', 'فصل في معاني (لو) و (لولا) و (لوما)',
    'فصل الاختلاف والوهم', 'فصل الاختلاف والوهم فيه', 'فصل في الاختلاف والوهم', 'فصل الخلاف والوهم', 'فصل الاخلاف والوهم',
    'فصل الاختلاف والوهم في هذا الحرف', 'فصل الاختلاف والوهم في هذا الفصل', 'فصل الاختلاف والوهم في هذا الباب',
    'فصل في (أو) كذا بالإسكان أو (أو) كذا بالفتح', 'فصل في (ذي) و (ذا) و (ذيت) و (ذات) و (ذه) و (ذاك)',
    'فصل في الفرق بين (من) و (من)', 'فصل: في بيان مشكل ما وقع فيها من (إن) و (أن) و (إن) و (أن)',
    'فصل: في بيان ما اشتبه في هذه الكتب من (إلا) و (ألا) و (ألا) و (إلى) و (إلي)',
    'فصل فيما جاءت فيه الميم زائدة', 'فصل منه فيما فيه (ابن) زائدة', 'فصل منه في الإسناد',
    'فصل آخر منه فيما جاء من الاختلاف في الأسانيد', 'فصل من الاختلاف بين المتون والأسانيد والوهم فيهما',
    'فصل الاختلاف في (عبيد الله) و (عبد الله) والوهم في ذلك', 'فصل آخر في (عبد) و (عبيد) و (عبيدة) و (عبد الله) و (عبيد الله)',
    'فصل آخر من الاختلاف في أسماء العبادلة', 'فصل آخر من الاختلاف والوهم في ذلك', 'فصل منه من الاختلاف في (سعد) و (سعيد)',
    'فصل الاختلاف في الفاء والواو والوهم فيه', 'فصل ومن المشكل والمشتبه في هذا الحرف',
    'فصل تقييد أسماء البقع والمواضع الواقعة فيه', 'في بقية الاختلاف والوهم في حرف الهمزة والواو', 'باب الألف والهمزتين المنفردتين',
), key=len, reverse=True)
STOP = re.compile(r'[(«{\[:؛.]| (?:قوله|وقوله|قولها|قول|وقول|قال|ذكر|ذكرنا|وقع|كل|فيه|فيها|وفيه|وفيها|تقدم)(?= )')

# the closing chapters: the words that open each part, its name
PARTS = [(re.compile(rx), name, book) for rx, name, book in (
    (r'الباب الأول في الجمل التي وقع فيها التصحيف', 'الباب الأول في الجمل التي وقع فيها التصحيف', 'الموطأ'),
    (r'ومن ذلك في متون «صحيح البخاري»', None, 'صحيح البخاري'),
    (r'ومن ذلك في كتاب «صحيح مسلم»', None, 'صحيح مسلم'),
    (r'فصل فيما جاء من الوهم في هذه الأصول في حرف من القرآن', 'فصل فيما جاء من الوهم في حرف من القرآن', None),
    (r'فمن ذلك ما جاء من ذلك في «الموطأ»', None, 'الموطأ'),
    (r'ومن ذلك في «صحيح البخاري»', None, 'صحيح البخاري'),
    (r'ومن ذلك في كتاب مسلم', None, 'صحيح مسلم'),
    (r'فصل فيما جاء من ذلك في الأسانيد', 'فصل فيما جاء من ذلك في الأسانيد', 'الموطأ'),
    (r'ومن ذلك في أسانيد «صحيح البخاري»', None, 'صحيح البخاري'),
    (r'ومن ذلك في كتاب مسلم', None, 'صحيح مسلم'),
    (r'الباب الثاني في ألفاظ وجمل', 'الباب الثاني في ألفاظ وجمل تحتاج إلى تعريف بصوابها وتقويم إعرابها', None),
    (r'فصل في بيان إضمارات مشكلة', 'فصل في بيان إضمارات مشكلة', None),
    (r'فصل في التقديم والتأخير', 'فصل في التقديم والتأخير', None),
    (r'الباب الثالث في إلحاق ما بتر من الحديث', 'الباب الثالث في إلحاق ما بتر من الحديث', None),
    (r'فمن ذلك في «الموطأ»', None, 'الموطأ'),
    (r'ومن ذلك في «صحيح البخاري»', None, 'صحيح البخاري'),
    (r'ومن ذلك في «صحيح مسلم»', None, 'صحيح مسلم'),
)]
PLACE = r'(?:و?(?:قوله|قولها|قول \S+(?: \S+)?) )?و?في (?!هذا|الحديث الآخر|بعض|غير|الباب|الرواية|حرف|رواية|كلا|جميع|ال?حديثه|نسخ|سنده|الشعر في هذه|آخر الحديث|آخر الكتاب|طريق|الحديث نفسه|كتاب التميمي)((?:\[[^\]]*\]|[^«:.\[]){2,110}?) ?(?=:)'
PASSAGE = re.compile(r'(?<=[.؟!] )' + PLACE)
FIRST = re.compile(r'[^.]{0,60}?[:.] ' + PLACE)          # the first passage follows the title of its part


def flat(text, a, b):
    """The text without vowel marks and line ends, and where each of its characters stands."""
    plain, at = [], []
    for i in range(a, b):
        c = text[i]
        if '\u064b' <= c <= '\u0652' or c in '\u0670ـ' or c in ' \u2028' and plain and plain[-1] == ' ':
            continue
        plain.append(' ' if c == '\u2028' else c)
        at.append(i)
    return ''.join(plain), at + [b]


def title_of(plain):
    plain = plain.strip(' ([').replace(')و', ') و')
    title = next((t for t in TITLES if plain.startswith(t) and not re.match('[ء-ي]', plain[len(t):])), None)
    if title is None:
        stop = STOP.search(plain, 4)
        title = re.sub(r'(?: (?:و|في|من))+$', '', plain[:stop.start() if stop else 60].strip())
    return title.replace(':', '')


def section(start, head, chapter):
    return dict(entry(start, start, head, None, chapter), section=True, none=True)


def place_name(place, after):
    """'(باب نفخ الصور) في حديث ...' -> 'باب نفخ الصور'; 'النكاح في باب' before 'قوله: {وربائبكم}' -> 'النكاح في باب {وربائبكم}'"""
    inner = re.match(r'\(([^()]{4,130})\)', place)
    name = inner.group(1) if inner else re.sub(r'\[[^\]]*\]|[()]', ' ', re.split(r' (?:قوله|قولها|قول)(?: |$)', place)[0])
    name = re.sub(r'(?:،? (?:وفيه|ففيه|وفي آخره|ثم|في|قال|فقال|وهو|ذكر|وذكر فيه|أنه قال|ثم قال بعده|في حديث|قال مسلم|رفعه إلى .*|قوله))+$', '', ' '.join(name.split()).strip(' ،'))
    if re.search(r'(?:^|ال\S+ في )(?:باب|باب تفسير|كتاب|حديث|تفسير|سجدة|سورة|فضل|قوله|قوله تعالى)(?: تعالى)?$', name):
        verse = re.match(r'[ :«(]*(?:قوله(?: تعالى| عز وجل)?|قول الله(?: تعالى)?)?[ :«(]*(\{[^{}]{2,60}|[^{}«».:،()\[]{3,40})', after)
        name = re.sub(r'قوله(?: تعالى)?$', 'تفسير', name) + (' ' + verse.group(1).strip() if verse else '')
        name += '}' if '{' in name and '}' not in name else ''
    words = name.split()
    while len(' '.join(words)) > 80 or len(words) > 2 and words[-1] in ('حديث', 'في'):
        words.pop()
    return ' '.join(words)


def closing(text, a, b):
    """The three chapters that close the book, one entry for each passage of the hadith books."""
    plain, at = flat(text, a, b)
    yield section(a, 'بيان أمور مشكلة', None)
    parts, pos, name = [], 0, None
    for rx, title, book in PARTS:
        m = rx.search(plain, pos)
        name, pos = title or name, m.end()
        parts.append((m.start(), pos, title, name + (f'، {book}' if book else '')))
    for n, (start, end, title, chapter) in enumerate(parts):
        stop = parts[n + 1][0] if n + 1 < len(parts) else len(plain)
        first = FIRST.match(plain, end, stop)
        passages = [(first.start(1), first.group(1))] if first else []
        if first:
            opening = plain.rfind(' في ', end, first.start(1)) + 1
            passages = [(start if not title else opening, first.group(1))]
        passages += [(m.start(), m.group(1)) for m in PASSAGE.finditer(plain, max(end, first.end() if first else end), stop)]
        if not passages or passages[0][0] > start:
            yield section(at[start], title or chapter, chapter)
        for p, place in passages:
            yield section(at[p], place_name(place, plain[p + plain[p:p + 200].index(place) + len(place):][:120]), chapter)


def mashariq(book):
    text, chapter = book.text, None
    for a, b in book.segments():
        plain, at = flat(text, a, min(b, a + 300))
        root, title = ROOT.match(text, a, b), CHAPTER.match(plain)
        head = (root.group(1) or root.group(2)).strip() if root else ''
        if plain.strip(' [').startswith('بيان أمور مشكلة'):
            yield from closing(text, a, len(text))
            return
        if title:
            chapter = title.group(1)
            if len(letters(text[at[title.end()]:b])) > 12:                      # the chapter itself is an article
                yield section(a, chapter, chapter)
            else:
                yield entry(a, a, None, None, chapter)
        elif SECTION.match(plain):
            yield section(a, title_of(plain), chapter)
        elif 2 <= len(letters(head)) <= 7:
            yield entry(a, root.end(), head, letters(head), chapter)
        # any other mark stands in the middle of an article
