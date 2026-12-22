// Search page. The index is written by tools/build_site.py; entries are read from data/ by byte range.
const REPO = 'https://github.com/samt-qa/khizanat-almaajim';
// short words whose root does not show in their letters
const KNOWN = { 'ماء': 'موه', 'مياه': 'موه', 'اسم': 'سمو', 'أسماء': 'سمو', 'ابن': 'بني', 'بنت': 'بني', 'أخ': 'أخو', 'أخت': 'أخو', 'أب': 'أبو', 'شيء': 'شيأ', 'أشياء': 'شيأ', 'آية': 'أيي', 'آيات': 'أيي', 'الله': 'أله', 'ناس': 'نوس', 'يد': 'يدي', 'فم': 'فوه', 'دم': 'دمي', 'سنة': 'سنو', 'لغة': 'لغو', 'امرأة': 'مرأ', 'شفة': 'شفه', 'شاة': 'شوه' };
const LETTERS = 'أبتثجحخدذرزسشصضطظعغفقكلمنهوي';
const DIAC = /[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]/g;
const FOLD = { 'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ٱ': 'ا', 'ى': 'ي', 'ة': 'ه', 'ؤ': 'و', 'ئ': 'ي', 'ء': '', 'ی': 'ي', 'ک': 'ك' };

/** Same as fold() in tools/build_site.py. */
export const fold = s => s.replace(DIAC, '').replace(/[أإآٱىةؤئءیک]/g, c => FOLD[c]).replace(/[^ا-ي ]/g, ' ').replace(/ +/g, ' ').trim();
const bare = w => w.startsWith('ال') && w.length > 4 ? w.slice(2) : w;
const code = s => [...s].map(c => c.charCodeAt(0).toString(16).padStart(4, '0')).join('-');
const num = n => n.toLocaleString('en');
const $ = id => document.getElementById(id);

function el(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) k in e ? e[k] = v : e.setAttribute(k, v);
  e.append(...kids.filter(k => k != null));
  return e;
}

/** Arabic counts: كلمة، كلمتان، ٣ كلمات، ١١ كلمة. */
function count(n, one, two, few, many) {
  if (n === 1) return one;
  if (n === 2) return two;
  const r = n % 100;
  return `${num(n)} ${r >= 3 && r <= 10 ? few : many}`;
}
const inBooks = n => count(n, 'معجم واحد', 'معجمان', 'معاجم', 'معجمًا');

let meta, books, rootCount, byFold;
const cache = new Map();

async function get(url, options) {
  const r = await fetch(url, options);
  if (!r.ok && r.status !== 404) throw new Error(`${r.status} ${url}`);
  return r;
}

function shard(kind, key) {
  const url = `site/index/${kind}-${code(key.slice(0, 2))}.json?v=${meta.version}`;
  if (!cache.has(url)) {
    const p = get(url).then(r => r.ok ? r.json() : {});
    p.catch(() => cache.delete(url));
    cache.set(url, p);
  }
  return cache.get(url);
}

let started;
function start() {
  started ??= (async () => {
    meta = await (await get('site/index/meta.json', { cache: 'no-cache' })).json();
    books = new Map(meta.books.map(b => [b.id, b]));
    rootCount = new Map();
    byFold = new Map();
    for (const line of (await (await get(`site/index/roots.txt?v=${meta.version}`)).text()).trim().split('\n')) {
      const [root, n] = line.split(' ');
      rootCount.set(root, +n);
      const k = fold(root);
      byFold.has(k) ? byFold.get(k).push(root) : byFold.set(k, [root]);
    }
  })().catch(e => { started = null; throw e; });
  return started;
}

/** Entries in a byte range. A server that ignores Range sends the whole file, and the range is cut here. */
async function entries(book, [file, at, size]) {
  const url = `data/${book.id}/${book.files[file]}?v=${meta.version}`;
  const r = await get(url, { headers: { Range: `bytes=${at}-${at + size - 1}` } });
  if (!r.ok) throw new Error(`404 ${url}`);
  let bytes = new Uint8Array(await r.arrayBuffer());
  if (r.status !== 206) bytes = bytes.subarray(at, at + size);
  return JSON.parse(`[${new TextDecoder().decode(bytes).trim().replace(/,$/, '')}]`);
}

