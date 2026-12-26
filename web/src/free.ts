/**
 * The free layout: letters of any size, in lines as wide as the reader wants, so that a larger letter puts fewer words on a line.
 * Its lines are no print's. The printed page is still the unit it is made of: each page's words are broken into lines alone
 * (`pageLines`), so any page can be opened without the ones before it, and its last line is as full as the others, so that the
 * next page's first line follows it with no seam. Only a sūrah's last line is short, as in a print.
 *
 * With `ayat` each āyah starts a line. A page then has the āyāt that begin on it, whole: the words of the last one are
 * taken from the pages after (`ownAyat`).
 *
 * A screen of the paged reading (`screenFrom`, `screenBefore`) is so many of these lines, from any line on: it can hold the end of one page
 * and the start of the next. The views of its pages are made one (`joinViews`) and set by the same layout as a printed page.
 * No DOM.
 */
import { lineRuns, naturalWidth, type DrawList, type Geometry, type Item, type PageView, type Run, type ViewLine } from "./layout.ts";
import { DEFAULT_TEXT_WIDTH } from "./justify.ts";
import { MARGIN_PX, PAGE_BOTTOM, PAGE_PX, PAGE_TOP } from "./setting.ts";
import type { Shaper } from "./shape.ts";

// --- what the reader sets ----------------------------------------------------------------------------------------

/** `size`: the letters' em, CSS px. `spacing`: from one line to the next, font units. `width`: the text's width, % of the
 *  reading area; null: the area's, up to COLUMN. `pages`: a mark where each printed page begins. `ayat`: each āyah on a new line. */
export interface FreeText { size: number | null; spacing: number; width: number | null; pages: boolean; ayat: boolean }
export const SIZE = { min: 14, max: 120, step: 1.12 } as const;
export const SPACING = { min: 1700, max: 3200, step: 100, usual: 2100 } as const;
export const WIDTH = { min: 40, max: 100, step: 5 } as const;
/** The widest a line is where the reader has set no width, CSS px: a longer one is hard to follow. */
export const COLUMN = 760;
export const DEFAULT_FREE: Readonly<FreeText> = { size: null, spacing: SPACING.usual, width: null, pages: true, ayat: false };

const within = (x: unknown, r: { min: number; max: number }): x is number => typeof x === "number" && x >= r.min && x <= r.max;
/** The stored settings, each the default where it is missing or not a value. */
export function readFree(got: unknown): FreeText {
  const g = (got ?? {}) as Partial<Record<keyof FreeText, unknown>>;
  return {
    size: within(g.size, SIZE) ? g.size : null,
    spacing: within(g.spacing, SPACING) ? g.spacing : SPACING.usual,
    width: within(g.width, WIDTH) ? g.width : null,
    pages: g.pages !== false,
    ayat: g.ayat === true,
  };
}
export const clampSize = (px: number): number => Math.round(Math.min(SIZE.max, Math.max(SIZE.min, px)) * 10) / 10;

/** The text's width in a reading area `area` CSS px wide. */
export const columnOf = (area: number, f: Pick<FreeText, "width">): number =>
  Math.floor(f.width === null ? Math.min(area, COLUMN) : Math.max(Math.min(area, 200), area * f.width / 100));
/** Page px to a font unit on the printed page, as the reader lays it out. */
const UNIT = (PAGE_PX - 2 * MARGIN_PX) / DEFAULT_TEXT_WIDTH;
/** The em, CSS px, of a 15-line page drawn `w` px wide: what a size is said in percent of. */
export const pageEm = (w: number): number => w / PAGE_PX * UNIT * 1000;
/** The size where the reader has set none: half as large again as on a page as wide as a phone, and no more than 40 px. */
export const usualSize = (column: number): number => clampSize(Math.min(40, Math.max(26, pageEm(column) * 1.5)));

/** The size of letters of the "large text" there was before free text, from the page size saved then (`f` times as large as on a page as wide
 *  as the screen, or as 760 px), or null where that was not it. Free text scrolled is what it was, with every page after the last. */
