/**
 * The headless Chrome that sw_proof.ts drives: found on the machine, started, and spoken to in the DevTools protocol over a
 * pipe (no port to look for, no dependency). Every wait is for an event of the protocol or of the page, with a limit; none
 * sleeps. (mobile/scripts/lib/cdp.mjs is for a phone's web view: one page, and it asks again and again.)
 */
import { spawn } from "node:child_process";
import { accessSync, constants, readdirSync } from "node:fs";
import { homedir } from "node:os";
import { delimiter, join } from "node:path";
import type { Readable, Writable } from "node:stream";

const runs = (f: string) => { try { accessSync(f, constants.X_OK); return true; } catch { return false; } };

/** `CHROME`, else the first of the usual names on the path, else the newest of Playwright's; null with none (and where
 *  `CHROME` names what is not there). */
export function findChrome(env: Record<string, string | undefined> = process.env, home = homedir()): string | null {
  if (env.CHROME) return runs(env.CHROME) ? env.CHROME : null;
  for (const name of ["google-chrome", "chromium", "chromium-browser"])
    for (const dir of (env.PATH ?? "").split(delimiter)) if (dir && runs(join(dir, name))) return join(dir, name);
  const kept = join(home, ".cache/ms-playwright");
  let builds: string[] = [];
  try { builds = readdirSync(kept).filter((d) => /^chromium-\d+$/.test(d)); } catch { /* none */ }
  return builds.sort((a, b) => +b.slice(9) - +a.slice(9)).map((d) => join(kept, d, "chrome-linux64/chrome")).find(runs) ?? null;
}

/** How long a wait may take before it is a failure. */
export const LIMIT_MS = 10_000;

interface Event { method: string; params: any; sessionId?: string }

