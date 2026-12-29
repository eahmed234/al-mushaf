/**
 * Loading a file from the site, with the three things a plain `fetch(...).then(r => r.json())` leaves out: a time
 * limit, a check that what came back is data and not a web page, and an error that says which file and why.
 *
 * Cloudflare Pages answers a path it does not have with 404 once the site carries a `404.html` (scripts/site_files.ts);
 * before that, and on any dev server, it answered 200 with the app's own page. `fetchChecked` treats an HTML answer to a
 * request for data as a failure of its own kind (`html`), so a missing file is never read as a bad one.
 *
 * No DOM here: the start-up error box that shows these messages is src/startup.ts.
 */

/** Why a file did not load. `missing`: 404. `html`: 200, but a web page where data was asked for. `http`: any other
 *  status. `timeout`: nothing finished in time. `network`: no answer at all. `bad`: it arrived but is not what was
 *  expected (not JSON, a wrong shape). */
export type LoadKind = "missing" | "html" | "http" | "timeout" | "network" | "bad";

/** Something went wrong before the reader could show anything, in words a person can act on. */
export class StartupError extends Error {}

export class LoadError extends StartupError {
  readonly kind: LoadKind;
  readonly what: string;
  readonly status?: number;
  constructor(kind: LoadKind, what: string, detail = "", status?: number) {
    const d = detail ? ` (${detail})` : "";
    super(kind === "missing" ? `${what} is not on the site (HTTP 404)${d}`
      : kind === "html" ? `${what}: the site answered with a web page instead of the file${d}`
      : kind === "http" ? `${what}: the site answered HTTP ${status}${d}`
      : kind === "timeout" ? `${what} did not arrive in time${d}`
      : kind === "network" ? `no connection while loading ${what}${d}`
      : `${what} is not valid${d}`);
    this.kind = kind;
    this.what = what;
    this.status = status;
  }
}

export interface LoadOptions {
  /** What is being loaded, in words for a person ("the font", "the index of the readings"). */
  what: string;
  fetch?: typeof fetch;
  /** The most a try waits for the response to begin (the headers). */
  headersMs?: number;
  /** The most a try waits for the next bytes of the body. A limit on silence, not on the whole download: a slow link that
   *  keeps delivering is never cut off, one that stops is. */
  stallMs?: number;
  /** Tries before giving up, for a timeout, a lost connection or a 5xx; a 404 or a web page is not retried. */
  tries?: number;
  /** Pause before try n+1 is `retryMs * n`. */
  retryMs?: number;
  init?: RequestInit;
}

const secs = (ms: number) => `${(ms / 1000).toFixed(ms < 1000 ? 1 : 0)} s`;
/** What a limit that ran out rejects with: its name is what `isTimeout` (and store.ts) look for. */
export const timeoutError = (msg: string) => new DOMException(msg, "TimeoutError");

/** `fetch` with a limit on how long the response takes to begin. Once the headers are in, the limit is gone: the body has
 *  its own (`readBody`). */
export async function fetchBegin(net: typeof fetch, url: string, init: RequestInit | undefined, headersMs: number): Promise<Response> {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(timeoutError(`no response in ${secs(headersMs)}`)), headersMs);
  try { return await net(url, { ...init, signal: ctl.signal }); } finally { clearTimeout(timer); }
}

/** The body of a response, whole. Rejects with a `TimeoutError` if no bytes arrive for `stallMs`; every chunk that does
 *  arrive starts the wait again, so a slow body that keeps moving loads however long it takes. */
