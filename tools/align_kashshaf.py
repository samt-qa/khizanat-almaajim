#!/usr/bin/env python3
"""Find where each translated passage of كشاف اصطلاحات الفنون begins (needs numpy; run once, result in kashshaf_cuts.json).

A note mark closes the passage and the note holds the author's Persian. Word pairs Persian -> Arabic are learned from the
passages themselves (IBM model 1, helped by the words both languages share), then the start that explains the most of
both texts, with a fitting length, at the end of a clause, wins.
"""
import json
import math
import re
import sys
from collections import defaultdict

import numpy as np

from arabic import HAMZA, strip
from parser_kashshaf import BREAK, NOTE, TOOLS, DIGITS, authors_note, stream

WORD = re.compile('[ء-یپچژگ\u064b-\u0652\u0670ـ]+')
SMALL = {'در': 'في', 'از': 'من', 'نزد': 'عند', 'است': 'هو', 'كه': 'ان', 'را': '', 'بر': 'علي', 'با': 'مع', 'يا': 'او', 'نيز': 'ايضا', 'چون': 'مثل',
         'گويند': 'يقال', 'گويد': 'يقول', 'ميگويد': 'يقول', 'نامند': 'يسمي', 'دو': 'اثنان', 'آن': 'ذلك', 'اين': 'هذا', 'پس': 'اذا', 'هر': 'كل', 'اگر': 'ان', 'بمعني': 'معني'}


def norm(w):
    w = strip(w).translate(HAMZA).replace('ء', 'ا').replace('ٱ', 'ا')
    m = re.match(r'(?:[وف]?[بك]?ال|[وف]?لل|و)(?=.{3})', w)
    if m:
        w = w[m.end():]
    w = re.sub(r'(?<=.{3})(?:است|ست|هاي|ها|ي)$', '', w)
    return re.sub(r'(?<=..)[هت]$', 'ه', w)


def bones(w):
    return re.sub('[اويهء]', '', w)


def words(s):
    return [(m.start(), norm(m.group())) for m in WORD.finditer(s)]


def gather():
    raw = json.loads((TOOLS.parent / '.cache/turath/2573.json').read_text(encoding='utf-8'))
    text, notes, pages = stream(raw)
    starts = [0] + [m.end() for m in re.finditer(BREAK, text)] + [len(text)]
    marks = [(m.start(), m.end(), int(m.group(1).translate(DIGITS))) for m in NOTE.finditer(text)]
    where = defaultdict(list)
    i = 0
    for a, b, n in marks:
        while a >= starts[i + 1]:
            i += 1
        where[i, n].append((a, b))
    jobs, author = [], set()
    used = defaultdict(int)
    for i, n, note in notes:
        page = pages[i]['page']
        home = MOVED.get((page, n))
        spots = where[(i + home[0] - page, home[1]) if home else (i, n)]
        k = min(used[i, n], len(spots) - 1)
        used[i, n] += 1
        if authors_note(i, n, note):
            jobs.append({'key': f'{pages[i]["page"]}/{n}' + (f'/{used[i, n]}' if used[i, n] > 1 else ''), 'at': spots[k][0], 'note': note, 'idx': i})
            author.add(spots[k][0])
    opens = sorted([m.end() for m in re.finditer(r'@@\s*|§[^\n]*\n', text)])
    import bisect
    ends = [m[1] for m in marks]
    for j in jobs:
        floor = opens[bisect.bisect_right(opens, j['at']) - 1]
        soft = floor                                   # the mark before this one
        for a, b, n in reversed(marks[:bisect.bisect_left(ends, j['at'])]):
            if b <= floor:
                break
            soft = max(soft, b)
            if a in author:
                floor = b
                break
        j['floor'], j['soft'], j['entry'] = floor, soft, floor in opens
        j['past'] = text.index('»', j['at']) + 1
        nxt = bisect.bisect_right(marks, (j['at'] + 1,))
        close = re.compile(r'\n[^\n@]*\n\f*@@|\n§').search(text, j['past'])
        j['stop'] = min(marks[nxt][0] if nxt < len(marks) else len(text), close.start() if close else len(text))
        body = text[floor:j['at']]
        j['w'] = [(floor + p, w) for p, w in words(body)][-4000:]
        j['f'] = [w for _, w in words(j['note'])]
    return text, jobs


