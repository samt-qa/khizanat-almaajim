#!/usr/bin/env python3
"""Index of Quran roots: root -> occurrences (sura:ayah:word), linked to data/roots.json.

    python tools/build_quran_roots.py            # writes quran/roots.json

The file is built on your machine and is not part of the repository: its source, the Quranic Arabic Corpus
(https://corpus.quran.com, Kais Dukes, GNU GPL), has terms of its own. An app that uses it must name the corpus
and link to it. Corrected copy used here: https://github.com/mustafa0x/quran-morphology
"""
import json
import re
import urllib.request
from pathlib import Path

from arabic import sort_rank
from roots import canonical

ROOT = Path(__file__).resolve().parent.parent
URL = 'https://raw.githubusercontent.com/mustafa0x/quran-morphology/master/quran-morphology.txt'


def main():
    cache = ROOT / '.cache' / 'quran-morphology.txt'
    if not cache.exists():
        cache.parent.mkdir(exist_ok=True)
        urllib.request.urlretrieve(URL, cache)
    table = json.loads((ROOT / 'tools' / 'weak_roots.json').read_text(encoding='utf-8'))
    index = json.loads((ROOT / 'data' / 'roots.json').read_text(encoding='utf-8'))
    out = {}
    for line in cache.read_text(encoding='utf-8').splitlines():
        m = re.match(r'(\d+:\d+:\d+):\d+\t.*ROOT:([^|\t]+)', line)
        if m:
            words = out.setdefault(canonical(m.group(2), table)[0], [])
            if m.group(1) not in words[-1:]:
                words.append(m.group(1))
    result = {r: {'count': len(out[r]), 'dictionaries': len(index.get(r, {})), 'words': out[r]} for r in sorted(out, key=sort_rank)}
    (ROOT / 'quran').mkdir(exist_ok=True)
    (ROOT / 'quran' / 'roots.json').write_text(json.dumps(
        {'source': 'Quranic Arabic Corpus - https://corpus.quran.com - GNU GPL', 'roots': result}, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    missing = [r for r, v in result.items() if not v['dictionaries']]
    print(len(result), 'roots,', sum(v['count'] for v in result.values()), 'words; not found in any dictionary:', len(missing), missing[:20])


if __name__ == '__main__':
    main()