export function largeText(zoom: { mode?: unknown; f?: unknown } | null | undefined, screen: number): number | null {
  const f = zoom?.mode === "wrap" ? zoom.f : null;
  return typeof f === "number" && f >= 1 && f <= 3 ? clampSize(pageEm(Math.min(screen, 760)) * f) : null;
}

/** The geometry of free text, page px: one letter is as large in it as on a printed page of 1,040 px, so every sign and bar
 *  keeps its proportion to the letters, and the width follows from the size. `px`: CSS px to one of its px. `side`: the margins,
 *  CSS px. `rows` lines fill `height` (CSS px) where they are given; else as many lines as there are, `spacing` apart, and nothing over
 *  or under them. */
export function freeGeometry(upem: number, column: number, size: number, spacing: number, side: number, screen?: { height: number; rows: number }): Geometry & { px: number } {
  const px = size / 1000 / UNIT, u = UNIT;
  const pitch = screen ? (screen.height / px - (PAGE_TOP + PAGE_BOTTOM) * u) / screen.rows : spacing * u;
  return {
    width: column / px, marginLeft: side / px, marginRight: side / px, top: screen ? PAGE_TOP * u : 0, bottom: screen ? PAGE_BOTTOM * u : 0,
    lineHeight: pitch, baseline: 0.75, fontSize: u * upem, legendGap: 0, px,
  };
}
/** How many lines a screen `height` CSS px high holds: one at least. */
export function rowsOf(height: number, size: number, spacing: number): number {
  return Math.max(1, Math.floor((height / size * 1000 - PAGE_TOP - PAGE_BOTTOM) / spacing));
}

// --- breaking lines ----------------------------------------------------------------------------------------------

/** A line may be this much wider than the measure: it is set by tightening its spaces and narrowing its letters a little, as
 *  a print's fullest lines are (justify.ts). */
export const OVER = 1.045;
/** A last line shorter than this share of the width stands at its own width. */
const LAST = 0.9;
/** Whether two runs stay on one line: an āyah's end with its last word, a ḥizb sign with the word it stands before. */
const held = (a: Run, b: Run) => b.kind === "ayah" || a.kind === "hizb";

/** Where each line starts (an index into the runs), for lines of `target`, with the least unevenness: the squares of what each
 *  is short of the measure, and more for what it is over it. `full`: the last line counts as the others do; else it may be of
 *  any length. Words held together that are wider than a line have one of their own. */
export function breaks(runs: readonly Run[], space: number, target: number, full = false): number[] {
  const may = runs.map((_, k) => k).filter((k) => k === 0 || !held(runs[k - 1], runs[k]));   // where a line may start
  const n = may.length, cost = new Array<number>(n + 1).fill(Infinity), from = new Array<number>(n + 1).fill(0);
  // the width of runs a to b (not in it): the sum to b less the sum to a, less the gap after the last
  const gap = runs.map((r) => Math.max(space, r.gapMin ?? 0)), sum = [0];
  runs.forEach((r, k) => sum.push(sum[k] + r.advance + gap[k]));
  cost[0] = 0;
  for (let i = 0; i < n; i++) for (let j = i + 1; j <= n; j++) {
    const a = may[i], b = may[j] ?? runs.length, q = (sum[b] - sum[a] - gap[b - 1]) / target;
    if (q > OVER && j > i + 1) break;
    const c = cost[i] + (q > 1 ? 16 * (q - 1) ** 2 : j === n && !full ? 0 : (1 - q) ** 2);
    if (c < cost[j]) { cost[j] = c; from[j] = i; }
  }
  const out: number[] = [];
  for (let j = n; j > 0; j = from[j]) out.unshift(may[from[j]]);
  return out;
}

/** Lines of text, and beside each the printed page its first word is on. */
export interface Lines { lines: ViewLine[]; page: number[] }
export interface BreakOptions {
  /** The measure, font units. */
  target: number;
  /** The text goes on after these items, in the same sūrah: the last line is full. */
  goesOn: boolean;
  ayat: boolean;
}

/** An item and the printed page it is on. */
type Placed = { it: Item; page: number };
/** Running text broken into lines: whole where it goes on, its last line short where it does not; with `ayat`, each āyah so,
 *  its short line at the right. */