def edge(text, p, job):
    """How likely a passage is to open at p, judged by what stands before."""
    if p <= job['floor'] + 2:
        return 1.5
    before = text[max(0, p - 6):p]
    tail = before.rstrip(' («"[-')
    cost = 0 if '\n' in before[len(before.rstrip(' («"[-\n')):] or tail[-1:] in '.؟!؛' else -1 if tail[-1:] == ':' or tail[-1:] == '»' else -2 if tail[-1:] in '،' else -5
    if p < job['soft']:
        cost -= 9
    return cost


def score(job, R, text, mu, sd):
    n, m = R.shape
    csum = np.zeros((n + 1, m + 1))
    csum[1:, 1:] = R.cumsum(0).cumsum(1)
    best = []
    jj = np.arange(m)
    for s in range(n):
        k = n - s
        r = math.log(k / m)
        lengthy = -((r - mu) / sd) ** 2 / 2
        e = edge(text, job['w'][s][0], job)
        if lengthy < -14 and s:
            continue
        ii = np.arange(k)
        c = (ii + .5) * m / k
        wj = max(5, .1 * m)
        lo, hi = np.clip(c - wj, 0, m).astype(int), np.clip(c + wj + 1, 0, m).astype(int)
        f = (csum[s + ii + 1, hi] - csum[s + ii, hi] - csum[s + ii + 1, lo] + csum[s + ii, lo]) / np.maximum(hi - lo, 1)
        c = (jj + .5) * k / m
        wi = max(5, .1 * k)
        lo, hi = s + np.clip(c - wi, 0, k).astype(int), s + np.clip(c + wi + 1, 0, k).astype(int)
        g = (csum[hi, jj + 1] - csum[lo, jj + 1] - csum[hi, jj] + csum[lo, jj]) / np.maximum(hi - lo, 1)
        total = np.minimum(np.log(.25 + .75 * f), 2.5).sum() + np.minimum(np.log(.25 + .75 * g), 2.5).sum() + lengthy + e
        # the first words of both texts must answer each other
        a, b = min(k, 16), min(m, 16)
        top = R[s:s + a, :b]
        near = np.minimum(np.log(.25 + .75 * 4 * top.mean(1))[:8], 2).sum() + np.minimum(np.log(.25 + .75 * 4 * top.mean(0))[:8], 2).sum()
        best.append((float(total + near), s))
    best.sort(reverse=True)
    return best


DI = '[\u064b-\u0652\u0670ـ]*'
loose = lambda s: ''.join(c + DI if 'ء' <= c <= 'ي' else c for c in s)
GLOSS = re.compile(rf'(?<![ء-ي\u064b-\u0652])(?:({loose("في اللغة")}|{loose("في لغة العرب")}|{loose("لغة")})(?! {loose("الفارسي")})|(?:{loose("في اللغة")} )?و?(?:{loose("بالفارسي")}|{loose("الفارسي")}|{loose("معنا")}|{loose("بمعني")}|{loose("بمعنى")}|{loose("والمعنى")}|{loose("يعني")})[ء-ي{DI[1:-2]}]*)[ :،(]*')
SAID = set('فتح بفتح بفتحتين كسر بكسر بكسرتين ضم بضم بضمتين بالفتح بالكسر بالضم وبالفتح والفتح والكسر والضم سكون وسكون وفتح وكسر وضم بسكون بالسكون الاول الأول الثاني اوله أوله '
           'المهملة المعجمة الموحدة المثناة المثلثة الفوقانية التحتانية المشددة المخففة المهملتين المعجمتين وتشديد وتخفيف بتشديد بتخفيف والتشديد والتخفيف والمد والقصر وبعدها بعدها هي هو وهو وهي مصدر'.split()
           + [p + 'ال' + x for p in ('', 'و', 'ب', 'وب') for x in 'همزة ألف باء تاء ثاء جيم حاء خاء دال ذال راء زاء زاي سين شين صاد ضاد طاء ظاء عين غين فاء قاف كاف لام ميم نون هاء واو ياء'.split()])