/** What a word leads to: roots, best first, and entries filed under the word itself. */
async function lookup(raw) {
  const w = fold(raw);
  const found = new Map(), roots = new Set();
  const add = r => rootCount.has(r) && roots.add(r);
  let guess = false;
  const read = async x => {
    if (x.length < 2) return;
    const v = (await shard('w', x))[x];
    for (const t of v ? v.split(',') : []) t[0] !== '@' ? add(t) : guess || found.set(t, t.slice(1).split(' '));
  };
  const plain = raw.replace(DIAC, '').trim();
  add(KNOWN[plain] ?? KNOWN[plain.replace(/^ال/, '')]);
  add(plain);
  for (const r of byFold.get(w) ?? []) add(r);
  if (w.length === 2) add(w + w[1]);
  await read(w);
  if (bare(w) !== w) { for (const r of byFold.get(bare(w)) ?? []) add(r); await read(bare(w)); }
  if (!roots.size && !found.size && !w.includes(' ')) {
    // not in any article as written: take off what may be added to a word, the least first
    guess = true;
    let forms = [w];
    for (let step = 0; step < 5 && !roots.size && forms.length; step++) {
      const next = new Set();
      for (const f of forms) {
        for (const p of ['وال', 'بال', 'كال', 'فال', 'لل', 'ال', 'است', 'و', 'ف', 'ب', 'ل', 'ك', 'س', 'م', 'ي', 'ت', 'ن', 'ا']) if (f.startsWith(p) && f.length - p.length >= 3) next.add(f.slice(p.length));
        for (const s of ['يات', 'ات', 'ون', 'ين', 'ان', 'هم', 'ها', 'نا', 'كم', 'وا', 'وه', 'يه', 'و', 'ه', 'ي', 'ك', 'ت', 'ا', 'ن']) if (f.endsWith(s) && f.length - s.length >= 3) next.add(f.slice(0, -s.length));
      }
      forms = [...next];
      for (const f of forms) for (const r of byFold.get(f) ?? []) add(r);
      if (!roots.size) for (const f of forms.slice(0, 40)) await read(f);
    }
  }
  let list = [...roots];
  if (/^(ال)?إي/.test(raw)) list = [...list.filter(r => r[0] === 'أ'), ...list.filter(r => r[0] !== 'أ')];
  return { word: w, guess, roots: list, own: [...found.values()].map(([id, ...n]) => [id, n.map(Number)]) };
}

const link = p => '?' + new URLSearchParams(p);
const say = (...x) => $('status').replaceChildren(...x);

/** Text with the searched word marked. */
function marked(text, word) {
  const out = [];
  let from = 0;
  if (word) for (const m of text.matchAll(/[\u0610-\u06ed]+/g)) {
    const f = fold(m[0]);
    if (f.endsWith(word) && f.length - word.length <= 3 || f.startsWith(word) && f.length - word.length <= 2) {
      out.push(text.slice(from, m.index), el('mark', {}, m[0]));
      from = m.index + m[0].length;
    }
  }
  return [...out, text.slice(from)];
}

const place = e => [e.vol && `المجلد ${e.vol}`, e.page && `الصفحة ${e.page}`].filter(Boolean).join('، ');

