"""غريب الحديث للحربي: the hadiths of each Companion; a chapter 'باب: خدر' for every permutation of a root.

A chapter gives the hadiths with their chains first and explains them after ('قوله: ...'), so it stays one entry.
"""
import json
import re

from arabic import letters, strip
from parsers import AR, DI, MARK, entry

BAB = re.compile(r'(?:ال)?باب(?= ?:| )')
TURN = re.compile(r'⦗([٠-٩]+)⦘(?:\s*[٠-٩]+ - )?')
METRE = re.compile(r'[^\S\n]*\[البحر[^\]\n]*\][^\S\n]*\n?')
VERSE = re.compile(r' ?\[[^\[\]:]+: ?[٠-٩]+(?: ?- ?[٠-٩]+)?\]')
OPENING = re.compile(r'\W*[وف]?(?:حدث|أخبر|أنشد|قوله|قال إبراهيم)')
# titles that are words, not roots; None: 'أورى شلم' is a foreign name
WORDS = dict(p.split('=') for p in '''غياية=غيي إصبع=صبع كنة=كنن تلعثم=لعثم إرة=وأر ورا=وري وراء=رأي رؤيا=رأي رؤية=رأي رياء=رأي ريا=روي رئي=رأي راية=ريي
ريان=روي تروية=روي راوية=روي أورى=وري تأرى=أري أخفى=خفي فتنة=فتن أزيز=أزز زي=زيي زاد=زود ناجذ=نجذ'''.split())


def rows(pages):
    """(volume, page, text): the export's rows, cut again where a page of the print turns (⦗٢٤⦘)."""
    for p in pages:
        parts = TURN.split(p['text'])
        yield p['vol'], p['page'], parts[0]
        for n, text in zip(parts[1::2], parts[2::2]):
            yield p['vol'], int(n), text


def convert(sid):
    """Cache the pages: headings marked, the export's verse numbers and names of metres removed."""
    from fetch_turath import PAGES, card, download, page
    book = download(sid)
    out, cut = [], False
    for p in book['pages']:
        text = page(p)[0]
        if strip(text).startswith('غريب حديث عبد الله بن عمر'):
            text = MARK + text.replace(MARK, '')                         # only the end of this title was marked
        elif BAB.match(strip(text)):
            text = MARK + text                                           # titles run on with their chapter are not marked
        if cut:
            text = re.sub(r'^\s*: ?[٠-٩]+(?: ?- ?[٠-٩]+)?\]', '', text)      # '[مريم' / ': ١١]' across two rows
        cut = re.search(rf' ?\[[{AR}{DI} ]+$', text)
        text = VERSE.sub('', METRE.sub('', text[:cut.start()] if cut else text))
        if OPENING.match(strip(text)):
            text = '\n' + text                                           # each hadith is a row, and a line of its own
        out.append({'vol': p['vol'], 'page': p['page'], 'text': text})
    PAGES.mkdir(parents=True, exist_ok=True)
    with open(PAGES / f'{sid}.jsonl', 'w', encoding='utf-8') as f:
        f.write(json.dumps({'meta': {'from': 'turath', **card(book)}}, ensure_ascii=False) + '\n')
        for vol, n, text in rows(out):
            f.write(json.dumps({'vol': vol, 'page': n, 'text': text, 'notes': False}, ensure_ascii=False) + '\n')


TITLE = re.compile(rf'\s*بَاب[{DI}]?(?: آخَرُ)? ?:? ?([{AR}{DI}]{{2,}}(?: أَيْضًا| وعقر)?)[ :]*')
OTHER = re.compile(rf'\s*(الْبَابُ (?:\S+ ){{1,2}}مِنَ \S+)\s*')          # 'الباب الثالث من الفضائل', about the hadith of زوى


def harbi(book):
    who = number = None
    for a, b in book.segments():
        seg = book.text[a:b]
        start = a - len(MARK)
        chapter = '، '.join(filter(None, (who, number)))
        o, m = OTHER.match(seg), TITLE.match(seg)
        if o:
            yield entry(start, a + o.end(), o.group(1), None, chapter)
        elif m:
            head = m.group(1)
            word = strip(head.split()[0])
            root = WORDS.get(word, letters(word))
            if word == 'أورى' and 'شَلَمَ' in seg[:200]:
                root = None
            yield dict(entry(start, a + m.end(), head, root, chapter), inferred=bool(root) and word in WORDS)
        else:
            title = ' '.join(strip(seg).split()).strip(' :ﷺ')
            if title.startswith('الحديث '):
                number = title
            else:
                who, number = re.sub(r'(?: عن (?:النبي|رسول الله))?(?: صلى الله عليه)?$', '', title.replace(' ﷺ', '')).replace('عن النبي،', '، ').replace(' ،', '،').replace('  ', ' '), None
            yield entry(start, a, None, None, chapter)
