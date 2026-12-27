/**
 * The pack store of the mobile app (docs/packs.md "Syncing"): the reading packs of the ruwāt the reader keeps, held
 * on the device and filled from the site. One store holds one pack schema (`PACK_SCHEMA`), so an app built for 5 only
 * ever asks for `pack/v5/` (and never mixes in another schema's files).
 *
 * What is stored, by name relative to the index's folder (the names the index lists):
 *   state.json                       `{index, ruwat, drop}`: the index the kept ruwāt were last fully synced against
 *   state.next.json                  its copy while it is being written (`NEXT`)
 *   madinah15/{rawi}/{bundle}.{hash16}.json, options/{rawi}.{hash16}.json    the files themselves
 * A rāwī is available only when it is in `state.ruwat`, which is written last, after every file of the index the
 * sync was against is stored and checked. Until then the old state (and the old files, which stay until then) keep
 * serving; an interrupted download leaves files that the next try finds and does not fetch again.
 *
 * The app also carries a seed: the packs of all the ruwāt inside the build (`Seed`). With no state the seed's index is
 * the current one, a file the seed has is read from it and is never copied into the store or downloaded, and a sync
 * fetches only what is in neither. The state records which seed it was made over; an app update that ships another seed
 * starts again from that seed (the older stored files are removed).
 *
 * No network, a retired schema and a bad file are values (`SyncOutcome`), never exceptions the page dies of.
 */
import { PACK_SCHEMA, packIndexPath, type IndexFile, type PackIndex } from "./pack.ts";
import { fetchBegin, readBody, StartupError } from "./load.ts";

export const DEFAULT_ORIGIN = "https://al-mushaf.pages.dev";

// --- storage ---------------------------------------------------------------------------------------------

/** A flat store of files by name (index-relative, "/" inside), bytes in and bytes out. */
export interface FileStorage {
  get(name: string): Promise<Uint8Array | null>;
  put(name: string, bytes: Uint8Array): Promise<void>;
  delete(name: string): Promise<void>;
  list(): Promise<string[]>;
}

/** For tests (and anything that must not touch a disk). */
export class MemoryStorage implements FileStorage {
  readonly files = new Map<string, Uint8Array>();
  async get(name: string) { return this.files.get(name) ?? null; }
  async put(name: string, bytes: Uint8Array) { this.files.set(name, bytes.slice()); }
  async delete(name: string) { this.files.delete(name); }
  async list() { return [...this.files.keys()]; }
}

/** The browser's storage: IndexedDB. Chosen over the Cache API because the files are ours and keyed by name, not
 *  responses to requests (no Request/Response juggling, `list` is a key listing), and bytes go in and out as they
 *  are. It is the store a plain browser (the app build opened on localhost, the Android WebView if the shell has no
 *  Filesystem plugin) uses; the web demo does not use it. Not testable under node (no IndexedDB): run in Chromium. */
export class IndexedDbStorage implements FileStorage {
  private db: Promise<IDBDatabase> | null = null;
  private readonly dbName: string;
  constructor(dbName = "al-mushaf-packs") { this.dbName = dbName; }
  private open(): Promise<IDBDatabase> {
    this.db ??= new Promise((ok, no) => {
      const rq = indexedDB.open(this.dbName, 1);
      rq.onupgradeneeded = () => rq.result.createObjectStore("files");
      rq.onsuccess = () => ok(rq.result);
      rq.onerror = () => no(rq.error);
    });
    return this.db;
  }
  private async run<T>(mode: IDBTransactionMode, f: (s: IDBObjectStore) => IDBRequest<T>): Promise<T> {
    const db = await this.open();
    return new Promise((ok, no) => {
      const tx = db.transaction("files", mode);
      const rq = f(tx.objectStore("files"));
      tx.oncomplete = () => ok(rq.result);
      tx.onerror = tx.onabort = () => no(tx.error);
    });
  }
  async get(name: string) {
    const v = await this.run<ArrayBuffer | undefined>("readonly", (s) => s.get(name));
    return v ? new Uint8Array(v) : null;
  }
  async put(name: string, bytes: Uint8Array) {
    const copy = bytes.slice().buffer;
    await this.run("readwrite", (s) => s.put(copy, name));
  }
  async delete(name: string) { await this.run("readwrite", (s) => s.delete(name)); }
  async list() { return (await this.run("readonly", (s) => s.getAllKeys())).map(String); }
}