function card({ book, ranges, word, root }) {
  const text = el('div', { className: 'text' });
  const acts = el('div', { className: 'acts' });
  const load = async () => {
    text.replaceChildren('…');
    let list;
    try { list = (await Promise.all(ranges.map(r => entries(book, r)))).flat(); }
    catch {
      text.replaceChildren(el('button', { className: 'retry', type: 'button', onclick: load }, 'تعذر تحميل النص. أعد المحاولة'));
      return;
    }
    text.replaceChildren(...list.flatMap(e => [
      el('p', {}, e.text.replace(DIAC, '').startsWith(e.head.replace(DIAC, '')) ? null : el('span', { className: 'head' }, e.head, ': '), ...marked(e.text, word)),
      el('p', { className: 'where' }, [place(e), e.chapter, e.root_inferred && 'الجذر مستنتج آليًا'].filter(Boolean).join(' · ')),
    ]));
    text.classList.add('done');
    if (text.scrollHeight > 420) {
      text.classList.add('cut');
      const more = el('button', { type: 'button', className: 'more', ariaExpanded: 'false', onclick() {
        const cut = text.classList.toggle('cut');
        more.textContent = cut ? 'اقرأ المادة كاملة' : 'اطوِ المادة';
        more.ariaExpanded = String(!cut);
        if (cut) text.closest('article').scrollIntoView({ block: 'start' });
      } }, 'اقرأ المادة كاملة');
      acts.append(more);
    }
    const cite = () => list.map(e => `${e.text}\n[${book.title}، ${book.author}${place(e) ? '، ' + place(e) : ''}]`).join('\n\n');
    const copy = el('button', { type: 'button', async onclick() {
      try { await navigator.clipboard.writeText(cite()); copy.textContent = 'نُسخ'; } catch { copy.textContent = 'تعذر النسخ'; }
      setTimeout(() => copy.textContent = 'انسخ مع المصدر', 2000);
    } }, 'انسخ مع المصدر');
    acts.append(copy, el('a', { target: '_blank', rel: 'noopener', href: `${REPO}/issues/new?` + new URLSearchParams({
      template: 'entry-error.yml', title: `[خطأ] ${book.title}: ${root ?? word}`, entry: list.slice(0, 5).map(e => e.id).join('، '),
    }) }, 'أبلغ عن خطأ'));
  };
  const node = el('article', {}, el('h3', {}, book.title), el('p', { className: 'by' }, `${book.author}${book.death ? `، ت ${book.death} هـ` : ''}`), text, acts);
  node.load = load;
  node.group = book.group;
  return node;
}

const seen = new IntersectionObserver(list => {
  for (const x of list) if (x.isIntersecting) { seen.unobserve(x.target); x.target.load(); }
}, { rootMargin: '600px' });

function cards(items) {
  const list = items.sort((a, b) => (a.book.death || 9999) - (b.book.death || 9999)).map(card);
  const box = el('div', {}, ...list);
  const groups = [...new Set(meta.books.map(b => b.group))].map(g => [g, list.filter(c => c.group === g).length]).filter(g => g[1]);
  const bar = el('div', { className: 'groups', role: 'group', ariaLabel: 'نوع المعجم' });
  if (groups.length > 1 && list.length > 5) for (const [g, n] of [['الكل', list.length], ...groups]) {
    bar.append(el('button', { type: 'button', ariaPressed: String(g === 'الكل'), onclick(ev) {
      for (const b of bar.children) b.ariaPressed = String(b === ev.currentTarget);
      for (const c of list) c.hidden = g !== 'الكل' && c.group !== g;
    } }, `${g} ${n}`));
  }
  list.forEach(c => seen.observe(c));
  return [bar.children.length ? bar : null, box].filter(Boolean);
}

async function showSearch(q, choice) {
  let hit = await lookup(q), words = null;
  if (!hit.roots.length && !hit.own.length && hit.word.includes(' ')) words = q.trim().split(/\s+/).slice(0, 8);
  if (words) {
    const hits = await Promise.all(words.map(lookup));
    return () => {
      say('لا مادة بهذه العبارة. اختر كلمة منها:');
      return [el('ul', { className: 'picks' }, ...words.filter((w, i) => hits[i].roots.length || hits[i].own.length).map(w => el('li', {}, el('a', { href: link({ q: w }) }, w))))];
    };
  }
  if (!hit.roots.length && !hit.own.length) return () => {
    say(fold(q) ? `لم نجد «${q}» في المعاجم. جرّب الجذر، مثل «كتب» بدل «مكتبات»، أو تصفح الحروف.` : 'اكتب الكلمة بحروف عربية.');
    return [];
  };
  const own = choice === '=' || !hit.roots.length;
  const root = own ? null : hit.roots.includes(choice) ? choice : hit.roots[0];
  let items;
  if (own) {
    const by = Map.groupBy ? Map.groupBy(hit.own, x => x[0]) : hit.own.reduce((m, x) => m.set(x[0], [...m.get(x[0]) ?? [], x]), new Map());
    items = [...by].map(([id, list]) => ({ book: books.get(id), ranges: list.map(x => x[1]), word: bare(hit.word) }));
  } else {
    const word = bare(hit.word) === fold(root) ? null : bare(hit.word);
    items = Object.entries((await shard('r', root))[root]).map(([id, p]) => ({
      book: books.get(id), root, word, ranges: Array.from({ length: p.length / 3 }, (_, i) => p.slice(i * 3, i * 3 + 3)),
    }));
  }
  return () => {
    say(...hit.guess ? [`لم نجد «${q}» بلفظها في فهرس الكلمات. هذا أقرب جذر إليها، وقد لا يكون جذرها.`] : []);
    const picks = hit.roots.map(r => el('li', {}, el('a', { href: link({ q, r }), ...(r === root && { ariaCurrent: 'true' }) }, r)));
    if (hit.own.length && hit.roots.length) picks.push(el('li', {}, el('a', { href: link({ q, r: '=' }), ...(own && { ariaCurrent: 'true' }) }, `مداخل بلفظ «${bare(hit.word)}»`)));
    return [
      picks.length > 1 ? el('p', { className: 'count' }, `«${q}» تحتمل أكثر من موضع:`) : null,
      picks.length > 1 ? el('ul', { className: 'picks' }, ...picks) : null,
      el('h2', {}, own ? q : `جذر ${root}`),
      el('p', { className: 'count' }, `في ${inBooks(items.length).replace('معجمان', 'معجمين')}، من الأقدم إلى الأحدث`),
      ...cards(items),
    ].filter(Boolean);
  };
}

