/**
 * The options UI's pure parts: the published catalogue's types, the state in the URL hash, which keys a page offers,
 * what a choice breaks on the whole muṣḥaf (`globalConflicts`; the reader's own path is src/settle.ts) and how cites
 * are written. Knows no qirāʾāt rule: every key, wajh, label and constraint is the catalogue's or the pack's.
 */
import { indices, pageChoice, stopForm, violated, type Choice, type Constraint, type Pack } from "./pack.ts";
import { conflict, involved, keysOf, pagesOf } from "./ways.ts";
import type { Binding, RelationRow, SlimCatalogue, SlimConstraint, SlimKey } from "./publish.ts";

export type { SlimCatalogue as Catalogue, SlimKey as CatKey } from "./publish.ts";

// --- state in the URL hash -------------------------------------------------------------------------

export interface UrlState {
  rawi?: string;
  page?: number;
  /** The rāwī's choice: key → wajh. */
  choice: Record<string, string>;
  highlight?: boolean;
  marks?: boolean;
  fit?: "justified" | "digitalkhatt" | "natural";
  /** The rāwī compared beside this one: `side=1` (the older "Beside Ḥafṣ") is Ḥafṣ, `cmp=<rawi>` any other. */
  cmp?: string;
  /** The rukūʿ marks (an edition mark set; not a reading choice). */
  ruku?: boolean;
}

/** The order a link counts a key's wujūh in (the pack's `link`, else the wujūh as offered, the default first). */
export function linkWujuh(k: SlimKey): string[] {
  return k.link ?? k.wujuh.map((w) => w.wajh);
}

/**
 * `#r=warsh&p=19&c=badal.tul,madd_arid.ishba,farsh:10:50:2.1&hl=1`: a choice entry is `key.wajh` (split at the
 * last dot); a farsh wajh, a word text, is written as its index in the key's wujūh (`wujuhOf`: `linkWujuh`'s order,
 * which stays when another wajh becomes the default) to keep links short and plain. Defaults are left out (marks on,
 * justified, no highlight, no comparison). A field it does not know is passed over: `madd=0`, of links from before
 * 2026-12-24, turned the madd signs off, which are now always drawn.
 */
export function encodeHash(s: UrlState, wujuhOf: (key: string) => readonly string[] | undefined): string {
  const parts: string[] = [];
  if (s.rawi) parts.push(`r=${s.rawi}`);
  if (s.page) parts.push(`p=${s.page}`);
  const c = Object.keys(s.choice).sort().map((k) => {
    const w = s.choice[k];
    const i = wujuhOf(k)?.indexOf(w) ?? -1;
    return `${k}.${k.startsWith("farsh:") && i >= 0 ? i : encodeURIComponent(w)}`;
  });
  if (c.length) parts.push(`c=${c.join(",")}`);
  if (s.highlight) parts.push("hl=1");
  if (s.marks === false) parts.push("m=0");
  if (s.fit === "natural" || s.fit === "digitalkhatt") parts.push(`fit=${s.fit}`);
  if (s.cmp === "hafs") parts.push("side=1");
  else if (s.cmp) parts.push(`cmp=${s.cmp}`);
  if (s.ruku) parts.push("ruku=1");
  return "#" + parts.join("&");
}

