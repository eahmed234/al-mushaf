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
  /** What is being loaded, in words for a person ("the font", "the pack index"). */
  what: string;
  fetch?: typeof fetch;
  /** The most one try may take, headers and body together. */
  timeoutMs?: number;
  /** Tries before giving up, for a timeout, a lost connection or a 5xx; a 404 or a web page is not retried. */
  tries?: number;
  /** Pause before try n+1 is `retryMs * n`. */
  retryMs?: number;
  init?: RequestInit;
}

const sleep = (ms: number) => new Promise((ok) => setTimeout(ok, ms));
const isTimeout = (e: unknown) => (e as { name?: string })?.name === "TimeoutError" || (e as { name?: string })?.name === "AbortError";

async function once(url: string, o: LoadOptions, read: (r: Response) => Promise<unknown>): Promise<unknown> {
  const net = o.fetch ?? ((...a) => globalThis.fetch(...a));
  const signal = AbortSignal.timeout(o.timeoutMs ?? 20_000);
  let r: Response;
  try { r = await net(url, { ...o.init, signal }); }
  catch (e) {
    if (isTimeout(e)) throw new LoadError("timeout", o.what, `no answer in ${((o.timeoutMs ?? 20_000) / 1000).toFixed(0)} s`);
    throw new LoadError("network", o.what, (e as Error).message);
  }
  if (r.status === 404) throw new LoadError("missing", o.what);
  if (!r.ok) throw new LoadError("http", o.what, "", r.status);
  if ((r.headers.get("content-type") ?? "").toLowerCase().includes("text/html")) throw new LoadError("html", o.what);
  try { return await read(r); }
  catch (e) {
    if (e instanceof LoadError) throw e;
    if (isTimeout(e)) throw new LoadError("timeout", o.what, "the download stalled");
    if (e instanceof SyntaxError) throw new LoadError("bad", o.what, e.message);
    throw new LoadError("network", o.what, (e as Error).message);
  }
}

async function load(url: string, o: LoadOptions, read: (r: Response) => Promise<unknown>): Promise<unknown> {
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

export const fetchJson = <T>(url: string, o: LoadOptions) => load(url, o, (r) => r.json()) as Promise<T>;
export const fetchBytes = (url: string, o: LoadOptions) => load(url, o, async (r) => new Uint8Array(await r.arrayBuffer())) as Promise<Uint8Array>;

/** A step of start-up that is not a fetch (the shaper, the storage): whatever it throws becomes a `StartupError` that
 *  names the step, so the error box never says only "undefined". */
export async function during<T>(what: string, work: Promise<T> | (() => Promise<T>)): Promise<T> {
  try { return await (typeof work === "function" ? work() : work); }
  catch (e) {
    if (e instanceof StartupError) throw e;
    throw new StartupError(`${what}: ${e instanceof Error ? e.message : String(e)}`);
  }
}

/** The cause as one sentence for the error box. */
export const startupMessage = (e: unknown): string =>
  e instanceof StartupError ? e.message : `unexpected error: ${e instanceof Error ? e.message : String(e)}`;
