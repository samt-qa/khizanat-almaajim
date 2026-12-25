<div dir="rtl">

# الإصدارات

هذه الوثيقة تحدد ما يضمنه كل إصدار، وما فيه من ملفات، وكيف يُصنع.

## ما نضمنه

**معرّف المدخل ثابت.** ‏`lisan-2976` يشير إلى المادة نفسها في كل الإصدارات من 1.0 فصاعدًا، ولو أضيفت قبلها مواد أو تغيّر جذرها. احفظه في تطبيقك مطمئنًا.

- المدخل الجديد يأخذ رقمًا لم يُستعمل من قبل، ولو جاء في وسط الكتاب.
- المدخل الذي ضُم إلى غيره لا يُعاد استعمال رقمه. يُسجل في `data/moved.json` مع المدخل الذي صار فيه نصه.
- **الرقم ليس الموضع.** في الإصدار 1.0 يتطابقان، ثم يفترقان مع أول مادة تضاف. الأعداد في `roots.json` و`first` و`last` مواضع لا معرّفات.

## أرقام الإصدارات

الرقم في ملف `VERSION`، ويظهر في `data/index.json` وفي قاعدة SQLite.

| يتغير | متى |
|---|---|
| الأول (2.0.0) | إذا تغيرت بنية الحقول أو معناها بما يعطل تطبيقًا قائمًا |
| الثاني (1.1.0) | معجم جديد، أو حقل جديد، أو مواد أضيفت أو قُسمت |
| الثالث (1.0.1) | تصحيح جذور أو رؤوس أو نصوص |

## ملفات الإصدار

| الملف | ما فيه |
|---|---|
| `khizana.db.zip` | كل المعاجم في قاعدة SQLite واحدة |
| `khizana-lite.db.zip` | معاجم مختارة صغيرة الحجم، لتطبيق جوال |
| `khizana-json.zip` | مجلد `data` كاملًا |
| `<id>.zip` | معجم واحد: ملفات JSON وبياناته |
| `SHA256SUMS.txt` | بصمات الملفات للتحقق من سلامة التنزيل |

المعاجم في النسخة الصغيرة: `mukhtar` و`misbah` و`maqayis` و`mufradat` و`nihaya` و`tarifat`.

## بنية قاعدة SQLite

</div>

```sql
CREATE TABLE info(key TEXT PRIMARY KEY, value TEXT);              -- version, date, entries
CREATE TABLE books(id TEXT PRIMARY KEY, title TEXT, author TEXT, death_ah INT, grp TEXT, entries INT, edition TEXT, publisher TEXT);
CREATE TABLE entries(n INTEGER PRIMARY KEY, id TEXT UNIQUE, book TEXT, pos INT, root TEXT, root_alt TEXT, root_also TEXT,
                     root_inferred INT, head TEXT, text TEXT, vol INT, page INT, chapter TEXT, section INT);
CREATE TABLE roots(root TEXT, n INT, PRIMARY KEY(root, n)) WITHOUT ROWID;   -- root, root_alt and every root_also
CREATE TABLE moved(old TEXT PRIMARY KEY, new TEXT);
CREATE VIRTUAL TABLE search USING fts5(head, text, content='entries', content_rowid='n',                     -- rowid = entries.n
                                       tokenize="unicode61 remove_diacritics 0 categories 'L* N* Co Mn'");
```

<div dir="rtl">

`n` رقم داخلي يخص ملف القاعدة وحده وقد يتغير بين إصدارين. احفظ `id` لا `n`.

الفهرس `search` مبني من النص بلا تشكيل، والنص المعروض من `entries` بتشكيله. فالبحث لا يتأثر بالحركات، و`snippet()` و`highlight()` تعيدان النص مشكولًا.

## كيف تثبت المعرّفات

في `tools/ids/<id>.txt` سجل بمداخل آخر إصدار: رقم كل مدخل وصفحته وبصمة رأسه وأول نصه. عند البناء يقابل `tools/ids.py` المداخل الجديدة بالسجل:

1. ما طابقت بصمتاه أخذ رقمه القديم.
2. ما بقي بين مدخلين معروفين يُقابل بأول نصه، ثم برأسه وصفحته.
3. ما لا مقابل له يأخذ رقمًا جديدًا بعد آخر رقم مستعمل.

السجل لا يتغير إلا عند الإصدار، فالبناء من المصدر نفسه يعطي الأرقام نفسها دائمًا.

## خطوات الإصدار

</div>

```bash
python tools/build.py && python tools/build_site.py
python tools/validate.py && python -m unittest discover tests
python tools/ids.py freeze             # يحدّث السجل، ويسجل ما ضُم من المداخل
python tools/build.py                  # يجب أن يعطي البيانات نفسها
# حدّث VERSION وCHANGELOG.md، ثم:
git tag v1.2.0 && git push origin v1.2.0
```

<div dir="rtl">

قبل `freeze` راجع `data/moved.json`: الأداة تختار لكل مدخل ضُم المادةَ التي فيها نصه، وقد تختار المجاورة إذا كان نصه قصيرًا أو موزعًا. صحح الصف في الملف نفسه، ثم شغّل `freeze` فيثبت التصحيح في السجل.

وسم الإصدار يشغّل `.github/workflows/release.yml`، فيفحص البيانات ويبني ملفات الإصدار بـ`tools/build_release.py` وينشرها في صفحة الإصدارات.

ويمكن وضع الوسم من موقع GitHub بلا أوامر: افتح [صفحة إصدار جديد](https://github.com/samt-qa/khizanat-almaajim/releases/new)، واكتب الوسم `v` ثم رقم `VERSION`، مثل `v1.2.0`، ثم اضغط Publish release. بعد دقائق يضيف GitHub الملفات والوصف إلى الإصدار نفسه.

</div>
