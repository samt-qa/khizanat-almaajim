"""Look-up in the SQLite file of Khizanat al-Maajim. The SQL is explained in docs/DEVELOPERS.md.

The other languages in examples/ have the same functions with the same results.
"""
import json
import re
import sqlite3

MARKS = re.compile('[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]')         # diacritics and tatweel
FOLD = str.maketrans('أإآٱىةؤئ', 'اااايهوي')
HAMZA = str.maketrans('إآؤئءٱىیکة', 'أأأأأاييكه')

ENTRY = '''
    SELECT e.*, b.title, b.author, b.death_ah
    FROM entries e JOIN books b ON b.id = e.book'''


def connect(path):
    db = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    return db


def plain(text):
    """The spelling that the search index uses. Same as plain() in tools/build_sqlite.py."""
    return MARKS.sub('', text).translate(FOLD)


def words(text):
    return re.findall(r'[^\W_]+', plain(text).lower())


def fts(text, prefix=False):
    """What the user typed as an FTS5 query: every word quoted, all of them required."""
    w = words(text)
    return ' '.join(f'"{x}"' for x in w) + ('*' if prefix and w and len(w[-1]) > 2 else '')


def keys(word):
    """The spellings that the root of a typed word may have in the table roots."""
    word = re.sub('[^ء-ي]', '', MARKS.sub('', word).translate(HAMZA))
    out = []
    for w in (word, word[2:] if word.startswith('ال') else ''):
        if not w:
            continue
        w = re.sub('^ا', 'أ', w)
        out.append(w)
        if len(w) == 2:
            out.append(w + w[1])                                    # شد: شدد
        elif len(w) == 3 and w[2] == 'ا':
            out += [w[:2] + x for x in 'ويأ']                       # دعا: دعو
        elif len(w) == 3 and w[1] == 'ا':
            out += [w[0] + x + w[2] for x in 'ويأ']                 # قال: قول
    return out


def roots(db, word):
    """The roots that a typed word may stand for, the one with most entries first."""
    return [r['root'] for r in db.execute('''
        SELECT root FROM roots WHERE root IN (SELECT value FROM json_each(?))
        GROUP BY root ORDER BY count(*) DESC, root''', (json.dumps(keys(word)),))]


def article(db, root):
    """Everything said about a root, the oldest author first."""
    return db.execute(ENTRY + '''
        WHERE e.n IN (SELECT n FROM roots WHERE root = ?)
        ORDER BY b.death_ah, e.n''', (root,)).fetchall()


def search(db, text, prefix=False, limit=20):
    """Entries that hold all the words, those with a word in the head first. Cut the text with snippet()."""
    query = fts(text, prefix)
    if not query:
        return []
    return db.execute(ENTRY + '''
        JOIN (SELECT rowid AS n, bm25(search, 10, 1) AS score FROM search
              WHERE search MATCH ? ORDER BY score, rowid LIMIT ?) s ON s.n = e.n
        ORDER BY s.score, e.n''', (query, limit)).fetchall()


def snippet(text, query, prefix=False, size=12):
    """A few words of the text around the first word that was searched for."""
    parts, wanted = text.split(), words(query)
    found = (i for i, part in enumerate(parts) for w in words(part)
             if w in wanted or prefix and wanted and w.startswith(wanted[-1]))
    start = max(0, next(found, 0) - 4)
    return ('… ' if start else '') + ' '.join(parts[start:start + size]) + (' …' if start + size < len(parts) else '')


def entry(db, id):
    """An entry by the id that the app has stored, also when a later release joined it to another. None if unknown."""
    return db.execute(ENTRY + '''
        WHERE e.id = coalesce((SELECT new FROM moved WHERE old = ?), ?)''', (id, id)).fetchone()


def neighbours(db, e):
    """The entries before and after this one in the same dictionary."""
    return db.execute(ENTRY + '''
        WHERE e.book = ? AND e.pos IN (? - 1, ? + 1) ORDER BY e.pos''', (e['book'], e['pos'], e['pos'])).fetchall()


def books(db):
    return db.execute('SELECT * FROM books ORDER BY grp, death_ah, id').fetchall()
