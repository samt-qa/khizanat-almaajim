#!/usr/bin/env python3
"""Download the Shamela page export and cache the pages of the dictionaries in catalog.py.

    pip install pyarrow
    python tools/fetch_shamela.py

Source: https://huggingface.co/datasets/MoMonir/shamela_books_text_full
Editors' footnotes are not copied: only a flag that the page had some (used to drop their reference numbers).
"""
import json
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

import pyarrow.compute as pc
import pyarrow.parquet as pq

from catalog import BOOKS

ROOT = Path(__file__).resolve().parent.parent
URL = 'https://huggingface.co/datasets/MoMonir/shamela_books_text_full/resolve/main/data/train-category-{:03d}.parquet'


def main(src=None):
    cache = ROOT / '.cache'
    pages = cache / 'pages'
    pages.mkdir(parents=True, exist_ok=True)
    want = defaultdict(set)
    for v in BOOKS.values():
        if v[1] == 'turath':
            continue
        want[v[1]].add(str(v[0]))
    for cat, ids in want.items():
        f = Path(src, f'c{cat:03d}.parquet') if src else cache / f'c{cat:03d}.parquet'
        if not f.exists():
            print('downloading category', cat)
            urllib.request.urlretrieve(URL.format(cat), f)
        out = {}
        for batch in pq.ParquetFile(f).iter_batches(batch_size=20000):
            col = pc.cast(batch.column('book_id'), 'string')
            batch = batch.filter(pc.is_in(col, value_set=__import__('pyarrow').array(sorted(ids))))
            for r in batch.to_pylist():
                b = str(r['book_id'])
                if b not in out:
                    out[b] = open(pages / f'{b}.jsonl', 'w', encoding='utf-8')
                    clean = lambda x: x if x and x != 'None' else None
                    out[b].write(json.dumps({'meta': {'title': r['book_title'], 'edition': clean(r['edition']), 'publisher': clean(r['publisher'])}}, ensure_ascii=False) + '\n')
                note = r['foot_note']
                out[b].write(json.dumps({'vol': r['volume_number'], 'page': r['page_number'], 'text': r['text'] or '', 'notes': bool(note and note != 'None')}, ensure_ascii=False) + '\n')
        for h in out.values():
            h.close()
        missing = ids - set(out)
        print('category', cat, 'books', len(out), 'missing', missing or 'none')


if __name__ == '__main__':
    main(*sys.argv[1:2])
