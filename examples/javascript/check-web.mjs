// node check-web.mjs khizana-lite.db [address of data/]
// The JSON files over the web must lead to the same entries as the database.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { DatabaseSync } from 'node:sqlite';
import * as sql from './khizana.mjs';
import * as web from './web.mjs';

const db = new DatabaseSync(process.argv[2], { readOnly: true });
const base = process.argv[3];
const chosen = sql.books(db).map((b) => b.id);
let compared = 0;

for (const word of readFileSync(new URL('../words.txt', import.meta.url), 'utf8').split('\n').slice(0, -1)) {
  for (const root of sql.roots(db, word)) {
    assert.ok((await web.roots(word, base)).includes(root));
    const a = sql.article(db, root), b = await web.article(root, chosen, base);
    assert.deepEqual(b.map((e) => [e.id, e.text]), a.map((e) => [e.id, e.text]));
    assert.equal((await web.entry(a[0].id, base)).text, a[0].text);
    compared += a.length;
  }
}
assert.equal(await web.entry('mukhtar-999999', base), undefined);
console.log(compared, 'entries are the same');
