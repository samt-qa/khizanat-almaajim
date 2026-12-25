<div dir="rtl">

# دليل المطورين

كيف تقرأ المعاجم من تطبيقك: أي ملف تختار، وما الاستعلامات، وكيف تهيئ ما يكتبه المستخدم. الشيفرة كاملة في [`examples`](../examples) بأربع لغات: Kotlin وDart وJavaScript وPython، بأسماء دوال واحدة ونتائج واحدة.

شرح الحقول في [DATA.md](DATA.md)، وبنية القاعدة وما يضمنه كل إصدار في [RELEASES.md](RELEASES.md).

## أي ملف تختار

| الحاجة | الملف | التنزيل | بعد الفك |
|---|---|---:|---:|
| كل المعاجم مع البحث النصي، لخادم أو برنامج سطح مكتب | `khizana.db.zip` | 162 م.ب | 490 م.ب |
| تطبيق جوال بلا إنترنت: ستة معاجم مع البحث النصي | `khizana-lite.db.zip` | 11 م.ب | 36 م.ب |
| معجم واحد بصيغة JSON | `<id>.zip` | حتى 16 م.ب | حتى 58 م.ب |
| كل المعاجم بصيغة JSON | `khizana-json.zip` | 88 م.ب | 343 م.ب |
| موقع يعرض مواد من معجم أو معاجم قليلة، بلا تنزيل مسبق | ملفات JSON من الويب | انظر أدناه | |

الأحجام تقريبية. عنوان ملفات الإصدار:

</div>

```
https://github.com/samt-qa/khizanat-almaajim/releases/latest/download/khizana-lite.db.zip
```

<div dir="rtl">

وعنوان ملفات JSON من الويب، وهي تُقرأ من أي موقع لأن الخادم يرسل `access-control-allow-origin: *`:

</div>

```
https://samt-qa.github.io/khizanat-almaajim/data/index.json
https://samt-qa.github.io/khizanat-almaajim/data/roots.json
https://samt-qa.github.io/khizanat-almaajim/data/mufradat/01.json
```

<div dir="rtl">

القراءة من الويب تنزّل ملفات كاملة: فهرس الجذور 0.8 م.ب مضغوطًا، وكل جزء من معجم نحو 1 م.ب. مادة «صبر» من معجم واحد كلّفت 1.7 م.ب في أول طلب، ومن المعاجم كلها 40 م.ب. فإن أردت المعاجم كلها أو البحث في النصوص فاستعمل SQLite.

## الاستعلامات

كل استعلام هنا جُرّب على القاعدة الكاملة، ويصل إلى المداخل بفهرس لا بمسح الجدول. علامة `?` موضع قيمة يمررها تطبيقك، ولا تلصق كلام المستخدم في نص الاستعلام.

**مادة الجذر في كل المعاجم**، من الأقدم وفاة إلى الأحدث:

</div>

```sql
SELECT e.*, b.title, b.author, b.death_ah
FROM entries e JOIN books b ON b.id = e.book
WHERE e.n IN (SELECT n FROM roots WHERE root = ?)
ORDER BY b.death_ah, e.n;
```

<div dir="rtl">

ابحث بالجذر في جدول `roots` لا في العمود `entries.root`. العمود بلا فهرس، ولا يحمل إلا الجذر الأول، أما `roots` ففيه `root_alt` و`root_also` أيضًا.

**البحث في النصوص.** القيمتان: عبارة البحث، وعدد النتائج. يتقدم ما وقعت الكلمة في رأسه:

</div>

```sql
SELECT e.*, b.title, b.author, b.death_ah
FROM entries e JOIN books b ON b.id = e.book
JOIN (SELECT rowid AS n, bm25(search, 10, 1) AS score FROM search
      WHERE search MATCH ? ORDER BY score, rowid LIMIT ?) s ON s.n = e.n
ORDER BY s.score, e.n;
```