function broken(shaper: Shaper, items: readonly Placed[], o: BreakOptions, space: number, out: Lines): void {
  const put = (part: readonly Placed[], full: boolean, start: boolean) => {
    if (!part.length) return;
    const own = part.map((x) => x.it), runs = lineRuns(shaper, { n: 0, type: "text", items: own });
    // an item with nothing to draw (a word this reading has not) goes with the one after it
    const at = runs.map((r) => own.indexOf(r.source ?? r.item));
    const starts = breaks(runs, space, o.target, full);
    if (!starts.length) return;
    starts.forEach((a, k) => {
      const b = starts[k + 1] ?? runs.length, last = b === runs.length, i0 = k ? at[a - 1] + 1 : 0, i1 = last ? own.length : at[b - 1] + 1;
      const w = naturalWidth(runs.slice(a, b), space) / o.target, short = last && !full && w < LAST;
      out.lines.push({ n: 0, type: "text", ...(short ? { width: Math.min(1, w * 1.02), ...(start ? { side: "start" as const } : {}) } : {}), items: own.slice(i0, i1) });
      out.page.push(part[i0].page);
    });
  };
  if (!o.ayat) { put(items, o.goesOn, false); return; }
  let from = 0;
  items.forEach((x, k) => { if (x.it.t === "ayah") { put(items.slice(from, k + 1), false, true); from = k + 1; } });
  put(items.slice(from), o.goesOn, true);
}

/** Lines of views broken anew, the views one after another: the running text at the measure; the sūrah headers and the
 *  basmalahs keep their own lines, and a basmalah the print has in the header gets one. `from`, `to`: only these items
 *  (`ownAyat`). */
export function pageLines(shaper: Shaper, views: readonly PageView[], o: BreakOptions, own?: (k: number, it: Item) => boolean): Lines {
  const space = shaper.shapeWord(" ").advance, out: Lines = { lines: [], page: [] };
  let items: Placed[] = [];
  /** A basmalah, on more than one line where the measure is too short for it. */
  const basmalah = (l: Extract<ViewLine, { type: "basmalah" }>, page: number) => {
    const words = l.text.split(" "), starts = breaks(lineRuns(shaper, l), space, o.target, true);
    starts.forEach((a, k) => { out.lines.push(starts.length > 1 ? { ...l, text: words.slice(a, starts[k + 1]).join(" ") } : l); out.page.push(page); });
  };
  const flush = (goesOn: boolean) => { broken(shaper, items, { ...o, goesOn }, space, out); items = []; };
  views.forEach((v, k) => {
    for (const l of v.lines) {
      if (l.type === "text") { for (const it of l.items) if (!own || own(k, it)) items.push({ it, page: v.page }); continue; }
      if (k) break;   // (a page after gives its first words only, and never past a header)
      flush(false);
      if (l.type === "surah_header" && l.text !== undefined) {
        const { text, ...head } = l;
        out.lines.push(head);
        out.page.push(v.page);
        basmalah({ n: 0, type: "basmalah", surah: l.surah, text }, v.page);
        continue;
      }
      if (l.type === "basmalah") { basmalah(l, v.page); continue; }
      out.lines.push(l);
      out.page.push(v.page);
    }
  });
  flush(o.goesOn);
  out.lines = out.lines.map((l, i) => ({ ...l, n: i + 1 }));
  return out;
}

/** The widest a gap between two words may be opened to fill a line, and what one is opened by where that would not do, font units. */
export const WIDE = 800, EASED = 300;
/** The view with the lines that could be filled only by gaps wider than that (two short words of very large letters) at a width of
 *  their own, at the right; null where `dl`, the view laid out, has none. */
export function eased(view: PageView, dl: Pick<DrawList, "lines">): PageView | null {
  let any = false;
  const lines = view.lines.map((l, i): ViewLine => {
    const d = dl.lines[i];
    if (l.type !== "text" || l.width !== undefined || !d.gaps.length || Math.max(...d.gaps) <= WIDE) return l;
    any = true;
    return { ...l, width: Math.min(1, (d.naturalWidth + EASED * d.gaps.length) / d.target), side: "start" };
  });
  return any ? { ...view, lines } : null;
}

