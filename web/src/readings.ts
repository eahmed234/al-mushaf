/**
 * The readings as the site publishes them (docs/packs.md; web/scripts/shelve.ts writes them), and the page packs, stops and
 * madd places the reader works with, put together from them.
 *
 * A word is read the same whatever page it is printed on, and most words are read the same by most of the twenty. So the
 * words are published once, for every page layout and every rāwī together:
 *
 *   text   the words of a part of the muṣḥaf: each different way a word is read stands once in `words`, and each rāwī has
 *          a number into it for every word
 *   stop   the stops on the words of the same part, in the same way
 *   pages  of one layout: the lines of its pages, the options each rāwī has on each, and the few words a page's edge
 *          changes (`fix`)
 *
 * `Readings` gives back what the engine built, page by page (`Pack`, `StopBundle`, `MaddSide`); the publish decodes every page of
 * every rāwī again and fails where one is not the page that was built. Knows no qirāʾāt rule.
 */
import type { BuildStamp, Constraint, IndexFile, KeyKind, Pack, PackItem, PackLine } from "./pack.ts";
import type { StopBundle, StopPage, StopRow } from "./stops.ts";
import type { MaddSide } from "./madd.ts";

/** The schema of everything under `data/v{N}/`. A client reads its own schema's folder and no other. */
export const DATA_SCHEMA = 6;
export const dataPath = (schema: number = DATA_SCHEMA) => `data/v${schema}/`;
/** The tree of the readings beside the twenty (docs/packs.md, "The readings beside the twenty"): the same form, apart, so
 *  that a client that does not ask for it neither fetches nor stores anything of it. */
export const waysPath = (schema: number = DATA_SCHEMA) => `data/v${schema}-ways/`;

// --- the files ---------------------------------------------------------------------------------------------------------

type Json = Record<string, unknown>;
/** A part of the muṣḥaf: how many words it has, and its two files. */
export interface PartEntry { words: number; text: IndexFile; stop: IndexFile }
export interface LayoutEntry {
  /** The files of its pages, each with its first and last page. */
  pages: (IndexFile & { pages: [first: number, last: number] })[];
  /** Each rāwī's options over the layout's pages (src/options.ts `Catalogue`). */
  options: Record<string, IndexFile>;
}
/** A reading beside the twenty: `of`, the rāwī it is of; `name`, the set of ways it is read by; `base`, what his own
 *  reading is by. */
export interface BesideReading { id: string; of: string; experimental: boolean; name: { en: string; ar: string }; base: { en: string; ar: string } }
/** `data/v6/index.json`: every file there is, so that no two of them can be of different builds. */
export interface DataIndex {
  schema: number;
  build?: BuildStamp;
  /** What every page view says of the font and the rukūʿ marks. */
  font: unknown;
  ruku: Json;
  /** The lengths of a madd by name, in alifs (engine/src/madd_place.rs `ALIFS`). */
  alifs: Record<string, number>;
  /** What every page view of a rāwī says: his numbering, the print his signs are from. */
  ruwat: Record<string, { ayah_count: string; signs: unknown }>;
  /** In the tree of the readings beside the twenty, those of `ruwat`; the twenty's index has none. */
  readings?: BesideReading[];
  parts: PartEntry[];
  layouts: Record<string, LayoutEntry>;
  /** What is of no layout: the verses of the two poems, and the search's words (none in a tree without the search). */
  more: { shawahid: IndexFile; search?: IndexFile };
}

/** Every file an index lists. */
export const indexFiles = (i: DataIndex): IndexFile[] => [
  ...i.parts.flatMap((p) => [p.text, p.stop]),
  ...Object.values(i.layouts).flatMap((l) => [...l.pages, ...Object.values(l.options)]),
  i.more.shawahid, ...(i.more.search ? [i.more.search] : []),
];

/** A word item without its slot, and its rules as numbers into the file's `rules`. A rule named by an item (`marks`, `bars`,
 *  `notes`) is its place among the word's own, or "N#place" for a word N words away, or the full "slot#place". */
