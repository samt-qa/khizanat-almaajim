#!/usr/bin/env python3
"""Find the words that the source's heading marks broke, and write tools/broken_words.json.

    python tools/broken_words.py              # every dictionary
    python tools/broken_words.py sihah taj    # some of them; the others keep their rows

The index of a book in the Shamela library sometimes points at a word that only contains the root: the title 'فرح'
stands inside 'مُفْرَحاً'. The page export puts a mark before such a title and a space after it, so the word comes out as
'مُ|فْرَح اً'. Turath's copy of the same book keeps the exact extent of every title, and tells which spaces are not the
author's. A row is [volume, page, text in the export, text in the book, letters of the title].
"""
import json
import re
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from catalog import BOOKS
from fetch_turath import MARK, NOTES, PAGES, download

TABLE = Path(__file__).with_name('broken_words.json')
LETTER = '[ء-ؿف-ي\u064b-\u0652\u0670]'            # without the tatweel, which closes 'ه‍ـ'
TITLE = re.compile(r'''<span data-type=['"]?title['"]?[^>]*>''')
LIGATURE = re.compile('[\ufb50-\ufdff\ufe70-\ufeff]')        # 'ﷺ', spelled out in the export
KEEP = {'diwan', 'shams', 'taymur'}                # heads that are whole words: a title at the head of a line is right, only cut short
AFTER = {'shams': re.compile(r'(?:[*\n]|(?<![ء-ي\u064b-\u0652])و|\A)\s*\Z')}      # or a title that opens with a word here: 'و |[تَأَخَّيْت]', '*** |فَعْل، بفتح الفاء'


def letters_only(text):
    return re.sub('[^ء-ؿف-ي]', '', text)


def titles(html):
    """The page without its tags, and (start, end) of every title in it, nested ones too."""
    plain, size, stack, found = [], 0, [], []
    for piece in re.split(r'(<[^>]+>)', html):
        if piece.startswith('<') and piece.endswith('>'):
            if piece.startswith('<span'):
                stack.append(size if TITLE.fullmatch(piece) else None)
            elif piece == '</span>' and stack:
                start = stack.pop()
                if start is not None:
                    found.append((start, size))
        else:
            plain.append(piece)
            size += len(piece)
    return ''.join(plain), found


def misplaced(text, start, end):
    """Does the title begin or end inside a word? Then (does it stand at the head of a line, is the space after it false, does a space open it, does it end
    inside a word, does it begin inside one)."""
    title = text[start:end]
    left = re.search(LETTER + r'\Z', text[:start]) and re.match(LETTER, title)
    right = re.search(LETTER + r'\Z', title) and re.match(LETTER, text[end:end + 1])
    lost = re.search(LETTER + r'\Z', text[:start]) and re.match(rf'\s+{LETTER}', title)      # the export drops the space
    if not left and not right and not lost:
        return None
    line = text[:start].rstrip(' ')[-1:] in ('', '\n')
    words = [letters_only(w) for w in title.split()]
    if line and not left and len(words) > 1 and (len(words[-1]) == 1 and len(words[-2]) < 3 or words[0] == 'باب'):
        return None                                # 'ص ب و' before 'الصبوة', 'باب الكاف' before 'قال'
    if line and not left and len(letters_only(title)) == 1:
        return None                                # 'أ جَأ', the first head of العباب
    return line, bool(re.search(r'\S\Z', title) and re.match(r'\S', text[end:end + 1])), bool(lost), bool(right), bool(left)


def place(page, text, start, end):
    """Where the title stands in the page of the export: (mark, its end, end of the title, end of the space after it)."""
    before = letters_only(LIGATURE.split(text[max(0, start - 60):start])[-1])[-8:]
    title = letters_only(text[start:end])
    after = letters_only(LIGATURE.split(text[end:end + 30])[0])[:4]
    for m in re.finditer(f'(?:{MARK})+', page):
        if before and letters_only(page[max(0, m.start() - 60):m.start()])[-len(before):] != before \
                or not letters_only(page[m.end():m.end() + 2 * (end - start) + 40]).startswith(title + after):
            continue
        at, count = m.end(), 0
        while count < len(title):
            count += bool(letters_only(page[at]))
            at += 1
        at += len(re.match('[\u064b-\u0652\u0670]*', page[at:]).group())
        yield m.start(), m.end(), at, at + len(re.match(r'\s*', page[at:]).group())


def rows(bid):
    sid, pages = BOOKS[bid][0], defaultdict(list)
    for line in open(PAGES / f'{sid}.jsonl', encoding='utf-8'):
        p = json.loads(line)
        if 'meta' not in p:
            pages[str(p['vol']), str(p['page'])].append(p)
    spots, lost = {}, 0
    for p in download(sid)['pages']:
        text, found = titles(NOTES.split(p['text'], maxsplit=1)[0])
        for start, end in found:
            wrong = misplaced(text, start, end)
            if not wrong:
                continue
            line, join, lost_space, right, left = wrong
            hits = [(n, *spot) for n, q in enumerate(pages[str(p.get('vol')), str(p.get('page'))]) for spot in place(q['text'], text, start, end)]
            if len(hits) != 1:
                lost += 1
                continue
            n, mark, first, stop, rest = hits[0]
            if lost_space and not right and pages[str(p.get('vol')), str(p.get('page'))][n]['text'][first] == ' ':
                continue                           # the space is there: parsers.repair_marks sees to the mark
            keep = line and (bid in KEEP or first - mark > len(MARK))        # two titles of the index at one word agree
            if bid in AFTER and not left and not lost_space:
                keep = keep or bool(AFTER[bid].search(pages[str(p.get('vol')), str(p.get('page'))][n]['text'][:mark]))
            spots.setdefault((str(p.get('vol')), str(p.get('page')), n), set()).add((mark, first, stop, rest, keep, join, lost_space))
    return bid, [row for (vol, page, n), found in spots.items() for row in page_rows(pages[vol, page][n], sorted(found))], lost


def page_rows(page, spots):
    """One row for each broken word, or for several that stand close together."""
    text, near = page['text'], []
    for spot in spots:
        if near and spot[0] - 18 < near[-1][-1][3]:
            near[-1].append(spot)
        else:
            near.append([spot])
    for group in near:
        a, z = max(0, group[0][0] - 12), group[-1][3] + 6
        while text.count(text[a:z]) != 1:
            a, z = max(0, a - 6), z + 6
        right, at, heads = '', a, []
        for mark, first, stop, rest, keep, join, lost_space in group:
            right += text[at:mark] + (MARK if keep else ' ' if lost_space and text[first] != ' ' else '') + text[first:stop] + ('' if join else text[stop:rest])
            at = rest
            if not keep:
                heads.append(letters_only(text[first:stop]))
        yield [page['vol'], page['page'], text[a:z], right + text[at:z], ' '.join(heads)]


def main(ids):
    table = json.loads(TABLE.read_text(encoding='utf-8')) if TABLE.exists() else {}
    with ProcessPoolExecutor(4) as pool:
        for bid, out, lost in pool.map(rows, ids or list(BOOKS)):
            table.pop(bid, None)
            if out:
                table[bid] = out
            if out or lost:
                print(f'{bid:14} {len(out):5} places' + (f', {lost} not found in the export' if lost else ''))
    body = ',\n'.join(f'"{bid}": [\n' + ',\n'.join(' ' + json.dumps(r, ensure_ascii=False) for r in table[bid]) + '\n]' for bid in BOOKS if bid in table)
    TABLE.write_text('{\n' + body + '\n}\n', encoding='utf-8')


if __name__ == '__main__':
    main(sys.argv[1:])
