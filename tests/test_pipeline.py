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

import chapters  # noqa: E402
import import_epub  # noqa: E402
import parsers  # noqa: E402
import repair  # noqa: E402
from arabic import letter_names, letters, root_key, strip  # noqa: E402
from build import mend, own_pages, rejoin, renumber, tidy, without_printer  # noqa: E402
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


def book(bid):
    return [e for f in sorted((ROOT / 'data' / bid).glob('[0-9]*.json')) for e in json.loads(f.read_text(encoding='utf-8'))]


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

    def test_long_piece(self):
        """'upto': a passage that the source has twice goes. An empty 'after': the record of the page that opens with 'cut'."""
        pages = [('1', '7', 'أبد: الدهر. أبر: لقح. أبد: الدهر. أبس: قهر.', False), ('1', '8', 'سطر أول', False), ('1', '8', 'سطر ثان', False)]
        got = mend(pages, [{'vol': '1', 'page': '7', 'after': 'لقح. ', 'cut': 'أبد:', 'upto': 'الدهر. ', 'text': ''},
                           {'vol': '1', 'page': '8', 'after': '', 'cut': 'سطر ثان', 'text': 'السطر الثاني'}])
        self.assertEqual([p[2] for p in got], ['أبد: الدهر. أبر: لقح. أبس: قهر.', 'سطر أول', 'السطر الثاني'])


class Repaired(unittest.TestCase):
    def test_broken_word(self):
        """tools/broken_words.json: the mark of the title 'فرح' stands inside the word 'مفرحا'."""
        got = rejoin([('1', '7', 'لا يترك م\u200c \u200cفرح ا، أي مثقلا', False)], [['1', '7', 'م\u200c \u200cفرح ا', 'مفرحا', '']])
        self.assertEqual(got[0][2], 'لا يترك مفرحا، أي مثقلا')

    def test_printed_pages(self):
        """tools/printed_pages.json: the publisher's words go, the author's stay on both sides."""
        seen, rows = set(), [['الطبعة الأولى', 'بسم الله'], ['حقوق الطبع', None]]
        self.assertEqual(without_printer('تمّ الجزء. الطّبعة الأولى 1408 بسم الله الرحمن', rows, seen), 'تمّ الجزء. بسم الله الرحمن')
        self.assertEqual(without_printer('والله أعلم. * * * حُقوق الطبع محفوظة', rows, seen), 'والله أعلم.')
        self.assertEqual(seen, {0, 1})
        pages, seen = [('1', '140', 'نص', False), ('1', '141', 'السفر الثاني', False), ('1', '143', 'نص', False)], set()
        self.assertEqual([p[1] for p in own_pages(pages, [['حقوق الطبع', None], [1, 141]], seen)], ['140', '143'])
        self.assertEqual(seen, {1})


