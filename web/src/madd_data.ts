/**
 * Madd data (render/madd_data.py, whose docstring is the format; docs/packs.md "Madd data"): for each page of a rāwī, the
 * letter every madd rule puts its sign on, beside the packs in `madd/v{MADD_SCHEMA}/`. Loaded when the reader wants the
 * madd signs: the index `madd/v1/index.json`, then the bundle of the rāwī's page. Knows no qirāʾāt rule: the rows are
 * render/madd_place.py's, and `maddView` (src/madd.ts) reads them with the page's resolved view.
 *
 * `MaddData.side(pack)` gives the `MaddSide` of one page, or why it cannot: the rāwī has no madd data, a download
 * failed, or the data was made against another build of the pack page (`stale`: draw no sign).
 */
import { type IndexFile, type Pack } from "./pack.ts";
import { baseHash } from "./stops.ts";
import type { MaddRow, MaddSide } from "./madd.ts";

/** The madd data's schema (render/madd_data.py `SCHEMA`): its own folder, `madd/v1/`, beside `pack/v5/` and `stop/v1/`. */
export const MADD_SCHEMA = 1;
export const maddIndexPath = (schema: number = MADD_SCHEMA) => `madd/v${schema}/index.json`;

/** `madd/v1/index.json`: per bundle (`"{rawi}/pAAA-BBB"`, 8 pages as the packs) the file named by its sha256. `pack`:
 *  the pack schema the places were made against. Only the ruwāt listed here have madd data. */
export interface MaddIndex {
  schema: number;
  layout: string;
  pack: number;
  bundles: Record<string, IndexFile & { pages: [first: number, last: number] }>;
}
export interface MaddPage {
  /** The first 16 hex digits of the sha256 of the pack page's default view (`baseHash`): the page these were made for. */
  base: string;
  /** slot → the word's text → its madd rows (the `MaddSide.places` of one page). */
  places: Record<string, Record<string, MaddRow[]>>;
}
export interface MaddBundle {
  schema: number;
  rawi: string;
  layout: string;
  bundle: string;
  pack: number;
  /** The lengths the decision gives a number for (render/madd_place.py `ALIFS`): the `MaddSide.alifs`. */
  alifs: Record<string, number>;
  pages: Record<string, MaddPage>;
}

/** Where the madd data comes from: the site the packs come from, same origin by default (`useMaddOrigin` for the app, which
 *  carries the default layout's too: `useMaddSeed`). */
let origin = "", base = "", seeded = false;
export const useMaddOrigin = (o: string) => { origin = o.replace(/\/+$/, ""); };
/** The folder of the layout read (src/edition.ts), "" for the default: its madd data is under it. */
export const useMaddBase = (b: string) => { base = b; };

/** The app has the default layout's madd data beside its packs (vite.config.ts `appBuild`): read there first, and from the site
 *  for a page it has no use for (a pack the app took newer from the site, another layout). */
export const useMaddSeed = (on = true) => { seeded = on; };

export type FetchJson = (path: string) => Promise<unknown>;
const fetchJson: FetchJson = async (path) => {
  const r = await fetch(`${origin}${base}/${path}`);
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
  return r.json();
};

const fetchSeed: FetchJson = async (path) => {
  const r = await fetch(`/${path}`);
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
  return r.json();
};

/** What the data gives for one page. */
export type MaddLookup =
  | { kind: "ok"; side: MaddSide }
  | { kind: "unbuilt"; why: "rawi" | "page" }   // no madd data for this rāwī (`rawi`), or none for this page of a rāwī that has some
  | { kind: "failed"; error: string }           // a download failed or was not what it should be; asking again tries again
  | { kind: "stale" };                          // made against another build of the pack page: no sign is drawn

/** The page's side data out of a bundle: its `places` and the bundle's `alifs`. */
export function sideOf(b: MaddBundle, page: MaddPage): MaddSide {
  return { alifs: b.alifs, places: page.places };
}

/** The madd data, fetched when first asked for and kept; a failed fetch is forgotten, so asking again tries again. */
export class MaddData {
  private idx: Promise<MaddIndex> | null = null;
  private files = new Map<string, Promise<MaddBundle>>();
  private bases = new WeakMap<Pack, Promise<string>>();
  private readonly get: FetchJson;
  private readonly seed: MaddData | null;
  /** `seed`: a copy to read first (`useMaddSeed`; null for the copy itself). */
  constructor(get: FetchJson = fetchJson, seed: FetchJson | null = fetchSeed) { this.get = get; this.seed = seed && new MaddData(seed, null); }
  private get own(): MaddData | null { return seeded && base === "" ? this.seed : null; }

  /** The index: the app's own where it has one, else the site's. */
  async index(): Promise<MaddIndex> {
    if (this.own) try { return await this.own.index(); } catch { /* the site's */ }
    return this.siteIndex();
  }
  private siteIndex(): Promise<MaddIndex> {
    if (!this.idx) {
      const p = this.get(maddIndexPath()).then((x) => {
        const i = x as MaddIndex;
        if (!i || i.schema !== MADD_SCHEMA || typeof i.bundles !== "object" || i.bundles === null) throw new Error(`madd data schema ${(i as MaddIndex | null)?.schema}, this reader reads ${MADD_SCHEMA}`);
        return i;
      });
      p.catch(() => { if (this.idx === p) this.idx = null; });
      this.idx = p;
    }
    return this.idx;
  }

  /** The side data of `pack`'s page (`pack.view` is the default view it was made against). Never throws. */
  async side(pack: Pack): Promise<MaddLookup> {
    const own = await this.own?.side(pack);
    if (own?.kind === "ok") return own;
    try {
      const idx = await this.siteIndex();
      const mine = Object.entries(idx.bundles).filter(([k]) => k.startsWith(`${pack.rawi}/`));
      if (!mine.length) return { kind: "unbuilt", why: "rawi" };
      const at = mine.find(([, e]) => pack.page >= e.pages[0] && pack.page <= e.pages[1]);
      if (!at) return { kind: "unbuilt", why: "page" };
      const file = at[1].file;
      if (!this.files.has(file)) {
        const p = this.get(`madd/v${MADD_SCHEMA}/${file}`) as Promise<MaddBundle>;
        p.catch(() => this.files.delete(file));
        this.files.set(file, p);
      }
      const b = await this.files.get(file)!;
      if (b.schema !== MADD_SCHEMA || b.rawi !== pack.rawi) return { kind: "failed", error: `${file}: not the madd data of ${pack.rawi} (schema ${b.schema}, rāwī ${b.rawi})` };
      const pg = b.pages[String(pack.page)];
      if (!pg) return { kind: "unbuilt", why: "page" };
      if (!this.bases.has(pack)) this.bases.set(pack, baseHash(pack));
      if (await this.bases.get(pack) !== pg.base) return { kind: "stale" };
      return { kind: "ok", side: sideOf(b, pg) };
    } catch (e) {
      return { kind: "failed", error: e instanceof Error ? e.message : String(e) };
    }
  }
}