# starts put right by hand after reading: note -> the first words of the passage ('' = the whole entry so far)
FIX = {'735/1': '', '1003/2': '', '818/3': 'وقال صاحب الذّخيرة', '557/1': 'وسكون راء', '631/1': 'وأورد في مجمع', '859/3': 'ويقول في منتخب', '157/1': '',
       '1753/4': 'وباء عام', '1398/4': '', '1299/3': '', '71/2': 'رجل أسمر', '428/2': '', '783/1': 'هو حبك', '874/2': '', '607/3': '', '1182/2': 'هي الغمزة',
       '177/2': '', '357/1': '', '568/2': 'الكحل والضّياء', '569/5': 'صاحب العمل', '607/4': '', '765/1': 'معجر المرأة', '746/1': 'هو اسم لنبي', '916/2': '',
       '954/4': '', '1076/8': '', '1091/1': '', '1253/1': 'ومعناه محادثة', '1255/1': '', '1341/1': '', '1357/2': '', '1577/1': '', '742/3': 'هي قطعة',
       '1485/2': 'وفي بعض الرسائل', '1487/1': 'كما جاء في مجمع', '377/2': 'مثل اسم خليل', '746/3': 'الخط في اصطلاح', '594/4': 'الجنس: اسم عام',
       '508/2': 'وفي كشف اللغات', '1201/1': 'وأهل الرّمل', '1256/1': 'وفي كشف اللغات', '383/1': 'ومثاله على ما', '1011/2': 'كما قال قائل',
       '1556/1': 'وترجمته:', '786/2': 'وفي اصطلاح البلغاء', '466/4': 'بمعنى: العداوة', '525/5': 'فتوبة الإنابة', '1047/2': 'وأورد في مجمع',
       '257/1': 'وهم موافقون', '619/1': 'وقولهم ومعتقدهم', '913/1': '', '1733/1': '', '426/2': 'وهو الإتيان بلفظ مركّب'}
ENDS = {'426/2': 'كذا في رسالة للمولوي', '594/4': 'وهكذا في المنتخب',    # the author's Arabic goes on before the mark
        '256/1': '\nالألم:', '443/1': 'صدغ الحبيب'}                                 # or the translation runs past it
AT_MARK = {'943/4'}                                        # ends at the mark, whatever the words say
MOVED = {(1508, 2): (1508, 1)}                             # printed under the wrong number
SETTLED = {'عند': 'نزد', 'في': 'در', 'لدي': 'نزد', 'يقول': 'گويد', 'هو': '', 'هي': ''}


def said(text, a, b):
    """Skip the words that only spell out the vowels of the head: بالفتح وسكون الراء المهملة."""
    for m in re.finditer(r'[^\s،:.]+[\s،:.]*', text[a:b]):
        if strip(m.group()).strip(' \n\f،:.') not in SAID:
            return a + m.start()
    return b


def outward(job, text, p):
    """Move an unsettled start back, so that no translated words stay behind. Returns (start, why)."""
    base = job['floor']
    lead = text[base:p]
    if not lead.strip():
        return p, 'whole'
    strong = max([base] + [base + m.end() for m in re.finditer(r'[.؟!؛]\s|\n', lead)])
    e = edge(text, p, job)
    opening = job['entry'] and len(lead) < 160
    first = strip(re.sub('^و', '', text[p:p + 12])).split()
    note = [w.lstrip('و') if len(w) > 2 else w for w in job['note'].split()[:3]]
    settled = first and first[0] in SETTLED and (not SETTLED[first[0]] or any(SETTLED[first[0]] in w for w in note)) or \
        any(x in ('نزد', 'در') for x in note[:1]) and first and first[0] in SETTLED
    # 'معناها بالفارسية كذا.' before the passage is the translator's help for a Persian head
    region = base if opening else strong
    if opening or e < 0:
        for m in GLOSS.finditer(text, region, p):
            if e == 0 and (m.group(1) or p - m.end() > 60 or m.start() - base > 12 and 'فارس' not in m.group()):
                continue
            if m.group(1):
                if settled or strip(job['note'])[:12].find('لغ') >= 0 and e == 0:
                    continue
                return (m.end() if m.end() < p else p), 'gloss'
            if e < 0 and settled and 'فارس' not in m.group() and p - m.start() > 40:
                continue
            return m.start(), 'gloss'
    if e == 0 or settled:
        return p, 'clause' if e == 0 else 'word'
    near = max([region] + [base + m.end() for m in re.finditer(r'[،:.؛؟!»]\s|\n', lead) if m.end() < len(lead) - 1])
    if e in (-1, -2):
        if len(job['f']) > 12:
            return p, 'comma'
        near = region
    q = said(text, near, p) if near == base else near
    return q, 'moved'


