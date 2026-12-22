<div dir="rtl">

# إعادة البناء

تحتاج Python 3.10 أو أحدث. مكتبة `pyarrow` لازمة للتنزيل وحده.

</div>

```bash
pip install pyarrow
python tools/fetch_shamela.py          # ينزّل نحو 1.2 غيغابايت إلى .cache/
python tools/fetch_turath.py           # الكتب المأخوذة من تراث، وما نقص من صفحات التوقيف
python tools/build.py                  # كل المعاجم، أو: build.py lisan taj
python tools/build_site.py             # فهرس صفحة البحث، بعد كل بناء
python tools/validate.py               # فحص البنية والفهارس
python -m unittest discover tests      # اختبارات الأدوات
```

<div dir="rtl">

## الأدوات

| الملف | عمله |
|---|---|
| `tools/catalog.py` | قائمة المعاجم، وطريقة قراءة كل واحد |
| `tools/parsers.py` | تقسيم النص إلى مداخل، دالة لكل نوع من الترتيب |
| `tools/parser_*.py` | قواعد خاصة بكتاب واحد |
| `tools/roots.py` و`tools/arabic.py` | توحيد الجذور واستنتاجها، ومعالجة الحروف |
| `tools/heads_fix.json` | تصحيحات يدوية لعناوين المواد في الأمهات، وشرحها أسفل |
| `tools/root_fix.json` | جذور كلمات تخطئ فيها `roots.py` |
| `tools/lisan_missing.json` | عشرة مواضع سقطت من نص اللسان، وموضع كل منها |
| `tools/build.py` | يكتب `data` ويحدّث الجداول في README و`docs/SOURCES.md` |
| `tools/validate.py` | الفحص |
| `tools/build_site.py` | فهرس صفحة البحث (`index.html` و`site`): موضع كل جذر داخل الملفات، والكلمات وجذورها |
| `tools/fetch_shamela.py` | تنزيل النصوص من المصدر |
| `tools/fetch_turath.py` | تنزيل الكتب المأخوذة من تراث |
| `tools/import_epub.py` | قراءة معجم من EPUB، وشرحه في [EPUB.md](EPUB.md) |
| `tools/build_sqlite.py` | قاعدة SQLite |
| `tools/build_quran_roots.py` | فهرس جذور القرآن |

## البناء الكامل مرتين

بعض المعاجم تستعين بجذور البناء السابق (`data/roots.json`). بعد أي تعديل يمس الجذور شغّل `build.py` حتى لا يتغير الناتج، ثم `build_site.py` لأن فهرس البحث يحفظ مواضع المداخل داخل الملفات.

## تصحيح العناوين

في `tools/heads_fix.json` لكل كتاب ثلاثة جداول. كل صف ثلاث خانات، والحروف فيها بلا تشكيل:

- `fix`: العنوان كما قُرئ، وأول نص مادته، والصواب. الصواب جذر أو أكثر، أو `null` لضم المادة إلى ما قبلها، أو `""` إذا كانت مقدمة باب، أو `"-"` لحذف كلام الناشر.
- `add`: علامة المادة المدفونة، وأول نصها، وجذرها. إذا بدأت العلامة بـ`~` فهي حروف الجذر، وقد تكون في المصدر مفرقة أو مشكولة أو بين قوسين. والعلامة الفارغة لمادة لا عنوان لها.
- `also`: العنوان، وأول النص، وجذور أخرى تشرحها المادة نفسها.

الصف الذي لا يجد موضعه يُطبع عند البناء: `heads_fix: nothing done for`.

## فهرس جذور القرآن

</div>

```bash
python tools/build_quran_roots.py      # يكتب quran/roots.json
```

<div dir="rtl">

يعطي كل جذر قرآني، ومواضعه (سورة:آية:كلمة)، وعدد المعاجم التي فيها هذا الجذر. الملف يُبنى على جهازك ولا يُرفع مع المستودع، لأن مصدره [Quranic Arabic Corpus](https://corpus.quran.com) له رخصة مستقلة. من يستعمله في تطبيق يذكر المصدر ويضع رابطه.

</div>
