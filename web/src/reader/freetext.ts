/** Free text: the words set to the screen's width, chunk by chunk (src/free.ts has the setting of lines). */
import type { PageView, Geometry, LayoutOptions } from "../layout.ts";
import { fitDigitalKhatt, fitMadina, LINE_PITCH } from "../justify.ts";
import { wordsToMark, stopMarks } from "../stopmarks.ts";
import { columnOf, usualSize, rowsOf, freeGeometry, endsOpen, numbered, pageLines, ownAyat, sameLines, joinViews, asWritten, lineOf, screenFrom, screenBefore, type Lines, type Part, type Place } from "../free.ts";
import { Recent } from "../prepared.ts";
import { PAGE_MARKS } from "../theme.ts";
import * as mg from "../margin.ts";
import { phone, DEV, rawiSel, fitSel } from "./dom.ts";
import type { Reading, Section, Spread, Goal } from "./types.ts";
import { state } from "./state.ts";
import { settings, allPages, defaultOf, loadPack, catalogues, loadCat, readingsOf } from "./book.ts";
import { column, short } from "./sheet.ts";

/** What this asks of the rest of the reader. */
export interface FreetextDeps {
  area: (n: number) => { W: number; H: number; };
  areaKey: () => string;
  compared: (rs: Reading[]) => void;
  draw: () => Promise<void>;
  drawIn: (r: Reading, view: PageView, geometry: Geometry, more: Partial<LayoutOptions>) => void;
  dressed: (r: Reading) => PageView;
  headRoom: (w: number, pages: number) => number;
  keyFor: (page: number, line?: number) => string;
  layOut: (rs: Reading[]) => number;
  noteDrawn: () => void;
  outerMargin: (quarters?: number) => number;
  paint: (turning?: boolean, come?: string, ahead?: Section[] | undefined) => void;
  pitchHere: (pages: number) => number;
  prepareAround: () => void;
  quarterColumn: (size?: number, white?: number) => number;
  read: (rawi: string, page: number) => Promise<Reading>;
  scrolling: () => boolean;
  shown: () => Reading[];
}
let area: FreetextDeps["area"];
let areaKey: FreetextDeps["areaKey"];
let compared: FreetextDeps["compared"];
let draw: FreetextDeps["draw"];
let drawIn: FreetextDeps["drawIn"];
let dressed: FreetextDeps["dressed"];
let headRoom: FreetextDeps["headRoom"];
let keyFor: FreetextDeps["keyFor"];
let layOut: FreetextDeps["layOut"];
let noteDrawn: FreetextDeps["noteDrawn"];
let outerMargin: FreetextDeps["outerMargin"];
let paint: FreetextDeps["paint"];
let pitchHere: FreetextDeps["pitchHere"];
let prepareAround: FreetextDeps["prepareAround"];
let quarterColumn: FreetextDeps["quarterColumn"];
let read: FreetextDeps["read"];
let scrolling: FreetextDeps["scrolling"];
let shown: FreetextDeps["shown"];

// --- free text: letters of any size in lines of the reader's own (src/free.ts) ----------------------------------------------

/** What free text is set in, now: the column and the letters, CSS px; the lines of a screen where the pages are turned. */
interface Frame { column: number; size: number; rows: number; high: number; target: number; geometry: ReturnType<typeof freeGeometry> }
export function frameNow(): Frame {
  const n = state.cmpRawi && !phone() ? 2 : 1, { W, H } = area(n), tx = settings.text, scroll = scrolling();
  const edge = scroll || phone() ? 0 : 2;   // (a page's border: 1 px on each side)
  const box = columnOf(W, tx), column = box - edge, size = tx.size ?? usualSize(box);
  const high = Math.floor(H - headRoom(box, DEV ? 2 : n) - edge), rows = scroll ? 0 : rowsOf(high, size, tx.spacing);
  const side = tx.pages ? Math.max(22, column * 0.03) : Math.max(8, column * 0.02);
  const g = freeGeometry(state.shaper.upem, column, size, tx.spacing, side, scroll ? undefined : { height: high, rows });
  const quarterCol = quarterColumn(g.fontSize, g.marginRight), outer = outerMargin(quarterCol);
  const geometry = { ...g, width: g.width - outer, outer, quarterCol, outerOn: "left" as const };
  return { column: box, size, rows, high, target: (geometry.width - geometry.marginLeft - geometry.marginRight) * state.shaper.upem / geometry.fontSize, geometry };
}

/** A printed page's words in free lines, for each rāwī shown: `rs` the readings its words are of (the page's, and where each āyah has a line of its own
 *  those its last āyah goes on to), `views` the same as drawn, `begins` the line on which a page starts. */
