/// Look-up in the SQLite file of Khizanat al-Maajim. The SQL is explained in docs/DEVELOPERS.md.
/// The other languages in examples/ have the same functions with the same results.
library;

import 'dart:convert';
import 'dart:math';

import 'package:sqlite3/sqlite3.dart';

final _marks = RegExp('[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]'); // diacritics and tatweel
const _fold = {'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ٱ': 'ا', 'ى': 'ي', 'ة': 'ه', 'ؤ': 'و', 'ئ': 'ي'};
const _hamza = {'إ': 'أ', 'آ': 'أ', 'ؤ': 'أ', 'ئ': 'أ', 'ء': 'أ', 'ٱ': 'ا', 'ى': 'ي', 'ی': 'ي', 'ک': 'ك', 'ة': 'ه'};

const _entry = '''
  SELECT e.*, b.title, b.author, b.death_ah
  FROM entries e JOIN books b ON b.id = e.book''';

Database connect(String path) => sqlite3.open(path, mode: OpenMode.readOnly);

/// The spelling that the search index uses. Same as plain() in tools/build_sqlite.py.
String plain(String text) => text.replaceAll(_marks, '').replaceAllMapped(RegExp('[أإآٱىةؤئ]'), (m) => _fold[m[0]]!);

List<String> _words(String text) => [
  for (final m in RegExp(r'[\p{L}\p{N}]+', unicode: true).allMatches(plain(text).toLowerCase())) m[0]!,
];

/// What the user typed as an FTS5 query: every word quoted, all of them required.
String fts(String text, {bool prefix = false}) {
  final w = _words(text);
  return w.map((x) => '"$x"').join(' ') + (prefix && w.isNotEmpty && w.last.runes.length > 2 ? '*' : '');
}

/// The spellings that the root of a typed word may have in the table roots.
List<String> keys(String word) {
  word = word
      .replaceAll(_marks, '')
      .replaceAllMapped(RegExp('[إآؤئءٱىیکة]'), (m) => _hamza[m[0]]!)
      .replaceAll(RegExp('[^ء-ي]'), '');
  final out = <String>[];
  for (var w in [word, if (word.startsWith('ال')) word.substring(2)]) {
    if (w.isEmpty) continue;
    w = w.replaceFirst(RegExp('^ا'), 'أ');
    out.add(w);
    if (w.length == 2) {
      out.add(w + w[1]); // شد: شدد
    } else if (w.length == 3 && w[2] == 'ا') {
      out.addAll(['و', 'ي', 'أ'].map((x) => w.substring(0, 2) + x)); // دعا: دعو
    } else if (w.length == 3 && w[1] == 'ا') {
      out.addAll(['و', 'ي', 'أ'].map((x) => w[0] + x + w[2])); // قال: قول
    }
  }
  return out;
}

/// The roots that a typed word may stand for, the one with most entries first.
List<String> roots(Database db, String word) => [
  for (final r in db.select(
    '''
    SELECT root FROM roots WHERE root IN (SELECT value FROM json_each(?))
    GROUP BY root ORDER BY count(*) DESC, root''',
    [jsonEncode(keys(word))],
  ))
    r['root'] as String,
];

/// Everything said about a root, the oldest author first.
ResultSet article(Database db, String root) => db.select(
  '''$_entry
  WHERE e.n IN (SELECT n FROM roots WHERE root = ?)
  ORDER BY b.death_ah, e.n''',
  [root],
);

/// Entries that hold all the words, those with a word in the head first. Cut the text with [snippet].
List<Row> search(Database db, String text, {bool prefix = false, int limit = 20}) {
  final query = fts(text, prefix: prefix);
  if (query.isEmpty) return [];
  return db.select(
    '''$_entry
    JOIN (SELECT rowid AS n, bm25(search, 10, 1) AS score FROM search
          WHERE search MATCH ? ORDER BY score, rowid LIMIT ?) s ON s.n = e.n
    ORDER BY s.score, e.n''',
    [query, limit],
  );
}

/// A few words of the text around the first word that was searched for.
String snippet(String text, String query, {bool prefix = false, int size = 12}) {
  final parts = text.trim().split(RegExp(r'\s+')), wanted = _words(query);
  bool hit(String w) => wanted.contains(w) || prefix && wanted.isNotEmpty && w.startsWith(wanted.last);
  final start = max(0, parts.indexWhere((part) => _words(part).any(hit)) - 4);
  return (start > 0 ? '… ' : '') + parts.skip(start).take(size).join(' ') + (start + size < parts.length ? ' …' : '');
}

/// An entry by the id that the app has stored, also when a later release joined it to another. Null if unknown.
Row? entry(Database db, String id) {
  final found = db.select(
    '''$_entry
    WHERE e.id = coalesce((SELECT new FROM moved WHERE old = ?), ?)''',
    [id, id],
  );
  return found.firstOrNull;
}

/// The entries before and after this one in the same dictionary.
ResultSet neighbours(Database db, Row e) => db.select(
  '''$_entry
  WHERE e.book = ? AND e.pos IN (? - 1, ? + 1) ORDER BY e.pos''',
  [e['book'], e['pos'], e['pos']],
);

ResultSet books(Database db) => db.select('SELECT * FROM books ORDER BY grp, death_ah, id');