type Short = Json;
/** A word as a rāwī reads it: the item; the options it depends on (numbers into `keys`) with its item by their values;
 *  its madd rows by its text: [the rule's place or null, a number into `madds`, the letter's start and end]. */
type Word = [item: Short, vary: [keys: number[], table: Record<string, Short>] | 0, madd: Record<string, (number | null)[][]> | 0];
export interface TextFile {
  schema: number;
  /** The part's words: a slot and how many follow it by number in its āyah, itself included. */
  slots: [slot: string, n: number][];
  rules: Json[];
  keys: string[];
  madds: [cat: string, wajh: string][];
  words: Word[];
  /** `w`: by word of `slots`, a number into `words`, -1 where he has no such word; `ends`: the word and the number of each
   *  āyah that ends; `hizb`: the words a ḥizb sign stands before. */
  ruwat: Record<string, { w: number[]; ends: number[]; hizb: number[] }>;
}

/** Items a stop redraws: how far each word is from the stopped one (or its slot, in another part), and its number in `items`. */
type Redrawn = (number | string)[];
export interface StopFile {
  schema: number;
  names: Pick<StopBundle, "labels" | "rule_names" | "starts" | "by_names" | "ends" | "way_labels" | "why">;
  keys: StopBundle["keys"];
  ways: NonNullable<StopBundle["ways"]>;
  rules: Json[];
  items: Short[];
  /** The rows (`StopRow`), with `Redrawn` in place of {slot: item}. */
  rows: Json[];
  ruwat: Record<string, number[]>;
}

/** What a page of a layout has for one rāwī: his options there (numbers into `keys`), a number into `judged`, and what the
 *  parts do not say of this page. */
export type RawiPage = [keys: number[], judged: number, own?: PageOwn];
export interface PageOwn {
  /** `Pack.before` and `after`, null where the page has none though the word beside it is of the same āyah. */
  before?: string | null;
  after?: string | null;
  /** Words the page reads otherwise than the part: [item, vary (its options by name), madd rows], null for one as in the part. */
  fix?: Record<string, [item: PackItem | null, vary: [string[], Record<string, PackItem>] | 0 | null, madd: MaddSide["places"][string] | 0 | null]>;
  /** Stops of this page that are not the part's, `b` and `m` with them: with the items themselves in place of numbers. */
  stops?: { rows?: Record<string, Json | null>; b?: [string, Json] | null; m?: [string, string, Json][] };
}
export interface PageFile {
  schema: number;
  layout: string;
  keys: [name: string, wujuh: string[], kind: KeyKind][];
  judged: { tied: Record<string, string>; as_base: Record<string, string>; constraints: Constraint[] }[];
  pages: Record<string, {
    /** Its first word: the part and the place there; `words`: how many it has. */
    at: [part: number, word: number];
    words: number;
    /** The lines, `items` a number: how many words. */
    lines: (Json & { items?: number })[];
    ruku: Json;
    ruwat: Record<string, RawiPage>;
  }>;
}

// --- small steps, shared with the writer ---------------------------------------------------------------------------------

export const slotsOf = (f: Pick<TextFile, "slots">): string[] => f.slots.flatMap(([s, n]) => {
  if (n === 1) return [s];
  const cut = s.lastIndexOf(":") + 1, from = +s.slice(cut);
  return Array.from({ length: n }, (_, i) => s.slice(0, cut) + (from + i));
});
const arabic = (n: number) => String(n).replace(/\d/g, (d) => String.fromCharCode(0x660 + +d));
export const ayahItem = (n: number, slot: string): PackItem => ({ t: "ayah", n, slot, text: `\u06dd${arabic(n)}` });
export const hizbItem = (slot: string): PackItem => ({ t: "hizb", slot, text: "\u06de" });