<div dir="rtl">

للمقتطف طريقان، وكلاهما يُبقي التشكيل: دالة FTS5 في الاستعلام نفسه، مثل `snippet(search, 1, '[', ']', '…', 12)`، أو الدالة `snippet` في الأمثلة، تقطعه من `text` داخل التطبيق فلا تحتاج إلى استعلام آخر.

**المدخل السابق والتالي في المعجم نفسه.** القيم: `book` ثم `pos` مرتين:

</div>

```sql
SELECT e.*, b.title, b.author, b.death_ah
FROM entries e JOIN books b ON b.id = e.book
WHERE e.book = ? AND e.pos IN (? - 1, ? + 1) ORDER BY e.pos;
```

<div dir="rtl">

**مدخل بمعرّف محفوظ**، ولو ضُم إلى غيره في إصدار لاحق. القيمة هي المعرّف مرتين. إن لم يرجع صف فالمعرّف غير موجود في هذه القاعدة:

</div>

```sql
SELECT e.*, b.title, b.author, b.death_ah
FROM entries e JOIN books b ON b.id = e.book
WHERE e.id = coalesce((SELECT new FROM moved WHERE old = ?), ?);
```

<div dir="rtl">

**قائمة المعاجم بحسب النوع:**

</div>

```sql
SELECT * FROM books ORDER BY grp, death_ah, id;
```

<div dir="rtl">

## تهيئة ما يكتبه المستخدم

### للبحث في النصوص

فهرس البحث مكتوب بصورة واحدة، فحوّل كلام المستخدم إليها قبل البحث. هذه قواعد الدالة `plain`:

| القاعدة | مثال |
|---|---|
| حذف التشكيل والتطويل وعلامات المصحف | الصَّبْرُ ← الصبر |
| أ إ آ ٱ ← ا | إسلام ← اسلام |
| ى ← ي | رمى ← رمي |
| ة ← ه | رحمة ← رحمه |
| ؤ ← و، وئ ← ي | سُئل ← سيل |

الهمزة المفردة «ء» تبقى كما هي.

ثم اجعل كل كلمة بين علامتي تنصيص، وإلا فهم FTS5 علامات مثل `"` و`-` و`*` على أنها أوامر، وتوقف الاستعلام بخطأ. الدالة `fts` تستخرج الحروف والأرقام وحدها ثم تضع العلامات:

| ما كتبه المستخدم | عبارة البحث |
|---|---|
| `الصَّبْرُ` | `"الصبر"` |
| `"الصبر" -الجميل* (في)` | `"الصبر" "الجميل" "في"` |

- الكلمات كلها مطلوبة في المدخل، بأي ترتيب. للعبارة المتصلة ضع كلماتها بين علامتين معًا: `"عند الصدمه الاولي"`.
- إن لم يبق من كلام المستخدم شيء فلا تستعلم: العبارة الفارغة خطأ في FTS5.
- البحث بأول الكلمة: `"صبر"*`، والنجمة خارج العلامتين. استعملها من ثلاثة أحرف فصاعدًا، فالبحث عن `"ال"*` يستغرق نحو ثانيتين في القاعدة الكاملة على حاسوب.
- الفهرس لا يعرف الاشتقاق ولا أداة التعريف: «صبر» لا تجد «الصبر» ولا «صابر». لهذا ابحث بالجذر أولًا، ثم في النصوص.

### للبحث بالجذر

الجذور مكتوبة بطريقة واحدة، شرحها في [DATA.md](DATA.md). الدالة `keys` تعيد الصور التي قد يكون عليها جذر كلمة واحدة:

1. احذف التشكيل، وجرّب الكلمة كما هي ثم بلا «ال».
2. كل همزة «أ»، والألف في أول الكلمة «أ»: سُئل ← سأل، آمن ← أمن.
3. الحرفان يُضعّف ثانيهما: شد ← شدد.
4. الألف في آخر الثلاثي أو وسطه تحتمل الواو والياء والهمزة: دعا ← دعو أو دعي أو دعأ، وقال ← قول أو قيل أو قأل.