export function decodeHash(hash: string, wujuhOf: (key: string) => readonly string[] | undefined): UrlState {
  const out: UrlState = { choice: {} };
  for (const part of hash.replace(/^#/u, "").split("&")) {
    const eq = part.indexOf("=");
    if (eq < 0) continue;
    const k = part.slice(0, eq), v = part.slice(eq + 1);
    if (k === "r") out.rawi = v;
    else if (k === "p" && /^\d+$/u.test(v)) out.page = +v;
    else if (k === "hl") out.highlight = v === "1";
    else if (k === "m") out.marks = v !== "0";
    else if (k === "fit") out.fit = v === "natural" || v === "digitalkhatt" ? v : "justified";
    else if (k === "side") { if (v === "1") out.cmp = "hafs"; }
    else if (k === "cmp") { if (/^[a-z_-]+$/u.test(v)) out.cmp = v; }
    else if (k === "ruku") out.ruku = v === "1";
    else if (k === "c") {
      for (const e of v.split(",")) {
        const dot = e.lastIndexOf(".");
        if (dot <= 0 || dot === e.length - 1) continue;
        let raw: string;
        try { raw = decodeURIComponent(e.slice(dot + 1)); } catch { continue; }
        const key = e.slice(0, dot);
        const ws = wujuhOf(key);
        out.choice[key] = key.startsWith("farsh:") && /^\d+$/u.test(raw) && ws && +raw < ws.length ? ws[+raw] : raw;
      }
    }
  }
  return out;
}

// --- a page's keys ---------------------------------------------------------------------------------

export interface PageKey {
  cat: SlimKey;
  /** The key's index in the pack's `keys`, and its wujūh on this page. */
  index: number;
  here: string[];
  /** Slots of this page's words that the key can change (the pack's variant tables). */
  slots: string[];
  /** Every such slot is the page's last word where it ends a sūrah: only there is the page read with a stop
   *  (engine/src/page.rs `read_of`). */
  stopOnly: boolean;
}

/** The page's last word (read with a stop only where it ends a sūrah). */
export function lastWord(pack: Pack): string | null {
  let last: string | null = null;
  for (const ln of pack.view.lines) for (const it of ln.items ?? []) if (it.t === "word") last = it.slot!;
  return last;
}

/** The switchable catalogue keys the page has: rāwī-wide ones first (catalogue order), then the places in reading
 *  order. Tied keys are left out (they follow their parent): on a page that has a tied key without its parent, the
 *  parent's row stands for it (the whole choice gives the tied key the parent's wajh, `wholeChoice`). */
export function pageKeys(pack: Pack, cat: SlimCatalogue): PageKey[] {
  const byKey = new Map(cat.keys.map((k) => [k.key, k]));
  const order = new Map<string, number>();
  let n = 0;
  for (const ln of pack.view.lines) for (const it of ln.items ?? []) if (it.slot) order.set(it.slot, n++);
  const last = lastWord(pack);
  const onPage = new Set(pack.keys.map((k) => k[0]));
  const out: PageKey[] = [];
  pack.keys.forEach(([name, here], index) => {
    let c = byKey.get(name);
    if (!c || Object.hasOwn(pack.tied, name)) return;
    const parent = c.tied_to?.find((p) => byKey.has(p));
    if (parent !== undefined) {
      if (onPage.has(parent)) return;
      c = byKey.get(parent)!;
    }
    // offered here: the catalogue's switchable keys, and any key this page gives more than one wajh (a key whose
    // wujūh vary by page can be single-wajh on most pages, hence not `switchable` in the catalogue)
    if (!(c.switchable || here.length > 1)) return;
    const slots = Object.entries(pack.var).filter(([, [deps]]) => deps.includes(index)).map(([s]) => s);
    const had = out.find((k) => k.cat.key === c!.key);
    if (had) { had.slots.push(...slots.filter((s) => !had.slots.includes(s))); had.stopOnly = had.slots.length > 0 && had.slots.every((s) => s === last); return; }
    out.push({ cat: c, index, here, slots, stopOnly: slots.length > 0 && slots.every((s) => s === last) });
  });
  const rank = (k: PageKey) => (k.cat.scope === "place" ? 1 : 0);
  const pos = (k: PageKey) => order.get(k.cat.slot ?? "") ?? 1e9;
  const catPos = new Map(cat.keys.map((k, i) => [k.key, i]));
  return out.sort((a, b) => rank(a) - rank(b) || (rank(a) ? pos(a) - pos(b) : catPos.get(a.cat.key)! - catPos.get(b.cat.key)!));
}

// --- what a choice breaks ----------------------------------------------------------------------------

export interface Conflict {
  constraint: Constraint;
  /** Per category of the constraint: the page's key that supplies it and the wajh it has under the choice. */
  parts: { cat: string; key: string; wajh: string }[];
}
export interface Fix {
  /** The keys to set (key → wajh). */
  set: Record<string, string>;
  /** It changes the key the user just switched. */
  touchesLast: boolean;
}

/** The page key that supplies a constraint's category: the category's own key, else the first uṣūl key whose
 *  as_base is the category (pack.rs `Judge`). */
function supplier(pack: Pack, cat: string): number {
  const own = pack.keys.findIndex(([k, , kind]) => kind !== "f" && k === cat);
  if (own >= 0) return own;
  return pack.keys.findIndex(([k, , kind]) => kind === "u" && pack.as_base[k] === cat);
}

function wujuhUnder(pack: Pack, choice: Choice): Map<string, string> {
  const ix = pack.keys.map(([name, wujuh]) => {
    let i = 0;
    if (Object.hasOwn(choice, name) && wujuh.includes(choice[name])) i = wujuh.indexOf(choice[name]);
    const tiedTo = pack.tied[name];
    if (tiedTo) {
      const pw = pack.keys.find((k) => k[0] === tiedTo)!;
      const pi = Object.hasOwn(choice, tiedTo) ? pw[1].indexOf(choice[tiedTo]) : 0;
      i = Math.max(0, pi);
    }
    return i;
  });
  stopForm(pack, ix, choice);  // the stop's form, where the choice names none: as `indices`
  const ch = new Map<string, string>();
  pack.keys.forEach(([name, wujuh, kind], n) => { if (kind !== "f") ch.set(name, wujuh[ix[n]]); });
  return ch;
}

/** The violated constraints of a page-restricted choice, each with the keys and wujūh that meet in it. */
export function conflicts(pack: Pack, choice: Choice, ids: readonly string[]): Conflict[] {
  const ch = wujuhUnder(pack, choice);
  return pack.constraints.filter((c) => ids.includes(c.id)).map((c) => ({
    constraint: c,
    parts: c.cats.map((cat) => {
      const i = supplier(pack, cat);
      const key = i >= 0 ? pack.keys[i][0] : cat;
      return { cat, key, wajh: ch.get(key) ?? "?" };
    }),
  }));
}

// --- the whole choice: one choice per rāwī for the whole muṣḥaf -------------------------------------------

/**
 * The choice as every page reads it: each key the catalogue ties to a parent (`tied`: a finer case read with the
 * category it refines, the khulf convention) that the user did not set takes the parent's wajh. Where a page has
 * both, the pack ties them anyway; where it has the finer case alone (Warsh's faʿlā words, `imala_alif_tanith`, on
 * 37 pages without `imala_ya`), the choice of the category reaches them too, instead of their default.
 */
export function wholeChoice(cat: SlimCatalogue, choice: Choice): Record<string, string> {
  const out: Record<string, string> = { ...choice };
  for (const [k, parents] of Object.entries(cat.tied)) {
    if (Object.hasOwn(choice, k)) continue;
    const p = parents.find((x) => Object.hasOwn(choice, x));
    if (p !== undefined) out[k] = choice[p];
  }
  return out;
}

/** A taḥrīr constraint the whole choice breaks, the way it binds (its keys and wujūh there) and the pages. A row of
 *  the whole reading (`relations`) has no binding: `pages` are those where the catalogue's `binds` say it meets on a
 *  page (none for a row whose keys never meet on one). */
export interface GlobalConflict extends Conflict {
  constraint: SlimConstraint & Constraint;
  binding?: Binding;
  pages: number[];
}

/** A binding read as a page pack: the client's own `indices` and `violated` then decide it as on its pages. A
 *  constraint written on the stop's `waqf` key there (`at_stop`) is read with those pages' own rows. */
function bindingPack(cat: SlimCatalogue, c: SlimConstraint, b: Binding): Pack {
  const own = b.at_stop ? { ...c, ...b.at_stop } : c;
  return {
    page: b.pages[0], rawi: cat.rawi, keys: b.keys.map(([k, w]) => [k, w, k === "waqf" ? "w" : "u"]), tied: b.tied, as_base: b.as_base,
    constraints: [own as unknown as Constraint], view: { lines: [] }, var: {},
  };
}

/**
 * Every constraint of the rāwī the whole choice breaks, whatever page is shown. A catalogue with `relations`, as every
 * published one is: its rows on the whole reading (`readingConflicts`), and the rows on the stop on their pages (`binds` with
 * `at_stop`). A catalogue without: every constraint by its `binds` (`bindsConflicts`; equal to "some page refuses it",
 * web/test/global.test.ts).
 */
export function globalConflicts(cat: SlimCatalogue, choice: Choice): GlobalConflict[] {
  if (cat.relations) return [...readingConflicts(cat, choice), ...bindsConflicts(cat, choice, true)];
  return bindsConflicts(cat, choice, false);
}

/**
 * The keys whose default a row of the whole reading can read or move: every uṣūl key, and a farsh word only where a row
 * of the catalogue names it (Khallād's sakt and the ṣād of 1:6:2; data/relations/implications.yaml) or its ways differ on it.
 */
export function judged(cat: SlimCatalogue): (k: SlimKey) => boolean {
  const named = new Set((cat.relations?.rows ?? []).flatMap((r) => r.over.flatMap((p) => [p.key, ...(p.also ?? [])])));
  for (const o of cat.relations?.ways?.over ?? []) for (const k of keysOf(o)) named.add(k);
  return (k) => k.wujuh.length > 0 && (k.kind === "usul" || (k.kind === "farsh" && named.has(k.key)));
}

/**
 * The whole reading's choice (engine/src/validity.rs `whole`): `wholeChoice`, then every `judged` key of the catalogue the
 * choice leaves unset at its first wajh (its default; the engine refuses a catalogue whose row names a key with
 * wujūh that differ by page).
 */
export function readingChoice(cat: SlimCatalogue, choice: Choice): Record<string, string> {
  const out = wholeChoice(cat, choice);
  const reads = judged(cat);
  for (const k of cat.keys) if (reads(k) && !Object.hasOwn(out, k.key)) out[k.key] = k.wujuh[0].wajh;
  return out;
}

/** The first tuple of the positions' (key, wajh) lists, in product order, that `allowed` lacks (else null). */
function firstRefused(per: [string, string][][], allowed: string[][]): [string, string][] | null {
  const pick: [string, string][] = [];
  const go = (j: number): [string, string][] | null => {
    if (j === per.length) {
      const vals = pick.map(([, w]) => w);
      return allowed.some((a) => a.length === vals.length && a.every((w, i) => w === vals[i])) ? null : [...pick];
    }
    for (const kv of per[j]) {
      pick.push(kv);
      const bad = go(j + 1);
      pick.pop();
      if (bad) return bad;
    }
    return null;
  };
  return go(0);
}

/**
 * The rows of the whole reading the choice breaks (mushaf_model/relations.py `check`, scope "reading", its
 * implications): each position reads its key and each `also` key the whole reading's choice has; a row with a
 * position that reads nothing does not bind; else the first tuple (in product order) not in `allowed` refuses it. Then
 * the reading's ways: they bind it as a whole, whatever page is shown, and their refusal has the keys that cannot stand
 * together, no `allowed` (what the ways allow is never written out) and the pages of the ways it is about.
 */
export function readingConflicts(cat: SlimCatalogue, choice: Choice): GlobalConflict[] {
  const rows: RelationRow[] = cat.relations?.rows ?? [];
  const whole = readingChoice(cat, choice);
  const out: GlobalConflict[] = [];
  for (const row of rows) {
    const per = row.over.map((p) => [p.key, ...(p.also ?? [])].filter((k) => Object.hasOwn(whole, k)).map((k) => [k, whole[k]] as [string, string]));
    if (per.some((x) => !x.length)) continue;
    const bad = firstRefused(per, row.allowed);
    if (!bad) continue;
    const c = cat.constraints.enforced.find((x) => x.id === row.id);
    const constraint = { id: row.id, cats: row.over.map((p) => p.key), allowed: row.allowed, cite: c?.cite ?? row.cite, binds: c?.binds ?? [],
      ...(c?.exception ? { exception: true as const } : {}) };
    const pages = [...new Set((c?.binds ?? []).flatMap((b) => b.pages))].sort((a, b) => a - b);
    out.push({ constraint: constraint as unknown as SlimConstraint & Constraint, parts: bad.map(([k, w], j) => ({ cat: row.over[j].key, key: k, wajh: w })), pages });
  }
  const ways = cat.relations?.ways;
  if (ways) {
    const get = (k: string) => (Object.hasOwn(whole, k) ? whole[k] : undefined);
    const first = new Map(cat.keys.map((k) => [k.key, k.wujuh[0]?.wajh]));
    const keys = conflict(ways, get, (k, v) => first.get(k) === v);
    if (keys) {
      const constraint = { id: ways.id, cats: keys, allowed: [], cite: pagesOf(involved(ways, keys, get)), binds: [] };
      out.push({ constraint: constraint as unknown as SlimConstraint & Constraint, parts: keys.map((k) => ({ cat: k, key: k, wajh: whole[k] })), pages: [] });
    }
  }
  return out;
}

/** Each constraint by its `binds` (`stopOnly`: only the bindings on a stop, `at_stop`): every binding read as its
 *  pages read it. */
function bindsConflicts(cat: SlimCatalogue, choice: Choice, stopOnly: boolean): GlobalConflict[] {
  const whole = wholeChoice(cat, choice);
  const out: GlobalConflict[] = [];
  for (const c of cat.constraints.enforced) {
    for (const b of c.binds ?? []) {
      if (stopOnly && !b.at_stop) continue;
      const pk = bindingPack(cat, c, b);
      const pc = pageChoice(pk, whole).choice;
      if (!violated(pk, indices(pk, pc)).length) continue;
      const [cf] = conflicts(pk, pc, [c.id]);
      const own = b.at_stop ? { ...c, ...b.at_stop } : c;  // the rows its pages write on their stop's key
      out.push({ ...cf, constraint: own as SlimConstraint & Constraint, binding: b, pages: b.pages });
    }
  }
  return out;
}

/**
 * The smallest changes that make the whole choice pass: one `allowed` row per broken constraint, set on the
 * constraint's own keys (its `cats`, where the catalogue has them untied; else the key that supplied the category),
 * followed where the change breaks another constraint, kept when no constraint is broken anywhere after. Those that
 * keep the key just switched come first, then those that keep what the user set, then the fewest changes. At most
 * `max`. The reader no longer offers these (src/settle.ts moves the unset keys); test/pack_checks.ts uses them.
 */
export function globalFixes(cat: SlimCatalogue, choice: Choice, lastKey: string | null, max = 4): Fix[] {
  const byKey = new Map(cat.keys.map((k) => [k.key, k]));
  const has = (key: string, w: string) => {
    const k = byKey.get(key);
    return !!k && !k.tied_to && (k.wujuh.some((x) => x.wajh === w) || !!k.wujuh_vary?.some((v) => v.wujuh.includes(w)));
  };
  /** The settings that mend the constraints `set` still breaks, one allowed row per constraint; a fix that breaks
   *  another constraint (Warsh: a badal changed for dhawāt al-yāʾ meets the ʿāriḍ) is followed, `depth` times. */
  const done: Record<string, string>[] = [];
  const seen = new Set<string>();
  const walk = (set: Record<string, string>, depth: number) => {
    const sig = JSON.stringify(Object.entries(set).sort());
    if (seen.has(sig) || seen.size > 4096) return;
    seen.add(sig);
    const cs = globalConflicts(cat, { ...choice, ...set });
    if (!cs.length) { if (Object.keys(set).length) done.push(set); return; }
    if (!depth) return;
    let combos: Record<string, string>[] = [set];
    const ids = new Set<string>();
    for (const cf of cs) {
      if (ids.has(cf.constraint.id)) continue;
      ids.add(cf.constraint.id);
      const next: Record<string, string>[] = [];
      for (const row of cf.constraint.allowed) {
        const add: Record<string, string> = {};
        let ok = true;
        cf.parts.forEach((p, j) => {
          if (p.wajh === row[j]) return;
          const own = byKey.get(p.cat);
          const key = own && !own.tied_to ? p.cat : p.key;
          if (!has(key, row[j])) ok = false;
          else add[key] = row[j];
        });
        if (!ok) continue;
        for (const base of combos) {
          if (Object.entries(add).some(([k, w]) => Object.hasOwn(base, k) && base[k] !== w)) continue;
          next.push({ ...base, ...add });
        }
      }
      combos = next.slice(0, 256);
    }
    for (const c of combos) walk(c, depth - 1);
  };
  walk({}, 3);
  const out: Fix[] = done.map((set) => ({ set, touchesLast: lastKey !== null && Object.hasOwn(set, lastKey) }));
  const own = (f: Fix) => Object.keys(f.set).filter((k) => Object.hasOwn(choice, k)).length;
  out.sort((a, b) => Number(a.touchesLast) - Number(b.touchesLast) || own(a) - own(b) || Object.keys(a.set).length - Object.keys(b.set).length);
  const keep = out.some((f) => !f.touchesLast) ? out.filter((f) => !f.touchesLast) : out;
  return keep.slice(0, max);
}

/** A key some page offers a choice for: switchable, or with more than one wajh on some pages. */
export const offered = (k: SlimKey) => !k.tied_to && (k.switchable || (k.wujuh_vary?.some((v) => v.wujuh.length > 1) ?? false));

/** The wujūh a row shows: on a page, the page's own first (its default first), then the catalogue's that the page
 *  lacks (shown, not offered); off the page, the catalogue's. */
export function rowWujuh(k: SlimKey, here: readonly string[] | null): string[] {
  if (!here) return k.wujuh.map((w) => w.wajh);
  if (k.kind === "waqf") return [...here];
  return [...here, ...k.wujuh.map((w) => w.wajh).filter((w) => !here.includes(w))];
}

/** "2:255:3" → "2:255": the slot's verse, which is Ḥafṣ's (a slot is a spine id). */
export const ayahOf = (slot: string) => slot.split(":").slice(0, 2).join(":");

/** Where a place key is, for its header: the verse in the rāwī's own numbering (the catalogue's `verse`), and Ḥafṣ's
 *  beside it where the two differ ("2:220 (Ḥafṣ 2:219)"); Ḥafṣ's alone when the catalogue gives no `verse`. */
export function placeOf(k: Pick<SlimKey, "slot" | "verse">): string {
  if (!k.slot) return "";
  const hafs = ayahOf(k.slot);
  if (k.verse == null) return hafs;
  const [s, a] = hafs.split(":");
  return String(k.verse) === a ? hafs : `${s}:${k.verse} (Ḥafṣ ${hafs})`;
}

/**
 * Cites as one line, the pages of one book together and in order: "wafi 75, 77-78 · budur 30". A cite with no page
 * stands as it is ("as_hafs": read as Ḥafṣ).
 */
export function citeLine(cites: readonly string[]): string {
  const books = new Map<string, Set<string>>(), bare = new Set<string>();
  for (const c of cites) {
    const m = /^(\S+)\s+(\d.*)$/u.exec(c.trim());
    if (!m) { if (c.trim()) bare.add(c.trim() === "as_hafs" ? "as Ḥafṣ" : c.trim()); continue; }
    const pages = books.get(m[1]) ?? new Set<string>();
    for (const p of m[2].split(/,\s*/u)) pages.add(p);
    books.set(m[1], pages);
  }
  const by = (a: string, b: string) => parseInt(a, 10) - parseInt(b, 10) || a.localeCompare(b);
  return [...[...books].map(([book, pages]) => `${book} ${[...pages].sort(by).join(", ")}`), ...bare].join(" · ");
}