def place(job, text, T, alike, bg, total, mu, sd):
    """Settle both ends: the mark usually closes the passage, but it may stand inside or before it."""
    import bisect
    F = job['f']
    stop = min(job['stop'], job['at'] + 12 * len(F) + 150)
    after = [(job['past'] + p, w) for p, w in words(text[job['past']:stop])]
    W = job['w'] + after
    b0 = len(job['w'])
    A = [w for _, w in W]
    R = np.array([[max(alike(a, f), T.get((a, f), 0) * .9) / ((bg.get(a, 0) + 1) / total) for f in F] for a in A]).reshape(len(A), len(F))
    R = np.minimum(R, 400)
    starts = [s for _, s in job['best'][:6]] if b0 else []
    ends = [b0] + [e for e in range(b0 + 1, len(W) + 1) if re.match(r'[^\w]*(?:[.؛:،)\n]|$|«[٠-٩])', text[W[e - 1][0]:stop][len(WORD.match(text, W[e - 1][0]).group()):] + '\n')]
    found = []
    for s in dict.fromkeys(starts + [b0]):
        for e in ends:
            if e <= s or e > b0 and job['key'] in AT_MARK:
                continue
            v = total_score(R[s:e], mu, sd)
            v += edge(text, W[s][0], job) if s < b0 else 0
            v -= 0 if e == b0 else 10 if s < b0 else 6
            found.append((v, s, e))
    found.sort(reverse=True)
    if not found:
        job.update({'from': job['at'], 'to': job['at'], 'margin': 0, 'why': 'nothing', 'score': 0, 'ratio': 0})
        return
    v, s, e = found[0]
    p = W[s][0]
    rival = next((x[0] for x in found[1:] + [(b, c, b0) for b, c in job['best'][1:]] if abs(W[x[1]][0] - p) > 12 or x[2] != e), -99)
    if s < b0:
        p = max(p, job['floor'])
        while p > job['floor'] and text[p - 1] in '([«"':
            p -= 1
        p, why = outward(job, text, p)
        if job['key'] in FIX:
            p, why = text.index(FIX[job['key']], job['floor']) if FIX[job['key']] else job['floor'], 'read'
    else:
        why = 'after'
    to = job['at']
    if e > b0:
        to = W[e - 1][0] + len(WORD.match(text, W[e - 1][0]).group())
        why += '+past'
    if job['key'] in ENDS:
        to = text.index(ENDS[job['key']], p)
    job.update({'from': p, 'to': to, 'margin': round(v - rival, 1), 'why': why, 'score': round(v / (len(F) + 1), 2), 'ratio': round((e - s) / len(F), 2)})


