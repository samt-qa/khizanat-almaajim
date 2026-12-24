// dart run bin/check.dart khizana-lite.db
import 'dart:io';

import 'package:khizana_example/khizana.dart';
import 'package:sqlite3/sqlite3.dart';

String ids(Iterable<Row> rows) => rows.map((e) => e['id']).join(' ');

void main(List<String> args) {
  final db = connect(args[0]);
  for (final word in File.fromUri(Platform.script.resolve('../../words.txt')).readAsLinesSync()) {
    print('[$word]');
    print('  plain: ${plain(word)}');
    print('  keys: ${keys(word).join(' ')}');
    for (final root in roots(db, word)) {
      print('  article $root: ${ids(article(db, root))}');
    }
    for (final prefix in [false, true]) {
      final hits = search(db, word, prefix: prefix);
      print('  search ${fts(word, prefix: prefix)}: ${ids(hits)}');
      for (final e in hits.take(3)) {
        print('    ${e['title']}, ${e['vol']}/${e['page']}: ${snippet(e['text'], word, prefix: prefix)}');
      }
    }
  }
  for (final id in ['mukhtar-1673', 'mukhtar-1', 'tarifat-2083', 'mukhtar-999999']) {
    final e = entry(db, id);
    print('$id -> ${e == null ? 'none' : '${e['id']} ${e['head']} | ${ids(neighbours(db, e))}'}');
  }
  for (final b in books(db)) {
    print('${b['grp']} ${b['id']} ${b['death_ah']} ${b['entries']}');
  }
}
