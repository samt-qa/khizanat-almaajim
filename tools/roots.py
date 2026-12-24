"""Infer a root for word-headed entries (القاموس المحيط, شمس العلوم, بصائر...) from roots attested elsewhere."""
import json
import re
from collections import defaultdict
from pathlib import Path

from arabic import HAMZA, WEAK, letters, root_key, same_letter

# word heads whose root the reckoning below gets wrong: {dictionary: {head: root, or null for none}}
FIX = json.loads(Path(__file__).with_name('root_fix.json').read_text(encoding='utf-8'))
DATA_ROOTS = Path(__file__).resolve().parent.parent / 'data' / 'roots.json'
EXPLICIT = ('lisan', 'taj', 'sihah', 'muhkam', 'maqayis', 'mukhtar', 'takmila', 'nihaya', 'asas', 'ubab', 'misbah')
INFER = ('taj', 'qamus', 'shams', 'basair', 'tarifat', 'tawqif', 'kulliyyat', 'taymur', 'tuhfa', 'mufradat', 'dustur', 'kashshaf')



def attested(results, data):
    """Roots that at least two root-ordered dictionaries agree on (longer ones: at least one)."""
    seen = defaultdict(set)
    for bid in EXPLICIT:
        entries = results[bid][1] if bid in results else [
            e for f in sorted((data / bid).glob('[0-9]*.json')) for e in json.loads(f.read_text(encoding='utf-8'))]
        for e in entries:
            for k in map(root_key, filter(None, (e['root'], *(e.get('root_also') or ())))):
                if 3 <= len(k) <= 6:
                    seen[k].add(bid)
    return sorted(k for k, v in seen.items() if len(v) >= 2 or len(k) > 3)


def stated(bid, results, data):
    """Roots printed as heads in one dictionary: تاج العروس comments on القاموس article by article, so it knows the roots of both."""
    entries = results[bid][1] if bid in results else [
        e for f in sorted((data / bid).glob('[0-9]*.json')) for e in json.loads(f.read_text(encoding='utf-8')) if not e.get('root_inferred')]
    return {k for e in entries if e['root'] for k in [root_key(e['root'])] if 3 <= len(k) <= 6}


def fits(root, word):
    """Root letters appear in order inside word; weak letters may change or vanish. Returns a cost or None."""
    i, cost, first = 0, 0, None
    for r in root:
        j = i
        while j < len(word) and not (word[j] == r or (r in WEAK and word[j] in WEAK)):
            j += 1
        if j == len(word):
            if r in WEAK:
                cost += 2.5
                continue
            if i and word[i - 1] == r:       # gemination written once: شدّ
                cost += 0.6
                continue
            return None
        if word[j] != r:
            cost += 0.8
        cost += (j - i) * (1.0 if first is not None else 0.7)
        first = j if first is None else first
        i = j + 1
    return cost + (len(word) - i) * 0.5


PRE = {'': 0, 'ا': 1, 'م': 1, 'ت': 1, 'ي': 1.6, 'ان': 2, 'من': 2, 'مت': 1.6, 'است': 1.8, 'مست': 1.8, 'ات': 2.2, 'ء': 0.9}
SUF = {'': 0, 'ه': 0.4, 'ي': 1, 'يه': 1.1, 'ان': 1, 'انه': 1.6, 'انيه': 2, 'اني': 1.6, 'ات': 0.8, 'ون': 0.9, 'ين': 0.9, 'اء': 1, 'ا': 0.9, 'يات': 1.6, 'وه': 1.2, 'تان': 1.4, 'هم': 1.5}


