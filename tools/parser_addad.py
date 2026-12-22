"""الأضداد لابن الأنباري: one numbered paragraph per word with two opposite meanings, in no order.

'٨ - والقُرْء من الأَضداد. يقال: ...', '٢٠٩ - ومنها أَيْضًا قولهم: نار غاضية ؛ ...'. The numbers are the editor's.
The word sits anywhere in the first sentence, so the heads, with our roots, are in addad_words.json by those numbers;
the text keeps its opening sentence whole. Verses and lines of poetry explained in two opposite ways have no root.
"""
import json
import re
from pathlib import Path

from parsers import MARK, entry

WORDS = json.loads(Path(__file__).with_name('addad_words.json').read_text(encoding='utf-8'))
NUMBER = re.compile(r'([٠-٩]+) ?-\s*(?:[٠-٩]+ ?-\s*)?')             # one paragraph is '٢٤٧ - ٢٤٩ -'


def prepare(text, notes):
    """Marks only before the numbers: those of the source stand in the middle of the sentence, once inside a word."""
    text = re.sub(rf'(?<=ل){MARK}(?=[ار])', '', text).replace(MARK, ' ')
    return re.sub(r'^(?=(?:[٠-٩]+ )?[٠-٩]+ ?-)', MARK, text, flags=re.M)


def addad(book):
    yield entry(0, 0, 'مقدمة المصنف')
    for a, b in book.segments():
        m = NUMBER.match(book.text, a)
        head, root = WORDS[str(int(m.group(1)))]
        yield dict(entry(a - len(MARK), m.end(), head, root), inferred=bool(root))