ثم اسأل القاعدة أيها موجود، والقيمة مصفوفة JSON مثل `["دعو","دعي"]`:

</div>

```sql
SELECT root FROM roots WHERE root IN (SELECT value FROM json_each(?))
GROUP BY root ORDER BY count(*) DESC, root;
```

<div dir="rtl">

إن رجع أكثر من جذر، فاعرض مادة الأول واجعل الباقي خيارات: «باع» تحتمل «بيع» و«بوع».

هذه القواعد تكفي من يكتب الجذر أو الفعل الثلاثي. لا تستخرج جذر «استغفار»، ولا ترد «أب» و«يد» إلى «أبو» و«يدي».

## Kotlin وأندرويد

**لا تعتمد على SQLite المدمجة في أندرويد.** جدول البحث من نوع FTS5، ونظام أندرويد يبني مكتبته بـFTS3 وFTS4 دون FTS5. راجعنا [ملف البناء](https://github.com/LineageOS/android_external_sqlite/blob/lineage-23.2/dist/Android.bp) في إصدارات من أندرويد 8.1 إلى 16. فإذا بحثت بـ`SQLiteDatabase` أو `AndroidSQLiteDriver` فالنتيجة خطأ: `no such module: fts5`.

استعمل `BundledSQLiteDriver` من مكتبات أندرويد نفسها. تأتي بنسختها من SQLite [وفيها FTS5](https://github.com/androidx/androidx/blob/androidx-main/sqlite/sqlite-bundled/build.gradle)، وتعمل من أندرويد 6 (API 23):

</div>

```kotlin
// build.gradle.kts
dependencies {
    implementation("androidx.sqlite:sqlite-bundled:2.7.1")
}
```

<div dir="rtl">

انسخ [`Khizana.kt`](../examples/kotlin/src/main/kotlin/Khizana.kt) إلى مشروعك كما هو، وأضف هذا الوصل بينه وبين المكتبة. **لم يُشغَّل هذا الجزء على جهاز**، أما `Khizana.kt` فمجرّب على JVM:

</div>

```kotlin
import android.content.Context
import androidx.sqlite.SQLITE_DATA_INTEGER
import androidx.sqlite.SQLITE_DATA_NULL
import androidx.sqlite.driver.bundled.BundledSQLiteDriver
import androidx.sqlite.driver.bundled.SQLITE_OPEN_READONLY
import java.io.File
import khizana.Db

class AndroidDb(path: String) : Db {
    private val connection = BundledSQLiteDriver().open(path, SQLITE_OPEN_READONLY)

    @Synchronized
    override fun rows(sql: String, vararg args: Any): List<Map<String, Any?>> = connection.prepare(sql).use { s ->
        args.forEachIndexed { i, x -> if (x is Long) s.bindLong(i + 1, x) else s.bindText(i + 1, x as String) }
        buildList {
            while (s.step()) add((0 until s.getColumnCount()).associate {
                s.getColumnName(it) to when (s.getColumnType(it)) {
                    SQLITE_DATA_NULL -> null
                    SQLITE_DATA_INTEGER -> s.getLong(it)
                    else -> s.getText(it)
                }
            })
        }
    }
}

/** Copies the database out of the assets once. A new release gets a new file name. */
fun openKhizana(context: Context): Db {
    val file = File(context.noBackupFilesDir, "khizana-1.1.0.db")
    if (!file.exists()) {
        val part = File(file.path + ".part")
        context.assets.open("khizana-lite.db").use { from -> part.outputStream().use { from.copyTo(it) } }
        check(part.renameTo(file))
    }
    return AndroidDb(file.path)
}
```

<div dir="rtl">

افتح القاعدة واستعلم خارج الخيط الرئيس، مثل `withContext(Dispatchers.IO)`. والاستعمال:

</div>

```kotlin
val root = roots(db, "الصَّبْرُ").first()                      // صبر
for (e in article(db, root)) println("${e.title}: ${e.text.take(40)}")
for (e in search(db, "عند الصدمة")) println(snippet(e.text, "عند الصدمة"))
val saved = entry(db, "mukhtar-1673")
```

<div dir="rtl">

على الخادم وسطح المكتب استعمل `org.xerial:sqlite-jdbc:3.55.0.0`، والوصل بها في [`Check.kt`](../examples/kotlin/src/main/kotlin/Check.kt).

## Flutter وDart

استعمل الحزمة `sqlite3`. تأتي بنسختها من SQLite [وفيها FTS5](https://github.com/simolus3/sqlite3.dart/blob/main/sqlite3/doc/hook.md) لكل الأنظمة، وتحتاج Dart 3.10 فما بعدها:

</div>

```yaml
dependencies:
  sqlite3: ^3.9.4
```

<div dir="rtl">

- لا حاجة إلى `sqlite3_flutter_libs`، فقد انتهى دعمها.
- الحزمة `sqflite` تستعمل SQLite النظام، فلا يعمل بها البحث على أندرويد. مع هذه القاعدة استعمل `sqlite3`.

انسخ [`khizana.dart`](../examples/dart/lib/khizana.dart) إلى مشروعك:

</div>

```dart
final db = connect(path);
final root = roots(db, 'الصَّبْرُ').first; // صبر
for (final e in article(db, root)) {
  print('${e['title']}: ${e['text']}');
}
for (final e in search(db, 'عند الصدمة')) {
  print(snippet(e['text'], 'عند الصدمة'));
}
final saved = entry(db, 'mukhtar-1673');
```

<div dir="rtl">

في Flutter انسخ القاعدة من موارد التطبيق مرة واحدة، بالحزمة `path_provider`. **لم يُشغَّل هذا الجزء**:

</div>

```dart
Future<Database> openKhizana() async {
  final dir = await getApplicationSupportDirectory();
  final file = File('${dir.path}/khizana-1.1.0.db'); // a new release gets a new file name
  if (!file.existsSync()) {
    final data = await rootBundle.load('assets/khizana-lite.db');
    final part = File('${file.path}.part');
    await part.writeAsBytes(data.buffer.asUint8List(data.offsetInBytes, data.lengthInBytes), flush: true);
    await part.rename(file.path);
  }
  return connect(file.path);
}
```

<div dir="rtl">

الاستعلام متزامن. البحث في القاعدة الصغيرة سريع، وفي الكاملة شغّله داخل `Isolate.run` وافتح القاعدة داخله.

## JavaScript

**في المتصفح** اقرأ ملفات JSON بالوحدة [`web.mjs`](../examples/javascript/web.mjs)، وهي تحتاج معها `khizana.mjs`. فيها الجذر والمدخل بمعرّفه، وليس فيها بحث في النصوص:

</div>

```js
import { roots, article, entry } from './web.mjs';

const [root] = await roots('الصَّبْرُ');                                 // صبر
for (const e of await article(root, ['mufradat', 'mukhtar'])) console.log(e.title, e.text);
const saved = await entry('mukhtar-1673');
```

<div dir="rtl">

الأعداد في `roots.json` مواضع في المعجم لا معرّفات. أما المعرّف فتعرف `web.mjs` ملفه من الحقل `ids` في `index.json`.

في موقع منشور انسخ الملفات التي تحتاجها إلى خادمك، وغيّر `BASE`.

**في Node** تكفي الوحدة المدمجة `node:sqlite` من الإصدار 22.13، وفيها FTS5:

</div>

```js
import { DatabaseSync } from 'node:sqlite';
import { roots, article, search, snippet, entry } from './khizana.mjs';

const db = new DatabaseSync('khizana-lite.db', { readOnly: true });
const [root] = roots(db, 'الصَّبْرُ');                                   // صبر
for (const e of article(db, root)) console.log(e.title, e.text);
for (const e of search(db, 'عند الصدمة')) console.log(snippet(e.text, 'عند الصدمة'));
const saved = entry(db, 'mukhtar-1673');
```

<div dir="rtl">

تعرض Node 22 تنبيهًا بأن الوحدة تجريبية. إن أردت غيرها فالحزمة `better-sqlite3` تعمل بالشيفرة نفسها.

## عرض النص

- **الاتجاه:** اجعل العنصر من اليمين إلى اليسار بنفسه، ولا تترك ذلك للغة الجهاز: `dir="rtl" lang="ar"` في HTML، و`TextDirection.Rtl` في Compose، و`TextDirection.rtl` في Flutter.
- **التشكيل:** اعرض `text` كما هو. الدالة `plain` للبحث وحده.
- **الأسطر:** في بعض المعاجم أسطر جديدة داخل `text`، منها الأبيات. أبقها بـ`white-space: pre-line` في HTML، وهي باقية في Compose وFlutter دون عمل.
- **الشعر:** بين الشطرين ` … ` في أكثر المعاجم، و` * ` في الصحاح والتكملة. ترد العلامتان لغير ذلك أيضًا، فلا تقسم عليهما آليًا.
- **الرأس:** اعرض `head` إذا لم يبدأ به النص. في القاعدة الكاملة 65 مدخلًا لها رأس بلا نص.
- **الطول:** أكثر المواد قصير، وأطولها فوق 200 ألف حرف. اعرض أول المادة وزرًا لباقيها.
- **الأبواب:** المدخل الذي فيه `section = 1` باب أو مقدمة، لا مادة.
- **العزو:** اذكر المعجم والمجلد والصفحة مع كل نص، والطبعة في `books.edition` و`books.publisher`. الصفحة قد تكون `NULL` في مداخل قليلة. مثاله: المفردات في غريب القرآن، 1/474.
- **الجذر المستنتج:** إذا كان `root_inferred = 1` فالجذر حسبته أداة ولم يذكره المؤلف، وقد يكون خطأ. نبّه القارئ، مثل «الجذر مستنتج آليًا».

</div>

```html
<p dir="rtl" lang="ar" style="white-space: pre-line; line-height: 1.9">…</p>
```

<div dir="rtl">

## التحديث إلى إصدار جديد

1. احفظ في بيانات المستخدم `id` وحده، مثل `mukhtar-1673`. لا تحفظ `n` ولا `pos`، فقد يتغيران.
2. نزّل الملف و`SHA256SUMS.txt` من الإصدار نفسه، وتحقق قبل الفك:

</div>

```bash
base=https://github.com/samt-qa/khizanat-almaajim/releases/download/v1.1.0
curl -fLO $base/khizana-lite.db.zip -fLO $base/SHA256SUMS.txt
sha256sum --check --ignore-missing SHA256SUMS.txt && unzip khizana-lite.db.zip khizana-lite.db
```

<div dir="rtl">

3. ضع القاعدة الجديدة في ملف باسم جديد، ثم احذف القديم. لا تكتب فوق قاعدة مفتوحة.
4. المعرّفات المحفوظة تبقى صالحة. ما ضُم إلى غيره يجده الاستعلام عن طريق `moved`، فلا تحتاج إلى تعديل بيانات المستخدم.
5. إذا تغير الرقم الأول من الإصدار فراجع [RELEASES.md](RELEASES.md) قبل التحديث، فقد تغيرت البنية. الإصدار في القاعدة نفسها:

</div>

```sql
SELECT value FROM info WHERE key = 'version';
```

<div dir="rtl">

ثبّت رقم الإصدار في تطبيقك كما في المثال، ولا تنزّل `latest` آليًا.

</div>
