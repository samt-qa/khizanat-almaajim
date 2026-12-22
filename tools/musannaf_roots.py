#!/usr/bin/env python3
"""Work out a root for each entry of الغريب المصنف and write musannaf_roots.json ({root: ["page head", ...]}).

    python tools/musannaf_roots.py

A root is taken only if the word stands in its article in the other dictionaries. Among several, the one whose articles
explain the word with the words of our entry wins; when two are as good as each other there is no root.
"""
import json
import re
from collections import defaultdict
from pathlib import Path

import build
import parser_musannaf as book
from arabic import HAMZA, letters, root_key, strip
from roots import stems

DATA = Path(__file__).resolve().parent.parent / 'data'
BOOKS = ('lisan', 'sihah', 'tahdhib', 'muhkam', 'qamus', 'maqayis', 'jamhara', 'taj')
END = re.compile('(?:ناه|ناها|ناهم|ته|تها|تهم|تهما|ها|هم|هن|ه|ت|نا|ني|وا|تا|ا|ي)$')
EMPTY = {letters(w).translate(HAMZA) for w in book.GOES_ON | book.CARRIER}


def norm(w):
    return letters(w).translate(HAMZA)


def noun(w):
    return re.sub('^(?:[وفبك]?ال|لل)(?=..)', '', w)


def forms(head):
    """{written form: cost} under which the word may stand in an article."""
    w = noun(norm(head))
    out = {w: 0}
    if w.endswith('ه'):
        out[w[:-1]] = 0.5
    else:
        out[w + 'ه'] = 0.6
    if w[0] in 'وف' and len(w) > 3:
        out[w[1:]] = 0.7
    m = END.search(w)
    if m and len(w) - len(m.group()) >= 2:
        out[w[:m.start()]] = min(out.get(w[:m.start()], 9), 0.5)
        out[w[:m.start()] + 'ه'] = 0.8
    return {f: c for f, c in out.items() if len(f) > 1}


def candidates(head):
    best = {}
    if re.match('ا[\u064e-\u0650]?ل\u0652?ت\u064e', head):                                 # الْتَمَطَ is no noun with its article
        r = 'ل' + root_key(re.sub('(?<=..)(?:ت|ه|وا|ته|ها)$', '', noun(norm(head))[1:]))
        return {r: 0} if r in book.attested() else {}
    said = re.search('\u0652ت[\u064e\u064f]?$', head) and len(letters(head)) > 3          # كَمَيْتُ: the ت is 'I'
    twice = re.search(f'([{book.AR}])(?:\u0651|[\u064b-\u0650]\u0651)[^{book.AR}]*ة?$', head)     # السَبُّ
    for f, extra in list(forms(head).items())[1 if said else 0:]:
        for g, more in {f: 0, **other(f)}.items():
            for c, r in stems(g):
                c += extra + more - (1 if twice and r[1:] == norm(twice.group(1)) * 2 else 0)
                if r in book.attested() and c < best.get(r, 5.5):
                    best[r] = c
    return best


def other(w):
    """Cores that the general stemmer does not find."""
    out = {}
    v = re.sub('(?<=..)[اوي](?=.)|(?<=^.)ا', '', w)
    v = re.sub('^[متا](?=.{4})', '', v)
    m = re.match('(.)(.)\\1\\2', v)
    if m:
        out[m.group(1) + m.group(2) * 2] = 0.4                                        # مقامق: مقق
    m = re.match('(.)(.)(.)\\2\\3', v)
    if m:
        out[''.join(m.groups())] = 0                                                  # عرمرم
    m = re.match('(..)[نو](..)', v)
    if m:
        out[m.group(1) + m.group(2)] = 0.6                                            # محرنجم
    m = re.fullmatch('(.)و?اء(.)ه?', w)
    if m:
        out[m.group(1) + 'و' + m.group(2)] = out[m.group(1) + 'ي' + m.group(2)] = 0   # الغائط، قوائم
    m = re.fullmatch('(.)(.)اء(.)', w)
    if m:
        out[''.join(m.groups())] = 0                                                  # السقائف
    m = re.match('[اميتنء]*([زد])د(..)|[اميتنء]*([صضطظ])ط(..)|[اميتنء](.)ت(..)', w)
    if m:
        out[''.join(filter(None, m.groups()))] = 0.5                                  # ازدأب، يحتبي
    return out


def main():
    book.TABLE.unlink(missing_ok=True)
    entries = [e for e in build.parse('musannaf')[2] if not e.get('section')]
    jobs, byroot = [], defaultdict(list)
    for n, e in enumerate(entries):
        cand = candidates(e['head'])
        gloss = {noun(w) for w in map(norm, book.TOKEN.findall(e['text'])[:25]) if len(w) > 2 and w not in EMPTY} - set(forms(e['head']))
        jobs.append((e, cand, gloss, defaultdict(dict)))
        for r in cand:
            byroot[r].append(n)
    for b in BOOKS:
        for f in sorted((DATA / b).glob('[0-9]*.json')):
            for a in json.loads(f.read_text(encoding='utf-8')):
                k = root_key(a['root'] or '')
                if k not in byroot:
                    continue
                raw = book.TOKEN.findall(a['head'] + ' ' + a['text'])
                toks = [noun(norm(w)) for w in raw]
                place = defaultdict(list)
                for i, t in enumerate(toks):
                    place[t].append(i)
                for n in byroot[k]:
                    e, cand, gloss, seen = jobs[n]
                    top = None
                    for form, cost in forms(e['head']).items():
                        for i in place.get(form, ())[:60]:
                            near = len(gloss & set(toks[max(0, i - 8):i + 14]))
                            same = strip(raw[i]) != raw[i] and vowels(raw[i]) == vowels(e['head'])
                            top = max(top or 0, 1 - cost + 0.5 * min(near, 5) + 0.6 * same)
                    if top is not None:
                        seen[k][b] = max(top, seen[k].get(b, 0))
    table, none = defaultdict(set), 0
    for e, cand, gloss, seen in jobs:
        score = {}
        for r, by in seen.items():
            top = sorted(by.values(), reverse=True)[:3]
            score[r] = sum(top) / 3 * 1.6 + 0.25 * min(len(by), 5) - 0.55 * cand[r]
        rank = sorted(((v, r) for r, v in score.items()), reverse=True)
        if rank and rank[0][0] > 0.1 and (len(rank) == 1 or rank[0][0] - rank[1][0] >= 0.3):
            table[rank[0][1]].add(f"{e['page']} {e['head']}")
        else:
            none += 1
            if none % 25 == 0:
                print(e['page'], e['head'], [(round(v, 2), r) for v, r in rank[:3]])
    book.TABLE.write_text('{\n' + ',\n'.join(f'{json.dumps(r, ensure_ascii=False)}: {json.dumps(sorted(table[r]), ensure_ascii=False)}' for r in sorted(table)) + '\n}\n', encoding='utf-8')
    print(len(entries), 'entries,', none, 'without a root')


def vowels(w):
    """The vowelled word without the article and the case ending."""
    w = re.sub(f'^(?:[وفبك][{book.DI}]*)?ا[{book.DI}]*ل[\u0652]?(?=..)', '', w).replace('ـ', '')
    w = re.sub(r'(?<=^.)\u0651', '', w)
    return re.sub('[\u064b-\u0650\u0652]+$', '', w).translate(HAMZA)


if __name__ == '__main__':
    main()