interface Chunk { page: number; rs: Reading[][]; views: PageView[][]; lines: Lines[]; begins: { line: number; page: number }[] }
const chunks = new Recent<Promise<Chunk | null>>(24);
/** What of a stop asked for or read over changes how the pages near `page` are drawn. */
export const stopState = (page: number): string => {
  const near = (p: number) => Math.abs(p - page) <= (settings.free ? 3 : 0);
  return JSON.stringify([state.stop && near(state.stop.page) ? [state.stop.rawi, state.stop.slot, state.stop.form, state.stop.start, state.stop.value] : 0, state.readOver && near(state.readOver.page) ? [state.readOver.rawi, ...state.readOver.slots] : 0]);
};
/** Where the page `d` after `page` is, or undefined. */
export const pageBeside = (page: number, d: number): number | undefined => { const ps = allPages, k = ps.indexOf(page); return k < 0 ? undefined : ps[k + d]; };
/** A page as every rāwī's options leave it alone: for where its āyāt and its sūrahs begin and end. */
export async function plainView(rawi: string, page: number | undefined): Promise<PageView | null> {
  if (page === undefined) return null;
  return defaultOf(await loadPack(rawi, page));
}
export function chunkOf(page: number): Promise<Chunk | null> {
  if (!allPages.includes(page)) return Promise.resolve(null);
  const key = `${keyFor(page)}${stopState(page)}`, had = chunks.get(key);
  if (had) return had;
  const made = makeChunk(page);
  chunks.set(key, made);
  made.catch(() => chunks.delete(key));   // (a page that did not load is tried again)
  return made;
}
async function makeChunk(page: number): Promise<Chunk> {
  const own = rawiSel.value, other = state.cmpRawi, { target } = frameNow(), { ayat } = settings.text;
  const rs = [await read(own, page)];
  await Promise.all([own, other].map((r) => r && (catalogues.get(r) ?? loadCat(r))));
  let goesOn = false, opens = false;
  if (ayat) {
    const before = await plainView(own, pageBeside(page, -1));
    opens = !!before && endsOpen(before);
    const more = (v: PageView, k: number) => (k ? !v.lines.some((l) => l.type === "text" && l.items.some((it) => it.t === "ayah")) : endsOpen(v));
    for (let next = pageBeside(page, 1); next !== undefined && more(rs[rs.length - 1].view, rs.length - 1); next = pageBeside(next, 1)) rs.push(await read(own, next));
  } else goesOn = endsOpen(rs[0].view) || (await plainView(own, pageBeside(page, 1)))?.lines[0].type === "text";
  const views = rs.map((r) => numbered(dressed(r)));
  const lines = pageLines(state.shaper, views, { target, goesOn, ayat }, ayat ? ownAyat(views, opens) : undefined);
  const out: Chunk = { page, rs: [rs], views: [views], lines: [lines], begins: [] };
  views.forEach((v, k) => {
    const [l] = v.lines, first = l.type === "text" ? l.items[0] : null;
    const line = first ? lines.lines.findIndex((x) => x.type === "text" && x.items.includes(first)) : k ? -1 : lines.page.indexOf(v.page);
    if (line >= 0) out.begins.push({ line, page: v.page });
  });
  if (other) {
    const beside = await Promise.all(rs.map((r) => read(other, r.page))), drawn = beside.map((r) => numbered(dressed(r)));
    rs.forEach((r, k) => compared([r, beside[k]]));
    out.rs.push(beside);
    out.views.push(drawn);
    out.lines.push(sameLines(lines, drawn));
  }
  return out;
}
/** Lines of chunks as one drawing, for each rāwī shown. */
export function compose(cs: readonly Chunk[], parts: readonly Part[], geometry: Frame["geometry"]): Reading[] {
  const of = parts.map((p) => cs.find((c) => c.page === p.page)!);
  const out = of[0].rs.map((_, i): Reading => {
    const lines = parts.flatMap((p, k) => of[k].lines[i].lines.slice(p.from, p.to)), first = of[0].lines[i].page[parts[0].from];
    const z = of.length - 1, ends = of[z].lines[i].page[parts[z].to - 1];
    const rs = new Map<number, Reading>(), views = new Map<number, PageView>();
    for (const c of of) c.rs[i].forEach((r, k) => { rs.set(r.page, r); views.set(r.page, c.views[i][k]); });
    const all = [...rs.values()], lead = rs.get(first) ?? all[0];
    const written = (from: (r: Reading) => PageView) => { const vs = all.map((r) => numbered(from(r))); return joinViews(vs, asWritten(lines, vs)); };
    let at = 0;
    const begins = parts.flatMap((p, k) => {
      const got = of[k].begins.filter((b) => b.line >= p.from && b.line < p.to).map((b) => ({ line: at + b.line - p.from, page: b.page }));
      at += p.to - p.from;
      return got;
    });
    const r: Reading = {
      ...lead, page: first, to: ends, px: geometry.px, view: written((x) => x.view), madd: { ...lead.madd, view: written((x) => x.madd.view) }, parts: all, begins,
      keys: [...new Map(all.flatMap((x) => x.keys).reverse().map((k) => [k.cat.key, k])).values()].reverse(), pageChoice: Object.assign({}, ...all.map((x) => x.pageChoice)),
      stops: all.find((x) => x.stops?.asked)?.stops ?? lead.stops,
      dropped: [...new Map(all.flatMap((x) => x.dropped).map((d) => [d.key, d])).values()],
      ...(lead.differs ? { differs: new Set(all.flatMap((x) => [...x.differs ?? []]).filter((s) => lines.some((l) => l.type === "text" && l.items.some((it) => it.slot === s)))) } : {}),
    };
    drawIn(r, joinViews([...views.values()], lines), geometry, { fitLine: fitSel.value === "digitalkhatt" ? fitDigitalKhatt : fitMadina });
    return r;
  });
  if (out.length > 1) out.forEach((r, i) => { r.beside = out[1 - i]; });
  return out;
}
/** Where a word is in free text, looked for on `page` and, as its āyah may have begun before it, on the page before. */
export async function placeOfSlot(slot: string, page: number): Promise<Place | null> {
  for (const p of [page, pageBeside(page, -1), pageBeside(page, 1)]) {
    const c = p === undefined ? null : await chunkOf(p), line = c && lineOf(c.lines[0], slot);
    if (c && line !== null) return { page: c.page, line };
  }
  return null;
}
const linesOf = async (page: number) => (await chunkOf(page))?.lines[0] ?? null;
/** The screen that begins at `at`, laid out. */
export async function screenAt(at: Place): Promise<Spread> {
  const f = frameNow(), got = await screenFrom(at, f.rows, linesOf), prev = await screenBefore(at, f.rows, linesOf);
  const cs = await Promise.all(got.parts.map((p) => chunkOf(p.page)));
  return { rs: compose(cs as Chunk[], got.parts, f.geometry), secs: null, pitch: LINE_PITCH, at: { page: got.parts[0].page, line: got.parts[0].from }, prev, next: got.next };
}
/** Where a screen asked for begins; with nothing asked for, where the one shown does, by its word. */
export async function placeFor(to: Goal | null, page: number): Promise<Place> {
  if (to && to.line !== undefined) return { page: to.page, line: to.line };
  let slot = to ? to.slot : state.spot?.slot;
  if (to && state.sought) slot = await firstSought() ?? slot;
  return (slot ? await placeOfSlot(slot, to ? page : state.spot!.at.page) : null) ?? (to ? null : state.spot?.at) ?? { page, line: 0 };
}
/** The first word of the āyah asked for. */
export async function firstSought(): Promise<string | undefined> {
  const v = state.sought && await plainView(rawiSel.value, state.sought.page);
  return v ? state.sought!.words(v)[0] : undefined;
}

