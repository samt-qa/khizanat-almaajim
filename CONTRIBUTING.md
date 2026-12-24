<div dir="rtl">

# المساهمة

## الإبلاغ عن خطأ

افتح بلاغًا من [قالب «خطأ في مدخل»](https://github.com/samt-qa/khizanat-almaajim/issues/new/choose)، واذكر:

1. **معرّف المدخل**، مثل `lisan-2976`.
2. **الخطأ**: جذر غير صحيح، أو مادتان ملتحمتان، أو مادة مقسومة، أو خطأ في النص.
3. **الدليل**، إن كان الخطأ في النص: الطبعة والمجلد والصفحة.

## تقديم نسخة أفضل من معجم

نسخة EPUB جيدة تحسّن معجمًا كاملًا دفعة واحدة. الخطوات والكتب المطلوبة في [docs/EPUB.md](docs/EPUB.md). لا ترفع ملف EPUB نفسه إلى المستودع.

## تعديل الأدوات

- لا تعدّل ملفات `data` يدويًا، فالبناء يكتبها من جديد. عدّل القاعدة في `tools/parsers.py` أو سطر المعجم في `tools/catalog.py`.
- لا تعدّل `tools/ids` يدويًا. هو سجل معرّفات الإصدار السابق، ولا يُحدَّث إلا عند الإصدار.
- أعد البناء، ثم شغّل `python tools/validate.py` و`python -m unittest discover tests`.
- اذكر في الطلب عدد المداخل قبل التعديل وبعده في كل معجم تغيّر.

## English

Report errors with the entry id (for example `lisan-2976`), what is wrong, and a printed edition as evidence if the text itself is at fault. Never edit `data/` by hand: change the rule in `tools/`, rebuild, run `python tools/validate.py` and the tests, and state the entry counts before and after.

</div>