class Repairs(unittest.TestCase):
    """tools/repair.py and tools/chapters.py"""
    def test_pages_without_number(self):
        pages = [('1', p, '', False) for p in (None, 2, None, 4, None, 8)]
        self.assertEqual([p[1] for p in renumber(pages)], [None, 2, 3, 4, None, 8])        # three pages in one record: no guess

    def test_words_run_together(self):
        self.assertEqual(repair.apart([('1', '2', 'نهىعن بيع', False)], {'1/2': ['نهى عن']})[0][2], 'نهى عن بيع')
        with self.assertRaises(ValueError):
            repair.apart([('1', '2', 'نهى عن بيع', False)], {'1/2': ['نهى عن']})

    def test_quotations_of_the_quran(self):
        got = repair.requote([('1', '2', '{أ ب} ثم {ج}', False)], {'1/2': [['{أ ب}', '{أ ب ت}'], ['{ج}', '{ح}']]})
        self.assertEqual(got[0][2], '{أ ب ت} ثم {ح}')
        self.assertEqual(repair.lost_madda('{فى صلى الله عليه وسلم 1764 - أيام}'), '{فى\u06e4 أيام}')
        self.assertEqual(repair.mirrored('قوله: } الحمد لله {] الفاتحة: 2 [ أي'), 'قوله: {الحمد لله} [الفاتحة: 2] أي')

    def test_words_of_the_editors(self):
        clean = lambda bid, text, **opts: ' '.join(repair.Editors(bid, **opts).clean(text).split())
        self.assertEqual(clean('umda', 'وقوله: [من الطويل] 11 - قفا نبك', labels=True), 'وقوله: قفا نبك')
        self.assertEqual(clean('jamhara', 'قال الراجز: // (رجز) // (يا رب)', labels=True), 'قال الراجز: (يا رب)')
        self.assertEqual(clean('gharibayn', 'النوم [156/ ب] بالشعب', folios=True), 'النوم بالشعب')
        self.assertEqual(clean('nihaya', 'أبدا 12 - النهاية - 1 هو'), 'أبدا هو')
        self.assertEqual(clean('sihah', 'له ثلاثة: 1 - أن'), 'له ثلاثة: 1 - أن')

    def test_signs(self):
        self.assertEqual(repair.paired('قال [أي زاد] كذا] وكذا'), 'قال [أي زاد] كذا وكذا')
        self.assertEqual(repair.signs('النخة _ لغتان _ يقال_في ق~: جبل \\ ها'), 'النخة - لغتان - يقال في ق: جبل ها')
        self.assertEqual(repair.signs('أيلم بها? نعم; ثم …... …... قال - - ثم ('), 'أيلم بها؟ نعم؛ ثم … قال - ثم')
        self.assertEqual(repair.signs('(الأبد) الدهر (كذا)'), '(الأبد) الدهر (كذا)')
        self.assertEqual(repair.signs('قال ذو الرمة:\nقفا نبك\n... وقال'), 'قال ذو الرمة:\nقفا نبك\n... وقال')     # the lines of verses stay

    def test_titles_of_chapters(self):
        self.assertEqual(chapters.neat('tuhfa', '(حرف الباء)'), '(حرف الباء)')
        self.assertIsNone(chapters.neat('ayn', None))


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

    def test_short_articles_after_a_title(self):
        """Short articles that stand right after the title of a chapter, and the author's words on a letter: once dropped with the title."""
        roots = json.loads((ROOT / 'data' / 'roots.json').read_text(encoding='utf-8'))
        for book, words in {'taj': 'يتخ تأف دأف كأف لأف كأن هيزمن', 'shams': 'غشمر ديث رثد دسق', 'tahdhib': 'عقن خثث ردخل كسط أدط دلظ زيي',
                            'mujmal': 'ظيي', 'mughrib': 'لتب', 'tuhfa': 'نون', 'muhit': 'عنده', 'maqayis': 'قذي نهض'}.items():
            for root in words.split():
                self.assertIn(book, roots.get(root, ()), f'{book}: {root}')
        lisan = [letters(e['text'][:60]) for f in (ROOT / 'data' / 'lisan').glob('[0-9]*.json') for e in json.loads(f.read_text(encoding='utf-8')) if not e['root']]
        for word in ('حرفالدالالمهملة', 'حرفالشينالمعجمة', 'حرفالضادالمعجمة', 'حرفالنون'):
            self.assertTrue(any(t.startswith(word) for t in lisan), word)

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

    def test_titles_leave_the_articles(self):
        """The titles of the next chapter no longer close an article: tools/parser_tahdhib.py."""
        tahdhib = {e['id']: e for f in (ROOT / 'data' / 'tahdhib').glob('[0-9]*.json') for e in json.loads(f.read_text(encoding='utf-8'))}
        self.assertNotIn('مستعملات', letters(tahdhib['tahdhib-1422']['text'])[-40:])
        self.assertEqual(tahdhib['tahdhib-1423']['chapter'], 'أبواب الحاء والجيم: ح ج ن')

    def test_furuq_roots(self):
        """An article on two words is found under the root of each: tools/furuq_roots.json."""
        furuq = {letters(e['head']): e for e in json.loads((ROOT / 'data' / 'furuq' / '01.json').read_text(encoding='utf-8'))}
        found = lambda head: (furuq[letters(head)]['root'], furuq[letters(head)].get('root_also'))
        self.assertEqual(found('الفرق بين الصبر والحلم'), ('صبر', ['حلم']))
        self.assertEqual(found('الفرق بين السنة والنافلة'), ('سنن', ['نفل']))
        self.assertEqual(found('الفرق بين لما ولم'), (None, None))
        self.assertGreater(len(furuq['مقدمةالمؤلف']['text']), 1000)

    def test_mukhassas_titles(self):
        """Chapters whose title the source does not close or does not mark: tools/mukhassas_titles.json."""
        heads = {letters(e['head']) for f in (ROOT / 'data' / 'mukhassas').glob('[0-9]*.json') for e in json.loads(f.read_text(encoding='utf-8'))}
        for title in ('الجهل', 'شرح الواو', 'هذا باب ما يبنى على أفعل', 'باب ما يذكر ويؤنث', 'القبر والدفن', 'نعوت الإبل في الوله واشتداد الحنين', 'الزوال'):
            self.assertIn(letters(title), heads)

    def test_roots_of_the_hadith_books(self):
        """Roots compared with the dictionaries arranged by root, and corrected in tools/heads_fix.json."""
        def book(bid):
            return {e['id']: e for e in json.loads((ROOT / 'data' / bid / '01.json').read_text(encoding='utf-8'))}
        ibnjawzi = book('ibnjawzi')
        self.assertEqual([ibnjawzi[f'ibnjawzi-{n}']['root'] for n in (2345, 5226)], ['رهج', 'موه'])
        self.assertEqual((ibnjawzi['ibnjawzi-47']['root'], ibnjawzi['ibnjawzi-47']['root_also']), ('خفف', ['جفأ']))
        abuubayd = book('abuubayd')
        self.assertEqual([abuubayd[f'abuubayd-{n}']['root'] for n in (863, 1511)], ['عرر', 'عرو'])
        self.assertLess(sum(not e['root'] for e in book('khattabi').values()), 40)

    def test_kulliyyat_heads(self):
        """Terms once buried in the one before them, and words before a colon that are no terms: tools/parser_kulliyyat.py."""
        heads = {letters(e['head']) for f in (ROOT / 'data' / 'kulliyyat').glob('[0-9]*.json') for e in json.loads(f.read_text(encoding='utf-8'))}
        self.assertGreater(len(heads), 1500)
        self.assertLessEqual({'الأزل', 'الإيمان', 'الحيال'}, heads)
        self.assertFalse([h for h in heads if h.startswith('واختلف')])

    def test_mashariq_chapters(self):
        """The closing chapters are divided by the places of the hadith books: tools/parser_mashariq.py."""
        entries = [e for f in sorted((ROOT / 'data' / 'mashariq').glob('[0-9]*.json')) for e in json.loads(f.read_text(encoding='utf-8'))]
        self.assertLess(max(len(e['text']) for e in entries), 25000)
        self.assertGreater(sum(e['chapter'].startswith('الباب الأول في الجمل') for e in entries if e.get('chapter')), 100)
        self.assertEqual([e['root'] for e in entries if letters(e['head']) in ('لؤلؤ', 'فني')], ['لألأ', 'فني'])

    def test_restored_headings(self):
        """Articles that had melted into the one before them."""
        for bid, words in {'asas': 'أزل أوم دخمس دسس فود معمع هرول', 'umda': 'دوم عون لوح', 'jamhara': 'خزز خلخل حذي حسك خرص وخم خمه خون جغو', 'mukhtar': 'ذعر لسق', 'misbah': 'عقف',
                           'mughrib': 'سنبل', 'nihaya': 'مرمر', 'taj': 'فرسكر ضيس ثيع برهسم', 'ayn': 'عكس عسك دكع حسف حسب دثث جوو', 'tahdhib': 'عضت هذف كجث جتف ضلب زطل زرت طنز',
                           'lisan': 'سفتج'}.items():
            roots = {r for e in book(bid) for r in [e['root'], *(e.get('root_also') or [])]}
            for root in words.split():
                self.assertIn(root, roots, f'{bid}: {root}')

    def test_clean_text(self):
        """In every book: brackets have their partners, and no sign stands that no printed dictionary has."""
        for bid in BOOKS:
            for e in book(bid):
                for key in ('text', 'head', 'chapter'):
                    text = e.get(key) or ''
                    for pair in ('[]', '{}'):
                        self.assertEqual(text.count(pair[0]), text.count(pair[1]), (e['id'], key))
                if bid != 'taymur':                       # a modern book, with Latin words
                    self.assertIsNone(re.search(r'[a-zA-Z_\\~$|?;\u06e4\u200c]|\.{4}|\*\*|=\s*=', e['text'].replace('oo', '')), e['id'])

    def test_no_editors(self):
        """No notes of modern editors, no colophons of copyists, no notes on missing pages."""
        for bid in BOOKS:
            text = '' if bid == 'taymur' else strip(' '.join(e['text'] for e in book(bid)))
            for words in ('كذا بالأصل', 'بياض بالأصل', 'كتبه مصححه', '(سقط:', 'الصفحة كاملة)', 'هامش الأصل', ' 1764 ', '- صحاح - ', '[من الطويل]', 'ويليه السفر', 'ويليه الجزء'):
                self.assertFalse(words in text, f'{bid}: {words}')

    def test_mukhassas_pages(self):
        """2/228-230: the source had lost the first letter of some three hundred words."""
        text = next(letters(e['text']) for e in book('mukhassas') if letters(e['head']) == letters('رضاع الغنم وضروعها وألبانها'))
        self.assertTrue(text.startswith(letters('ابن السكيت ملق الجدي أمه يملقها ملقا رضعها')), text[:80])

    def test_no_publisher(self):
        """Title pages and lists of the printed editions are not in the dictionaries: tools/printed_pages.json."""
        for bid in json.loads((ROOT / 'tools' / 'printed_pages.json').read_text(encoding='utf-8')):
            for f in (ROOT / 'data' / bid).glob('[0-9]*.json'):
                text = f.read_text(encoding='utf-8')
                for words in ('حقوق الطبع', 'جميع الحقوق', 'المصادر والمراجع', 'بتقسيم محققه', 'من تجزئتنا للكتاب', 'صفحة فارغة', 'السفر الثاني من كتاب المخصص', 'الموضوع الصفحة', 'الفهارس الفنية'):
                    self.assertNotIn(words, strip(text), f'{f}: {words}')

    def test_page_of_an_article_at_the_top(self):
        """An article that opens a page stands on that page, not on the one before."""
        pages = {e['id']: (e.get('vol'), e.get('page')) for b in ('lisan', 'mukhassas') for f in (ROOT / 'data' / b).glob('[0-9]*.json') for e in json.loads(f.read_text(encoding='utf-8'))}
        self.assertEqual((pages['mukhassas-2'], pages['mukhassas-574']), ((1, 43), (2, 125)))

    def test_no_broken_words(self):
        """Words that a heading mark cut in the source: tools/broken_words.json."""
        for bid in json.loads((ROOT / 'tools' / 'broken_words.json').read_text(encoding='utf-8')):
            for f in (ROOT / 'data' / bid).glob('[0-9]*.json'):
                self.assertNotIn('\u200c', f.read_text(encoding='utf-8'), f)
        shams = ' '.join(strip(e['text']) for f in (ROOT / 'data' / 'shams').glob('[0-9]*.json') for e in json.loads(f.read_text(encoding='utf-8')))
        self.assertLess(len(re.findall(r'(?<!\S)و (?=[ء-ي])', shams)), 40)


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