/** The running-text items of a view, in reading order. */
const itemsOf = (v: PageView): Item[] => v.lines.flatMap((l) => (l.type === "text" ? l.items : []));
/** Whether a view's last āyah ends on a page after it. */
export const endsOpen = (v: PageView): boolean => { const all = itemsOf(v); return all.length > 0 && all[all.length - 1].t !== "ayah"; };
/** Which items are of the āyāt that begin on `views[0]`, for `pageLines`: not the end of one begun before it (`opens`), and of the
 *  pages after, the end of its last. */
export function ownAyat(views: readonly PageView[], opens: boolean): (k: number, it: Item) => boolean {
  const own = new Set<Item>();
  const first = itemsOf(views[0]), end = opens ? first.findIndex((it) => it.t === "ayah") : -1;
  if (!opens || end >= 0) {
    for (const it of first.slice(end + 1)) own.add(it);
    if (endsOpen(views[0])) for (const v of views.slice(1)) {
      const all = itemsOf(v), z = all.findIndex((it) => it.t === "ayah");
      for (const it of z < 0 ? all : all.slice(0, z + 1)) own.add(it);
      if (z >= 0) break;
    }
  }
  return (_, it) => own.has(it);
}

/** The lines of another reading of the same page, broken where `as` is: each line begins with the same word, so that two ruwāt side by
 *  side are read line by line. */
export function sameLines(as: Lines, views: readonly PageView[]): Lines {
  const all = views.flatMap((v) => itemsOf(v).map((it) => ({ it, page: v.page })));
  const word = (it: Item) => it.t === "word" || it.t === "empty", at = new Map<string, number>();
  all.forEach((x, k) => { if (word(x.it) && !at.has(x.it.slot)) at.set(x.it.slot, k); });
  // where the text of line k begins in this reading: at its first word, or the ḥizb sign before it
  const start = (l: ViewLine): number | null => {
    const w = l.type === "text" ? l.items.find(word) : undefined;
    let k = w ? at.get(w.slot) : undefined;
    if (k === undefined) return null;
    while (k > 0 && all[k - 1].it.t === "hizb") k--;
    return k;
  };
  const starts = as.lines.map(start), heads = views.flatMap((v) => v.lines.filter((l) => l.type !== "text"));
  const lastWord = [...as.lines].reverse().find((l) => l.type === "text"), lw = lastWord?.type === "text" ? [...lastWord.items].reverse().find(word) : undefined;
  let stop = lw ? (at.get(lw.slot) ?? all.length - 1) + 1 : all.length;
  while (stop < all.length && all[stop].it.t === "ayah") stop++;
  const lines = as.lines.map((l, i): ViewLine => {
    if (l.type !== "text") return l.type === "basmalah" ? l : heads.find((h) => h.type === l.type && h.surah === l.surah) ?? l;
    const a = starts[i], next = starts.slice(i + 1).find((x) => x !== null);
    return a === null ? { ...l, items: [] } : { ...l, items: all.slice(a, next ?? stop).map((x) => x.it) };
  });
  return { lines: lines.map((l, i) => ({ ...l, n: i + 1 })), page: as.page };
}

// --- screens -----------------------------------------------------------------------------------------------------

/** A place in the text: a line of a printed page's lines. */
export interface Place { page: number; line: number }
/** The lines of a page, or null where there is no such page. */
export type LinesOf = (page: number) => Promise<Lines | null>;
/** A screen's lines, by page: `lines[from]` to `lines[to - 1]` of each. */
export interface Part { page: number; from: number; to: number }
export interface Screen { parts: Part[]; next: Place | null }

