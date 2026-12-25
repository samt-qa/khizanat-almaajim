<div align="center" dir="rtl">

<img src="assets/banner.png" width="100%" alt="خزانة المعاجم: معاجم العربية التراثية في بنية واحدة، يجمعها الجذر">

<h3>معاجم العربية التراثية بصيغة JSON موحّدة، جاهزة للتطبيقات والمواقع</h3>

<!-- badges -->
![Dictionaries](https://img.shields.io/badge/dictionaries-53-8A1538)
![Entries](https://img.shields.io/badge/entries-255%2C858-8A1538)
![Roots](https://img.shields.io/badge/roots-15%2C403-8A1538)
[![Code: MIT](https://img.shields.io/badge/code-MIT-5C0E26)](LICENSE)
[![Data: CC BY 4.0](https://img.shields.io/badge/data-CC%20BY%204.0-5C0E26)](LICENSE-DATA.md)
<!-- /badges -->

[المعاجم](#المعاجم) · [البدء السريع](#البدء-السريع) · [التنزيل](#التنزيل) · [دليل المطورين](docs/DEVELOPERS.md) · [نبذة عن الكتب](docs/BOOKS.md) · [بنية البيانات](docs/DATA.md) · [الجودة](docs/QUALITY.md) · [المصادر](docs/SOURCES.md) · [المساهمة](CONTRIBUTING.md) · [English](#english)

</div>

<div dir="rtl">

## الفكرة

لكل معجم ترتيبه: هذا على أوائل الأصول، وذاك على أواخرها، وآخر على مخارج الحروف. هنا يجتمع الكل في بنية واحدة، وتصل إلى المادة بجذرها أينما كانت.

<!-- summary -->
**53 معجمًا، و255,858 مدخلًا، و15,403 جذرًا.**
<!-- /summary -->

مثال ذلك جذر **صبر**:

<!-- sample -->
| المعجم | أول المادة | الموضع |
|---|---|---|
| معجم مقاييس اللغة | الصاد والباء والراء أصول ثلاثة: الأول الحبْس، والثانى أعالى الشئ، والثالث … | 3/329 |
| الصحاح تاج اللغة وصحاح العربية | الصَبْرُ: حَبس النفس عن الجزع. وقد صَبَر فلانٌ عند المصيبة يَصْبِرُ … | 2/706 |
| المفردات في غريب القرآن | الصَّبْرُ: الإمساك في ضيق، يقال: صَبَرْتُ الدّابّة: حبستها بلا علف، وصَبَرْتُ … | 1/474 |
| المصباح المنير في غريب الشرح الكبير | صَبَرْتُ صَبْرًا مِنْ بَابِ ضَرَبَ حَبَسْتُ النَّفْسَ عَنْ الْجَزَعِ وَاصْطَبَرْتُ مِثْلُهُ … | 1/331 |
| تاج العروس من جواهر القاموس | صَبَرَهُ عنْهُ يَصْبِرُهُ صبْراً: حَبَسَهُ، قَالَ الحُطَيْئَةُ: قلْتُ لَهَا أَصْبِرُهَا جاهِداً … | 12/271 |
<!-- /sample -->

- **مفتاح واحد:** الجذر مكتوب بطريقة واحدة في كل المعاجم، فلا فرق بين «دعا» و«دعو» ولا بين «شد» و«شدد».
- **موثّق:** مع المدخل رقم المجلد والصفحة في الطبعة المذكورة.
- **بلا إنترنت إن شئت:** قاعدة SQLite جاهزة للتنزيل، فيها بحث نصي يتجاهل التشكيل والهمزات.
- **معرّفات ثابتة:** رقم المدخل لا يتغير من إصدار إلى إصدار.
- **قابل لإعادة البناء:** كل ما في `data` تُنتجه الأدوات في `tools`، ويمكن استبدال نص أي معجم بنسخة EPUB أفضل.

## صفحة البحث

**[samt-qa.github.io/khizanat-almaajim](https://samt-qa.github.io/khizanat-almaajim/)**: اكتب كلمة أو جذرًا فترى شرحه في كل المعاجم، من الأقدم إلى الأحدث، مع المجلد والصفحة. تعمل الصفحة بلا خادم، وتقرأ من `data` المدخل المطلوب وحده.

## المعاجم

من مؤلف كل كتاب، وما الذي يميزه، وكيف رُتب؟ الجواب في [نبذة عن كتب الخزانة](docs/BOOKS.md).

<!-- dictionaries -->
### معاجم اللغة

| المعجم | المؤلف | الوفاة (هـ) | المداخل | التشكيل | المعرّف |
|---|---|---|---:|---|---|
| [كتاب العين](data/ayn) | الخليل بن أحمد الفراهيدي | 170 | 5,862 | قليل | `ayn` |
| [الجيم](data/jim) | أبو عمرو الشيباني | 206 | 9,800 | قليل | `jim` |
| [جمهرة اللغة](data/jamhara) | ابن دريد الأزدي | 321 | 5,160 | قليل | `jamhara` |
| [معجم ديوان الأدب](data/diwan) | أبو إبراهيم الفارابي | 350 | 24,050 | كثير | `diwan` |
| [البارع في اللغة](data/bari) | أبو علي القالي | 356 | 746 | بلا | `bari` |
| [تهذيب اللغة](data/tahdhib) | أبو منصور الأزهري | 370 | 7,322 | كثير | `tahdhib` |
| [المحيط في اللغة](data/muhit) | الصاحب بن عباد | 385 | 5,911 | كثير | `muhit` |
| [الصحاح تاج اللغة وصحاح العربية](data/sihah) | إسماعيل بن حماد الجوهري | 393 | 5,654 | قليل | `sihah` |
| [مجمل اللغة](data/mujmal) | أحمد بن فارس | 395 | 5,253 | بلا | `mujmal` |
| [معجم مقاييس اللغة](data/maqayis) | أحمد بن فارس | 395 | 4,792 | قليل | `maqayis` |
| [المحكم والمحيط الأعظم](data/muhkam) | ابن سيده | 458 | 6,630 | كثير | `muhkam` |
| [كتاب الأفعال](data/afal) | ابن القطاع الصقلي | 515 | 6,072 | قليل | `afal` |
| [أساس البلاغة](data/asas) | جار الله الزمخشري | 538 | 3,731 | بلا | `asas` |
| [شمس العلوم ودواء كلام العرب من الكلوم](data/shams) | نشوان الحميري | 573 | 30,302 | قليل | `shams` |
| [التكملة والذيل والصلة لكتاب تاج اللغة وصحاح العربية](data/takmila) | رضي الدين الصغاني | 650 | 8,829 | كثير | `takmila` |
| [العباب الزاخر واللباب الفاخر](data/ubab) | رضي الدين الصغاني | 650 | 1,580 | قليل | `ubab` |
| [مختار الصحاح](data/mukhtar) | زين الدين الرازي | 666 | 3,488 | كامل تقريبًا | `mukhtar` |
| [لسان العرب](data/lisan) | ابن منظور | 711 | 9,371 | كامل تقريبًا | `lisan` |
| [المصباح المنير في غريب الشرح الكبير](data/misbah) | أحمد بن محمد الفيومي | 770 | 2,977 | كامل تقريبًا | `misbah` |
| [القاموس المحيط](data/qamus) | مجد الدين الفيروزآبادي | 817 | 10,372 | كثير | `qamus` |
| [تاج العروس من جواهر القاموس](data/taj) | مرتضى الزبيدي | 1205 | 11,952 | كثير | `taj` |

### غريب القرآن

| المعجم | المؤلف | الوفاة (هـ) | المداخل | التشكيل | المعرّف |
|---|---|---|---:|---|---|
| [غريب القرآن](data/qutayba) | ابن قتيبة | 276 | 3,653 | قليل | `qutayba` |
| [غريب القرآن المسمى بنزهة القلوب](data/sijistani) | أبو بكر السجستاني | 330 | 2,184 | قليل | `sijistani` |
| [المفردات في غريب القرآن](data/mufradat) | الراغب الأصفهاني | 502 | 1,624 | قليل | `mufradat` |
| [تحفة الأريب بما في القرآن من الغريب](data/tuhfa) | أبو حيان الأندلسي | 745 | 1,137 | بلا | `tuhfa` |
| [عمدة الحفاظ في تفسير أشرف الألفاظ](data/umda) | السمين الحلبي | 756 | 1,709 | بلا | `umda` |
| [بصائر ذوي التمييز في لطائف الكتاب العزيز](data/basair) | مجد الدين الفيروزآبادي | 817 | 1,047 | قليل | `basair` |

### غريب الحديث

| المعجم | المؤلف | الوفاة (هـ) | المداخل | التشكيل | المعرّف |
|---|---|---|---:|---|---|
| [غريب الحديث لأبي عبيد](data/abuubayd) | أبو عبيد القاسم بن سلام | 224 | 1,626 | كثير | `abuubayd` |
| [غريب الحديث لابن قتيبة](data/hadithqutayba) | ابن قتيبة | 276 | 1,695 | قليل | `hadithqutayba` |
| [غريب الحديث للحربي](data/harbi) | إبراهيم الحربي | 285 | 384 | كامل تقريبًا | `harbi` |
| [غريب الحديث للخطابي](data/khattabi) | أبو سليمان الخطابي | 388 | 1,775 | قليل | `khattabi` |
| [مجمع الغرائب ومنبع الرغائب](data/majma) | عبد الغافر الفارسي | 529 | 3,132 | كامل تقريبًا | `majma` |
| [الفائق في غريب الحديث والأثر](data/faiq) | جار الله الزمخشري | 538 | 3,721 | قليل | `faiq` |
| [مشارق الأنوار على صحاح الآثار](data/mashariq) | القاضي عياض | 544 | 3,806 | قليل | `mashariq` |
| [غريب الحديث لابن الجوزي](data/ibnjawzi) | ابن الجوزي | 597 | 6,338 | قليل | `ibnjawzi` |
| [النهاية في غريب الحديث والأثر](data/nihaya) | مجد الدين ابن الأثير | 606 | 4,293 | كامل تقريبًا | `nihaya` |
| [مجمع بحار الأنوار في غرائب التنزيل ولطائف الأخبار](data/bihar) | محمد طاهر الفتني | 986 | 5,984 | بلا | `bihar` |

### غريب القرآن والحديث معًا

| المعجم | المؤلف | الوفاة (هـ) | المداخل | التشكيل | المعرّف |
|---|---|---|---:|---|---|
| [الغريبين في القرآن والحديث](data/gharibayn) | أبو عبيد الهروي | 401 | 2,964 | بلا | `gharibayn` |
| [المجموع المغيث في غريبي القرآن والحديث](data/mughith) | أبو موسى المديني | 581 | 2,555 | قليل | `mughith` |

### المصطلحات

| المعجم | المؤلف | الوفاة (هـ) | المداخل | التشكيل | المعرّف |
|---|---|---|---:|---|---|
| [طلبة الطلبة](data/talaba) | أبو حفص النسفي | 537 | 1,702 | كامل تقريبًا | `talaba` |
| [المغرب في ترتيب المعرب](data/mughrib) | ناصر الدين المطرزي | 610 | 2,352 | كامل تقريبًا | `mughrib` |
| [المطلع على ألفاظ المقنع](data/mutli) | شمس الدين البعلي | 709 | 2,574 | بلا | `mutli` |
| [التعريفات](data/tarifat) | الشريف الجرجاني | 816 | 2,083 | بلا | `tarifat` |
| [التوقيف على مهمات التعاريف](data/tawqif) | عبد الرؤوف المناوي | 1031 | 2,952 | بلا | `tawqif` |
| [الكليات](data/kulliyyat) | أبو البقاء الكفوي | 1094 | 2,084 | قليل | `kulliyyat` |
| [كشاف اصطلاحات الفنون والعلوم](data/kashshaf) | محمد علي التهانوي | 1158 | 3,216 | بلا | `kashshaf` |
| [دستور العلماء](data/dustur) | عبد النبي الأحمد نكري | 1173 | 2,823 | قليل | `dustur` |

### الموضوعات والفروق

| المعجم | المؤلف | الوفاة (هـ) | المداخل | التشكيل | المعرّف |
|---|---|---|---:|---|---|
| [الغريب المصنف](data/musannaf) | أبو عبيد القاسم بن سلام | 224 | 7,225 | قليل | `musannaf` |
| [الأضداد](data/addad) | أبو بكر ابن الأنباري | 328 | 356 | قليل | `addad` |
| [الفروق اللغوية](data/furuq) | أبو هلال العسكري | 395 | 940 | قليل | `furuq` |
| [فقه اللغة وسر العربية](data/fiqh) | أبو منصور الثعالبي | 429 | 2,218 | كثير | `fiqh` |
| [المخصص](data/mukhassas) | ابن سيده | 458 | 1,968 | كثير | `mukhassas` |

### العامية

| المعجم | المؤلف | الوفاة (هـ) | المداخل | التشكيل | المعرّف |
|---|---|---|---:|---|---|
| [معجم تيمور الكبير في الألفاظ العامية](data/taymur) | أحمد تيمور باشا | 1348 | 3,884 | بلا | `taymur` |
<!-- /dictionaries -->

## البدء السريع

كل ما قيل في جذر «صبر»، من المتصفح أو Node.js، بلا تنزيل المستودع:

</div>

```js
const base = 'https://raw.githubusercontent.com/samt-qa/khizanat-almaajim/main/data';
const get = (p) => fetch(`${base}/${p}`).then((r) => r.json());

const [index, roots] = await Promise.all([get('index.json'), get('roots.json')]);

for (const [id, numbers] of Object.entries(roots['صبر'])) {
  const book = index.books.find((b) => b.id === id);
  for (const n of numbers) {
    const part = book.files.find((f) => n >= f.first && n <= f.last);
    const entries = await get(`${id}/${part.file}`);
    console.log(book.title, entries[n - part.first].text);
  }
}
```

<div dir="rtl">

في تطبيق منشور، انسخ الملفات التي تحتاجها إلى خادمك أو داخل التطبيق.

## التنزيل

| الملف | لمن | الحجم |
|---|---|---|
| [`khizana.db.zip`](https://github.com/samt-qa/khizanat-almaajim/releases/latest/download/khizana.db.zip) | كل المعاجم في قاعدة SQLite واحدة ببحث نصي | 162 م.ب |
| [`khizana-lite.db.zip`](https://github.com/samt-qa/khizanat-almaajim/releases/latest/download/khizana-lite.db.zip) | ستة معاجم مختارة لتطبيق جوال | 11 م.ب |
| [`khizana-json.zip`](https://github.com/samt-qa/khizanat-almaajim/releases/latest/download/khizana-json.zip) | كل ملفات JSON | 88 م.ب |
| [معجم واحد](https://github.com/samt-qa/khizanat-almaajim/releases/latest) | مثل `lisan.zip` | حتى 16 م.ب |

</div>

```sql
SELECT b.title, e.head, e.text
FROM roots r JOIN entries e USING(n) JOIN books b ON b.id = e.book
WHERE r.root = 'صبر'
ORDER BY b.death_ah, e.pos;
```

<div dir="rtl">

معرّف المدخل، مثل `lisan-2976`، ثابت في كل الإصدارات، فاحفظه في تطبيقك مطمئنًا.

أمثلة كاملة بـKotlin وFlutter وJavaScript وPython في [دليل المطورين](docs/DEVELOPERS.md)، وما يضمنه كل إصدار في [docs/RELEASES.md](docs/RELEASES.md).

شرح الحقول والبحث النصي في [docs/DATA.md](docs/DATA.md).

## خريطة المستودع

| المسار | ما فيه |
|---|---|
| [`data`](data) | المعاجم، كل معجم في مجلد، مع الفهرس العام وفهرس الجذور |
| [`docs/DEVELOPERS.md`](docs/DEVELOPERS.md) و[`examples`](examples) | دليل المطورين، وأمثلة تعمل |
| [`docs/BOOKS.md`](docs/BOOKS.md) | نبذة عن كل كتاب: مؤلفه ومميزاته وطريقته |
| [`docs/DATA.md`](docs/DATA.md) | بنية البيانات وشرح الحقول |
| [`docs/RELEASES.md`](docs/RELEASES.md) و[`CHANGELOG.md`](CHANGELOG.md) | الإصدارات: ما تضمنه وما تغيّر فيها |
| [`docs/QUALITY.md`](docs/QUALITY.md) | الفحوص ونتائجها والحدود المعروفة |
| [`docs/SOURCES.md`](docs/SOURCES.md) | مصدر كل كتاب وطبعته وحقوقه |
| [`docs/BUILD.md`](docs/BUILD.md) | إعادة البناء، وفهرس جذور القرآن |
| [`docs/EPUB.md`](docs/EPUB.md) | إضافة معجم أو تحسينه من EPUB، والكتب المطلوبة |
| [`index.html`](index.html) و[`site`](site) | صفحة البحث وفهرسها وخطوطها (الخطوط برخصة OFL) |
| [`tools`](tools) و[`tests`](tests) | أدوات البناء والفحص، واختباراتها |

## قبل أن تعتمد عليها

- التقسيم إلى مداخل آلي. بقيت مواد ملتحمة بما قبلها.
- المعاجم المرتبة على الكلمات، مثل القاموس المحيط، جذورها مستنتجة، وعليها `root_inferred`، وفيها أخطاء.
- أخطاء الطباعة في المصدر باقية كما هي. والصفحات والجمل التي وجدناها ساقطة منه استُدركت، وهي مذكورة في [docs/SOURCES.md](docs/SOURCES.md).

الأرقام والتفاصيل في [docs/QUALITY.md](docs/QUALITY.md). وإذا وجدت خطأ فأخبرنا من [قالب البلاغ](https://github.com/samt-qa/khizanat-almaajim/issues/new/choose).

## الرخصة

- **الأدوات:** [MIT](LICENSE).
- **تنظيم البيانات والتوثيق:** [CC BY 4.0](LICENSE-DATA.md). استعملها كما شئت، واذكر المشروع.
- **نصوص المعاجم:** تراث في الملك العام. حواشي المحققين ومقدماتهم غير منقولة. التفصيل في [LICENSE-DATA.md](LICENSE-DATA.md).

</div>

## English

**Khizanat al-Maʿajim** (“The Treasury of Dictionaries”) is a set of classical Arabic dictionaries in one JSON structure: general lexicons, Qurʾan and hadith vocabulary, and technical terms. Entries share one normalised spelling of the root across all the books, and carry their volume and page in the cited edition.

- `data/index.json` lists the dictionaries; `data/roots.json` maps each root to its entries in every dictionary.
- [Releases](https://github.com/samt-qa/khizanat-almaajim/releases/latest) hold one SQLite file with full-text search, a small one for mobile apps, and one archive per dictionary.
- Entry ids such as `lisan-2976` stay the same from release to release. Positions in `roots.json` may shift.
- Entries were split automatically. Known gaps and measured coverage are in [docs/QUALITY.md](docs/QUALITY.md) (Arabic).
- Code is MIT, the data structure is CC BY 4.0, and the dictionary texts are in the public domain. See [LICENSE-DATA.md](LICENSE-DATA.md).

<div align="center">
<br>
<a href="https://github.com/samt-qa"><b>سَمْت · Samt</b></a>
</div>
