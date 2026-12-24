"""Arabic text helpers shared by every tool in this repository."""
import re

DIAC = re.compile('[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]')
HAMZA = str.maketrans({'أ': 'ء', 'إ': 'ء', 'آ': 'ء', 'ؤ': 'ء', 'ئ': 'ء', 'ٱ': 'ا', 'ى': 'ي', 'ی': 'ي', 'ک': 'ك', 'ة': 'ه'})
FOREIGN = str.maketrans('ٱیک', 'ايك')         # the same letters under other signs
WEAK = set('اويىءأإآؤئ')
ALPHABET = 'ءابتثجحخدذرزسشصضطظعغفقكلمنهوي'
RANK = {c: i for i, c in enumerate(ALPHABET)}

LETTER_NAMES = {
    'الهمزة': 'ء', 'الهمز': 'ء', 'الألف': 'ء', 'الالف': 'ء', 'الباء': 'ب', 'التاء': 'ت', 'الثاء': 'ث', 'الجيم': 'ج',
    'الحاء': 'ح', 'الخاء': 'خ', 'الدال': 'د', 'الذال': 'ذ', 'الراء': 'ر', 'الزاي': 'ز', 'الزاى': 'ز', 'الزاء': 'ز',
    'السين': 'س', 'الشين': 'ش', 'الصاد': 'ص', 'الضاد': 'ض', 'الطاء': 'ط', 'الظاء': 'ظ', 'العين': 'ع', 'الغين': 'غ',
    'الفاء': 'ف', 'القاف': 'ق', 'الكاف': 'ك', 'اللام': 'ل', 'الميم': 'م', 'النون': 'ن', 'الهاء': 'ه', 'الواو': 'و',
    'الياء': 'ي', 'الياى': 'ي',
}


def strip(s):
    """Remove diacritics and tatweel."""
    return DIAC.sub('', s)


def letters(s):
    """Arabic letters only, no spaces, no diacritics."""
    return re.sub('[^ء-ي]', '', strip(s).translate(FOREIGN))


def root_key(root):
    """Comparable key: hamza forms unified, geminate two-letter roots expanded (شد -> شدد)."""
    k = letters(root).translate(HAMZA)
    return k + k[1] if len(k) == 2 else k


def loose_key(root):
    """Like root_key but weak letters are folded, so شفا / شفو / شفي meet."""
    k = root_key(root)
    return ''.join('و' if c in 'ايو' else c for c in k)


def letter_names(s):
    """Letters named in a chapter title: 'باب القاف والشين' -> ['ق', 'ش']."""
    out = []
    for w in strip(s).split():
        w = w.strip('()[]{}،.:؛«»"/')
        for cand in (w, w[1:] if w[:1] in 'وف' else w, 'ا' + w[1:] if w[:1] == 'ل' else w):
            if cand in LETTER_NAMES:
                out.append(LETTER_NAMES[cand])
                break
    return out


def same_letter(a, b):
    a, b = a.translate(HAMZA), b.translate(HAMZA)
    return a == b or (a in WEAK and b in WEAK)


def sort_rank(word):
    return tuple(RANK.get(c, 0) for c in root_key(word))


def spelled(root, text):
    """The strong letters of the root occur, in order, in one word at the start of the article."""
    strong = [c for c in root_key(root) if c not in WEAK]
    strong = [c for i, c in enumerate(strong) if i == 0 or c != strong[i - 1]]
    for w in text.split()[:60]:
        it = iter(letters(w).translate(HAMZA))
        if all(c in it for c in strong):
            return True
    return False
