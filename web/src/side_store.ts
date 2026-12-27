/**
 * The stops' and the signs' data in the app (docs/packs.md "Stop data", "Madd data"; docs/render.md "The app entry"): one
 * store for each of the two, for each page layout. The app carries a copy of every bundle (`SideSeed`); a bundle the site has
 * corrected since is fetched alone, kept on the device, and read in place of the copy.
 *
 * It is not synced whole, as the packs are (store.ts): one rule changed in the engine changes nearly every stop bundle (on
 * 2026-12-27, all 5,020 of them, 357 MB on the device), and few of them are of pages this reader will open. So the site's
 * index is taken at each launch, and of the bundles it names otherwise than the app has them there are fetched: those of the
 * pages a sync of the packs changed, with that sync (`bring`); those of the rāwī the app was opened on (`inHand`, under 1 MB);
 * and any other when a page of it is opened.
 *
 * A page is never kept waiting for that. It is given at once the newest bundle on the device that was made for the page as it
 * is shown (`base`), the site being ahead of the packs here or behind them; the network is waited for only where no bundle
 * here is, and not for long. What a page was given it keeps until the app is closed (`pins`): a stop drawn from one bundle is
 * never drawn again from another.
 *
 * On the device: `state.json` (the site's index as last taken, and what it is over) and the bundles by their names in the
 * index. A name carries the hash of the content, and a file is held to it each time it is read, so one cut short by the app's
 * closing is no file.
 */
import type { IndexFile, PackIndex } from "./pack.ts";
import { fetchBytes, fetchJson, LoadError, timeoutError } from "./load.ts";
import { fetchFile, keepWhole, Offline, PackStore, readWhole, sha256Hex, Stale, STATE_FILES, type FileStorage, type Progress, type SyncOutcome } from "./store.ts";

export type SideKind = "stop" | "madd";
/** `stop/v1/index.json` and `madd/v1/index.json` alike. */
export interface SideIndex { schema: number; bundles: Record<string, IndexFile & { pages: [first: number, last: number] }> }
/** A bundle of either, as far as it is known here. */
export interface SideBundle { pages: Record<string, { base: string }> }
/** The app's own copy: its index, and its files by their names there. */
export interface SideSeed { index: SideIndex; read(file: string): Promise<Uint8Array | null> }
export type SidePage<B extends SideBundle> = { kind: "ok"; bundle: B; page: B["pages"][string] } | { kind: "unbuilt" } | { kind: "stale" };

/** `before`: by key, the bundle here that the index named before it named one not fetched yet. */
interface State { seed: string; index: SideIndex; before: Record<string, string> }

export interface SideOptions {
  kind: SideKind;
  schema: number;
  /** The site and the layout's folder on it. */
  origin: string;
  seed: SideSeed;
  fetch?: typeof fetch;
  tries?: number;
  headersMs?: number;
  stallMs?: number;
  retryMs?: number;
  /** The most a page waits for the site, where nothing here is of it. The download goes on, for the next time. */
  waitMs?: number;
}

const enc = new TextEncoder(), dec = new TextDecoder();
/** `madinah15/hafs/p001-008.0123456789abcdef.json` → its key in the index, `hafs/p001-008`, and its hash. */
const nameOf = (file: string) => { const m = /([^/]+\/[^/.]+)\.([0-9a-f]{16})\.json$/.exec(file); return m && { key: m[1], hash: m[2] }; };

export class SideStore {
  private readonly o: Required<Omit<SideOptions, "seed">>;
  private readonly seed: SideSeed;
  private readonly storage: FileStorage;
  private readonly seedFiles: Set<string>;
  private seedId = "";
  private state: State | null = null;
  private stored = new Set<string>();
  /** The site's index was taken since the app was opened. */
  private live = false;
  /** Files that could not be had: not asked for again behind the reader's back until the index is taken again. */
  private failed = new Set<string>();
  private parsed = new Map<string, Promise<SideBundle | null>>();
  private coming = new Map<string, Promise<Uint8Array>>();
  private pins = new Map<string, Promise<SidePage<SideBundle>>>();
  private refreshing: Promise<"ok" | "offline" | "none"> | null = null;
  /** Files had from the site since the app was opened, by the sync or by a page that asked for its own. */
  news = 0;
  /** The rāwī the app was opened on: of the first page asked for. */
  private first: string | null = null;