export async function readBody(r: Response, stallMs: number): Promise<Uint8Array> {
  if (!r.body) {
    // no stream to watch, so no silence to measure: a total limit instead, six times the stall limit (two minutes at the
    // default 20 s: the 2.4 MB font still arrives at 20 KB/s), so that this path cannot hang for good either
    const totalMs = stallMs * 6;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const late = new Promise<never>((_, no) => { timer = setTimeout(() => no(timeoutError(`no data for ${secs(totalMs)}`)), totalMs); });
    try { return new Uint8Array(await Promise.race([r.arrayBuffer(), late])); } finally { clearTimeout(timer); }
  }
  const reader = r.body.getReader();
  const chunks: Uint8Array[] = [];
  let total = 0;
  for (;;) {
    let timer: ReturnType<typeof setTimeout> | undefined;
    const stalled = new Promise<never>((_, no) => { timer = setTimeout(() => no(timeoutError(`no data for ${secs(stallMs)}`)), stallMs); });
    try {
      const { done, value } = await Promise.race([reader.read(), stalled]);
      if (done) break;
      chunks.push(value); total += value.length;
    } catch (e) { reader.cancel().catch(() => {}); throw e; }
    finally { clearTimeout(timer); }
  }
  const out = new Uint8Array(total);
  let at = 0;
  for (const c of chunks) { out.set(c, at); at += c.length; }
  return out;
}

const sleep = (ms: number) => new Promise((ok) => setTimeout(ok, ms));
const isTimeout = (e: unknown) => (e as { name?: string })?.name === "TimeoutError" || (e as { name?: string })?.name === "AbortError";

async function once(url: string, o: LoadOptions, read: (bytes: Uint8Array) => unknown): Promise<unknown> {
  const net = o.fetch ?? ((...a) => globalThis.fetch(...a));
  const headersMs = o.headersMs ?? 20_000, stallMs = o.stallMs ?? 20_000;
  let r: Response;
  try { r = await fetchBegin(net, url, o.init, headersMs); }
  catch (e) {
    if (isTimeout(e)) throw new LoadError("timeout", o.what, `no answer in ${secs(headersMs)}`);
    throw new LoadError("network", o.what, (e as Error).message);
  }
  if (r.status === 404) throw new LoadError("missing", o.what);
  if (!r.ok) throw new LoadError("http", o.what, "", r.status);
  if ((r.headers.get("content-type") ?? "").toLowerCase().includes("text/html")) throw new LoadError("html", o.what);
  try { return read(await readBody(r, stallMs)); }
  catch (e) {
    if (e instanceof LoadError) throw e;
    if (isTimeout(e)) throw new LoadError("timeout", o.what, `the download stalled: no data for ${secs(stallMs)}`);
    if (e instanceof SyntaxError) throw new LoadError("bad", o.what, e.message);
    throw new LoadError("network", o.what, (e as Error).message);
  }
}

async function load(url: string, o: LoadOptions, read: (bytes: Uint8Array) => unknown): Promise<unknown> {
  const tries = Math.max(1, o.tries ?? 2);
  for (let t = 1; ; t++) {
    try { return await once(url, o, read); }
    catch (e) {
      const again = e instanceof LoadError && (e.kind === "timeout" || e.kind === "network" || (e.kind === "http" && (e.status ?? 0) >= 500));
      if (!again || t >= tries) throw e;
      await sleep((o.retryMs ?? 400) * t);
    }
  }
}

export const fetchJson = <T>(url: string, o: LoadOptions) => load(url, o, (b) => JSON.parse(new TextDecoder().decode(b))) as Promise<T>;
export const fetchBytes = (url: string, o: LoadOptions) => load(url, o, (b) => b) as Promise<Uint8Array>;

/** A step of start-up that is not a fetch (the shaper, the storage): whatever it throws becomes a `StartupError` that
 *  names the step, so the error box never says only "undefined". */
export async function during<T>(what: string, work: Promise<T> | (() => Promise<T>)): Promise<T> {
  try { return await (typeof work === "function" ? work() : work); }
  catch (e) {
    if (e instanceof StartupError) throw e;
    throw new StartupError(`${what}: ${e instanceof Error ? e.message : String(e)}`);
  }
}

/** The first of `wanted` whose files load, each asked for once, with what `load` gave; null where none does. */
export async function firstThatLoads<T>(wanted: readonly string[], load: (id: string) => Promise<T>): Promise<{ id: string; got: T } | null> {
  for (const id of new Set(wanted)) {
    try { return { id, got: await load(id) }; }
    catch (e) { console.error(e); }
  }
  return null;
}

/** The cause as one sentence, naming the file: for the console and ?dev, not for a reader. */
export const startupMessage = (e: unknown): string =>
  e instanceof StartupError ? e.message : `unexpected error: ${e instanceof Error ? e.message : String(e)}`;
