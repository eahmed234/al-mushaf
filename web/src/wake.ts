/** The screen kept awake while a page is being read: asked for from the first touch, let go when the page is hidden or
 *  after ten minutes with no touch, asked again on the next touch or on coming back. Where the browser has no wake lock,
 *  or says no, nothing happens and nothing is said. */

export interface Sentinel {
  release(): Promise<unknown>;
  addEventListener?(type: "release", f: () => void): void;
}
export interface WakeEnv {
  /** null where there is no wake lock. */
  request(): Promise<Sentinel> | null;
  visible(): boolean;
  now(): number;
  timer(f: () => void, ms: number): unknown;
  untimer(h: unknown): void;
}

export const IDLE_MS = 10 * 60_000;

export function browserWake(): WakeEnv {
  const lock = () => (globalThis.navigator as { wakeLock?: { request(type: "screen"): Promise<Sentinel> } } | undefined)?.wakeLock;
  return {
    request: () => lock()?.request("screen") ?? null,
    visible: () => document.visibilityState === "visible",
    now: () => Date.now(),
    timer: (f, ms) => setTimeout(f, ms),
    untimer: (h) => clearTimeout(h as number),
  };
}

export function wakeKeeper(env: WakeEnv) {
  let held: Sentinel | null = null, asking = false, touched = -Infinity, late: unknown;
  /** Read within the last ten minutes, and on screen. */
  const wanted = () => env.visible() && env.now() - touched < IDLE_MS;
  const drop = () => {
    const h = held;
    held = null;
    h?.release().catch(() => {});
  };
  const ask = () => {
    if (held || asking || !wanted()) return;
    let p: Promise<Sentinel> | null = null;
    try { p = env.request(); } catch { return; }
    if (!p) return;
    asking = true;
    p.then((s) => {
      asking = false;
      held = s;
      // the browser lets it go by itself (hidden, low battery): the next touch asks again
      s.addEventListener?.("release", () => { if (held === s) held = null; });
      if (!wanted()) drop();
    }, () => { asking = false; });
  };
  return {
    touch() {
      touched = env.now();
      env.untimer(late);
      late = env.timer(drop, IDLE_MS);
      ask();
    },
    visibility() { if (env.visible()) ask(); else drop(); },
    held: () => held !== null,
  };
}