function showLetter(c, second) {
  const all = [...rootCount.keys()].filter(r => r[0] === c);
  const seconds = [...new Set(all.map(r => r[1]))];
  const s = seconds.includes(second) ? second : seconds[0];
  say();
  const list = all.filter(r => r[1] === s);
  return [
    el('h2', {}, `حرف ${c}`),
    el('p', { className: 'count' }, `${count(all.length, 'جذر واحد', 'جذران', 'جذور', 'جذرًا')}. اختر الحرف الثاني:`),
    el('ul', { className: 'picks' }, ...seconds.map(x => el('li', {}, el('a', { href: link({ l: c + x }), ...(x === s && { ariaCurrent: 'true' }) }, `${c} ${x}`)))),
    el('ul', { className: 'roots' }, ...list.map(r => el('li', {}, el('a', { href: link({ q: r }), title: `في ${inBooks(rootCount.get(r)).replace('معجمان', 'معجمين')}` }, r)))),
  ];
}

function showHome() {
  say(`${num(meta.entries)} مدخل من ${inBooks(meta.books.length)}، ومع كل نص مجلده وصفحته.`);
  return [
    el('p', { className: 'count' }, 'جرّب:'),
    el('ul', { className: 'roots' }, ...['صبر', 'استغفار', 'ميزان', 'قلب', 'زنجبيل'].map(w => el('li', {}, el('a', { href: link({ q: w }) }, w)))),
  ];
}

let turn = 0;
async function render() {
  const mine = ++turn, p = new URLSearchParams(location.search);
  const q = (p.get('q') ?? '').trim(), l = p.get('l') ?? '';
  $('q').value = q;
  document.body.classList.toggle('home', !q && !l);
  document.title = q ? `${q} | خزانة المعاجم` : l ? `حرف ${l[0]} | خزانة المعاجم` : 'خزانة المعاجم';
  for (const a of $('letters').children) l[0] === a.textContent ? (a.setAttribute('aria-current', 'true'), a.parentNode.scrollTo({ left: a.offsetLeft - (a.parentNode.clientWidth - a.offsetWidth) / 2 })) : a.removeAttribute('aria-current');
  seen.disconnect();
  $('out').replaceChildren();
  say('…');
  try {
    await start();
    const show = q ? await showSearch(q, p.get('r')) : l ? () => showLetter(l[0], l[1]) : showHome;
    if (mine === turn) $('out').replaceChildren(...show());
  } catch (e) {
    console.error(e);
    if (mine === turn) say('تعذر الاتصال بالخزانة. ', el('button', { className: 'retry', type: 'button', onclick: render }, 'أعد المحاولة'));
  }
}

const go = url => { history.pushState(null, '', url); scrollTo(0, 0); return render(); };
$('letters').append(...[...LETTERS].map(c => el('a', { href: link({ l: c }) }, c)));
document.querySelector('form').addEventListener('submit', e => {
  e.preventDefault();
  const q = $('q').value.trim();
  $('q').blur();
  go(q ? link({ q }) : './');
});
document.addEventListener('click', e => {
  const a = e.target.closest('a[href^="?"], h1 a');
  if (!a || e.ctrlKey || e.metaKey || e.shiftKey || e.button) return;
  e.preventDefault();
  go(a.getAttribute('href'));
});
addEventListener('popstate', render);
render();
