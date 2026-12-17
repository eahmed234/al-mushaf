/**
 * Stop data (render/stops.py, whose docstring is the format; docs/packs.md "Stop data"): how a word is drawn when the
 * reader stops on it, and the next word as a fresh start. Loaded only when someone asks for a stop: the index
 * `stop/v{STOP_SCHEMA}/index.json`, then the bundle of the rāwī's page. Knows no qirāʾāt rule: the forms, their order,
 * labels and cites, and the word items are the engine's, put in place of the page pack's own items and resolved by
 * pack.ts as any page is.
 */
import { canonicalJSON, indices, resolve, type Choice, type IndexFile, type Pack, type PackItem } from "./pack.ts";
import type { PageView } from "./layout.ts";

/** The stop data's schema (render/stops.py `SCHEMA`): its own folder, `stop/v1/`, beside `pack/v5/`. */
export const STOP_SCHEMA = 1;
export const stopIndexPath = (schema: number = STOP_SCHEMA) => `stop/v${schema}/index.json`;

/** `stop/v1/index.json`: per bundle (`"{rawi}/pAAA-BBB"`, 8 pages as the packs) the file named by its sha256. `pack`:
 *  the pack schema the stops were made against. */
export interface StopIndex {
  schema: number;
  layout: string;
  pack: number;
  bundles: Record<string, IndexFile & { pages: [first: number, last: number] }>;
}
/** One stop: its forms in the engine's order (label, cites, {slot: item index}, or null where the engine refuses the
 *  form with the default choices), the default form's index, the choice keys the forms were read at the default of. */
export interface StopRow {
  f: [label: string | null, cites: string[], items: Record<string, number> | null][];
  d?: number;
  k?: number[];
  /** How the word's end is read at a stop, the writing being the same (a key of the bundle's `ends`): a word with one
   *  unnamed form (render/stops.py `end_of`). */
  e?: string;
}
export interface StopPage { base: string; stops: Record<string, StopRow> }
export interface StopBundle {
  schema: number;
  rawi: string;
  layout: string;
  bundle: string;
  pack: number;
  labels: Record<string, { ar?: string; en?: string }>;
  /** The card's words for each kind of word end (render/stops.py `ENDS`) with the pages they rest on. */
  ends?: Record<string, { en: string; cites: string[] }>;
  items: Record<string, unknown>[];
  keys: [key: string, wujuh: string[]][];
  pages: Record<string, StopPage>;
}

/** A word item from its delta (render/stops.py `delta`): the page's own item with the delta's fields put in, a null
 *  field taken out. */
export function merged(base: PackItem, delta: Record<string, unknown>): PackItem {
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(base)) if (!Object.hasOwn(delta, k)) out[k] = v;
  for (const [k, v] of Object.entries(delta)) if (v !== null) out[k] = v;
  return out as PackItem;
}

/** The first 16 hex digits of the sha256 of the pack page's view, canonical (render/stops.py `base_hash`). */
export async function baseHash(pack: Pack): Promise<string> {
  const h = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(canonicalJSON(pack.view)) as BufferSource);
  return Array.from(new Uint8Array(h).slice(0, 8), (b) => b.toString(16).padStart(2, "0")).join("");
}

/** A form of a stop as the card shows it. */
export interface StopForm {
  /** The form's index in the engine's order (the stop's `f`). */
  i: number;
  label: string | null;
  labels: { ar?: string; en?: string } | null;
  cites: string[];
  /** The engine refuses this form with the default choices (a taḥrīr row over the stop). */
  refused: boolean;
  isDefault: boolean;
}

/** The stop's forms, the default first, then the others in the engine's order. */
export function stopForms(b: StopBundle, row: StopRow): StopForm[] {
  const d = row.d ?? 0;
  const all = row.f.map(([label, cites, items], i) => ({ i, label, labels: label !== null ? b.labels[label] ?? null : null, cites, refused: items === null, isDefault: i === d }));
  return [all[d], ...all.filter((x) => x.i !== d)];
}

/** Why the stop cannot be drawn for this choice: the keys (named as the pack or the stop names them) whose wajh is not
 *  the default the forms were read at. Empty: it can. A key of the pack that a word the stop redraws depends on
 *  (`var`), and a key of the stop's own reading (`k`, e.g. the length of a madd before the stopped letter). */
export function stopBlockers(pack: Pack, choice: Choice, b: StopBundle, row: StopRow, form = row.d ?? 0): string[] {
  const ix = indices(pack, choice);
  const out = new Set<string>();
  const slots = new Set<string>();
  for (const f of row.f) for (const s of Object.keys(f[2] ?? {})) slots.add(s);
  void form;
  for (const s of slots) {
    const v = pack.var[s];
    if (!v) continue;
    for (const d of v[0]) if (pack.keys[d][2] !== "w" && ix[d] !== 0) out.add(pack.keys[d][0]);
  }
  const pos = new Map(pack.keys.map((k, i) => [k[0], i]));
  for (const k of row.k ?? []) {
    const [key, wujuh] = b.keys[k];
    const at = pos.get(key);
    if (at !== undefined) { if (pack.keys[at][2] !== "w" && ix[at] !== 0) out.add(key); }
    else if (Object.hasOwn(choice, key) && choice[key] !== wujuh[0]) out.add(key);
  }
  return [...out];
}

