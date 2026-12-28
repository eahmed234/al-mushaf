/**
 * The readings store of the app (docs/packs.md "Syncing"): the published readings (src/readings.ts), all of them, held on the
 * device and filled from the site. One store holds one schema (`DATA_SCHEMA`), so an app built for 6 only ever asks for
 * `data/v6/` (and never mixes in another schema's files).
 *
 * What is stored, by name relative to the index's folder (the names the index lists):
 *   state.json                       `{index, drop, seed}`: the index the store was last fully synced against
 *   state.next.json                  its copy while it is being written (`NEXT`)
 *   text/, stop/, pages/, options/, more/    the files themselves
 * The index is one for every layout and every rāwī, the stops, the signs and the verses with them, and it is switched to whole
 * or not at all: the state is written last, after every file of the index the sync was against is stored and checked. Until
 * then the old state (and the old files) keep serving; an interrupted download leaves files that the next try finds and does
 * not fetch again.
 *
 * The app carries a copy of its own: the files inside the build (`Seed`). With no state the seed's index is the current one,
 * a file the seed has is read from it and is never copied into the store or downloaded, and a sync fetches only what is in
 * neither. The state records which seed it was made over; an app update that ships another seed starts again from that seed
 * (the older stored files are removed).
 *
 * No network, a retired schema and a bad file are values (`SyncOutcome`), never exceptions the page dies of.
 */
import type { IndexFile } from "./pack.ts";
import { DATA_SCHEMA, dataPath, indexFiles, type DataIndex } from "./readings.ts";
import { fetchBegin, readBody, StartupError } from "./load.ts";

/** Where the apps take newer readings from: the same site as name.ts `SITE`, by the address Cloudflare gives it. A bought name can
 *  lapse and be bought by another, who could then send every installed app a text of his own; this one cannot. */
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
  constructor(dbName: string) { this.dbName = dbName; }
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
  rmdir(o: { path: string; directory: string; recursive?: boolean }): Promise<unknown>;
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

/** Where the shell's plugin keeps the files: on the device, not backed up to iCloud. */
const DIRECTORY = "LIBRARY_NO_CLOUD";
/** The Capacitor shell's storage: the Filesystem plugin, directory LIBRARY_NO_CLOUD, under `readings/v{schema}/`.
 *  Run on the Android emulator (base64 write and read back, `list`, `delete`, missing files; LIBRARY_NO_CLOUD is the
 *  app's files/ folder there). Not yet run on iOS. */