  constructor(storage: FileStorage, o: SideOptions) {
    this.storage = storage;
    this.seed = o.seed;
    this.seedFiles = new Set(Object.values(o.seed.index.bundles).map((e) => e.file));
    this.o = { fetch: (...a) => globalThis.fetch(...a), tries: 2, headersMs: 20_000, stallMs: 20_000, retryMs: 500, waitMs: 8000, ...o, origin: o.origin.replace(/\/+$/, "") };
  }

  /** What is on the device. A copy of another build in the app is the start again, as the packs' is: the files kept were fetched
   *  over the one before it, and may be older. */
  async open(): Promise<void> {
    this.seedId = await sha256Hex(enc.encode(JSON.stringify(this.seed.index)));
    try {
      const files = (await this.storage.list()).filter((n) => !STATE_FILES.includes(n));
      const state = await readWhole(this.storage, (b) => {
        const s = JSON.parse(dec.decode(b)) as State;
        if (!this.valid(s.index) || !s.before) throw new Error("not a state");
        return s;
      });
      if (state?.seed === this.seedId) { this.state = state; this.stored = new Set(files); return; }
      for (const n of state ? [...files, ...STATE_FILES] : files) await this.storage.delete(n);
    } catch { /* the device would not open its storage: the app's own copy serves */ }
  }
  private valid(i: SideIndex | null | undefined): i is SideIndex { return !!i && i.schema === this.o.schema && typeof i.bundles === "object" && i.bundles !== null; }

  get index(): SideIndex { return this.state?.index ?? this.seed.index; }
  private url(name: string) { return `${this.o.origin}/${this.o.kind}/v${this.o.schema}/${name}`; }
  private here(file: string | undefined): file is string { return file !== undefined && (this.seedFiles.has(file) || this.stored.has(file)); }

  /** The site's index, taken now. `none`: the site has none that this app reads. */
  refresh(): Promise<"ok" | "offline" | "none"> {
    return this.refreshing ??= this.take().finally(() => { this.refreshing = null; });
  }
  private async take(): Promise<"ok" | "offline" | "none"> {
    const { fetch, headersMs, stallMs } = this.o;
    let index: SideIndex;
    try { index = await fetchJson<SideIndex>(this.url("index.json"), { what: `the ${this.o.kind} index`, fetch, headersMs, stallMs, tries: 1, init: { cache: "no-cache" } }); }
    catch (e) { return e instanceof LoadError && (e.kind === "network" || e.kind === "timeout") ? "offline" : "none"; }
    if (!this.valid(index)) return "none";
    this.live = true;
    this.failed.clear();
    const was = this.index;
    if (JSON.stringify(was) === JSON.stringify(index)) return "ok";
    const before = { ...this.state?.before };
    for (const [key, e] of Object.entries(was.bundles)) if (index.bundles[key]?.file !== e.file && this.here(e.file)) before[key] = e.file;
    this.state = { seed: this.seedId, index, before };
    try { await keepWhole(this.storage, enc.encode(JSON.stringify(this.state))); } catch { /* no room: it is taken again at the next launch */ }
    return "ok";
  }

  /** A file of the index from the site, checked against it and kept. */
  private get(e: IndexFile): Promise<Uint8Array> {
    let p = this.coming.get(e.file);
    if (!p) {
      p = (async () => {
        const b = await fetchFile(this.o.fetch, this.url(e.file), e, this.o);
        this.news++;
        try { await this.storage.put(e.file, b); this.stored.add(e.file); this.parsed.delete(e.file); }
        catch { this.parsed.set(e.file, Promise.resolve(JSON.parse(dec.decode(b)))); }   // no room: read as it came
        return b;
      })().finally(() => this.coming.delete(e.file));
      this.coming.set(e.file, p);
    }
    return p;
  }

  /** The bundles of `keys` as the site has them, those not here yet. `offline`: the connection was lost before all were in. */
  async fetch(keys: Iterable<string>, onProgress?: (p: Progress) => void): Promise<{ fetched: number; offline: boolean }> {
    const todo = [...keys].map((k) => this.index.bundles[k]).filter((e) => e && !this.here(e.file));
    const p: Progress = { files: 0, totalFiles: todo.length, bytes: 0, totalBytes: todo.reduce((n, e) => n + e.bytes, 0) };
    let next = 0, offline = false, fetched = 0;
    const worker = async () => {
      while (!offline && next < todo.length) {
        const e = todo[next++];
        try { await this.get(e); fetched++; } catch (x) { this.failed.add(e.file); if (x instanceof Offline) offline = true; }
        p.files++; p.bytes += e.bytes;
        onProgress?.({ ...p });
      }
    };
    await Promise.all(Array.from({ length: Math.min(4, todo.length) }, worker));
    return { fetched, offline };
  }