/** The page view with the stop drawn: the stop's items (form `form`) put in place of the page pack's items of their
 *  slots, whatever the choice would have made of them, and the rest resolved under the choice (pack.ts `resolve`).
 *  Throws where the form is refused. */
export function stoppedView(pack: Pack, choice: Choice, b: StopBundle, row: StopRow, form: number): PageView {
  const its = row.f[form]?.[2];
  if (!its) throw new Error("this stop form is not drawn with the default choices");
  const over = new Map(Object.entries(its));
  const lines = pack.view.lines.map((ln) => !ln.items ? ln : {
    ...ln,
    items: ln.items.map((it) => it.t === "word" && over.has(it.slot!) ? merged(it, b.items[over.get(it.slot!)!]) : it),
  });
  const varLeft: Pack["var"] = {};
  for (const [s, v] of Object.entries(pack.var)) if (!over.has(s)) varLeft[s] = v;
  return resolve({ ...pack, view: { ...pack.view, lines }, var: varLeft }, choice);
}

/** The slots a stop redraws, its own word first. */
export function stopSlots(row: StopRow, form: number, slot: string): string[] {
  const s = Object.keys(row.f[form]?.[2] ?? {});
  return [slot, ...s.filter((x) => x !== slot)];
}

/** Where the stop data comes from: the site the packs come from, same origin by default (`useStopOrigin` for the app,
 *  whose packs are its own but whose stops are the site's). */
let origin = "";
export const useStopOrigin = (o: string) => { origin = o.replace(/\/+$/, ""); };

export type FetchJson = (path: string) => Promise<unknown>;
const fetchJson: FetchJson = async (path) => {
  const r = await fetch(`${origin}/${path}`);
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
  return r.json();
};

/** What a stop on a word is, as the card needs it. */
export type StopLookup =
  | { kind: "ok"; bundle: StopBundle; row: StopRow | null }
  | { kind: "unbuilt" }              // no stop data for this rāwī's page
  | { kind: "stale" };               // made against another build of the pack page

/** The stop data, fetched when first asked for and kept; a failed fetch is forgotten, so asking again tries again. */
export class StopData {
  private idx: Promise<StopIndex> | null = null;
  private files = new Map<string, Promise<StopBundle>>();
  private bases = new WeakMap<Pack, Promise<string>>();
  private readonly get: FetchJson;
  constructor(get: FetchJson = fetchJson) { this.get = get; }

  index(): Promise<StopIndex> {
    if (!this.idx) {
      const p = this.get(stopIndexPath()).then((x) => {
        const i = x as StopIndex;
        if (i.schema !== STOP_SCHEMA) throw new Error(`stop data schema ${i.schema}, this reader reads ${STOP_SCHEMA}`);
        this.known = i;
        return i;
      });
      p.catch(() => { if (this.idx === p) this.idx = null; });
      this.idx = p;
    }
    return this.idx;
  }

  /** Whether the stop data has the rāwī's page: null until the index is in (`index()`), and while it cannot be had (the
   *  card then offers the stop, and a press says why it failed). */
  covers(rawi: string, page: number): boolean | null {
    if (!this.known) return null;
    return Object.entries(this.known.bundles).some(([k, e]) => k.startsWith(`${rawi}/`) && page >= e.pages[0] && page <= e.pages[1]);
  }
  private known: StopIndex | null = null;

  /** The stop on `slot` of the rāwī's page `pack`: its bundle and row (row null: the word is drawn the same at a stop). */
  async lookup(pack: Pack, slot: string): Promise<StopLookup> {
    const idx = await this.index();
    const at = Object.entries(idx.bundles).find(([k, e]) => k.startsWith(`${pack.rawi}/`) && pack.page >= e.pages[0] && pack.page <= e.pages[1]);
    if (!at) return { kind: "unbuilt" };
    const file = at[1].file;
    if (!this.files.has(file)) {
      const p = this.get(`stop/v${STOP_SCHEMA}/${file}`) as Promise<StopBundle>;
      p.catch(() => this.files.delete(file));
      this.files.set(file, p);
    }
    const b = await this.files.get(file)!;
    const pg = b.pages[String(pack.page)];
    if (!pg) return { kind: "unbuilt" };
    if (!this.bases.has(pack)) this.bases.set(pack, baseHash(pack));
    if (await this.bases.get(pack) !== pg.base) return { kind: "stale" };
    return { kind: "ok", bundle: b, row: pg.stops[slot] ?? null };
  }
}