/** An item (or a stop's change to one) from its short form, on the word `at` of `slots`. */
export function full(x: Short, rules: readonly Json[], slots: readonly string[], at: number): Json {
  const named = (r: unknown) => {
    if (typeof r === "number") return `${slots[at]}#${r}`;
    const [w, k] = (r as string).split("#");
    return w.includes(":") ? (r as string) : `${slots[at + +w]}#${k}`;
  };
  const out: Json = { ...x };
  if (Array.isArray(x.rules)) out.rules = x.rules.map((r) => rules[r as number]);
  if (Array.isArray(x.marks)) out.marks = (x.marks as { rule: unknown }[]).map((m) => ({ ...m, rule: named(m.rule) }));
  if (Array.isArray(x.bars)) out.bars = x.bars.map(named);
  if (Array.isArray(x.notes)) out.notes = (x.notes as Json[]).map((n) => ({ ...n, rule: named(n.rule) }));
  return out;
}

/** A row's items by slot go through `f`: every place a stop row has them. */
export function mapRow(row: Json, f: (items: any) => unknown): Json {
  const out: Json = { ...row }, third = (xs: unknown) => (xs as [unknown, unknown, unknown][]).map(([a, b, c]) => [a, b, c && f(c)]);
  if (row.f) out.f = third(row.f);
  if (row.n) out.n = third(row.n);
  if (row.o) { const [key, values] = row.o as [string, unknown]; out.o = [key, third(values)]; }
  return out;
}

/** The word's text with its pause sign and no sajdah sign, as a page beside it names it (`Pack.before`, `after`). */
export function spoken(x: { text?: unknown; pause?: unknown }): string | undefined {
  if (typeof x.text !== "string") return undefined;
  const p = x.pause as { mark: string; at: number } | undefined;
  if (!p) return x.text;
  const cs = Array.from(x.text);
  return cs.slice(0, p.at).join("") + p.mark + cs.slice(p.at).join("");
}

/** The options of a word by the page's own order of them, its table with them: what the page's `var` has of it. */
function varOf(names: string[], table: Record<string, PackItem>, place: Map<string, number>): [number[], Record<string, PackItem>] {
  const at = names.map((n) => place.get(n) ?? -1), order = at.map((_, i) => i).sort((a, b) => at[a] - at[b]);
  if (order.every((x, i) => x === i)) return [at, table];
  const turned = Object.entries(table).map(([k, v]) => { const xs = k.split("."); return [order.map((i) => xs[i]).join("."), v]; });
  return [order.map((i) => at[i]), Object.fromEntries(turned)];
}

// --- the pages -----------------------------------------------------------------------------------------------------------

/** Gives a file of the index by its name there. */
export type ReadFile = <T>(file: string) => Promise<T>;
interface Part { file: TextFile; slots: string[]; ends: Map<string, Map<number, number>>; hizb: Map<string, Set<number>> }
/** The words of a page: each its part and its place in it. */
type At = [part: number, word: number];
export interface PageData { pack: Pack; side: MaddSide }

export class Readings {
  readonly index: DataIndex;
  readonly layout: string;
  private readonly read: ReadFile;
  private readonly pagesMade = new Map<string, Promise<PageData | null>>();
  private readonly stopsMade = new WeakMap<Pack, Promise<{ bundle: StopBundle; page: StopPage }>>();
  private readonly partsRead = new Map<number, Promise<Part>>();
  private readonly filesRead = new Map<string, Promise<unknown>>();

  /** `read`: a file by its name in the index, from the site or the app's store. */
  constructor(index: DataIndex, layout: string, read: ReadFile) {
    if (!index.layouts[layout]) throw new Error(`the readings have no layout ${layout}`);
    this.index = index;
    this.layout = layout;
    this.read = read;
  }

  /** The first and last page of the layout. */
  get span(): [first: number, last: number] {
    const p = this.index.layouts[this.layout].pages;
    return [p[0].pages[0], p[p.length - 1].pages[1]];
  }
  get ruwat(): string[] { return Object.keys(this.index.ruwat); }