/** The subset of the Capacitor Filesystem plugin used here (its `readFile` result `data` is base64 when no
 *  `encoding` is given; `readdir` lists names, as strings in old versions and `{name, type}` in newer). */
export interface CapFilesystem {
  writeFile(o: { path: string; data: string; directory: string; recursive?: boolean }): Promise<unknown>;
  readFile(o: { path: string; directory: string }): Promise<{ data: string | Blob }>;
  deleteFile(o: { path: string; directory: string }): Promise<unknown>;
  readdir(o: { path: string; directory: string }): Promise<{ files: (string | { name: string; type?: string })[] }>;
}
/** The shell's plugin, if this page runs inside the Capacitor shell (the shell provides it; `web/` does not depend on
 *  @capacitor/*). */
export const capacitorFilesystem = (): CapFilesystem | null =>
  (globalThis as { Capacitor?: { Plugins?: { Filesystem?: CapFilesystem } } }).Capacitor?.Plugins?.Filesystem ?? null;

const b64 = (b: Uint8Array) => {
  let s = "";
  for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode(...b.subarray(i, i + 0x8000));
  return btoa(s);
};
const unb64 = (s: string) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));

/** The Capacitor shell's storage: the Filesystem plugin, directory LIBRARY_NO_CLOUD (kept on the device, not backed
 *  up to iCloud), under `packs/v{schema}/`; another layout's than the default under `packs/{layout}/v{schema}/`, which no
 *  listing of the default's folder reaches.
 *  Run on the Android emulator (base64 write and read back, `list`, `delete`, missing files; LIBRARY_NO_CLOUD is the
 *  app's files/ folder there). Not yet run on iOS. `kind`: the folder in place of `packs`, for what is beside them (side_store.ts). */
export class CapacitorStorage implements FileStorage {
  private readonly dir: string;
  private readonly fs: CapFilesystem;
  private readonly directory: string;
  constructor(fs: CapFilesystem, schema = PACK_SCHEMA, directory = "LIBRARY_NO_CLOUD", base = "", kind = "packs") {
    this.fs = fs;
    this.directory = directory;
    this.dir = `${kind}${base}/v${schema}/`;
  }
  async get(name: string) {
    try {
      const r = await this.fs.readFile({ path: this.dir + name, directory: this.directory });
      return typeof r.data === "string" ? unb64(r.data) : new Uint8Array(await r.data.arrayBuffer());
    } catch { return null; }   // the plugin throws for a file that does not exist
  }
  async put(name: string, bytes: Uint8Array) {
    await this.fs.writeFile({ path: this.dir + name, data: b64(bytes), directory: this.directory, recursive: true });
  }
  async delete(name: string) {
    try { await this.fs.deleteFile({ path: this.dir + name, directory: this.directory }); } catch { /* already gone */ }
  }
  async list() {
    const out: string[] = [];
    const walk = async (rel: string): Promise<void> => {
      let r;
      try { r = await this.fs.readdir({ path: this.dir + rel, directory: this.directory }); } catch { return; }
      for (const e of r.files) {
        const n = typeof e === "string" ? e : e.name;
        if (typeof e !== "string" && e.type === "directory") await walk(`${rel}${n}/`);
        else if (typeof e === "string" && !n.includes(".")) await walk(`${rel}${n}/`);   // old plugin: names only
        else out.push(rel + n);
      }
    };
    await walk("");
    return out;
  }
}

/** The storage this page should use for the layout under `base` ("" for the default; src/edition.ts): the shell's Filesystem if
 *  there, else IndexedDB. Each layout has its own, as each has its own index and state; so has each `kind` of data. */
export const defaultStorage = (base = "", kind = "packs", schema = PACK_SCHEMA): FileStorage => {
  const fs = capacitorFilesystem();
  return fs ? new CapacitorStorage(fs, schema, "LIBRARY_NO_CLOUD", base, kind) : new IndexedDbStorage(`al-mushaf-${kind}${base.replace("/", "-")}`);
};

// --- the store ------------------------------------------------------------------------------------------

/** What the store keeps as `state.json`. `drop`: files of an earlier state to delete at the next `open` (a sync made
 *  while a page still reads them leaves them in place). */
export interface State { schema: number; index: PackIndex; ruwat: string[]; drop: string[]; seed?: string }
/** The state is written to `NEXT` first, then over `STATE`, and `NEXT` is deleted: a file being written is cut short until it
 *  is done, and the app may be closed or the page loaded again meanwhile. One of the two is whole at every moment. */
