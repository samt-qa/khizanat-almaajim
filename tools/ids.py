#!/usr/bin/env python3
"""Entry ids that stay with their entry from one release to the next: docs/RELEASES.md.

    python tools/ids.py freeze        # at a release: record the ids of data/ in tools/ids/
    python tools/ids.py check         # is every id of the last release still there, or listed in data/moved.json?

tools/ids/<dictionary>.txt has one line per entry, in the order of the book:
    number page print-of-the-head print-of-the-opening
and '>' lines for the entries that later releases joined to another: '>number target'.
"""
import hashlib
import json
import sys
from base64 import urlsafe_b64encode
from difflib import SequenceMatcher
from pathlib import Path

from arabic import letters

ROOT = Path(__file__).resolve().parent.parent
DATA, FROZEN = ROOT / 'data', ROOT / 'tools' / 'ids'
OPENING = 60          # letters of the text that tell one entry from another


def prints(text):
    return urlsafe_b64encode(hashlib.sha1(text.encode()).digest()[:4])[:6].decode()


def key(e):
    """(page, head, opening) of an entry, short enough to keep for every entry."""
    return f"{e.get('vol') or 0}/{e.get('page') or 0}", prints(letters(e['head'])), prints(letters(e['text'])[:OPENING])


def load(bid):
    """The last release: [(number, page, head, opening)] in order, {joined: target}."""
    f = FROZEN / f'{bid}.txt'
    rows, moved = [], {}
    for line in f.read_text(encoding='utf-8').splitlines() if f.exists() else ():
        if line[0] == '>':
            a, b = map(int, line[1:].split())
            moved[a] = b
        else:
            n, *k = line.split()
            rows.append((int(n), *k))
    return rows, moved


def pair(old, new):
    """{index in new: index in old}. Whole prints first, then, between two known neighbours, the opening, then head and page, then the head."""
    found = {}

    def match(a, b, sign):
        """Align old[a] with new[b] (lists of indexes) by a sign, keeping the order."""
        m = SequenceMatcher(None, [sign(old[i]) for i in a], [sign(new[j]) for j in b], autojunk=False)
        for i, j, size in m.get_matching_blocks():
            for x in range(size):
                found[b[j + x]] = a[i + x]

    a, b = once([r[1:] for r in old]), once([r[1:] for r in new])      # what occurs once on both sides is the frame for the rest
    for s in a.keys() & b.keys():
        found[b[s]] = a[s]
    for sign in (lambda r: r[1:], lambda r: r[3], lambda r: r[1:3], lambda r: r[2]):
        for a, b in gaps(found, len(old), len(new)):
            match(a, b, sign)
    for a, b in gaps(found, len(old), len(new)):       # as many gone as come, page by page: the same entries with another head and opening
        if [old[i][1] for i in a] == [new[j][1] for j in b]:
            found.update(zip(b, a))
    return found


def once(rows):
    """{value: its index} for the values that occur once."""
    seen, twice = {}, set()
    for i, s in enumerate(rows):
        if s in seen:
            twice.add(s)
        seen[s] = i
    return {s: i for s, i in seen.items() if s not in twice}


def gaps(found, n_old, n_new):
    """Runs of unmatched entries on both sides that stand between the same two matched ones."""
    taken, out = set(found.values()), []
    before, last = -1, -1
    for j, i in [*sorted(found.items()), (n_new, n_old)]:
        a, b = [x for x in range(last + 1, i) if x not in taken], list(range(before + 1, j))
        if a and b:
            out.append((a, b))
        before, last = j, max(last, i)
    return out


def holder(row, entries):
    """The first entry with the opening of an old one somewhere in its text, or its head among several."""
    for e in entries:
        t = letters(e['text'])
        if any(prints(t[p:p + OPENING]) == row[3] for p in range(max(len(t) - OPENING, 0) + 1)):
            return e
    return next((e for e in entries if row[2] in [prints(letters(w)) for w in e['head'].split('،')]), None)


def number(bid, entries):
    """Give every entry its id. Returns {old id: id of the entry that now holds its text}."""
    old, moved = load(bid)
    if not old:
        for n, e in enumerate(entries, 1):
            e['id'] = f'{bid}-{n}'
        return {}
    new = [(None, *key(e)) for e in entries]
    found = pair(old, new)
    top = max([r[0] for r in old] + [*moved, 0])
    nums = {}
    for j, e in enumerate(entries):
        if j in found:
            nums[j] = old[found[j]][0]
        else:
            top += 1
            nums[j] = top
        e['id'] = f'{bid}-{nums[j]}'
    place = {i: j for j, i in found.items()}
    held = 0
    for i, row in enumerate(old):            # an entry that is gone: where its opening stands now, else the one before it
        if i in place:
            held = place[i]
        else:
            after = next((place[x] for x in range(i + 1, len(old)) if x in place), len(entries) - 1)
            e = holder(row, entries[held:after + 1])
            moved[row[0]] = nums[held] if e is None else int(e['id'].rsplit('-', 1)[1])
    alive = set(nums.values())

    def follow(n):
        while n not in alive:
            n = moved[n]
        return n
    return {f'{bid}-{a}': f'{bid}-{follow(a)}' for a in sorted(moved)}


def runs(entries):
    """The numbers in the ids of a file as unbroken runs: [[1, 480], [6625, 6625], [481, 900]]."""
    out = []
    for n in (int(e['id'].rsplit('-', 1)[1]) for e in entries):
        if out and n == out[-1][1] + 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return out


def entries_of(bid):
    d = DATA / bid
    for f in json.loads((d / 'meta.json').read_text(encoding='utf-8'))['files']:
        yield from json.loads((d / f['file']).read_text(encoding='utf-8'))


def books():
    return [b['id'] for b in json.loads((DATA / 'index.json').read_text(encoding='utf-8'))['books']]


def freeze():
    FROZEN.mkdir(exist_ok=True)
    gone = json.loads((DATA / 'moved.json').read_text(encoding='utf-8'))
    for bid in books():
        lines = [' '.join((e['id'].rsplit('-', 1)[1], *key(e))) for e in entries_of(bid)]
        lines += [f'>{a.rsplit("-", 1)[1]} {b.rsplit("-", 1)[1]}' for a, b in gone.items() if a.rsplit('-', 1)[0] == bid]
        (FROZEN / f'{bid}.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('ids of', len(books()), 'dictionaries recorded')


def check():
    gone = json.loads((DATA / 'moved.json').read_text(encoding='utf-8'))
    lost = []
    for bid in books():
        now = {e['id'] for e in entries_of(bid)}
        rows, moved = load(bid)
        lost += [x for x in (f'{bid}-{n}' for n in [*(r[0] for r in rows), *moved]) if x not in now and gone.get(x) not in now]
    print('ids of the last release:', 'all accounted for' if not lost else f'{len(lost)} lost: {lost[:10]}')
    return 1 if lost else 0


if __name__ == '__main__':
    sys.exit({'freeze': freeze, 'check': check}[sys.argv[1]]())
