"""python -m unittest discover tests"""
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))

import import_epub  # noqa: E402
import parsers  # noqa: E402
from arabic import letter_names, root_key  # noqa: E402
from build import tidy  # noqa: E402
from roots import canonical, infer  # noqa: E402

PAGE = '''<html xmlns="http://www.w3.org/1999/xhtml"><head><title>x</title></head><body>
<h2>فصل الهمزة</h2><p class="title">[أبد]</p><p>الأَبَدُ: الدَّهْرُ.</p>
<p>لَنا الجَفَناتُ الغُرُّ</p><p>وَأَسْيافُنا يَقْطُرْنَ</p>
<div class="footnote">حاشية المحقق</div><div>الجزء: ٢ ¦ الصفحة: ١٥</div>
<h3>[أبر]</h3><p>أَبَرَ النَّخْلَ: لَقَّحَه [الإخلاص: 1] [ص: 6] [2/25].</p><div>الجزء: ٢ ¦ الصفحة: ١٦</div></body></html>'''


def epub(folder):
    path = Path(folder, 'b.epub')
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('META-INF/container.xml', '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
                   '<rootfile full-path="OEBPS/c.opf"/></rootfiles></container>')
        z.writestr('OEBPS/c.opf', '<package xmlns="http://www.idpf.org/2007/opf"><manifest><item id="a" href="t/1.xhtml"/></manifest>'
                   '<spine><itemref idref="a"/></spine></package>')
        z.writestr('OEBPS/t/1.xhtml', PAGE)
    return path


class Epub(unittest.TestCase):
    def setUp(self):
        with tempfile.TemporaryDirectory() as d:
            self.pages = list(import_epub.pages([epub(d)]))

    def test_pages(self):
        self.assertEqual([(p['vol'], p['page']) for p in self.pages], [(2, 15), (2, 16)])
        self.assertNotIn('حاشية', self.pages[0]['text'])

    def test_entries_keep_verse_lines(self):
        book = parsers.Book([(p['vol'], p['page'], p['text'], False) for p in self.pages])
        found = [e for e in parsers.bracket(book, '[', ']') if e['head']]
        self.assertEqual([e['root'] for e in found], ['أبد', 'أبر'])
        self.assertEqual([book.loc(e['start'])[1] for e in found], [15, 16])
        text = tidy(book.text[found[0]['body']:found[1]['start']])
        self.assertEqual(text, 'الأَبَدُ: الدَّهْرُ.\nلَنا الجَفَناتُ الغُرُّ\nوَأَسْيافُنا يَقْطُرْنَ')


class Roots(unittest.TestCase):
    def test_canonical(self):
        table = {'دعو': 5, 'شفي': 3, 'شفو': 2, 'قول': 9}
        self.assertEqual(canonical('شد', table), ('شدد', None))
        self.assertEqual(canonical('دعا', table), ('دعو', None))
        self.assertEqual(canonical('شفا', table), ('شفي', 'شفو'))
        self.assertEqual(canonical('قرء', table), ('قرأ', None))

    def test_infer(self):
        known = ['كتب', 'فرق', 'قول', 'بدء', 'صلح', 'جمع', 'سفرجل']
        index = {'all': set(known), **{k: [r for r in known if r[0] == k] for k in {r[0] for r in known}}}
        for word, root in {'الافتراق': 'فرق', 'الاستصلاح': 'صلح', 'القَوْل': 'قول', 'الابتداء': 'بدء', 'المجموع': 'جمع', 'سفرجل': 'سفرجل'}.items():
            self.assertEqual(infer(word, index), root, word)
        self.assertIsNone(infer('بطاطس', index))

    def test_letters(self):
        self.assertEqual(letter_names('باب الْقَاف والشين'), ['ق', 'ش'])
        self.assertEqual(root_key('آمَ'), 'ءمم')


class Data(unittest.TestCase):
    def test_known_articles(self):
        roots = json.loads((ROOT / 'data' / 'roots.json').read_text(encoding='utf-8'))
        for root in ('كتب', 'صبر', 'رحم', 'علم', 'قرأ', 'سأل', 'دعو', 'شدد'):
            missing = {'lisan', 'taj', 'sihah', 'mufradat', 'qamus', 'umda'} - set(roots[root])
            self.assertFalse(missing, root)

    def test_articles_once_buried(self):
        """Articles whose head the source prints badly: each was hidden in the one before it until tools/heads_fix.json or a new parser."""
        roots = json.loads((ROOT / 'data' / 'roots.json').read_text(encoding='utf-8'))
        for book, words in {'sihah': 'شدن كرك', 'lisan': 'جلنبلق ضيج طرق حلل صقل', 'taj': 'مثل صبغ هذب مضر أفق أمم وفي سعي ظأف',
                            'tahdhib': 'فدم قلت شمم بوم لهو دنو وقي فوج صوب ريب برهن سدس'}.items():
            for root in words.split():
                self.assertIn(book, roots.get(root, ()), f'{book}: {root}')


if __name__ == '__main__':
    unittest.main()
