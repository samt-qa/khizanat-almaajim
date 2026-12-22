"""The search page's index points at the right bytes of data/."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))

from build_site import fold, pattern  # noqa: E402

INDEX = ROOT / 'site' / 'index'


class Site(unittest.TestCase):
    def test_fold(self):
        self.assertEqual(fold('الصَّلَاةُ'), 'الصلاه')
        self.assertEqual(fold('مَسْؤُول شَيْء'), 'مسوول شي')

    def test_pattern(self):
        self.assertEqual(pattern('درس').findall('والمدرسه يدرسون فرس'), ['مدرسه', 'يدرسون'])

    def test_places(self):
        """Every place holds entries of its root, and every entry with a root is placed."""
        books = {b['id']: b for b in json.loads((INDEX / 'meta.json').read_text(encoding='utf-8'))['books']}
        raw = {}
        placed = {b: set() for b in books}
        for f in INDEX.glob('r-*.json'):
            for root, by in json.loads(f.read_text(encoding='utf-8')).items():
                for b, p in by.items():
                    for i in range(0, len(p), 3):
                        n, at, size = p[i:i + 3]
                        if (b, n) not in raw:
                            raw[b, n] = (ROOT / 'data' / b / books[b]['files'][n]).read_bytes()
                        for e in json.loads('[' + raw[b, n][at:at + size].decode().strip().rstrip(',') + ']'):
                            self.assertIn(root, (e['root'], e.get('root_alt'), *e.get('root_also', ())))
                            placed[b].add(e['id'])
        for b in json.loads((ROOT / 'data' / 'index.json').read_text(encoding='utf-8'))['books']:
            self.assertEqual(len(placed[b['id']]), b['with_root'], b['id'])


if __name__ == '__main__':
    unittest.main()