def total_score(R, mu, sd):
    n, m = R.shape
    csum = np.zeros((n + 1, m + 1))
    csum[1:, 1:] = R.cumsum(0).cumsum(1)
    ii, jj = np.arange(n), np.arange(m)
    c = (ii + .5) * m / n
    wj = max(5, .1 * m)
    lo, hi = np.clip(c - wj, 0, m).astype(int), np.clip(c + wj + 1, 0, m).astype(int)
    f = (csum[ii + 1, hi] - csum[ii, hi] - csum[ii + 1, lo] + csum[ii, lo]) / np.maximum(hi - lo, 1)
    c = (jj + .5) * n / m
    wi = max(5, .1 * n)
    lo, hi = np.clip(c - wi, 0, n).astype(int), np.clip(c + wi + 1, 0, n).astype(int)
    g = (csum[hi, jj + 1] - csum[lo, jj + 1] - csum[hi, jj] + csum[lo, jj]) / np.maximum(hi - lo, 1)
    top = R[:16, :16]
    near = np.minimum(np.log(.25 + 3 * top.mean(1))[:8], 2).sum() + np.minimum(np.log(.25 + 3 * top.mean(0))[:8], 2).sum()
    return float(np.minimum(np.log(.25 + .75 * f), 2.5).sum() + np.minimum(np.log(.25 + .75 * g), 2.5).sum() + near - ((math.log(n / m) - mu) / sd) ** 2 / 2)


def main():
    text, jobs = gather()
    print(len(jobs), 'notes of the author')
    bg = defaultdict(float)
    for _, w in words(text):
        bg[w] += 1
    total = sum(bg.values())
    T, mu, sd = {}, 0.05, .3
    same = {}

    def alike(a, f):
        if (a, f) not in same:
            v = .5 if a == f or SMALL.get(f) and norm(SMALL[f]) == a else 0
            if not v and len(a) > 2 and len(f) > 2 and bones(a) == bones(f) and len(bones(a)) > 1:
                v = .2
            same[a, f] = v
        return same[a, f]
    for turn in range(5):
        for j in jobs:
            A, F = [w for _, w in j['w']], j['f']
            limit = int(4 * len(F)) + 25                 # no passage is longer than that
            j['w'], A = j['w'][-limit:], A[-limit:]
            if not A or not F:
                j['best'] = [(0, 0)]
                continue
            R = np.array([[max(alike(a, f), T.get((a, f), 0) * .9) / ((bg[a] + 1) / total) for f in F] for a in A])
            R = np.minimum(R, 400)
            j['best'] = score(j, R, text, mu, sd)
        ratio = [math.log((len(j['w']) - j['best'][0][1]) / len(j['f'])) for j in jobs if len(j['f']) > 25 and j['best'][0][0] > 0]
        mu = float(np.median(ratio))
        sd = max(.18, float(np.percentile(np.abs(np.array(ratio) - mu), 68)))
        print(turn, 'length', round(mu, 3), round(sd, 3), 'score', round(sum(j['best'][0][0] for j in jobs)))
        count = defaultdict(float)
        mass = defaultdict(float)
        for j in jobs:
            A, F = [w for _, w in j['w']][j['best'][0][1]:], j['f']
            n, m = len(A), len(F)
            for i, a in enumerate(A):
                c = (i + .5) * m / n
                lo, hi = int(max(0, c - max(5, .1 * m))), int(min(m, c + max(5, .1 * m) + 1))
                p = [max(alike(a, F[k]), T.get((a, F[k]), 0)) + .002 for k in range(lo, hi)]
                z = sum(p) + .01
                for k, v in zip(range(lo, hi), p):
                    count[a, F[k]] += v / z
        for (a, f), v in count.items():
            mass[f] += v
        T = {(a, f): v / (mass[f] + 1.5) for (a, f), v in count.items() if v > .25}
    for j in jobs:
        place(j, text, T, alike, bg, total, mu, sd)
    save(jobs)


def save(jobs):
    """note -> [start of the passage, its end (both counted from the note's mark), place of the mark]; doubtful ones apart"""
    rows = [f'{json.dumps(j["key"])}: {[j["from"] - j["at"], j["to"] - j["at"], j["at"]]}' for j in jobs]
    (TOOLS / 'kashshaf_cuts.json').write_text('{\n' + ',\n'.join(rows) + '\n}\n', encoding='utf-8')
    doubt = [j['key'] for j in jobs if j['why'] != 'read' and (j['margin'] < 3 or j['score'] < 0)]
    print(len(jobs), 'passages,', len(doubt), 'with a second possible beginning')


if __name__ == '__main__':
    main()
