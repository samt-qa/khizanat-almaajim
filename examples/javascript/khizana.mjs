// Look-up in the SQLite file of Khizanat al-Maajim. The SQL is explained in docs/DEVELOPERS.md.
// The other languages in examples/ have the same functions with the same results.
// `db` is a database of node:sqlite or better-sqlite3: both have prepare(sql).all(...).

const MARKS = /[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]/g;         // diacritics and tatweel
const FOLD = { أ: 'ا', إ: 'ا', آ: 'ا', ٱ: 'ا', ى: 'ي', ة: 'ه', ؤ: 'و', ئ: 'ي' };
const HAMZA = { إ: 'أ', آ: 'أ', ؤ: 'أ', ئ: 'أ', ء: 'أ', ٱ: 'ا', ى: 'ي', ی: 'ي', ک: 'ك', ة: 'ه' };

const ENTRY = `
  SELECT e.*, b.title, b.author, b.death_ah
  FROM entries e JOIN books b ON b.id = e.book`;

/** The spelling that the search index uses. Same as plain() in tools/build_sqlite.py. */
export const plain = (text) => text.replace(MARKS, '').replace(/[أإآٱىةؤئ]/g, (c) => FOLD[c]);

const words = (text) => plain(text).toLowerCase().match(/[\p{L}\p{N}]+/gu) ?? [];

/** What the user typed as an FTS5 query: every word quoted, all of them required. */
export function fts(text, prefix = false) {
  const w = words(text);
  return w.map((x) => `"${x}"`).join(' ') + (prefix && w.length && [...w.at(-1)].length > 2 ? '*' : '');
}

/** The spellings that the root of a typed word may have in the table roots. */
export function keys(word) {
  word = word.replace(MARKS, '').replace(/[إآؤئءٱىیکة]/g, (c) => HAMZA[c]).replace(/[^ء-ي]/g, '');
  const out = [];
  for (let w of [word, word.startsWith('ال') ? word.slice(2) : '']) {
    if (!w) continue;
    w = w.replace(/^ا/, 'أ');
    out.push(w);
    if (w.length === 2) out.push(w + w[1]);                                                  // شد: شدد
    else if (w.length === 3 && w[2] === 'ا') out.push(...[...'ويأ'].map((x) => w.slice(0, 2) + x));  // دعا: دعو
    else if (w.length === 3 && w[1] === 'ا') out.push(...[...'ويأ'].map((x) => w[0] + x + w[2]));    // قال: قول
  }
  return out;
}

/** The roots that a typed word may stand for, the one with most entries first. */
export const roots = (db, word) => db.prepare(`
  SELECT root FROM roots WHERE root IN (SELECT value FROM json_each(?))
  GROUP BY root ORDER BY count(*) DESC, root`).all(JSON.stringify(keys(word))).map((r) => r.root);

/** Everything said about a root, the oldest author first. */
export const article = (db, root) => db.prepare(`${ENTRY}
  WHERE e.n IN (SELECT n FROM roots WHERE root = ?)
  ORDER BY b.death_ah, e.n`).all(root);

/** Entries that hold all the words, those with a word in the head first. Cut the text with snippet(). */
export function search(db, text, prefix = false, limit = 20) {
  const query = fts(text, prefix);
  if (!query) return [];
  return db.prepare(`${ENTRY}
    JOIN (SELECT rowid AS n, bm25(search, 10, 1) AS score FROM search
          WHERE search MATCH ? ORDER BY score, rowid LIMIT ?) s ON s.n = e.n
    ORDER BY s.score, e.n`).all(query, limit);
}

/** A few words of the text around the first word that was searched for. */
export function snippet(text, query, prefix = false, size = 12) {
  const parts = text.trim().split(/\s+/), wanted = words(query);
  const hit = (w) => wanted.includes(w) || (prefix && wanted.length > 0 && w.startsWith(wanted.at(-1)));
  const start = Math.max(0, parts.findIndex((part) => words(part).some(hit)) - 4);
  return (start ? '… ' : '') + parts.slice(start, start + size).join(' ') + (start + size < parts.length ? ' …' : '');
}

/** An entry by the id that the app has stored, also when a later release joined it to another. Undefined if unknown. */
export const entry = (db, id) => db.prepare(`${ENTRY}
  WHERE e.id = coalesce((SELECT new FROM moved WHERE old = ?), ?)`).all(id, id)[0];

/** The entries before and after this one in the same dictionary. */
export const neighbours = (db, e) => db.prepare(`${ENTRY}
  WHERE e.book = ? AND e.pos IN (? - 1, ? + 1) ORDER BY e.pos`).all(e.book, e.pos, e.pos);

export const books = (db) => db.prepare('SELECT * FROM books ORDER BY grp, death_ah, id').all();