  /** A file, asked for once; a failure is forgotten, so that asking again tries again. */
  private file<T>(name: string): Promise<T> {
    let p = this.filesRead.get(name) as Promise<T> | undefined;
    if (!p) {
      this.filesRead.set(name, (p = this.read<T>(name)));
      p.catch(() => this.filesRead.delete(name));
    }
    return p;
  }
  catalogue<T>(rawi: string): Promise<T> { return this.file<T>(this.index.layouts[this.layout].options[rawi].file); }

  private part(i: number): Promise<Part> {
    let p = this.partsRead.get(i);
    if (!p) {
      p = this.file<TextFile>(this.index.parts[i].text.file).then((file) => ({ file, slots: slotsOf(file), ends: new Map(), hizb: new Map() }));
      this.partsRead.set(i, p);
      p.catch(() => this.partsRead.delete(i));
    }
    return p;
  }
  private async pageFile(page: number): Promise<PageFile | null> {
    const e = this.index.layouts[this.layout].pages.find((x) => page >= x.pages[0] && page <= x.pages[1]);
    return e ? this.file<PageFile>(e.file) : null;
  }
  /** The words of a page and the parts they are in. */
  private words([part, word]: At, n: number): { at: At[]; parts: number[] } {
    const at: At[] = [], parts = [part];
    for (let i = 0; i < n; i++, word++) {
      if (word === this.index.parts[part].words) { parts.push(++part); word = 0; }
      at.push([part, word]);
    }
    return { at, parts };
  }

  /** The files a page is made of, by name: what to fetch ahead for it. */
  async filesOf(page: number): Promise<string[]> {
    const f = await this.pageFile(page), pg = f?.pages[page];
    return pg ? this.words(pg.at, pg.words).parts.map((i) => this.index.parts[i].text.file) : [];
  }

  /** A rāwī's page: its pack, and where its madd signs sit. Null: no such page. The same page is the same object each time. */
  page(rawi: string, page: number): Promise<PageData | null> {
    const id = `${rawi}/${page}`;
    let p = this.pagesMade.get(id);
    if (!p) {
      this.pagesMade.set(id, (p = this.make(rawi, page)));
      p.catch(() => this.pagesMade.delete(id));
    }
    return p;
  }
  async pack(rawi: string, page: number): Promise<Pack | null> { return (await this.page(rawi, page))?.pack ?? null; }

  private async make(rawi: string, page: number): Promise<PageData | null> {
    const file = await this.pageFile(page), pg = file?.pages[page], his = pg?.ruwat[rawi];
    if (!file || !pg || !his) return null;
    const { at, parts } = this.words(pg.at, pg.words);
    const got = new Map(await Promise.all(parts.map(async (i) => [i, await this.part(i)] as const)));
    return assemble(this.index, file, page, rawi, at, got);
  }

  /** The stops on a page's words, as a bundle of that page alone. */
  stops(pack: Pack): Promise<{ bundle: StopBundle; page: StopPage }> {
    let p = this.stopsMade.get(pack);
    if (!p) {
      this.stopsMade.set(pack, (p = this.makeStops(pack)));
      p.catch(() => this.stopsMade.delete(pack));
    }
    return p;
  }
  private async makeStops(pack: Pack) {
    const file = await this.pageFile(pack.page), pg = file?.pages[pack.page];
    if (!pg) throw new Error(`the readings have no page ${pack.page}`);
    const { at, parts } = this.words(pg.at, pg.words);
    const got = new Map(await Promise.all(parts.map(async (i) => [i, { slots: (await this.part(i)).slots, stop: await this.file<StopFile>(this.index.parts[i].stop.file) }] as const)));
    return assembleStops(pg.ruwat[pack.rawi]?.[2], pack, at, got);
  }
}

