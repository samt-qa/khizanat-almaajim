#!/usr/bin/env python3
"""Build data/<id>/*.json from cached book pages.

    python tools/build.py                 # every dictionary
    python tools/build.py lisan qamus     # some of them

Pages come from .cache/pages/<shamela id>.jsonl (see tools/fetch_shamela.py and tools/import_epub.py):
one JSON object per page: {"vol": 1, "page": 12, "text": "...", "notes": true}
"""
import importlib
import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import chapters
import ids
import parsers
import repair
import roots
from arabic import letter_names, letters, root_key, sort_rank, spelled, strip
from catalog import BOOKS

ROOT = Path(__file__).resolve().parent.parent
PAGES = ROOT / '.cache' / 'pages'
FIX = json.loads((ROOT / 'tools' / 'heads_fix.json').read_text(encoding='utf-8'))
RESTORED = json.loads((ROOT / 'tools' / 'restored.json').read_text(encoding='utf-8'))
# words that the source ran together, by book and page
SPACES = json.loads((ROOT / 'tools' / 'spaces.json').read_text(encoding='utf-8'))
BROKEN = json.loads((ROOT / 'tools' / 'broken_words.json').read_text(encoding='utf-8'))
PRINTED = json.loads((ROOT / 'tools' / 'printed_pages.json').read_text(encoding='utf-8'))
DATA = ROOT / 'data'
LETTER = re.compile('[ء-ي]')
PART_BYTES = 4_000_000
EDITOR = r'(مراجع التحقيق|فهارس الكتاب|فهرس الموضوعات|مقدمة المحقق|نماذج المخطوطات)'


def tidy(s):
    s = s.replace('\u200c', ' ').replace('***', ' ').replace('؟؟', ' ')
    s = re.sub(r'[^\S\u2028]+', ' ', s)
    s = re.sub(r' ?(?:\u2028 ?)+', '\n', s)
    s = re.sub(r' ([.،؛:؟!])', r'\1', s)
    return s.strip(' -*\n')