def stems(w):
    """(cost, root candidate) pairs: strip prefixes, suffixes and vowel letters; restore weak and doubled ones."""
    for p, pc in PRE.items():
        if not w.startswith(p):
            continue
        for x, xc in SUF.items():
            if not w.endswith(x) or len(w) - len(p) - len(x) < 2:
                continue
            core, c = w[len(p):len(w) - len(x)], pc + xc
            forms = {core: 0.0}
            if len(core) > 3 and p in ('ا', 'م', '') and core[1] in 'تط':       # افتعل
                forms[core[0] + core[2:]] = 0.6 if p else 9
            for f, fc in list(forms.items()):                                    # vowel letters inside: ا و ي
                todo = [(f, fc)]
                while todo:
                    g, gc = todo.pop()
                    for i in range(1, len(g)):
                        if g[i] in 'اوي' and len(g) > 2:
                            h = g[:i] + g[i + 1:]
                            hc = gc + (0.3 if len(g) > 3 else 1.2) + (1.2 if i == 1 and g[0] in 'مت' and p == '' and g[1] in 'وي' else 0)
                            if hc < forms.get(h, 99):
                                forms[h] = hc
                                todo.append((h, hc))
            for f, fc in forms.items():
                k = c + fc
                if len(f) == 2:
                    yield k + (0.3 if p + x == '' else 0.8), f + f[1]            # شد -> شدد
                    for z in 'وي':
                        yield k + 1.5, f[0] + z + f[1]                           # أجوف
                        yield k + 1.6, f + z                                     # ناقص
                    yield k + 2.2, 'و' + f                                       # عدة -> وعد
                elif 3 <= len(f) <= 6:
                    yield k, f
                    if f[1] == 'ا':
                        yield k + 0.3, f[0] + 'و' + f[2:]
                        yield k + 0.4, f[0] + 'ي' + f[2:]
                    if f[1] == 'ي':
                        yield k + 0.6, f[0] + 'و' + f[2:]
                    if f[-1] in 'اءي' and len(f) == 3:
                        yield k + 0.3, f[:-1] + 'و'
                        yield k + 0.3, f[:-1] + 'ي'
                    if len(f) == 4 and f[2] == f[3]:
                        yield k + 1.4, f[:3]


def infer(word, index, first=None, last=None, second=None, exact=False):
    w = letters(word).translate(HAMZA)
    bare = w[2:] if w.startswith('ال') and len(w) > 3 else w
    best = {}
    for start in {bare, w} if len(w) <= 5 else {bare}:
        extra = 2.5 if start != bare else 0
        for c, r in stems(start):
            if r in index['all'] and (not first or same_letter(r[0], first)) and (not last or (r[-1] == last if exact else same_letter(r[-1], last))) \
                    and (not second or same_letter(r[1], second)):
                c = c + extra - (0.7 if r[0] not in 'تما' else -0.8) * (len(r) - 3)
                if c < best.get(r, 99):
                    best[r] = c
    if best:
        rank = sorted((c, r) for r, c in best.items())
        clear = len(rank) == 1 or rank[1][0] - rank[0][0] >= 0.3 or first or rank[0][1][:-1] == rank[1][1][:-1]
        if rank[0][0] <= (9 if first else 3.4) and clear:
            return rank[0][1]
    if not (first and last) or len(bare) < 2:
        return None
    # the chapter already gives two radicals: fall back to a letter-by-letter alignment
    found = None
    for r in index.get(first.translate(HAMZA), ()):
        if same_letter(r[-1], last) and (not second or same_letter(r[1], second)):
            c = fits(r, bare)
            if c is not None and (found is None or (c - 0.9 * (len(r) - 3), r) < found):
                found = (c - 0.9 * (len(r) - 3), r)
    return found[1] if found and found[0] <= 6 else None


def plain_head(head, first, last, second=None):
    """'الرَّصَبُ' under باب الباء، فصل الراء: three strong letters, the first and last of them the chapter's own, are the root."""
    w = letters(head).translate(HAMZA)
    for x in (w[2:] if w.startswith('ال') else w, w):
        for r in (x, x[:-1] if x[-1:] == 'ه' else ''):
            if len(r) == 3 and first and last and same_letter(r[0], first) and same_letter(r[2], last) and not set(r) & set('ءاوي') \
                    and (not second or same_letter(r[1], second)):
                return r
    return None