/** A page put together from its layout's file and its parts. */
export function assemble(index: DataIndex, file: PageFile, page: number, rawi: string, at: readonly At[], parts: ReadonlyMap<number, Part>): PageData {
  const pg = file.pages[page], [keyed, judged, own = {}] = pg.ruwat[rawi];
  const keys = keyed.map((k) => file.keys[k]), place = new Map(keys.map((k, i) => [k[0], i]));
  const variants: Pack["var"] = {}, places: MaddSide["places"] = {}, lines: PackLine[] = [];
  let next = 0, first = "", last = "";
  for (const { items: count, ...line } of pg.lines) {
    if (count === undefined) { lines.push(line as unknown as PackLine); continue; }
    const items: PackItem[] = [];
    for (let i = 0; i < count; i++) {
      const [n, w] = at[next++], part = parts.get(n)!, slot = part.slots[w], his = part.file.ruwat[rawi], num = his.w[w];
      if (num < 0) continue;
      const [short, vary, madd] = part.file.words[num], fix = own.fix?.[slot];
      const item = (x: Short) => ({ t: "word", slot, ...full(x, part.file.rules, part.slots, w) }) as PackItem;
      if (hizbOf(part, rawi).has(w)) items.push(hizbItem(slot));
      const word = fix?.[0] ?? item(short);
      items.push(word);
      if (!word.added) { first ||= slot; last = slot; }   // (a page is named by the words of the muṣḥaf)
      const v = fix?.[1] ?? (vary && [vary[0].map((k) => part.file.keys[k]), Object.fromEntries(Object.entries(vary[1]).map(([k, x]) => [k, item(x)]))]);
      if (v) variants[slot] = varOf(v[0] as string[], v[1] as Record<string, PackItem>, place);
      const m = fix?.[2] ?? (madd && Object.fromEntries(Object.entries(madd).map(([text, rows]) => [text, rows.map(([i, k, a, b]) =>
        ({ i, cat: part.file.madds[k!][0], wajh: part.file.madds[k!][1], cp: a === undefined ? null : [a, b] }))])));
      if (m) places[slot] = m as MaddSide["places"][string];
      const end = endsOf(part, rawi).get(w);
      if (end !== undefined) items.push(ayahItem(end, slot));
    }
    lines.push({ ...line, items } as unknown as PackLine);
  }
  const { ayah_count, signs } = index.ruwat[rawi];
  const view = { schema: 5, rawi, layout: file.layout, page, ref: `${first}-${last}`, ayah_count, font: index.font, signs, ruku: { ...index.ruku, marks: pg.ruku }, lines };
  const pack: Pack = { page, rawi, keys, ...file.judged[judged], view: view as Pack["view"], var: variants };
  // the words beside the page, where they are of the same āyah: from the parts at hand, else given
  const beside = (side: "before" | "after") => {
    if (own[side] !== undefined) return own[side] ?? undefined;
    return neighbour(rawi, at, parts, side);
  };
  const before = beside("before"), after = beside("after");
  if (before !== undefined) pack.before = before;
  if (after !== undefined) pack.after = after;
  return { pack, side: { alifs: index.alifs, places } };
}

/** The word before a page's first or after its last, where it is of the same āyah in the rāwī's numbering and its part is at hand. */
export function neighbour(rawi: string, at: readonly At[], parts: ReadonlyMap<number, Part>, side: "before" | "after"): string | undefined {
  const step = side === "before" ? -1 : 1;
  let [n, w] = side === "before" ? at[0] : at[at.length - 1];
  const part = parts.get(n)!, his = part.file.ruwat[rawi], ends = endsOf(part, rawi), surah = (x: number) => part.slots[x].split(":", 1)[0];
  const from = w;
  if (step > 0 && ends.has(w)) return undefined;
  do { w += step; if (w < 0 || w >= part.slots.length || surah(w) !== surah(from)) return undefined; if (step < 0 && ends.has(w)) return undefined; } while (his.w[w] < 0);
  return spoken(part.file.words[his.w[w]][0]);
}

const endsOf = (p: Part, rawi: string) => {
  let m = p.ends.get(rawi);
  if (!m) { m = new Map(); const e = p.file.ruwat[rawi].ends; for (let i = 0; i < e.length; i += 2) m.set(e[i], e[i + 1]); p.ends.set(rawi, m); }
  return m;
};
const hizbOf = (p: Part, rawi: string) => {
  let s = p.hizb.get(rawi);
  if (!s) p.hizb.set(rawi, (s = new Set(p.file.ruwat[rawi].hizb)));
  return s;
};