const STATE = "state.json", NEXT = "state.next.json";
export const STATE_FILES: readonly string[] = [STATE, NEXT];
/** Writes a state so that it can be read at every moment of the writing. */
export async function keepWhole(storage: FileStorage, bytes: Uint8Array): Promise<void> {
  await storage.put(NEXT, bytes);
  await storage.put(STATE, bytes);
  await storage.delete(NEXT).catch(() => {});   // left there it does no harm: it is only read where STATE cannot be
}
/** The state kept, by `read`, which throws at what is not one; null where none can be read. */
export async function readWhole<T>(storage: FileStorage, read: (bytes: Uint8Array) => T): Promise<T | null> {
  for (const name of [STATE, NEXT, STATE]) {   // (STATE again: the write it was cut short by may have ended meanwhile)
    const b = await storage.get(name);
    try { if (b) return read(b); } catch { /* the next one */ }
  }
  return null;
}

/** The one status line for a finished (or failed) update. The offline line must start with the words the mobile checks
 *  look for (mobile/scripts/ios.mjs, android.mjs). A sync that throws is "Update failed", never "Checking…" for good. */
export function syncLine(r: SyncOutcome | { error: unknown }): string {
  if ("error" in r) return `Update failed: ${r.error instanceof Error ? r.error.message : String(r.error)}`;
  return r.status === "ok" ? `${r.message}. Close and reopen the app to use them.`
    : r.status === "beside" ? "Stops and signs updated. Reopen the app to see them on every page."
    : r.status === "current" ? "Readings are up to date."
    : r.status === "offline" ? `Offline or too slow: using the readings already in the app. (${r.message})`
    : r.status === "retired" ? "This version of the app is too old: update it. The built-in readings still work."
    : `Update failed: ${r.message}`;
}

/** Whether that line asks something of the reader (reopen the app, update it) or tells of a failure: only then is it shown
 *  over the page (packnote.ts). Up to date and offline are how the app always is, and corrected stops are on the pages opened from
 *  then on: the View sheet's line is enough. */
export const syncAsks = (r: SyncOutcome | { error: unknown }): boolean => "error" in r || !["current", "offline", "beside"].includes(r.status);

/** What is said of the layouts' syncs together: the one that asks most of the reader (a failure, then an app too old, then an
 *  update to reopen for), and "up to date" only where every one of them is. */
export function weightiest(got: readonly (SyncOutcome | { error: unknown })[]): SyncOutcome | { error: unknown } {
  const weight = (r: SyncOutcome | { error: unknown }) => ("error" in r ? 5 : { current: 0, beside: 0, offline: 1, ok: 2, retired: 3, failed: 4 }[r.status]);
  return got.reduce((a, b) => (weight(b) > weight(a) ? b : a));
}

/** The layouts brought to the site's one after another, and what is said of them together. It never rejects: a sync that
 *  throws is an outcome like the others, and the layouts after it still get theirs. Offline, the rest are not tried: they
 *  would wait for the same site. */
export async function updateEach(bases: readonly string[], update: (base: string) => Promise<SyncOutcome>): Promise<SyncOutcome | { error: unknown }> {
  const got: (SyncOutcome | { error: unknown })[] = [];
  for (const base of bases) {
    const r = await update(base).catch((error: unknown) => ({ error }));
    got.push(r);
    if ("status" in r && r.status === "offline") break;
  }
  return weightiest(got);
}

export type SyncOutcome =
  | { status: "ok"; message: string }                  // everything is in; the stored index is the new one
  | { status: "current"; message: string }             // nothing to do
  | { status: "beside"; message: string }              // the packs are current; stops or signs were fetched (side_store.ts)
  | { status: "offline"; message: string }             // no network (or the site did not answer); what is stored is untouched
  | { status: "retired"; message: string }             // the schema's index is 404: keep what is stored, the app needs updating
  | { status: "failed"; message: string };             // a file stayed wrong, the site changed under us, or the device would not store

export interface Progress { files: number; totalFiles: number; bytes: number; totalBytes: number }

/** `keepOld`: the files a sync replaces stay until the next `open`. `beside`: what goes with the packs of the new index, fetched
 *  once they are all in and before the switch to them (side_store.ts); false where the connection was lost, and nothing is
 *  switched: the next sync finds what came. */