def infer_book(bid, entries, known):
    index = defaultdict(list)
    index['all'] = set(known)
    for r in known:
        index[r[0]].append(r)
        if r[0] in WEAK:
            for c in 'ءوي':
                if c != r[0]:
                    index[c].append(r)
    for e in entries:
        if e.get('section') or re.match('سورة |ذكر ', e['head']) or e.get('_none') or e['root'] and (e.get('_exact') or not e.get('root_inferred')):
            continue
        if letters(e['head']) in FIX.get(bid, ()):      # before a root that the book's own parser inferred
            root = FIX[bid][letters(e['head'])]
            e.pop('root_inferred', None)
            e.update(root=root, **({'root_inferred': True} if root else {}))
            continue
        if e['root']:
            continue
        head = re.split(r'[\s:،]', re.sub(r'^\W+', '', e['head']))[0]
        hint = tuple(e.get('_hint') or ()) + (None, None, None, None)
        r = hint[3] or plain_head(head, *hint[:3]) or infer(head, index, hint[0], hint[1], hint[2], e.get('_exact', False))
        if not r and hint[0] and hint[1]:         # 'رجلٌ خِنْثَبَةٌ': the word treated comes after the first
            for w in e['text'].split()[1:5]:
                r = infer(w, index, hint[0], hint[1], hint[2], e.get('_exact', False))
                if r:
                    break
        if r and len(r) == 3 and r[1] in 'اوي' and hint[2] and hint[2] in 'وي':
            r = r[0] + hint[2] + r[2]             # 'باب الباء والياء' tells بيض from بوض
        if r:
            e['root'] = r
            e['root_inferred'] = True
    return bid, entries


DISTINGUISH = ('ayn', 'jamhara', 'tahdhib', 'muhit', 'maqayis', 'mujmal', 'muhkam', 'mufradat', 'umda', 'misbah', 'asas')


def weak_table(lists):
    """Count, per dictionary that tells و from ي, the roots ending or centred in a weak letter."""
    count = defaultdict(int)
    for roots in lists:
        for k in set(map(root_key, filter(None, roots))):
            if len(k) == 3 and (k[2] in 'وي' or k[1] in 'وي'):
                count[k] += 1
    return dict(count)


# letter names, pronouns and particles stay as they are: they have no third letter to restore
PARTICLES = set('لا ما يا ها با تا ثا حا خا را زا طا ظا فا ذا وا هو هي لو ذو أو كي وي في لي'.split())


def middle(root, head, table):
    """راد is رود or ريد. A و after a or u, or a ي after a, tells ('الرَّوْق', 'السَّيْف'); 'الغِيلان' does not, and canonical decides."""
    k = root_key(root)
    if len(k) != 3 or k[1] != 'ا':
        return root
    for sign, w in (('\u064e\u064f', 'و'), ('\u064e', 'ي')):
        if table.get(k[0] + w + k[2]) and re.search(rf'{k[0]}\u0651?[{sign}]\u0651?{w}(?!\u0651)[\u0652\u064b-\u0650]?{k[2]}', head.translate(HAMZA)):
            return k[0] + w + k[2]
    return root


# both roots exist in most dictionaries, and a bare alif stands for this one
COMMONER = {'راب': 'ريب', 'شاب': 'شيب', 'غاث': 'غوث'}


def canonical(root, table):
    """One spelling for the same root in every dictionary.

    أ for every hamza, شدد for شد, and دعو for the دعا of dictionaries that print an alif. Returns (root, other or None).
    """
    if letters(root).replace('ى', 'ي') in PARTICLES:
        return letters(root).replace('ى', 'ي'), None
    k = root_key(root)
    if k[:1] == 'ا':
        k = 'ء' + k[1:]
    other = None
    k = COMMONER.get(k, k)
    if len(k) == 3 and k[1] == 'ا':
        k = max((k[0] + w + k[2] for w in 'وي'), key=lambda x: table.get(x, 0))
    if len(k) == 3 and k[2] == 'ا':
        best, second = sorted((k[:2] + w for w in 'وي'), key=lambda x: -table.get(x, 0))
        if table.get(best):
            k = best
            other = second if table.get(second) else None
    return k.replace('ء', 'أ'), other and other.replace('ء', 'أ')
