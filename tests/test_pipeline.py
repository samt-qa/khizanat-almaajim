"""python -m unittest discover tests"""
import json
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))

import import_epub  # noqa: E402
import parsers  # noqa: E402
from arabic import letter_names, letters, root_key  # noqa: E402
from build import mend, tidy  # noqa: E402
from catalog import BOOKS  # noqa: E402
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


def heads(parse, text, **opts):
    return [e['root'] for e in parse(parsers.Book([(1, 1, text, False)]), **opts) if e['head']]


class Buried(unittest.TestCase):
    MARK = '\u200c \u200c'

    def test_neglected_root(self):
        text = f'{self.MARK}باب العين والقاف والشين معهما. عشق: العشق معروف وهو فرط الحب. عقش: مهمل عند الخليل. الخارزنجي: العقش ضرب من النبت. شقع: مهمل.'
        self.assertEqual(heads(parsers.perm, text, neglected=True), ['عشق', 'عقش'])
        self.assertEqual(heads(parsers.perm, text), ['عشق'])

    def test_lost_mark(self):
        text = f'{self.MARK}(أبي) في الحديث: أبى أشد الإباء. (أتن) - في الحديث: على أتان. وفي (أجل) كلام. {self.MARK}(أجر) في الحديث: الأجر.'
        book = parsers.Book([(1, 1, text, False)])
        found = [e for e in parsers.bracket(book, '(', ')') if e['head']]
        rx = r'(?<=[ .])\(([ء-ي]{3,6})\) ?(?! ?[.،,:؛])'
        self.assertEqual([e['root'] for e in sorted(parsers.rescue(book, found, rx), key=lambda e: e['start'])], ['أبي', 'أتن', 'أجر'])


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