def number(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return None


def twins(a, b):
    """Do two neighbouring heads differ by one letter only?"""
    a, b = root_key(a), root_key(b)
    return len(a) == len(b) and sum(x != y for x, y in zip(a, b)) <= 1


# books whose heads are words: a corrected root leaves the printed word as the head
WORD_HEADS = {'abuubayd', 'furuq', 'jim', 'diwan', 'khattabi', 'hadithqutayba', 'qutayba', 'mutli', 'musannaf', 'fiqh', 'addad', 'talaba', 'sijistani', 'ibnjawzi',
              'shams', 'tarifat', 'tawqif', 'kulliyyat', 'dustur', 'kashshaf', 'taymur', 'basair'}


def correct(book, raw, table, words=False):
    """Hand corrections of misprinted heads: tools/heads_fix.json, whose use docs/BUILD.md explains."""
    out, used = [], set()
    for e in raw:
        opening = letters(book.text[e['body']:e['body'] + 200])
        for i, (head, start, new, *word) in enumerate(table['fix']):
            if e['head'] and letters(e['head']) == letters(head) and opening.startswith(start):
                used.add(i)
                if new == '-':            # the publisher's words
                    out.append(dict(e, cut=True))
                elif new == '?':          # an article without a root
                    out.append(dict(e, root=None, inferred=None, none=True, head=word[0] if word else e['head']))
                elif new == '':           # the introduction of a chapter
                    out.append(dict(e, head=None, root=None, body=e['start']))
                elif new:                 # one head, or several that share the article
                    first, *more = new.split()
                    out.append(dict(e, head=word[0] if word else e['head'] if words else '، '.join([first, *more]), root=first, exact=True,
                                    **({'also': more} if more else {}), **({'inferred': True} if words else {})))
                break
        else:
            out.append(e)
    left = [x for i, x in enumerate(table['fix']) if i not in used]
    soft = r'[\u064b-\u0652\u0640\u2028\u200c\s:،؛;.…\-\d\[\](){}"“”«»]*'
    for mark, start, new, *word in table['add']:       # word: the head as the author words it, when it is not the root, and the chapter it opens
        first = soft.join(map(re.escape, mark[1:])) + r'[\u064b-\u0652\u2028\s:)\]]*(?=[(]*' + soft if mark[:1] == '~' else re.escape(mark) + soft + '(?='
        found = [m for m in re.finditer(first + soft.join(map(re.escape, start)) + ')', book.text)
                 if mark[:1] not in ('', '~') or not re.match(r'[ء-ي\u064b-\u0652]', book.text[m.start() - 1:m.start()])]
        found = found if mark else list({m.end(): m for m in found}.values())         # with and without the space before it
        if len(found) != 1:
            left.append([mark, start, new, len(found)])
            continue
        a, b = found[0].span() if mark else (found[0].end(),) * 2
        if not mark and a and book.text[a - 1] == '"':        # the quotes open the article
            a = b = a - 1
        near = max((e for e in out if e['start'] <= a), key=lambda e: e['start'], default={})
        if near.get('head') and near['start'] <= a <= near['body']:
            left.append([mark, start, new, 'already a head'])
            continue
        root = None if new in ('', '?') else new
        out.append(dict(parsers.entry(a, b, *(word[:1] or [new]), root, word[1] if len(word) > 1 else near.get('chapter')), exact=True,
                        **({'none': True} if new == '?' else {'inferred': True} if words and root else {})))
    for head, start, new in table.get('also', ()):       # other roots that the article explains
        found = [e for e in out if e['head'] and letters(e['head']) == letters(head) and letters(book.text[e['body']:e['body'] + 200]).startswith(start)]
        if len(found) != 1:
            left.append([head, start, new, len(found)])
        for e in found:
            e['also'] = [*(e.get('also') or ()), *(r for r in new.split() if r not in (e.get('also') or ()))]
    if left:
        print('heads_fix: nothing done for', left)
    return out


def restore(pages, passages):
    """Put back passages that the source lost, taken from another copy of the book. Each names the words around it."""
    out, todo = [], {(p['vol'], p['page']): p for p in passages}
    for vol, page, text, notes in pages:
        p = todo.pop((number(vol), number(page)), None)
        if not p:
            out.append((vol, page, text, notes))
            continue
        a = text.index(p['after']) + len(p['after'])
        b = text.index(p['before'], a) if p['before'] else len(text)
        kind = type(page)
        out += [(vol, page, text[:a], notes), (vol, kind(p['lost'][0]), p['text'], False)]
        if text[b:].strip():
            out.append((vol, kind(p['lost'][1]), text[b:], notes))
    if todo:
        raise ValueError(f'no page for {list(todo)}')
    return out


def rejoin(pages, rows):
    """Mend the words that a misplaced heading mark broke (tools/broken_words.json) and mark the heading it was meant for."""
    pages, at, left = [list(p) for p in pages], {}, 0
    for p in pages:
        at.setdefault((p[0], p[1]), []).append(p)
    for vol, page, wrong, right, titles in rows:
        found = [p for p in at[vol, page] if wrong in p[2]]
        if len(found) != 1:
            left += 1
            continue
        text = found[0][2]
        near = text.index(wrong)
        text = text[:near] + right + text[near + len(wrong):]
        for title in titles.split():
            text = parsers.mark_heading(text, title, near)
        found[0][2] = text
    if left:
        print('broken_words: not found', left)
    return pages


def renumber(pages):
    """Give a page without a number the one that its neighbour shows: before page n+1 of the same volume it is page n."""
    out = list(pages)
    for i in range(len(out) - 2, 0, -1):
        (vol, page, text, notes), before, after = out[i], out[i - 1], out[i + 1]
        n = number(after[1])
        if number(page) is None and n is not None and before[0] == vol == after[0] and number(before[1]) in (None, n - 2):
            out[i] = (vol, type(after[1])(n - 1), text, notes)
    return out


def without_printer(text, rows, seen):
    """Leave out the publisher's title pages, colophons and lists that the source runs into the last article of a volume:
    from the words `first` to the words `resume`, or to the end (tools/printed_pages.json; see own_pages for [volume, page])."""
    for n, (first, resume) in enumerate(rows):
        if isinstance(first, int):
            continue
        plain, at = strip(text), [i for i, c in enumerate(text) if strip(c)] + [len(text)]
        a = plain.find(first)
        if a >= 0:
            z = plain.index(resume, a) if resume else len(plain)
            text = text[:at[a]] + text[at[z]:] if resume else text[:at[a]].rstrip(' \n*~')
            seen.add(n)
    return text


def own_pages(pages, rows, seen):
    """Leave out the pages that are the publisher's from end to end: the rows [volume, page] of tools/printed_pages.json."""
    whole, out = {(str(v), str(p)): n for n, (v, p) in enumerate(rows) if isinstance(v, int)}, []
    for page in pages:
        n = whole.get((str(page[0]), str(page[1])))
        if n is None:
            out.append(page)
        else:
            seen.add(n)
    return out


def mend(pages, rows):
    """Put back sentences that the source lost (tools/restored.json). 'after' is the text just before the gap, 'cut' a
    broken piece that goes, 'upto' the last words of a long piece that goes (what the source has twice). An empty 'after'
    is the start of the page: of the record that opens with 'cut' when the page stands in several. A row without 'after' is
    a whole page."""
    pages = [list(p) for p in pages]
    for r in rows:
        if 'after' not in r:
            i = max((number(p[1]), i) for i, p in enumerate(pages) if number(p[0]) == r['vol'] and (number(p[1]) or r['page']) < r['page'])[1]
            pages.insert(i + 1, [pages[i][0], type(pages[i][1])(r['page']), r['text'], False])
            continue
        found = [p for p in pages if (p[0], p[1]) == (r['vol'], r['page']) and r['after'] in p[2] and (r['after'] or p[2].startswith(r.get('cut', '')))]
        if len(found) != 1 or r['after'] and found[0][2].count(r['after']) != 1:
            raise ValueError(f"no single place for {r['vol']}:{r['page']} {r['after']!r}")
        head, tail = found[0][2].split(r['after']) if r['after'] else ('', found[0][2])
        if not tail.startswith(cut := r.get('cut', '')):
            raise ValueError(f"{cut!r} does not follow {r['after']!r}")
        end = tail.index(r['upto']) + len(r['upto']) if 'upto' in r else len(cut)
        found[0][2] = head + r['after'] + r['text'] + tail[end:]
    return pages


# books that print a short article, or a word of the author on the chapter, right after its title, without a heading of its own
GLUED = {'ayn', 'jamhara', 'muhit', 'muhkam', 'mashariq', 'bihar', 'taymur', 'qamus', 'gharibayn', 'lisan', 'taj'}
TITLE_WORD = re.compile(r'(?:و?(?:ال)?(?:باب|ابواب|أبواب|حرف|حروف|كتاب|فصل|ثلاثي|ثلاثى|ثنائي|ثنائى|رباعي|رباعى|خماسي|سداسي|صحيح|معتل|لفيف|مضاعف|مطابق|أصم|مستعمل\w*|يستعمل\w*|مهمل\w*|يثلثهما|يليهما|'
                        r'تليهما|بعدهما|بعدها|معهما|معها|فقط|مع|من|في|فى|ما|على|سائر|أهمل\w*|همزة|فارغ\w*|مقلوب\w*|بالهاء|معجمة|مهملة|موحدة|فوقانية|فوقية|تحتية|مثناة|مثلثة|مشالة|نفسها|يثلثها|رباعى|أبواب|فرف|زيادة|أسماء|أفعال|'
                        r'بسم|الله|الرحمن|الرحيم|جاء|كلام|عرب|أكثر|ثلاثة|أحرف|أوله|آخر|انقضى|باقي|ذلك|كله|كلها|عند|عنده|خليل|الذي|الذى|يقال|له|عليه|وجوهها|وجوه|هذا|تم|مكرر|تكرير|لله|حمد|'
                        r'فصل|اختلاف|وهم|مشكل|الأمكنة|المواضع|منه|فيه))')


def has_article(text):
    """Does a chapter title carry more than the names of its letters?"""
    words = [w for w in re.findall('[ء-ي]{3,}', strip(text)) if not TITLE_WORD.fullmatch(w) and not letter_names(w)]
    return len(words) >= 3 and not re.search('مستعملات? ?فقط ?$|مستعملا(?:ن|ت)\\W*$', strip(text))


def section_root(text):
    """'العين والكاف والزاي زعك: مهمل عند الخليل ...' treats one root: زعك."""
    words, names, n = strip(text).split(), [], 0
    for n, w in enumerate(words[:12]):
        got = letter_names(w)
        if not got and names and not re.match(r'\W*(?:و|ا|ي|وا|يء)\W*$', w):
            break
        names += got
    if len(names) == 2 and re.search(r'\( ?و ?\.? ?ا', ' '.join(words[:12])):
        names.append('و')
    if len(names) != 3:
        return None
    told = re.search(rf'\[ ?([ء-ي]{{3}})[ :،\]]', ' '.join(words[n:n + 14]))
    if told and len(set(told.group(1)) & set(names)) >= 2:       # '[هيخ:]' says it outright
        return root_key(told.group(1)).replace('ء', 'أ')
    apart = ''
    for w in words[n:n + 4]:                                     # so does 'ض أ ز', also printed 'ض أز'
        if len(w := letters(w)) > 2 or len(apart + w) > 3:
            break
        apart += w
    if len(apart) == 3 and sorted(root_key(apart)) == sorted(root_key(''.join(names))):
        return apart
    for w in words[n:n + 14]:
        r = parsers.order_from_word(names, w, 4) if len(letters(w)) > 2 else None
        if r:
            return r
    return None


def source_pages(bid):
    """The pages of the book as the parsers read them: [(volume, page, text, notes)] with every repair done, and the card."""
    sid, opts = BOOKS[bid][0], BOOKS[bid][-1]
    table = lambda name: json.loads((ROOT / 'tools' / opts[name]).read_text(encoding='utf-8'))
    pages, meta = [], {}
    with open(PAGES / f'{sid}.jsonl', encoding='utf-8') as f:
        for line in f:
            p = json.loads(line)
            if 'meta' in p:
                meta = p['meta']
                continue
            pages.append((p['vol'], p['page'], p['text'], p['notes']))
    pages = renumber(pages)
    if bid in BROKEN:
        pages = rejoin(pages, BROKEN[bid])
    if 'missing' in opts:
        pages = restore(pages, table('missing'))
    if 'verses' in opts:                   # Tahdhib: its quotations of the Quran came out shifted
        pages = [(v, p, repair.lost_madda(t), n) for v, p, t, n in pages]
        pages = repair.requote(pages, table('verses'))
    if bid in RESTORED:
        pages = mend(pages, RESTORED[bid])
    return repair.apart(pages, SPACES.get(bid, {})), meta


def parse(bid):
    sid, _, title, author, death, group, parser, opts = BOOKS[bid]
    pages, meta = source_pages(bid)
    seen = set()                           # the rows of printed_pages.json that were used
    if bid in PRINTED:
        pages = own_pages(pages, PRINTED[bid], seen)
    if 'marks' in opts:                    # a printed number that shows where a head stands: '12 - (أ ت ي)'
        pages = [(v, p, re.sub(opts['marks'], '\u200c \u200c', t), n) for v, p, t, n in pages]
    drop = opts.get('drop')
    book = parsers.Book(pages, drop)
    fn = getattr(parsers, parser, None) or getattr(importlib.import_module('parser_' + parser), parser)
    keep = {k: v for k, v in opts.items() if k not in ('drop', 'from', 'until', 'rescue', 'missing', 'verses', 'pairs', 'marks', 'labels', 'folios')}
    lo, hi = 0, len(book.text)
    if 'from' in opts:
        lo = re.search(r'\u200c \u200c *' + re.escape(opts['from']), book.text).start()
    if 'until' in opts:
        hi = [m.start() for m in re.finditer(r'\u200c \u200c *' + re.escape(opts['until']), book.text)][-1]
    raw = [e for e in fn(book, **keep) if lo <= e['start'] < hi]
    if 'rescue' in opts:
        raw = parsers.rescue(book, raw, *opts['rescue'])
    if bid in FIX:
        raw = correct(book, raw, FIX[bid], bid in WORD_HEADS)
    raw.sort(key=lambda e: (e['start'], e['head'] is not None))
    entries, first = [], None
    editors = repair.Editors(bid, opts.get('labels'), opts.get('folios'))
    dropped = 0
    for i, e in enumerate(raw):
        end = raw[i + 1]['start'] if i + 1 < len(raw) else hi
        end = max(end, e['body'])
        text = repair.signs(tidy(repair.paired(editors.clean(book.text[e['body']:end]))))
        if bid in PRINTED:
            text = without_printer(text, PRINTED[bid], seen)
        if e.get('cut'):
            continue
        if e['head'] and re.match(EDITOR, e['head'] + ' ' + text[:40]):
            continue
        if e['head'] is None:
            # a section title; long prose under it is the author's introduction to the chapter
            if first is None or len(text) < 250 and not (bid in GLUED and has_article(text)):
                dropped += len(text)
                continue
            e = dict(e, root=section_root(text) if bid in ('muhit', 'muhkam', 'ayn') else None, head=chapters.neat(bid, parsers.title_of(book.text[e['start']:e['start'] + 90]) or e['chapter'] or ''), section=True)
        elif first is None:
            first = e['start']
        if not text:
            text = ''
        first_letter = LETTER.search(book.text, e['start'])           # a mark or a space before it may end the page before
        vol, page = book.loc(first_letter.start() if first_letter else e['start'])
        entries.append({k: v for k, v in {
            'id': None, 'root': e['root'], 'root_inferred': e.get('inferred') or None, 'root_also': e.get('also') or None, 'head': tidy(repair.paired(e['head'], '[](){}')), 'text': text,
            'vol': number(vol), 'page': number(page), 'chapter': chapters.neat(bid, e['chapter']),
            'section': e.get('section'), '_hint': e.get('hint'), '_none': e.get('none'), '_exact': e.get('exact') or None, '_heads': e.get('heads')}.items() if v is not None or k == 'root'})
    if len(seen) < len(PRINTED.get(bid, ())):
        print('printed_pages: not found', [r for n, r in enumerate(PRINTED[bid]) if n not in seen])
    merged = []
    for e in entries:                 # 'أرخ:' + 'الإراخ: بقر الوحش' is one article
        prev = merged[-1] if merged else None
        if prev and prev['root'] and not prev['text'] and not e.get('section') and spelled(prev['root'], e['head']):
            same = root_key(prev['root']) == root_key(e['root'] or '')
            prev['text'] = e['text'] if same else f"{e['head']}: {e['text']}"
            continue
        if opts.get('pairs') and prev and prev['root'] and e['root'] and letters(prev['text']) in ('', 'و') and twins(prev['root'], e['root']):
            if root_key(prev['root']) != root_key(e['root']):       # 'عضفج، | عضنج' are two heads of one article
                e['root_also'] = (prev.get('root_also') or []) + [prev['root']] + (e.get('root_also') or [])
                e['head'] = prev['head'] + '، ' + e['head']
            merged[-1] = e
            continue
        if parser == 'jamhara' and not e['text']:
            continue                       # '(ج ر ه)' only announces the permutations that follow
        if bid == 'muhit' and e['root'] and re.fullmatch('و[ء-ي]{2}[وي]', e['root']):    # 'دهى ودهو:'
            e['root'] = e['head'] = e['root'][1:]
        if e['root'] and letters(e['root']).startswith('ال') and len(letters(e['root'])) > 4:
            e['root'] = None
        merged.append(e)
    entries = merged
    out = [e for e in entries if e['text'] or e['head']]
    gone = ids.number(bid, out)
    kept = sum(len(e['text']) for e in out)
    kept += sum(len(e['head']) + 6 for e in out)
    total = hi - (first or 0)
    return bid, meta, out, {'coverage': min(1, round(kept / max(total, 1), 3)), 'front_matter_chars': first or 0, 'gone': gone}


def write(bid, meta, entries, stats):
    sid, _, title, author, death, group, parser, _o = BOOKS[bid]
    d = DATA / bid
    d.mkdir(parents=True, exist_ok=True)
    for old in d.glob('*.json'):
        old.unlink()
    parts, cur, size, spans = [], [], 0, []
    for n, e in enumerate(entries, 1):
        line = json.dumps({k: v for k, v in e.items() if not k.startswith('_')}, ensure_ascii=False)
        b = len(line.encode()) + 2
        if cur and size + b > PART_BYTES:
            parts.append(cur)
            cur, size = [], 0
        if not cur:
            spans.append(n)
        cur.append(line)
        size += b
    parts.append(cur)
    files = []
    for i, p in enumerate(parts, 1):
        name = f'{i:02d}.json'
        (d / name).write_text('[\n' + ',\n'.join(p) + '\n]\n', encoding='utf-8')
        files.append({'file': name, 'first': spans[i - 1], 'last': spans[i - 1] + len(p) - 1, 'ids': ids.runs(entries[spans[i - 1] - 1:spans[i - 1] - 1 + len(p)])})
    text = ''.join(e['text'] for e in entries[:: max(1, len(entries) // 400)])
    info = {
        'id': bid, 'title': title, 'author': author, 'death_ah': death, 'group': group,
        'entries': len(entries), 'with_root': sum(1 for e in entries if e['root']),
        'diacritics_per_letter': round(len(re.findall('[\u064b-\u0652]', text)) / max(len(letters(text)), 1), 2),
        'edition': meta.get('edition'), 'publisher': meta.get('publisher'),
        'source': {'library': 'EPUB'} if meta.get('from') == 'epub' else
                  {'library': 'المكتبة الشاملة', 'book_id': sid, 'url': f'https://shamela.ws/book/{sid}'},
        'files': files,
    }
    (d / 'meta.json').write_text(json.dumps(info, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return info


def fill(path, parts):
    """Replace what stands between <!-- name --> and <!-- /name -->."""
    f = ROOT / path
    text = f.read_text(encoding='utf-8')
    for name, body in parts.items():
        text = re.sub(f'<!-- {name} -->.*?<!-- /{name} -->', lambda _: f'<!-- {name} -->\n{body}\n<!-- /{name} -->', text, flags=re.S)
    f.write_text(text, encoding='utf-8')


SECTIONS = {'لغة': 'معاجم اللغة', 'غريب القرآن': 'غريب القرآن', 'غريب الحديث': 'غريب الحديث', 'غريب القرآن والحديث': 'غريب القرآن والحديث معًا',
            'مصطلحات': 'المصطلحات', 'موضوعات وفروق': 'الموضوعات والفروق', 'عامية': 'العامية'}
SAMPLE = ('صبر', ('maqayis', 'sihah', 'mufradat', 'misbah', 'taj'))


def vocalised(rate):
    return 'كامل تقريبًا' if rate >= 0.6 else 'كثير' if rate >= 0.4 else 'قليل' if rate >= 0.1 else 'بلا'


def sample(books, index):
    """The opening words of one root in a few dictionaries."""
    root, ids = SAMPLE
    rows = ['| المعجم | أول المادة | الموضع |', '|---|---|---|']
    for b in (b for i in ids for b in books if b['id'] == i and i in index.get(root, {})):
        n = index[root][b['id']][0]
        part = next(f for f in b['files'] if f['first'] <= n <= f['last'])
        e = json.loads((DATA / b['id'] / part['file']).read_text(encoding='utf-8'))[n - part['first']]
        text = ' '.join(re.sub(r'[()]', '', e['text']).split()[:11]).rstrip('،:. ')
        rows.append(f"| {b['title']} | {text} … | {e['vol']}/{e['page']} |")
    return '\n'.join(rows)


def documents(books, index):
    """Refresh the figures and tables in the Arabic documents."""
    tables = []
    for g in [*SECTIONS, *dict.fromkeys(b['group'] for b in books if b['group'] not in SECTIONS)]:
        rows = [f"| [{b['title']}](data/{b['id']}) | {b['author']} | {b['death_ah']} | {b['entries']:,} | {vocalised(b['diacritics_per_letter'])} | `{b['id']}` |"
                for b in books if b['group'] == g]
        if rows:
            tables.append(f'### {SECTIONS.get(g, g)}\n\n| المعجم | المؤلف | الوفاة (هـ) | المداخل | التشكيل | المعرّف |\n|---|---|---|---:|---|---|\n' + '\n'.join(rows))
    entries = sum(b['entries'] for b in books)
    shield = 'https://img.shields.io/badge/'
    number = lambda n: f'{n:,}'.replace(',', '%2C')
    fill('README.md', {
        'badges': '\n'.join([
            f'![Dictionaries]({shield}dictionaries-{len(books)}-8A1538)',
            f'![Entries]({shield}entries-{number(entries)}-8A1538)',
            f'![Roots]({shield}roots-{number(len(index))}-8A1538)',
            f'[![Code: MIT]({shield}code-MIT-5C0E26)](LICENSE)',
            f'[![Data: CC BY 4.0]({shield}data-CC%20BY%204.0-5C0E26)](LICENSE-DATA.md)']),
        'summary': f'**{len(books)} معجمًا، و{entries:,} مدخلًا، و{len(index):,} جذرًا.**',
        'sample': sample(books, index),
        'dictionaries': '\n\n'.join(tables)})
    fill('docs/SOURCES.md', {'books': '\n'.join(
        ['| المعجم | الناشر | الطبعة | المصدر |', '|---|---|---|---|']
        + [f"| {b['title']} | {b['publisher'] or '—'} | {b['edition'] or '—'} | {'[' + str(b['source']['book_id']) + '](' + b['source']['url'] + ')' if 'url' in b['source'] else 'EPUB'} |" for b in books])})


def write_index():
    """data/index.json (catalogue) and data/roots.json: root -> {dictionary: [positions]}."""
    books, index = [], {}
    for d in sorted(DATA.iterdir()):
        if not (d / 'meta.json').exists():
            continue
        info = json.loads((d / 'meta.json').read_text(encoding='utf-8'))
        books.append(info)
        n = 0
        for f in info['files']:
            for e in json.loads((d / f['file']).read_text(encoding='utf-8')):
                n += 1
                for r in filter(None, (e.get('root'), e.get('root_alt'), *e.get('root_also', ()))):
                    index.setdefault(r, {}).setdefault(info['id'], []).append(n)
    books.sort(key=lambda b: (b['death_ah'], b['title']))
    index = {r: dict(sorted(index[r].items())) for r in sorted(index, key=sort_rank)}
    (DATA / 'index.json').write_text(json.dumps(
        {'version': (ROOT / 'VERSION').read_text(encoding='utf-8').strip(), 'dictionaries': len(books), 'entries': sum(b['entries'] for b in books), 'roots': len(index), 'books': books},
        ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    body = ',\n'.join(f'{json.dumps(r, ensure_ascii=False)}:{json.dumps(v, separators=(",", ":"))}' for r, v in index.items())
    (DATA / 'roots.json').write_text('{\n' + body + '\n}\n', encoding='utf-8')
    documents(books, index)
    print(len(books), 'dictionaries,', sum(b['entries'] for b in books), 'entries,', len(index), 'roots')


def main():
    chosen = sys.argv[1:] or list(BOOKS)
    DATA.mkdir(exist_ok=True)
    results = {}
    with ProcessPoolExecutor(4) as ex:
        order = sorted(chosen, key=lambda b: -(PAGES / f'{BOOKS[b][0]}.jsonl').stat().st_size)
        for bid, meta, entries, stats in ex.map(parse, order):
            results[bid] = (meta, entries, stats)
        known = roots.attested(results, DATA)
        jobs = [(bid, results[bid][1], sorted({*known, *roots.stated('taj', results, DATA)}) if bid == 'qamus' else known) for bid in results if bid in roots.INFER]
        for bid, entries in ex.map(roots.infer_book, *zip(*jobs)) if jobs else ():
            results[bid] = (results[bid][0], entries, results[bid][2])
    table = roots.weak_table([r for e in results[b][1] for r in (e['root'], *e.get('root_also', ()))] for b in roots.DISTINGUISH if b in results) \
        if len(chosen) == len(BOOKS) else json.loads((ROOT / 'tools' / 'weak_roots.json').read_text(encoding='utf-8'))
    if len(chosen) == len(BOOKS):
        (ROOT / 'tools' / 'weak_roots.json').write_text(json.dumps(dict(sorted(table.items())), ensure_ascii=False, indent=0) + '\n', encoding='utf-8')
    for bid in chosen:
        meta, entries, stats = results[bid]
        for e in entries:
            if e['root']:
                e['root'], alt = roots.canonical(roots.middle(e['root'], e['head'], table), table)
                if alt:
                    e['root_alt'] = alt
            if 'root_also' in e:
                also = [r for r in dict.fromkeys(roots.canonical(r, table)[0] for r in e['root_also']) if r not in (e['root'], e.get('root_alt'))]
                e.pop('root_also') if not also else e.update(root_also=also)
        info = write(bid, meta, entries, stats)
        print(f"{bid:10s} entries {info['entries']:6d}  root {info['with_root']:6d}  coverage {stats['coverage']:.3f}  "
              f"tashkil {info['diacritics_per_letter']:.2f}  parts {len(info['files'])}")
    moved = DATA / 'moved.json'            # the entries that were joined to another since version 1.0
    gone = {a: b for a, b in (json.loads(moved.read_text(encoding='utf-8')) if moved.exists() else {}).items() if a.rsplit('-', 1)[0] not in chosen}
    for bid in chosen:
        gone.update(results[bid][2]['gone'])
    order = {b: i for i, b in enumerate(BOOKS)}
    rows = sorted(gone.items(), key=lambda x: (order[x[0].rsplit('-', 1)[0]], int(x[0].rsplit('-', 1)[1])))
    moved.write_text('{' + ','.join(f'\n{json.dumps(a)}: {json.dumps(b)}' for a, b in rows) + '\n}\n', encoding='utf-8')
    write_index()


if __name__ == '__main__':
    main()