export class CapacitorStorage implements FileStorage {
  private readonly dir: string;
  private readonly fs: CapFilesystem;
  private readonly directory: string;
  constructor(fs: CapFilesystem, schema = DATA_SCHEMA, directory = DIRECTORY) {
    this.fs = fs;
    this.directory = directory;
    this.dir = `readings/v${schema}/`;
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

/** The storage this page should use: the shell's Filesystem if there, else IndexedDB. */
export const defaultStorage = (): FileStorage => {
  const fs = capacitorFilesystem();
  return fs ? new CapacitorStorage(fs) : new IndexedDbStorage(`al-mushaf-readings-v${DATA_SCHEMA}`);
};

/** What apps built before schema 6 kept, over 100 MB of it: a store for each layout and each kind of file. */
const OLD_KINDS = ["packs", "stop", "madd", "shawahid"], OLD_LAYOUTS = ["", "-indopak13", "-indopak16"];
/** Removes it. Never rejects: what could not be removed is tried again at the next launch, and what is not there costs nothing. */
export async function dropOld(fs: CapFilesystem | null = capacitorFilesystem(), idb: Pick<IDBFactory, "deleteDatabase"> | undefined = globalThis.indexedDB): Promise<void> {
  for (const kind of OLD_KINDS) {
    if (fs) await fs.rmdir({ path: kind, directory: DIRECTORY, recursive: true }).catch(() => {});
    else for (const l of OLD_LAYOUTS) try { idb?.deleteDatabase(`al-mushaf-${kind}${l}`); } catch { /* blocked */ }
  }
}

// --- the store ------------------------------------------------------------------------------------------

/** What the store keeps as `state.json`. `drop`: files of an earlier state to delete at the next `open` (a sync made
 *  while a page still reads them leaves them in place). */
interface State { schema: number; index: DataIndex; drop: string[]; seed: string }
/** The state is written to `NEXT` first, then over `STATE`, and `NEXT` is deleted: a file being written is cut short until it
 *  is done, and the app may be closed or the page loaded again meanwhile. One of the two is whole at every moment. */
const STATE = "state.json", NEXT = "state.next.json";

/** The one status line for a finished (or failed) update. The offline line must start with the words the mobile checks
 *  look for (mobile/scripts/ios.mjs, android.mjs). A sync that throws is "Update failed", never "Checking…" for good. */
export function syncLine(r: SyncOutcome | { error: unknown }): string {
  if ("error" in r) return `Update failed: ${r.error instanceof Error ? r.error.message : String(r.error)}`;
  return r.status === "ok" ? `${r.message}. Close and reopen the app to use them.`
    : r.status === "current" ? "Readings are up to date."
    : r.status === "offline" ? `Offline or too slow: using the readings already in the app. (${r.message})`
    : r.status === "retired" ? "This version of the app is too old: update it. The built-in readings still work."
    : `Update failed: ${r.message}`;
}

/** Whether that line asks something of the reader (reopen the app, update it) or tells of a failure: only then is it shown
 *  over the page (packnote.ts). Up to date and offline are how the app always is: the Settings tab's line is enough. */
export const syncAsks = (r: SyncOutcome | { error: unknown }): boolean => "error" in r || !["current", "offline"].includes(r.status);

export type SyncOutcome =
  | { status: "ok"; message: string }                  // everything is in; the stored index is the new one
  | { status: "current"; message: string }             // nothing to do
  | { status: "offline"; message: string }             // no network (or the site did not answer); what is stored is untouched
  | { status: "retired"; message: string }             // the schema's index is 404: keep what is stored, the app needs updating
  | { status: "failed"; message: string };             // a file stayed wrong, the site changed under us, or the device would not store

export interface Progress { files: number; totalFiles: number; bytes: number; totalBytes: number }

/** The copy of the readings inside the app (the app build's own `data/v6/`): an index and a way to read its files. A file
 *  the seed has (by name: names carry the content hash) is read from it and never copied into the store or downloaded. */
export interface Seed {
  index: DataIndex;
  read(file: string): Promise<Uint8Array | null>;
}

export interface StoreOptions {
  origin?: string;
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
  /** Rounds from the index (docs/packs.md "Syncing"). */
  rounds?: number;
  concurrency?: number;
}

const hex = (b: ArrayBuffer) => [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join("");
const sha256Hex = async (b: Uint8Array) => hex(await crypto.subtle.digest("SHA-256", b as BufferSource));
const matches = async (b: Uint8Array, e: IndexFile) => b.length === e.bytes && (await sha256Hex(b)) === e.sha256;
const enc = new TextEncoder(), dec = new TextDecoder();
const isIndex = (i: DataIndex | null | undefined): i is DataIndex => !!i && Array.isArray(i.parts) && !!i.layouts && !!i.ruwat && !!i.more;
/** An index without the build that made it: what the readings are. */
const unstamped = (i: DataIndex) => JSON.stringify({ ...i, build: undefined });

class Offline extends Error {}
/** The device would not open its storage (blocked by the browser, a private window, no room): nothing can be kept, and the
 *  start-up error box says so (src/startup.ts). */
export class StorageError extends StartupError {}
class Stale extends Error {}   // a file the index lists is missing or wrong: the site was deployed since the index

/** A file of an index from the site: its bytes only where they are what the index says, so nothing else is ever stored.
 *  `Offline`: the connection was lost; `Stale`: the file is gone or stayed wrong, so the index is no longer the site's. */
async function fetchFile(net: typeof fetch, url: string, e: IndexFile, o: { tries: number; headersMs: number; stallMs: number; retryMs: number }): Promise<Uint8Array> {
  let why = "";
  for (let t = 1; t <= o.tries; t++) {
    if (t > 1 && o.retryMs) await new Promise((ok) => setTimeout(ok, o.retryMs * (t - 1)));
    // a retry goes past the web view's HTTP cache: these files are served as immutable, so a plain fetch would be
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

export class ReadingsStore {
  readonly origin: string;
  readonly schema: number;
  private state: State | null = null;
  private readonly net: typeof fetch;
  private readonly o: Required<Pick<StoreOptions, "fileTries" | "fileHeadersMs" | "fileStallMs" | "retryMs" | "rounds" | "concurrency">>;
  /** What `open` found wrong with `state.json`, if anything (the seed then serves). */
  stateProblem: string | null = null;

  readonly storage: FileStorage;
  private readonly seed: Seed;
  private readonly seedFiles: ReadonlySet<string>;
  private seedId = "";
  constructor(storage: FileStorage, seed: Seed, opts: StoreOptions = {}) {
    this.storage = storage;
    this.seed = seed;
    this.seedFiles = new Set(indexFiles(seed.index).map((e) => e.file));
    this.origin = (opts.origin ?? DEFAULT_ORIGIN).replace(/\/+$/, "");
    this.schema = opts.schema ?? DATA_SCHEMA;
    this.net = opts.fetch ?? ((...a) => globalThis.fetch(...a));
    this.o = { fileTries: opts.fileTries ?? 3, fileHeadersMs: opts.fileHeadersMs ?? 30_000, fileStallMs: opts.fileStallMs ?? 30_000, retryMs: opts.retryMs ?? 500, rounds: opts.rounds ?? 3, concurrency: opts.concurrency ?? 4 };
  }

  /** Read the stored state and carry out the removals an earlier sync deferred. */
  async open(): Promise<void> {
    this.state = null;
    this.stateProblem = null;
    // the seed is the same seed whatever build stamped its index: only a change of files is another seed
    this.seedId = await sha256Hex(enc.encode(unstamped(this.seed.index)));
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
      if (!this.state) { this.stateProblem = `the stored state is unreadable (${(e as Error).message}); the stored readings are not used`; return; }
    }
    if (this.state.seed !== this.seedId) {   // the app was updated to another seed: its copy is the start again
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
    if (s.schema !== this.schema || !isIndex(s.index) || !Array.isArray(s.drop)) throw new Error("not this schema's state");
    return s;
  }
  /** Writes the state so that it can be read at every moment of the writing (see `NEXT`). */
  private async keep(state: State): Promise<void> {
    const bytes = enc.encode(JSON.stringify(state));
    await this.storage.put(NEXT, bytes);
    await this.storage.put(STATE, bytes);
    await this.storage.delete(NEXT).catch(() => {});   // left there it does no harm: it is only read where STATE cannot be
  }

  /** What reads now: the index of the last finished sync, else the seed's. */
  get index(): DataIndex { return this.state?.index ?? this.seed.index; }

  /** A file (index-relative name) as parsed JSON: the seed's copy if the seed has that name (names carry the content
   *  hash, so it is the same file, and the device's storage is not asked for the files the app already holds), else
   *  the store's; throws if neither. */
  async json<T>(file: string): Promise<T> {
    const b = (this.seedFiles.has(file) ? await this.seed.read(file) : null) ?? (await this.storage.get(file));
    if (!b) throw new Error(`${file}: not stored`);
    return JSON.parse(dec.decode(b)) as T;
  }

  private url(rel: string) { return `${this.origin}/${dataPath(this.schema)}${rel}`; }

  /** The live index. `no-cache`: the web view revalidates with the ETag itself (never set If-None-Match by hand:
   *  across origins that fails the preflight, docs/packs.md). */
  private async fetchIndex(): Promise<{ status: "ok"; index: DataIndex } | { status: "offline" | "retired" | "failed"; message: string }> {
    const gone = (x: unknown) => (x as { name?: string })?.name === "TimeoutError" || (x as { name?: string })?.name === "AbortError"
      ? `the index from ${this.origin}: ${(x as Error).message}` : `no connection to ${this.origin} (${(x as Error).message})`;
    let r: Response;
    // limits on silence, as for the files (src/load.ts): a slow link that keeps delivering must be allowed to finish,
    // while a stalled one ends as "offline", never as a bad index
    try { r = await fetchBegin(this.net, this.url("index.json"), { cache: "no-cache" }, this.o.fileHeadersMs); }
    catch (e) { return { status: "offline", message: gone(e) }; }
    if (r.status === 404) return { status: "retired", message: `data schema ${this.schema} is retired on ${this.origin}: this app needs updating; what is stored still works` };
    if (!r.ok) return { status: "offline", message: `${this.origin} answered HTTP ${r.status} for the index` };
    let text: string;
    try { text = new TextDecoder().decode(await readBody(r, this.o.fileStallMs)); }
    catch (e) { return { status: "offline", message: gone(e) }; }
    try {
      // a 200 that is a web page (a site with no 404.html, a captive portal) is not a bad index: say what it is
      if ((r.headers.get("content-type") ?? "").toLowerCase().includes("text/html") || /^\s*</.test(text))
        return { status: "failed", message: `${this.origin} answered the index request with a web page, not the index` };
      const index = JSON.parse(text) as DataIndex;
      if (index.schema !== this.schema || !isIndex(index)) throw new Error(`not a schema ${this.schema} index`);
      return { status: "ok", index };
    } catch (e) { return { status: "failed", message: `the index from ${this.origin} is unreadable: ${(e as Error).message}` }; }
  }

  /**
   * Brings the store to the live index (docs/packs.md "Syncing"): fetch the index, fetch every file of it that is not here and
   * correct, check each against its sha256 and length (a wrong file is retried, never stored), and only when all are in write
   * the state (the switch). The page is still reading the files it started with: those that no state lists are deleted at the
   * next `open`.
   */
  update(onProgress?: (p: Progress) => void): Promise<SyncOutcome> {
    const run = this.chain.then(() => this.sync(onProgress));   // one sync at a time
    this.chain = run.catch(() => undefined);
    return run;
  }
  private chain: Promise<unknown> = Promise.resolve();
  private async sync(onProgress?: (p: Progress) => void): Promise<SyncOutcome> {
    let last = "";
    for (let round = 1; round <= this.o.rounds; round++) {
      const live = await this.fetchIndex();
      if (live.status !== "ok") return { status: live.status, message: live.message };
      const index = live.index;
      if (unstamped(index) === unstamped(this.index)) return { status: "current", message: "up to date" };
      const files = new Map(indexFiles(index).map((e) => [e.file, e]));
      let fetched = 0;
      try {
        fetched = await this.fetchAll([...files.values()], onProgress);
      } catch (e) {
        if (e instanceof Offline) return { status: "offline", message: e.message };
        if (e instanceof Stale) { last = e.message; continue; }   // the site was deployed since the index: start again from it
        return { status: "failed", message: `could not store the readings: ${(e as Error).message}` };
      }
      try {
        const drop = (await this.storage.list()).filter((n) => !files.has(n) && n !== STATE && n !== NEXT);
        const next: State = { schema: this.schema, index, drop, seed: this.seedId };
        await this.keep(next);   // the switch
        this.state = next;
      } catch (e) { return { status: "failed", message: `could not store the readings: ${(e as Error).message}` }; }
      return { status: "ok", message: `updated: ${fetched} files downloaded (${files.size} files in all)` };
    }
    return { status: "failed", message: `the site kept changing or a file stayed wrong after ${this.o.rounds} tries (${last})` };
  }

  private async fetchAll(all: readonly IndexFile[], onProgress?: (p: Progress) => void): Promise<number> {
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