/** The page's stops read, to sign the words they change; a failure is quiet (the words are only not signed) and is tried again on
 *  the next page. */
export async function readRows(r: Reading): Promise<boolean> {
  if (r.parts) return (await Promise.all(r.parts.map(readRows))).some(Boolean);
  if (!settings.stopMarks || r.rows !== undefined) return false;
  try {
    const { bundle, page } = await readingsOf(r.pack.rawi).stops(r.pack);
    r.rows = page.stops;
    r.toSign = wordsToMark(page, bundle.items, r.pack.view);
    return true;
  } catch { return false; }
}
/** The words of a reading that are signed: those a stop changes and is not drawn on. */
export const signed = (r: Reading): string[] => {
  if (r.parts) { const here = new Set(r.dl!.words.map((w) => w.slot)); return r.parts.flatMap(signed).filter((s) => here.has(s)); }
  return settings.stopMarks && r.toSign ? [...r.toSign].filter((s) => !r.stops?.on.has(s)) : [];
};
/** The signs put under them (src/stopmarks.ts): a tap on such a word opens its card. */
export function signStops(r: Reading) {
  const dl = r.dl!, on = new Set(signed(r));
  dl.decorations = dl.decorations.filter((x) => !(x.kind === "poly" && x.slot));
  if (!on.size) return;
  dl.decorations.push(...stopMarks(dl, r.shaper!, on, PAGE_MARKS[state.theme].sign));
  for (const s of on) r.marked!.add(s);
}
/** The reading area changed (a window, a phone turned, a note over the page): where it asks for another pitch, the pages are
 *  laid out again, once it has stopped changing. */
let pitchTimer = 0;
export function followArea() {
  clearTimeout(pitchTimer);
  pitchTimer = setTimeout(() => {
    // (the page is out of sight under a pane of the whole height: it is looked at again when that shuts)
    if (!state.current.length || mg.whole(state.margin, column(), short())) return;
    // (free text, and pages scrolled, are set anew where the area is another: at the words that are in view)
    if (scrolling() || settings.free) { if (areaKey() !== state.laidArea) void draw(); return; }
    if (pitchHere(shown().length) === state.laidPitch) return;
    state.laidPitch = layOut(state.current);
    paint();
    noteDrawn();
    prepareAround();
  }, 120) as unknown as number;
}

/** Takes what the section asks for. */
export function initFreetext(deps: FreetextDeps) {
  ({ area, areaKey, compared, draw, drawIn, dressed, headRoom, keyFor, layOut, noteDrawn, outerMargin, paint, pitchHere, prepareAround, quarterColumn, read, scrolling, shown } = deps);
}