export async function launch(bin: string, profile: string) {
  const child = spawn(bin, ["--headless=new", "--remote-debugging-pipe", `--user-data-dir=${profile}`, "--no-first-run", "--no-default-browser-check",
    "--disable-background-networking", "--disable-extensions", "--disable-gpu", "--mute-audio", "--lang=en-US", "--window-size=1100,900", "about:blank"],
    { stdio: ["ignore", "ignore", "pipe", "pipe", "pipe"] });
  const to = child.stdio[3] as Writable, from = child.stdio[4] as Readable;
  let stderr = "";
  child.stderr!.on("data", (d) => { stderr = (stderr + d).slice(-2000); });
  const pending = new Map<number, { ok: (r: any) => void; no: (e: Error) => void }>();
  const heard = new Set<(e: Event) => void>();
  let id = 0, gone: Error | null = null, buffer = "";
  const lost = (why: string) => {
    gone ??= new Error(`Chrome ${why}${stderr ? `: ${stderr.trim().split("\n").slice(-3).join(" | ")}` : ""}`);
    for (const p of pending.values()) p.no(gone);
    pending.clear();
  };
  const exited = new Promise<void>((ok) => { child.on("exit", (code) => { lost(`ended (${code})`); ok(); }); child.on("error", (e) => { lost(`did not start (${e.message})`); ok(); }); });
  to.on("error", () => lost("closed its pipe"));
  from.setEncoding("utf8");
  from.on("data", (d: string) => {
    const parts = (buffer + d).split("\0");
    buffer = parts.pop()!;
    for (const m of parts.map((p) => JSON.parse(p))) {
      if (m.id === undefined) { for (const f of [...heard]) f(m); continue; }
      const p = pending.get(m.id);
      pending.delete(m.id);
      if (m.error) p?.no(new Error(m.error.message));
      else p?.ok(m.result);
    }
  });
  const send = (method: string, params: object = {}, sessionId?: string) => new Promise<any>((ok, no) => {
    if (gone) { no(gone); return; }
    const t = setTimeout(() => { pending.delete(n); no(new Error(`no answer to ${method} in ${2 * LIMIT_MS} ms`)); }, 2 * LIMIT_MS);
    const n = ++id;
    pending.set(n, { ok: (r) => { clearTimeout(t); ok(r); }, no: (e) => { clearTimeout(t); no(e); } });
    to.write(`${JSON.stringify({ id: n, method, params, sessionId })}\0`);
  });
  /** The next such event. Ask for it before doing what brings it; `drop` where it turns out not to be wanted. */
  const next = (method: string, sessionId: string, ms = LIMIT_MS) => {
    let drop = () => {};
    const came = new Promise<any>((ok, no) => {
      const f = (e: Event) => { if (e.method === method && e.sessionId === sessionId) { drop(); ok(e.params); } };
      const t = setTimeout(() => { drop(); no(new Error(`no ${method} in ${ms} ms`)); }, ms);
      drop = () => { clearTimeout(t); heard.delete(f); };
      heard.add(f);
    });
    came.catch(() => {});   // (waited for later, or dropped)
    return { came, drop: () => drop() };
  };

  /** A tab. `errors`: what its scripts threw and nothing caught. */
  async function tab() {
    const { targetId } = await send("Target.createTarget", { url: "about:blank" });
    const { sessionId } = await send("Target.attachToTarget", { targetId, flatten: true });
    const call = (method: string, params: object = {}) => send(method, params, sessionId);
    const errors: string[] = [];
    heard.add((e) => { if (e.sessionId === sessionId && e.method === "Runtime.exceptionThrown") errors.push(e.params.exceptionDetails.exception?.description ?? e.params.exceptionDetails.text); });
    for (const d of ["Runtime", "Page", "Network"]) await call(`${d}.enable`);
    await call("Page.setLifecycleEventsEnabled", { enabled: true });

    /** The value of an expression in the page, a promise awaited; the page's exception is thrown here. */
    async function ev<T = any>(expression: string): Promise<T> {
      const r = await call("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });
      if (r.exceptionDetails) throw new Error((r.exceptionDetails.exception?.description ?? r.exceptionDetails.text).split("\n")[0].replace(/^Error: /, ""));
      return r.result.value as T;
    }
    /** What the expression is once it is truthy, looked at again at every change of the document. */
    const until = <T = any>(expression: string, what: string, ms = LIMIT_MS) => ev<T>(`new Promise((ok, no) => {
      const look = () => { const v = (${expression}); if (v) { seen.disconnect(); clearTimeout(t); ok(v); } };
      const seen = new MutationObserver(look);
      const t = setTimeout(() => { seen.disconnect(); no(new Error(${JSON.stringify(`${what}: not in ${ms} ms`)})); }, ${ms});
      seen.observe(document, { subtree: true, childList: true, attributes: true, characterData: true });
      look();
    })`);
    /** Does `go` and waits for the page it loads. A page the browser could not load is a failure. */
    async function load(go: () => Promise<unknown>, what: string): Promise<void> {
      const loaded = next("Page.loadEventFired", sessionId);
      try { await go(); await loaded.came; } finally { loaded.drop(); }
      if ((await ev<string>("location.protocol")) === "chrome-error:") throw new Error(`${what} does not open`);
    }
    /** Every event of this method, as it comes, until the answer is called. */
    const on = (method: string, f: (params: any) => void) => {
      const g = (e: Event) => { if (e.method === method && e.sessionId === sessionId) f(e.params); };
      heard.add(g);
      return () => { heard.delete(g); };
    };
    /** Opens the page. `quiet`: and waits for Chrome's word that its network has gone quiet (no request for half a second). */
    async function open(url: string, quiet = false): Promise<void> {
      // (a URL that differs only after its # is no new page to the browser: by way of a blank one)
      if ((await ev<string>("location.href")).split("#")[0] === url.split("#")[0]) await load(() => call("Page.navigate", { url: "about:blank" }), "about:blank");
      const idle = new Set<string>();
      let came = () => {}, loader = "";
      const off = on("Page.lifecycleEvent", (p) => { if (p.name === "networkIdle") { idle.add(p.loaderId); came(); } });
      try {
        await load(async () => { loader = (await call("Page.navigate", { url })).loaderId; }, new URL(url).pathname);
        if (quiet) await new Promise<void>((ok, no) => {
          const t = setTimeout(() => no(new Error(`${new URL(url).pathname}: its network is not quiet in ${LIMIT_MS} ms`)), LIMIT_MS);
          (came = () => { if (idle.has(loader)) { clearTimeout(t); ok(); } })();
        });
      } finally { off(); }
    }
    return {
      targetId, sessionId, errors, call, ev, until, load, on, open,
      next: (method: string, ms?: number) => next(method, sessionId, ms),
      reload: (what: string) => load(() => call("Page.reload"), what),
      offline: (off: boolean) => call("Network.emulateNetworkConditions", { offline: off, latency: 0, downloadThroughput: -1, uploadThroughput: -1 }),
      close: () => send("Target.closeTarget", { targetId }),
    };
  }
  await send("Browser.getVersion");   // (fails here, with Chrome's last words, where it will not start)
  return {
    tab,
    async close() {
      const t = setTimeout(() => child.kill("SIGKILL"), 3000);
      await send("Browser.close").catch(() => child.kill());
      await exited;
      clearTimeout(t);
    },
  };
}
export type Browser = Awaited<ReturnType<typeof launch>>;
export type Tab = Awaited<ReturnType<Browser["tab"]>>;
