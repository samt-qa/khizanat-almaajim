<div dir="rtl">

# أمثلة

القراءة من قاعدة SQLite بأربع لغات. الشرح في [دليل المطورين](../docs/DEVELOPERS.md).

| المجلد | الملف الذي تنسخه | جُرّب على |
|---|---|---|
| [`kotlin`](kotlin) | `Khizana.kt` | Kotlin 2.5.0 وJava 21 |
| [`dart`](dart) | `khizana.dart` | Dart 3.14.5 |
| [`javascript`](javascript) | `khizana.mjs`، ومعه `web.mjs` لقراءة JSON من الويب | Node 22.24 |
| [`python`](python) | `khizana.py` | Python 3.13 |

الدوال واحدة في اللغات كلها:

| الدالة | عملها |
|---|---|
| `plain` | الكلمة بالصورة التي في فهرس البحث |
| `fts` | كلام المستخدم عبارةً آمنة لـFTS5 |
| `keys` | الصور التي قد يكون عليها جذر الكلمة |
| `roots` | الجذور الموجودة منها |
| `article` | مادة الجذر في كل المعاجم |
| `search` و`snippet` | البحث في النصوص، ومقتطف من النتيجة |
| `entry` | مدخل بمعرّفه |
| `neighbours` | السابق والتالي في المعجم |
| `books` | المعاجم |

## التشغيل

برنامج الفحص في كل مجلد يمر على كلمات `words.txt` ويطبع ما يجده. ضع `khizana-lite.db` في مجلد `examples`، ثم:

</div>

```bash
python3 python/check.py khizana-lite.db > python.txt
node javascript/check.mjs khizana-lite.db > javascript.txt
(cd dart && dart pub get && dart run bin/check.dart ../khizana-lite.db) > dart.txt
(cd kotlin && gradle -q run --args="../khizana-lite.db ../words.txt") > kotlin.txt
```

<div dir="rtl">

الملفات الأربعة يجب أن تتطابق. ولمقارنة ملفات JSON من الويب بالقاعدة:

</div>

```bash
node javascript/check-web.mjs khizana-lite.db
```