/** The screen of `rows` lines that begins at `at`. A header is not left at its foot, away from the text it names: it begins the next. */
export async function screenFrom(at: Place, rows: number, of: LinesOf): Promise<Screen> {
  const parts: Part[] = [], all: { page: number; line: number; text: boolean }[] = [];
  let page = at.page, line = at.line, end = false;
  while (all.length < rows) {
    const got = await of(page);
    if (!got) { end = true; break; }
    for (; line < got.lines.length && all.length < rows; line++) all.push({ page, line, text: got.lines[line].type === "text" });
    if (line >= got.lines.length) { page++; line = 0; }
  }
  if (!end) {
    let k = all.length;
    while (k > 0 && !all[k - 1].text) k--;
    if (k > 0 && k < all.length) { ({ page, line } = all[k]); all.length = k; }
    // (a page may hold no line of its own: the next is where there is one)
    for (let got = await of(page); ; got = await of(page)) {
      if (!got) { end = true; break; }
      if (line < got.lines.length) break;
      page++;
      line = 0;
    }
  }
  for (const x of all) {
    const p = parts[parts.length - 1];
    if (p?.page === x.page) p.to = x.line + 1; else parts.push({ page: x.page, from: x.line, to: x.line + 1 });
  }
  return { parts, next: end ? null : { page, line } };
}
/** Where the screen before the one at `at` begins, so that it ends where that one starts; null: there is no line before it. */
export async function screenBefore(at: Place, rows: number, of: LinesOf): Promise<Place | null> {
  let { page, line } = at, back = 0;
  for (;;) {
    if (back + line >= rows) return { page, line: back + line - rows };
    back += line;
    const got = await of(page - 1);
    if (!got) return back ? { page, line: 0 } : null;
    page--;
    line = got.lines.length;
  }
}
/** The line that has the word `slot`, or null; with the header and the basmalah over it where it is a sūrah's first line. */
export function lineOf(got: Pick<Lines, "lines">, slot: string): number | null {
  let k = got.lines.findIndex((l) => l.type === "text" && l.items.some((it) => it.slot === slot));
  if (k < 0) return null;
  if (slot.endsWith(":1:1")) while (k > 0 && got.lines[k - 1].type !== "text") k--;
  return k;
}
/** The first word of lines `from` on. */
export function firstSlot(lines: readonly ViewLine[]): string | null {
  for (const l of lines) if (l.type === "text") for (const it of l.items) if (it.t === "word") return it.slot;
  return null;
}

// --- the views of several pages as one ---------------------------------------------------------------------------

/** A page's rule ids are its own: made different from every other page's, so that the pages' words can stand in one view. */
export function numbered(v: PageView): PageView {
  const id = (n: number) => v.page * 100_000 + n;
  return {
    ...v,
    rules: v.rules.map((r) => ({ ...r, id: id(r.id) })),
    lines: v.lines.map((l) => (l.type !== "text" ? l : {
      ...l,
      items: l.items.map((it) => (it.t !== "word" || !(it.marks || it.bars) ? it : {
        ...it, ...(it.marks ? { marks: it.marks.map((m) => ({ ...m, rule: id(m.rule) })) } : {}), ...(it.bars ? { bars: it.bars.map(id) } : {}),
      })),
    })),
  };
}
/** Views of pages (`numbered`) as one, of these lines: the first page's in all else, its `ref` the first word's. */
export function joinViews(views: readonly PageView[], lines: readonly ViewLine[]): PageView {
  const [v] = views, ruku = views.map((x) => x.ruku).filter((r) => r !== undefined), first = firstSlot(lines);
  const here = new Set(lines.flatMap((l) => (l.type === "text" ? l.items.map((it) => it.slot.replace(/[a-h]$/, "")) : [])));
  const marks = Object.fromEntries(ruku.flatMap((r) => Object.entries(r.marks)).filter(([slot]) => here.has(slot)));
  return {
    ...v,
    ref: first ?? v.ref,
    lines: lines.map((l, i) => ({ ...l, n: i + 1 })),
    rules: views.length > 1 ? views.flatMap((x) => x.rules) : v.rules,
    notes: views.flatMap((x) => x.notes),
    ...(ruku.length ? { ruku: { ...ruku[0], marks } } : {}),
  };
}
/** `lines` with each item as `views` have it: the lines are broken on the page as drawn, and its words are wanted as the engine wrote them. */
export function asWritten(lines: readonly ViewLine[], views: readonly PageView[]): ViewLine[] {
  const own = new Map<string, Item>();
  for (const v of views) for (const it of itemsOf(v)) own.set(`${it.t} ${it.slot}`, it);
  return lines.map((l) => (l.type !== "text" ? l : { ...l, items: l.items.map((it) => own.get(`${it.t} ${it.slot}`) ?? it) }));
}