export interface SyncOptions { keepOld?: boolean; beside?: (index: PackIndex) => Promise<boolean> }

/** The copy of the packs inside the app (the app build's own `pack/v5/`): an index and a way to read its files. A file
 *  the seed has (by name: names carry the content hash) is read from it and never copied into the store or downloaded. */
export interface Seed {
  index: PackIndex;
  read(file: string): Promise<Uint8Array | null>;
}

export interface StoreOptions {
  origin?: string;
  seed?: Seed;
  fetch?: typeof fetch;
  schema?: number;
  /** Tries a file gets before the round is given up (a wrong or missing file, a stalled or lost connection). */
  fileTries?: number;
  /** The most a try of a file waits for its response to begin. */
  fileHeadersMs?: number;
  /** The most a try waits for the next bytes of a file: a download that stalls ends here, not never, while a slow one that
   *  keeps moving is not cut off. */
  fileStallMs?: number;
  /** Pause before the next try of a file after a stall or a lost connection is this times the try's number. */
  retryMs?: number;
  /** Rounds from the index (docs/packs.md step 4: "two or three tries"). */
  rounds?: number;
  concurrency?: number;
}

const hex = (b: ArrayBuffer) => [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join("");
export const sha256Hex = async (b: Uint8Array) => hex(await crypto.subtle.digest("SHA-256", b as BufferSource));
const matches = async (b: Uint8Array, e: IndexFile) => b.length === e.bytes && (await sha256Hex(b)) === e.sha256;
const enc = new TextEncoder(), dec = new TextDecoder();

export class Offline extends Error {}
/** The device would not open its storage (blocked by the browser, a private window, no room): nothing can be kept, and the
 *  start-up error box says so (src/startup.ts). */
export class StorageError extends StartupError {}
export class Stale extends Error {}   // a file the index lists is missing or wrong: the site was deployed since the index

/** A file of an index from the site: its bytes only where they are what the index says, so nothing else is ever stored.
 *  `Offline`: the connection was lost; `Stale`: the file is gone or stayed wrong, so the index is no longer the site's. */
export async function fetchFile(net: typeof fetch, url: string, e: IndexFile, o: { tries: number; headersMs: number; stallMs: number; retryMs: number }): Promise<Uint8Array> {
  let why = "";
  for (let t = 1; t <= o.tries; t++) {
    if (t > 1 && o.retryMs) await new Promise((ok) => setTimeout(ok, o.retryMs * (t - 1)));
    // a retry goes past the web view's HTTP cache: pack files are served as immutable, so a plain fetch would be
    // answered with the same wrong bytes again (seen in the Android emulator, 2026-12-07). Every try has a limit on
    // silence, not on the whole download (src/load.ts): a stalled download ends in a retry and then a message, not in
    // "Downloading…" for good, and a slow one that keeps delivering is left to finish.
    const init: RequestInit | undefined = t > 1 ? { cache: "reload" } : undefined;
    const lost = (x: unknown) => (x as { name?: string })?.name === "TimeoutError" || (x as { name?: string })?.name === "AbortError"
      ? `${e.file}: ${(x as Error).message}` : `${e.file}: the connection broke (${(x as Error).message})`;
    let r: Response;
    try { r = await fetchBegin(net, url, init, o.headersMs); } catch (x) { why = lost(x); if (t < o.tries) continue; throw new Offline(`${why}, after ${o.tries} tries`); }
    if (r.status === 404) throw new Stale(`${e.file}: HTTP 404 (the site was deployed after the index was fetched)`);
    if (!r.ok) { why = `${e.file}: HTTP ${r.status}`; continue; }
    if ((r.headers.get("content-type") ?? "").toLowerCase().includes("text/html")) { why = `${e.file}: the site answered with a web page, not the file`; continue; }
    let b: Uint8Array;
    try { b = await readBody(r, o.stallMs); } catch (x) { why = lost(x); if (t < o.tries) continue; throw new Offline(`${why}, after ${o.tries} tries`); }
    if (!(await matches(b, e))) { why = `${e.file}: ${b.length} bytes, sha256 not the index's`; continue; }
    return b;
  }
  throw new Stale(why);
}

export class PackStore {
  readonly origin: string;
  readonly schema: number;
  private state: State | null = null;
  private readonly net: typeof fetch;
  private readonly o: Required<Pick<StoreOptions, "fileTries" | "fileHeadersMs" | "fileStallMs" | "retryMs" | "rounds" | "concurrency">>;
  /** What `open` found wrong with `state.json`, if anything (a store with no readable state has nothing available). */
  stateProblem: string | null = null;

  readonly storage: FileStorage;
  private readonly seed: Seed | null;
  private readonly seedFiles = new Set<string>();
  private seedId: string | undefined;
  constructor(storage: FileStorage, opts: StoreOptions = {}) {
    this.storage = storage;
    this.seed = opts.seed ?? null;
    if (this.seed) for (const r of PackStore.ruwatOf(this.seed.index)) for (const e of PackStore.filesOf(this.seed.index, r)) this.seedFiles.add(e.file);
    this.origin = (opts.origin ?? DEFAULT_ORIGIN).replace(/\/+$/, "");
    this.schema = opts.schema ?? PACK_SCHEMA;
    this.net = opts.fetch ?? ((...a) => globalThis.fetch(...a));
    this.o = { fileTries: opts.fileTries ?? 3, fileHeadersMs: opts.fileHeadersMs ?? 30_000, fileStallMs: opts.fileStallMs ?? 30_000, retryMs: opts.retryMs ?? 500, rounds: opts.rounds ?? 3, concurrency: opts.concurrency ?? 4 };
  }

  /** Read the stored state and carry out the removals an earlier sync deferred. */
  async open(): Promise<void> {
    this.state = null;
    this.stateProblem = null;
    // the seed is the same seed whatever build stamped its index: only a change of files is another seed
    this.seedId = this.seed ? await sha256Hex(enc.encode(JSON.stringify({ ...this.seed.index, build: undefined }))) : undefined;
    let raw: Uint8Array | null;
    try { raw = await this.storage.get(STATE); }
    catch (e) { throw new StorageError(`the browser would not open this device's storage for the readings (${(e as Error)?.message ?? e}); it may be blocked, for instance in a private window`); }
    if (!raw) return;
    try { this.state = this.read(raw); }
    catch (e) {
      // cut short: the whole one beside it; and if that is gone by now, the write it was kept for has just ended
      for (const name of [NEXT, STATE]) {
        const other = await this.storage.get(name).catch(() => null);
        try { if (other) { this.state = this.read(other); break; } } catch { /* the next one */ }
      }
      if (!this.state) { this.stateProblem = `the stored state is unreadable (${(e as Error).message}); the stored packs are not used`; return; }
    }
    if (this.seed && this.state.seed !== this.seedId) {   // the app was updated to another seed: its copy is the start again
      this.state = null;
      for (const n of await this.storage.list()) await this.storage.delete(n);
      return;
    }
    if (this.state.drop.length) {
      for (const n of this.state.drop) await this.storage.delete(n);
      this.state = { ...this.state, drop: [] };
      await this.keep(this.state);
    }
  }
  /** A stored state's bytes as a state; throws if they are not one. */
  private read(raw: Uint8Array): State {
    const s = JSON.parse(dec.decode(raw)) as State;
    if (s.schema !== this.schema || !s.index || !Array.isArray(s.ruwat)) throw new Error("not this schema's state");
    return { ...s, drop: s.drop ?? [] };
  }
  /** Writes the state so that it can be read at every moment of the writing (see `NEXT`). */
  private async keep(state: State): Promise<void> {
    await keepWhole(this.storage, enc.encode(JSON.stringify(state)));
  }

  /** What reads now: the state of the last finished sync, else the seed's index with all its ruwāt, else nothing. */
  private base(): { index: PackIndex; ruwat: string[] } | null {
    return this.state ?? (this.seed ? { index: this.seed.index, ruwat: PackStore.ruwatOf(this.seed.index) } : null);
  }
  /** The index of the last finished sync (lists every rāwī the site had then, kept or not), else the seed's, or null. */
  get index(): PackIndex | null { return this.base()?.index ?? null; }
  /** The ruwāt whose files are all in (stored or in the seed). */
  get ruwat(): string[] { return this.base()?.ruwat ?? []; }
  available(rawi: string): boolean { return this.ruwat.includes(rawi); }

  /** A file (index-relative name) as parsed JSON: the seed's copy if the seed has that name (names carry the content
   *  hash, so it is the same file, and the device's storage is not asked for the files the app already holds), else
   *  the store's; throws if neither. */
  async json<T>(file: string): Promise<T> {
    const b = (this.seedFiles.has(file) ? await this.seed!.read(file) : null) ?? (await this.storage.get(file));
    if (!b) throw new Error(`${file}: not stored`);
    return JSON.parse(dec.decode(b)) as T;
  }

  static ruwatOf(index: PackIndex): string[] {
    return [...new Set(Object.keys(index.bundles).map((k) => k.split("/")[0]))].filter((r) => index.options[r]).sort();
  }

  private url(rel: string) { return `${this.origin}/pack/v${this.schema}/${rel}`; }

  /** The live index. `no-cache`: the web view revalidates with the ETag itself (never set If-None-Match by hand:
   *  across origins that fails the preflight, docs/packs.md). */
  async fetchIndex(): Promise<{ status: "ok"; index: PackIndex } | { status: "offline" | "retired" | "failed"; message: string }> {
    const gone = (x: unknown) => (x as { name?: string })?.name === "TimeoutError" || (x as { name?: string })?.name === "AbortError"
      ? `the index from ${this.origin}: ${(x as Error).message}` : `no connection to ${this.origin} (${(x as Error).message})`;
    let r: Response;
    // limits on silence, as for the files (src/load.ts): the index is ~290 KB, which a slow link that keeps delivering
    // must be allowed to finish, while a stalled one ends as "offline", never as a bad index
    try { r = await fetchBegin(this.net, `${this.origin}/${packIndexPath(this.schema)}`, { cache: "no-cache" }, this.o.fileHeadersMs); }
    catch (e) { return { status: "offline", message: gone(e) }; }
    if (r.status === 404) return { status: "retired", message: `pack schema ${this.schema} is retired on ${this.origin}: this app needs updating; what is stored still works` };
    if (!r.ok) return { status: "offline", message: `${this.origin} answered HTTP ${r.status} for the index` };
    let text: string;
    try { text = new TextDecoder().decode(await readBody(r, this.o.fileStallMs)); }
    catch (e) { return { status: "offline", message: gone(e) }; }
    try {
      // a 200 that is a web page (a site with no 404.html, a captive portal) is not a bad index: say what it is
      if ((r.headers.get("content-type") ?? "").toLowerCase().includes("text/html") || /^\s*</.test(text))
        return { status: "failed", message: `${this.origin} answered the index request with a web page, not the index` };
      const index = JSON.parse(text) as PackIndex;
      if (index.schema !== this.schema || !index.bundles || !index.options) throw new Error(`not a schema ${this.schema} index`);
      return { status: "ok", index };
    } catch (e) { return { status: "failed", message: `the index from ${this.origin} is unreadable: ${(e as Error).message}` }; }
  }

  /** The files of one rāwī in an index: its bundles and its catalogue. */
  static filesOf(index: PackIndex, rawi: string): IndexFile[] {
    const out = Object.entries(index.bundles).filter(([k]) => k.split("/")[0] === rawi).map(([, e]) => e as IndexFile);
    if (index.options[rawi]) out.push(index.options[rawi]);
    return out;
  }

  /** Download one rāwī (and keep the others already kept): see `sync`. */
  download(rawi: string, onProgress?: (p: Progress) => void, opts: { keepOld?: boolean } = {}): Promise<SyncOutcome> {
    return this.sync([...new Set([...this.ruwat, rawi])], onProgress, opts);
  }
  /** Bring the store to the live index: every rāwī of it when there is a seed (the app keeps all), else the kept ones. */
  update(onProgress?: (p: Progress) => void, opts: SyncOptions = {}): Promise<SyncOutcome> {
    return this.sync(this.seed ? null : this.ruwat, onProgress, opts);
  }

  /**
   * docs/packs.md steps 1-5 for `want`: fetch the index, fetch every file of those ruwāt that is not stored and
   * correct, check each against its sha256 and length (a wrong file is retried, never stored), and only when all are in
   * write the state (the switch). Then delete what no state lists, unless `keepOld` (a page is still reading the old
   * files: they are deleted at the next `open`).
   */
  sync(want: string[] | null, onProgress?: (p: Progress) => void, opts: SyncOptions = {}): Promise<SyncOutcome> {
    const run = this.chain.then(() => this.syncNow(want, onProgress, opts));   // one sync at a time
    this.chain = run.catch(() => undefined);
    return run;
  }
  private chain: Promise<unknown> = Promise.resolve();
  private async syncNow(wantIn: string[] | null, onProgress: ((p: Progress) => void) | undefined, opts: SyncOptions): Promise<SyncOutcome> {
    let last = "";
    for (let round = 1; round <= this.o.rounds; round++) {
      const live = await this.fetchIndex();
      if (live.status !== "ok") return { status: live.status, message: live.message };
      const index = live.index;
      const want = wantIn ?? PackStore.ruwatOf(index);   // null: every rāwī the site has
      const missingRawi = want.filter((r) => !Object.keys(index.bundles).some((k) => k.split("/")[0] === r) || !index.options[r]);
      const wanted = want.filter((r) => !missingRawi.includes(r));
      if (!wanted.length) return { status: "failed", message: `the site has no ${want.join(", ")} in schema ${this.schema}` };
      const files = new Map<string, IndexFile>();
      for (const r of wanted) for (const e of PackStore.filesOf(index, r)) files.set(e.file, e);
      if (this.base() && wanted.every((r) => this.available(r)) && this.same(index, wanted)) return { status: "current", message: "up to date" };
      let fetched = 0;
      try {
        fetched = await this.fetchAll(files, onProgress);
      } catch (e) {
        if (e instanceof Offline) return { status: "offline", message: e.message };
        if (e instanceof Stale) { last = e.message; continue; }   // the site was deployed since the index: start again from it
        return { status: "failed", message: `could not store the packs: ${(e as Error).message}` };
      }
      if (opts.beside && !await opts.beside(index)) return { status: "offline", message: "the connection was lost" };
      const keep = new Set([...files.keys(), STATE, NEXT]);
      const dropNow = (await this.storage.list()).filter((n) => !keep.has(n));
      const next: State = { schema: this.schema, index, ruwat: [...wanted].sort(), drop: opts.keepOld ? dropNow : [], seed: this.seedId };
      try {
        await this.keep(next);   // the switch
        this.state = next;
        if (!opts.keepOld) for (const n of dropNow) await this.storage.delete(n);
      } catch (e) { return { status: "failed", message: `could not store the packs: ${(e as Error).message}` }; }
      return { status: "ok", message: `updated: ${fetched} files downloaded (${wanted.length} rāwī, ${files.size} files in all)${missingRawi.length ? `; not on the site: ${missingRawi.join(", ")}` : ""}` };
    }
    return { status: "failed", message: `the site kept changing or a file stayed wrong after ${this.o.rounds} tries (${last})` };
  }

  /** The bundles of an index (its keys) that are not in the seed. */
  notInSeed(index: PackIndex): string[] {
    return Object.entries(index.bundles).filter(([, e]) => !this.seedFiles.has(e.file)).map(([k]) => k);
  }

  /** Is the stored state the same for these ruwāt as `index` (every entry, by sha256)? */
  private same(index: PackIndex, wanted: string[]): boolean {
    const base = this.base();
    if (!base) return false;
    return wanted.every((r) => {
      const a = PackStore.filesOf(index, r), b = PackStore.filesOf(base.index, r);
      return a.length === b.length && a.every((e) => b.some((f) => f.file === e.file && f.sha256 === e.sha256));
    });
  }

  private async fetchAll(files: Map<string, IndexFile>, onProgress?: (p: Progress) => void): Promise<number> {
    const all = [...files.values()];
    const p: Progress = { files: 0, totalFiles: all.length, bytes: 0, totalBytes: all.reduce((s, e) => s + e.bytes, 0) };
    const todo: IndexFile[] = [];
    for (const e of all) {
      if (this.seedFiles.has(e.file)) { p.files++; p.bytes += e.bytes; continue; }   // in the app already: never downloaded
      const have = await this.storage.get(e.file);
      if (have && await matches(have, e)) { p.files++; p.bytes += e.bytes; } else todo.push(e);
    }
    onProgress?.({ ...p });
    let failure: Error | null = null;
    let next = 0;
    const worker = async () => {
      while (!failure && next < todo.length) {
        const e = todo[next++];
        try { await this.storage.put(e.file, await fetchFile(this.net, this.url(e.file), e, { tries: this.o.fileTries, headersMs: this.o.fileHeadersMs, stallMs: this.o.fileStallMs, retryMs: this.o.retryMs })); }
        catch (x) { failure ??= x as Error; return; }
        p.files++; p.bytes += e.bytes;
        onProgress?.({ ...p });
      }
    };
    await Promise.all(Array.from({ length: Math.min(this.o.concurrency, todo.length) }, worker));
    if (failure) throw failure;
    return todo.length;
  }
}