  /** The bundles of the rāwī the app was opened on. */
  inHand(): string[] { return this.first === null ? [] : Object.keys(this.index.bundles).filter((k) => k.startsWith(`${this.first}/`)); }

  /** Removes the files the site's index no longer names, once the packs here are the site's too: until then a page may be shown
   *  that only an older bundle was made for. One whose successor is not here yet stays. */
  async prune(): Promise<void> {
    if (!this.live) return;
    for (const f of [...this.stored]) {
      const key = nameOf(f)?.key, now = key === undefined ? undefined : this.index.bundles[key]?.file;
      if (f === now || (key !== undefined && now && !this.here(now) && this.state?.before[key] === f)) continue;
      this.stored.delete(f);
      await this.storage.delete(f).catch(() => {});
    }
  }

  private read(file: string): Promise<SideBundle | null> {
    let p = this.parsed.get(file);
    if (!p) {
      p = (async () => {
        if (this.seedFiles.has(file)) { const b = await this.seed.read(file); return b && JSON.parse(dec.decode(b)); }
        const b = await this.storage.get(file);
        if (b && (await sha256Hex(b)).startsWith(nameOf(file)?.hash ?? "-")) return JSON.parse(dec.decode(b));
        this.stored.delete(file);   // cut short, or gone
        return null;
      })().catch(() => null);
      this.parsed.set(file, p);
      void p.then((b) => { if (!b) this.parsed.delete(file); });
    }
    return p;
  }

  private keyAt(rawi: string, page: number): string | undefined {
    return Object.entries(this.index.bundles).find(([k, e]) => k.startsWith(`${rawi}/`) && page >= e.pages[0] && page <= e.pages[1])?.[0];
  }

  /** What the data has of a rāwī's page, whose default view has the hash `base`. Rejects where nothing here is of it and the site
   *  cannot be asked. */
  page<B extends SideBundle>(rawi: string, page: number, base: string): Promise<SidePage<B>> {
    this.first ??= rawi;
    const id = `${rawi}/${page}/${base}`;
    let p = this.pins.get(id);
    if (!p) {
      p = this.find(rawi, page, base);
      this.pins.set(id, p);
      const forget = () => { this.pins.delete(id); };
      p.then((got) => { if (got.kind !== "ok") forget(); }, forget);
    }
    return p as Promise<SidePage<B>>;
  }
  private async find(rawi: string, page: number, base: string): Promise<SidePage<SideBundle>> {
    const key = this.keyAt(rawi, page);
    if (key !== undefined) {
      const now = this.index.bundles[key];
      if (!this.here(now.file) && !this.failed.has(now.file)) this.get(now).catch(() => { this.failed.add(now.file); });
      const files = [now.file, this.state?.before[key], ...[...this.stored].filter((f) => nameOf(f)?.key === key), this.seed.index.bundles[key]?.file];
      for (const f of new Set(files)) {
        if (!this.here(f)) continue;
        const b = await this.read(f), pg = b?.pages[String(page)];
        if (pg?.base === base) return { kind: "ok", bundle: b!, page: pg };
      }
    }
    let timer: ReturnType<typeof setTimeout> | undefined;
    const late = new Promise<never>((_, no) => { timer = setTimeout(() => no(timeoutError("the site did not answer in time")), this.o.waitMs); });
    try { return await Promise.race([this.ask(rawi, page, base), late]); } finally { clearTimeout(timer); }
  }
  /** The page from the site. */
  private async ask(rawi: string, page: number, base: string): Promise<SidePage<SideBundle>> {
    for (let again = this.live; ; again = false) {
      if (!this.live && await this.refresh() !== "ok") throw new Error(`no connection to ${this.o.origin}`);
      const key = this.keyAt(rawi, page);
      if (key === undefined) return { kind: "unbuilt" };
      const e = this.index.bundles[key];
      try {
        if (!this.here(e.file)) await this.get(e);
        const b = await this.read(e.file);
        if (!b) throw new Error(`${e.file}: could not be read`);
        const pg = b.pages[String(page)];
        return !pg ? { kind: "unbuilt" } : pg.base !== base ? { kind: "stale" } : { kind: "ok", bundle: b, page: pg };
      } catch (x) {
        if (!(again && x instanceof Stale)) throw x;
        this.live = false;   // the site was deployed since its index was taken
      }
    }
  }
}

