// The same look-up without a database: the JSON files, read over the web when they are needed.
// Works in the browser and in Node. No full-text search: that needs the SQLite file.
import { keys } from './khizana.mjs';

const BASE = 'https://samt-qa.github.io/khizanat-almaajim/data/';
const files = new Map();

/** Every file is fetched once. */
function get(path, base) {
  const url = base + path;
  if (!files.has(url)) {
    const file = fetch(url).then((r) => {
      if (!r.ok) throw new Error(`${r.status} ${url}`);
      return r.json();
    });
    file.catch(() => files.delete(url));
    files.set(url, file);
  }
  return files.get(url);
}

export const books = async (base = BASE) => (await get('index.json', base)).books;

/** The roots that a typed word may stand for, the one with most entries first. */
export async function roots(word, base = BASE) {
  const index = await get('roots.json', base);
  const count = (r) => Object.values(index[r]).reduce((n, list) => n + list.length, 0);
  return keys(word).filter((r) => Object.hasOwn(index, r)).sort((a, b) => count(b) - count(a) || (a < b ? -1 : 1));
}

/** Everything said about a root in the chosen dictionaries, the oldest author first. */
export async function article(root, chosen, base = BASE) {
  const [index, all] = await Promise.all([get('roots.json', base), books(base)]);
  const found = all.filter((b) => chosen.includes(b.id)).sort((a, b) => a.death_ah - b.death_ah).map((b) =>
    (index[root]?.[b.id] ?? []).map(async (n) => {
      const part = b.files.find((f) => n >= f.first && n <= f.last);           // n is a place in the book, not an id
      const e = (await get(`${b.id}/${part.file}`, base))[n - part.first];
      return { ...e, book: b.id, title: b.title, author: b.author, death_ah: b.death_ah };
    }));
  return Promise.all(found.flat());
}

/** An entry by the id that the app has stored. Undefined if unknown. */
export async function entry(id, base = BASE) {
  const moved = await get('moved.json', base);
  if (Object.hasOwn(moved, id)) id = moved[id];
  const [book, number] = id.split('-');
  const b = (await books(base)).find((x) => x.id === book);
  const part = b?.files.find((f) => f.ids.some(([first, last]) => number >= first && number <= last));
  if (!part) return undefined;
  const e = (await get(`${book}/${part.file}`, base)).find((x) => x.id === id);
  return { ...e, book, title: b.title, author: b.author, death_ah: b.death_ah };
}
