"""Ids that stay, the database and the archives of a release."""
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))

import build_sqlite  # noqa: E402
import ids  # noqa: E402


def entry(head, text, page=1):
    return {'head': head, 'text': text, 'vol': 1, 'page': page}


BOOK = [entry('أبد', 'الأبد: الدهر الطويل', 1), entry('أبر', 'أبر النخل: لقحه', 1), entry('أبق', 'أبق العبد: هرب', 2), entry('أبل', 'الإبل: الجمال', 3)]


class Ids(unittest.TestCase):
    def number(self, entries, old=BOOK, moved=None):
        rows = [(n, *ids.key(e)) for n, e in enumerate(old, 1)]
        entries = [dict(e) for e in entries]
        with mock.patch.object(ids, 'load', lambda bid: (rows, dict(moved or {}))):
            gone = ids.number('x', entries)
        return [e['id'] for e in entries], gone

    def test_first_release_counts(self):
        with mock.patch.object(ids, 'load', lambda bid: ([], {})):
            book = [dict(e) for e in BOOK]
            ids.number('x', book)
        self.assertEqual([e['id'] for e in book], ['x-1', 'x-2', 'x-3', 'x-4'])

    def test_new_entry_in_the_middle(self):
        got, gone = self.number([*BOOK[:2], entry('أبس', 'أبسه: قهره', 2), *BOOK[2:]])
        self.assertEqual(got, ['x-1', 'x-2', 'x-5', 'x-3', 'x-4'])
        self.assertEqual(gone, {})

    def test_corrected_head_or_text(self):
        got, _ = self.number([BOOK[0], entry('أبر، إبرة', 'أبر النخل: لقحه', 1), entry('أبق', 'وأبق العبد: هرب', 2), entry('إبل', 'والإبل: الجمال', 3)])
        self.assertEqual(got, ['x-1', 'x-2', 'x-3', 'x-4'])

    def test_joined_entry(self):
        got, gone = self.number([BOOK[0], entry('أبر', 'أبر النخل: لقحه أبق العبد: هرب', 1), BOOK[3]])
        self.assertEqual(got, ['x-1', 'x-2', 'x-4'])
        self.assertEqual(gone, {'x-3': 'x-2'})

    def test_article_that_opens_earlier(self):
        got, gone = self.number([BOOK[0], entry('أبر', 'حديث في النخل. أبر النخل: لقحه', 0), *BOOK[2:]])
        self.assertEqual((got, gone), (['x-1', 'x-2', 'x-3', 'x-4'], {}))

    def test_joined_to_the_entry_after(self):
        opening = 'أبق العبد: هرب من مواليه من غير خوف ولا كد عمل، وقيل الإباق ذهاب العبد من غير خوف'
        old = [*BOOK[:2], entry('أبق', opening, 2), BOOK[3]]
        got, gone = self.number([*BOOK[:2], entry('أبل', 'في الحديث كلمة ' + opening + ' والإبل: الجمال', 3)], old)
        self.assertEqual((got, gone), (['x-1', 'x-2', 'x-4'], {'x-3': 'x-4'}))

    def test_number_is_never_used_again(self):
        got, gone = self.number([*BOOK, entry('أبي', 'أبى: امتنع', 4)], moved={9: 4, 8: 9})
        self.assertEqual(got[-1], 'x-10')
        self.assertEqual(gone, {'x-8': 'x-4', 'x-9': 'x-4'})

    def test_runs(self):
        self.assertEqual(ids.runs([{'id': f'x-{n}'} for n in (1, 2, 9, 3, 4)]), [[1, 2], [9, 9], [3, 4]])

    def test_same_words_twice(self):
        see = [entry('انظر', 'انظر', p) for p in (1, 1, 2)]
        self.assertEqual(self.number(see, old=see)[0], ['x-1', 'x-2', 'x-3'])


class Database(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        build_sqlite.build(Path(cls.dir.name, 'a.db'), ('mufradat', 'tarifat'))
        cls.db = sqlite3.connect(Path(cls.dir.name, 'a.db'))

    @classmethod
    def tearDownClass(cls):
        cls.db.close()
        cls.dir.cleanup()

    def test_root(self):
        rows = self.db.execute('SELECT e.book, e.head FROM roots r JOIN entries e USING(n) WHERE r.root = ?', ('صبر',)).fetchall()
        self.assertEqual({r[0] for r in rows}, {'mufradat', 'tarifat'})

    def test_search(self):
        got = self.db.execute("SELECT e.root FROM search JOIN entries e ON e.n = search.rowid WHERE search MATCH ?", (build_sqlite.plain('"الصَّبْرُ"'),)).fetchall()
        self.assertIn(('صبر',), got)

    def test_snippet_keeps_the_vowels(self):
        got = self.db.execute("SELECT snippet(search, 1, '[', ']', '…', 6) FROM search JOIN entries e ON e.n = search.rowid "
                              "WHERE search MATCH '\"الصبر\"' AND e.id LIKE 'mufradat-%' AND e.root = 'صبر'").fetchone()
        self.assertRegex(got[0], '\\[الص[\u064b-\u0652]+ب')

    def test_info(self):
        info = dict(self.db.execute('SELECT * FROM info'))
        self.assertEqual(info['version'], (ROOT / 'VERSION').read_text().strip())
        self.assertEqual(int(info['entries']), self.db.execute('SELECT count(*) FROM entries').fetchone()[0])

    def test_unknown_dictionary(self):
        with self.assertRaises(SystemExit):
            build_sqlite.build(Path(self.dir.name, 'b.db'), ('nothere',))


class Version(unittest.TestCase):
    def test_one_version_everywhere(self):
        version = (ROOT / 'VERSION').read_text().strip()
        self.assertEqual(json.loads((ROOT / 'data' / 'index.json').read_text(encoding='utf-8'))['version'], version)
        self.assertIn(f'## {version}', (ROOT / 'CHANGELOG.md').read_text(encoding='utf-8'))
        self.assertIn(f'version: {version}', (ROOT / 'CITATION.cff').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