// --- with the packs' sync ----------------------------------------------------------------------------------

/** The stops and signs of these bundles as the site has them now. False: the connection was lost. */
export async function bring(sides: readonly SideStore[], keys: readonly string[], onProgress?: (p: Progress) => void): Promise<boolean> {
  if (keys.length) for (const s of sides) {
    const got = await s.refresh();
    if (got === "offline" || (got === "ok" && (await s.fetch(keys, onProgress)).offline)) return false;
  }
  return true;
}

/** One layout brought to the site's: its packs, and with each page they change its stops and signs, so that both are here when the
 *  page is first shown. `read`: the layout being read, whose stops may have changed alone. */
export async function updateLayout(store: PackStore, sides: readonly SideStore[], read: boolean, onProgress?: (p: Progress) => void): Promise<SyncOutcome> {
  // (the sides' index first: then packs found to be the site's are of no earlier deploy than it, and what it does not name can go)
  if (read) await Promise.all(sides.map((s) => s.refresh()));
  const beside = (index: PackIndex) => bring(sides, store.notInSeed(index), onProgress);
  const r = await store.update(onProgress, { keepOld: true, beside });
  if (r.status === "current") {
    await beside(store.index!);   // what an earlier launch did not finish
    if (read) for (const s of sides) await s.prune();
  }
  return r;
}

/** The corrected bundles of the rāwī the app was opened on, so that he is whole here with no connection; how many files
 *  came since it was opened, a page's own among them (it may be drawn from the older one still). */
export async function bringInHand(sides: readonly SideStore[], onProgress?: (p: Progress) => void): Promise<number> {
  let n = 0;
  for (const s of sides) {
    const { offline } = await s.fetch(s.inHand(), onProgress);
    n += s.news;
    if (offline) break;
  }
  return n;
}

// --- the verses ----------------------------------------------------------------------------------------------

/** The verses of the rulings (src/shawahid.ts), one file named by its content in site.json: a ruling corrected in the packs may
 *  rest on another verse. The site's, where it is another than the app's own, is fetched after the sync and read from the next
 *  launch on. On the device it is `{the app's own hash}.{its hash}.json`: one fetched over another build's is no longer read. */
export class VersesStore {
  private readonly storage: FileStorage;
  private readonly origin: string;
  private readonly net: typeof fetch;
  constructor(storage: FileStorage, origin: string, net: typeof fetch = (...a) => globalThis.fetch(...a)) { this.storage = storage; this.origin = origin; this.net = net; }

  private static parts(file: string) { const m = /^(.*\.)([0-9a-f]{16})\.json$/.exec(file); return m && { folder: m[1], hash: m[2] }; }
  /** The site's file kept here over `own`, or null. */
  async read(own: string): Promise<unknown> {
    const mine = VersesStore.parts(own)?.hash;
    try {
      for (const n of await this.storage.list()) {
        const b = mine && n.startsWith(`${mine}.`) ? await this.storage.get(n) : null;
        if (b && n === `${mine}.${(await sha256Hex(b)).slice(0, 16)}.json`) return JSON.parse(dec.decode(b));
      }
    } catch { /* the app's own */ }
    return null;
  }
  /** Takes the site's file where it is not `own`; what is kept else goes. Never rejects: the next launch tries again. */
  async refresh(own: string): Promise<void> {
    try {
      const o = { fetch: this.net, tries: 1 }, site = await fetchJson<{ shawahid?: string }>(`${this.origin}/site.json`, { ...o, what: "site.json", init: { cache: "no-cache" } });
      const mine = VersesStore.parts(own), now = VersesStore.parts(site.shawahid ?? "");
      if (!mine || !now || now.folder !== mine.folder) return;   // (another schema's folder: not for this app)
      const name = `${mine.hash}.${now.hash}.json`, kept = await this.storage.list();
      if (now.hash !== mine.hash && !(kept.includes(name) && await this.read(own))) {
        const b = await fetchBytes(`${this.origin}/${site.shawahid}`, { ...o, what: "the verses of the rulings" });
        if (!(await sha256Hex(b)).startsWith(now.hash)) return;
        await this.storage.put(name, b);
      }
      for (const n of kept) if (n !== name || now.hash === mine.hash) await this.storage.delete(n);
    } catch { /* as it was */ }
  }
}
