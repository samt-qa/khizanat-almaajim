// node check.mjs khizana-lite.db
import { readFileSync } from 'node:fs';
import { DatabaseSync } from 'node:sqlite';
import { article, books, entry, fts, keys, neighbours, plain, roots, search, snippet } from './khizana.mjs';

const db = new DatabaseSync(process.argv[2], { readOnly: true });
const ids = (rows) => rows.map((e) => e.id).join(' ');

for (const word of readFileSync(new URL('../words.txt', import.meta.url), 'utf8').split('\n').slice(0, -1)) {
  console.log(`[${word}]`);
  console.log('  plain:', plain(word));
  console.log('  keys:', keys(word).join(' '));
  for (const root of roots(db, word)) console.log(`  article ${root}:`, ids(article(db, root)));
  for (const prefix of [false, true]) {
    const hits = search(db, word, prefix);
    console.log(`  search ${fts(word, prefix)}:`, ids(hits));
    for (const e of hits.slice(0, 3)) console.log(`    ${e.title}, ${e.vol}/${e.page}:`, snippet(e.text, word, prefix));
  }
}
for (const id of ['mukhtar-1673', 'mukhtar-1', 'tarifat-2083', 'mukhtar-999999']) {
  const e = entry(db, id);
  console.log(id, '->', e ? `${e.id} ${e.head} | ${ids(neighbours(db, e))}` : 'none');
}
for (const b of books(db)) console.log(b.grp, b.id, b.death_ah, b.entries);