/** A page's stops, its items numbered for it alone. */
export function assembleStops(own: PageOwn | undefined, pack: Pack, at: readonly At[], parts: ReadonlyMap<number, { slots: string[]; stop: StopFile }>): { bundle: StopBundle; page: StopPage } {
  const on = new Set<string>(), items: Json[] = [];
  for (const [n, w] of at) on.add(parts.get(n)!.slots[w]);
  const put = (x: Json) => items.push(x) - 1;
  const literal = (row: Json) => mapRow(row, (xs: Record<string, Json>) => Object.fromEntries(Object.entries(xs).map(([s, x]) => [s, put(x)]))) as unknown as StopRow;
  const stops: Record<string, StopRow> = {};
  // (the tables of a row's numbers are of its part: a page over two parts has the second's after the first's)
  const first = parts.get(at[0][0])!.stop, keys = [...first.keys], ways = [...first.ways], shift = new Map<number, [number, number]>();
  for (const [n, p] of parts) {
    if (p.stop === first) { shift.set(n, [0, 0]); continue; }
    shift.set(n, [keys.length, ways.length]);
    keys.push(...p.stop.keys);
    ways.push(...p.stop.ways);
  }
  const rowOf = ([n, w]: At): StopRow | null => {
    const { slots, stop } = parts.get(n)!, r = stop.ruwat[pack.rawi][w];
    if (r < 0) return null;
    const row = mapRow(stop.rows[r], (xs: Redrawn) => {
      const out: Record<string, number> = {};
      for (let i = 0; i < xs.length; i += 2) {
        const x = typeof xs[i] === "number" ? w + (xs[i] as number) : slots.indexOf(xs[i] as string), s = x < 0 ? (xs[i] as string) : slots[x];
        // (what a stop changes on another page is not of this one)
        if (on.has(s)) out[s] = put(full(stop.items[xs[i + 1] as number], stop.rules, slots, x < 0 ? w : x));
      }
      return out;
    });
    return moved(row as unknown as StopRow, shift.get(n)!);
  };
  const given = own?.stops, rows = given?.rows ?? {};
  for (const x of at) {
    const slot = parts.get(x[0])!.slots[x[1]], row = Object.hasOwn(rows, slot) ? rows[slot] && literal(rows[slot]!) : rowOf(x);
    if (row) stops[slot] = row;
  }
  const page = { stops } as StopPage;
  // the word before the page in its sūrah: of its stop the forms alone, as far as the page has them
  const [n, w] = at[0], p = parts.get(n)!, surah = (x: number) => p.slots[x].split(":", 1)[0];
  let was = w - 1;
  while (was >= 0 && p.stop.ruwat[pack.rawi][was] < 0) was--;
  if (given?.b !== undefined) { if (given.b) page.b = [given.b[0], literal(given.b[1])]; }
  else if (was >= 0 && surah(was) === surah(w)) page.b = [p.slots[was], { f: rowOf([n, was])!.f }];
  if (given?.m) page.m = given.m.map(([a, b, xs]) => [a, b, Object.fromEntries(Object.entries(xs).map(([s, x]) => [s, put(x as Json)]))]);
  return { bundle: { ...first.names, rawi: pack.rawi, layout: pack.view.layout as string, items, keys, ways, pages: { [pack.page]: page } } as StopBundle, page };
}

/** A row whose numbers into `keys` and `ways` are moved on. */
function moved(row: StopRow, [k, w]: [number, number]): StopRow {
  if (!k && !w) return row;
  return {
    ...row,
    ...(row.k ? { k: row.k.map((x) => x + k) } : {}),
    ...(row.w ? { w: row.w.map((x) => (x === null ? null : x + w)) } : {}),
    ...(row.l ? { l: [row.l[0], row.l[1].map(([a, x]) => [a, x + w])] } : {}),
  };
}