class Mend(unittest.TestCase):
    """tools/restored.json: sentences and pages that the source lost."""
    PAGES = [('1', '7', 'أبد: الدهر. أبر: لقـ', False), ('1', '9', 'أبق: هرب.', False)]

    def test_sentence_and_page(self):
        got = mend(self.PAGES, [{'vol': '1', 'page': '7', 'after': 'أبر: ', 'cut': 'لقـ', 'text': 'لقح.'}, {'vol': 1, 'page': 8, 'text': 'أبس: قهر.'}])
        self.assertEqual([p[2] for p in got], ['أبد: الدهر. أبر: لقح.', 'أبس: قهر.', 'أبق: هرب.'])

    def test_no_single_place(self):
        for row in ({'after': 'ليس هنا', 'text': 'x'}, {'after': 'أب', 'text': 'x'}, {'after': 'أبد: ', 'cut': 'السنة', 'text': 'x'}):
            with self.assertRaises(ValueError):
                mend(self.PAGES, [{'vol': '1', 'page': '7', **row}])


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

    def test_corrected_root_keeps_the_word(self):
        entries = {e['id']: e for f in (ROOT / 'data' / 'shams').glob('[0-9]*.json') for e in json.loads(f.read_text(encoding='utf-8'))}
        self.assertIn(('وجن', 'الأجنة'), {(e['root'], letters(e['head'])) for e in entries.values()})
        roots = {letters(e['head']): e['root'] for f in (ROOT / 'data' / 'dustur').glob('[0-9]*.json') for e in json.loads(f.read_text(encoding='utf-8'))}
        self.assertEqual((roots['السنةالشمسية'], roots['الكرة']), ('سنو', 'كرو'))

    def test_other_books_once_buried(self):
        """The same, in the books reviewed after the four mother dictionaries."""
        roots = json.loads((ROOT / 'data' / 'roots.json').read_text(encoding='utf-8'))
        for book, words in {'muhit': 'عقش كعد شطح رهس عذف', 'takmila': 'لفت كسب نبث خفس حيث', 'asas': 'قلع سفع خفض دفن شخت', 'mughith': 'أتن بذق جزي عرص ودي',
                            'gharibayn': 'بقع حول شيط كبد قضي', 'bihar': 'بشك ثيب رمض زهر عرض', 'nihaya': 'أين بشك ضمل', 'mashariq': 'أتي أخر أمر بخس وقع',
                            'mughrib': 'بدو قبو هون', 'ubab': 'جرط رسغ حلف', 'mujmal': 'قبط هرد', 'mukhtar': 'تيه كيد وكف', 'muhkam': 'عزز حقق قطط معض',
                            'jamhara': 'دفر ركس صعب', 'ayn': 'عقق', 'qamus': 'ذأب كحل بيض', 'shams': 'بيض'}.items():
            for root in words.split():
                self.assertIn(book, roots.get(root, ()), f'{book}: {root}')

    def test_articles_once_missing(self):
        """Articles whose text the source lost: tools/restored.json."""
        roots = json.loads((ROOT / 'data' / 'roots.json').read_text(encoding='utf-8'))
        for book, words in {'muhkam': 'سوك جفن نبج مجن منج فجم', 'asas': 'رحم رذذ', 'afal': 'عجم', 'mughrib': 'أوق بجح بجر بجل بهرم قمطر وضح', 'mashariq': 'عجو',
                            'muhit': 'غضب شغل صغغ ضمغ', 'mujmal': 'صعق صعف صعل صعن صعو', 'misbah': 'جعل حسن سجد سرق قرن نكح بدأ جزأ'}.items():
            for root in words.split():
                self.assertIn(book, roots.get(root, ()), f'{book}: {root}')

    def test_inferred_roots_corrected(self):
        """A corrected root is still marked as inferred, for the author did not state it; a word without a root has none."""
        def book(bid):
            return [e for f in (ROOT / 'data' / bid).glob('[0-9]*.json') for e in json.loads(f.read_text(encoding='utf-8'))]
        jim = {letters(e['head']): e for e in book('jim')}
        self.assertEqual((jim['الإرة']['root'], jim['المقاء']['root'], jim['الأفيق']['root']), ('أري', 'مقق', 'أفق'))
        self.assertTrue(jim['الإرة']['root_inferred'])
        taymur = {letters(e['head']): e['root'] for e in book('taymur')}
        self.assertEqual((taymur['رهوان'], taymur['جزمة']), ('رهو', None))

    def test_faiq_articles(self):
        """Articles open where the margin of the printed book puts them, and the words of the margin are not in the text: tools/align_faiq.py."""
        faiq = {letters(e['head']): e for e in json.loads((ROOT / 'data' / 'faiq' / '01.json').read_text(encoding='utf-8'))}
        self.assertTrue(letters(faiq['أبو']['text']).startswith('وكتبلوائلبنحجر'))
        self.assertTrue(letters(faiq['بابوس']['text']).startswith('كعب'))
        self.assertEqual((faiq['أدو']['chapter'], faiq['دعو']['chapter']), ('الهمزة مع الدال', 'الدال مع العين'))
        self.assertLessEqual({'الذال مع الراء', 'الكاف مع الشين', 'الواو مع النون'}, {e.get('chapter') for e in faiq.values()})


class Docs(unittest.TestCase):
    def test_every_book_is_introduced(self):
        """docs/BOOKS.md has one section for each dictionary, with its three parts."""
        sections = (ROOT / 'docs' / 'BOOKS.md').read_text(encoding='utf-8').split('\n### ')[1:]
        ids = [re.search(r'\[`(\w+)`\]\(\.\./data/(\w+)\)', s).groups() for s in sections]
        self.assertEqual(sorted(ids), sorted((b, b) for b in BOOKS))
        for (bid, _), section in zip(ids, sections):
            for part in ('المؤلف', 'مميزاته', 'طريقته'):
                self.assertEqual(section.count(f'- **{part}:** '), 1, f'{bid}: {part}')


if __name__ == '__main__':
    unittest.main()
