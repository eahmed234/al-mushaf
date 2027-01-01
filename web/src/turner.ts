/** The page turn on screen: `main` moves with the finger (or slides once for a key or a button) and the neighbouring page
 *  comes in beside it, drawn in `leaf`, a box lying over `main`. It moves boxes only: what the neighbour is, and what a
 *  completed turn does, are the caller's (reader.ts). One turn at a time: the next one finishes the running one at once, so
 *  that quick presses neither queue up nor lose a page. */
import { GAP, release, settleMs, turnOf, type Turn } from "./turn.ts";

/** A key's or a button's turn, ms. */
export const SLIDE_MS = 200;
const EASE = "cubic-bezier(.2, 0, 0, 1)";

/** What the turner needs of an element (the tests hand it plain objects). */
export interface Box {
  style: { transform: string };
  hidden?: boolean;
  animate?: (frames: Keyframe[], opt: KeyframeAnimationOptions) => { cancel(): void; onfinish: unknown };
}

export interface TurnerEnv {
  main: Box;
  leaf: Box;
  width(): number;
  /** Is there a page on side `d` (+1 the next)? */
  can(d: Turn): boolean;
  /** Draw the neighbour on side `d` into the leaf; a placeholder where it is not ready, filled when it comes. */
  fill(d: Turn): void;
  /** Empty the leaf. */
  clear(): void;
  /** The turn is done: show that page. `fromPage`: a swipe or an edge tap, not a button. */
  commit(d: Turn, fromPage: boolean): void;
  reduced(): boolean;
  timer?: (f: () => void, ms: number) => unknown;
  untimer?: (h: unknown) => void;
}

export function makeTurner(env: TurnerEnv) {
  const timer = env.timer ?? ((f, ms) => setTimeout(f, ms));
  const untimer = env.untimer ?? ((h) => clearTimeout(h as number));
  let side: Turn = 0, x = 0, up = 0;
  let running: { done: () => void; stop: () => void } | null = null;

  // the two boxes' transform is written here alone: the turn's way sideways, with the lift the margin asked for
  const moved = (a: number) => (up ? `translate(${a}px, ${-up}px)` : `translateX(${a}px)`);
  const still = (a: number) => (a || up ? moved(a) : "");
  const place = (at: number) => {
    x = at;
    env.main.style.transform = still(at);
    if (side && !env.leaf.hidden) env.leaf.style.transform = moved(at - side * (env.width() + GAP));
  };
  const show = (d: Turn) => {
    if (d === side) return;
    side = d;
    if (d && env.can(d)) { env.leaf.hidden = false; env.fill(d); }
    else { env.leaf.hidden = true; env.clear(); }
  };
  const reset = () => {
    side = 0; x = 0;
    env.main.style.transform = env.leaf.style.transform = still(0);
    env.leaf.hidden = true;
    env.clear();
  };
  /** From where the page is to `to`, then `then`. */
  const run = (to: number, ms: number, then: () => void) => {
    const from = x, off = side ? -side * (env.width() + GAP) : 0;
    const move = (b: Box, a: number, z: number) => b.animate?.([{ transform: moved(a) }, { transform: moved(z) }], { duration: ms, easing: EASE, fill: "forwards" });
    const anims = [move(env.main, from, to), env.leaf.hidden ? undefined : move(env.leaf, from + off, to + off)];
    let over = false;
    const stop = () => { over = true; untimer(late); for (const a of anims) a?.cancel(); running = null; };
    const done = () => { if (over) return; stop(); then(); };
    // a timer beside the animation's own end: a hidden tab does not always run animations
    const late = timer(done, anims[0] ? ms + 60 : ms);
    if (anims[0]) anims[0].onfinish = done;
    running = { done, stop };
  };
  const finish = () => running?.done();

  return {
    finish,
    /** The page shown from `px` down (the margin lies over it, src/margin.ts `cut`); 0, from the top. Kept through a
     *  drag, a turn and a spring back. */
    lift(px: number) {
      up = px;
      env.main.style.transform = still(side ? x : 0);
      env.leaf.style.transform = side ? moved(x - side * (env.width() + GAP)) : still(0);
    },
    /** Drop the turn: nothing is committed (a jump, another rāwī, the area resized). */
    cancel() { running?.stop(); reset(); },
    /** Is the page away from its place? */
    moving: () => running !== null || side !== 0,
    /** The page under the finger, `at` px from its place (src/turn.ts `pageAt`). */
    drag(at: number) {
      finish();
      if (env.reduced()) { x = at; return; }   // no movement: the release alone decides
      show(turnOf(at));
      place(at);
    },
    /** The finger lifts, at `at` and `vx` px per ms. */
    end(at: number, vx: number) {
      const w = env.width(), d = release(at, vx, w, env.can);
      if (env.reduced()) { reset(); if (d) env.commit(d, true); return; }
      const to = d * (w + GAP);
      run(to, settleMs(to - x, w), () => { reset(); if (d) env.commit(d, true); });
    },
    /** The finger was taken away (a pinch, the browser): back where it was. */
    back() {
      if (x === 0) { reset(); return; }
      run(0, settleMs(x, env.width()), reset);
    },
    /** One turn for a key, a button or an edge tap. */
    slide(d: Turn, fromPage: boolean) {
      finish();
      if (!d || !env.can(d)) return;
      if (env.reduced()) { env.commit(d, fromPage); return; }
      show(d);
      place(0);
      run(d * (env.width() + GAP), SLIDE_MS, () => { reset(); env.commit(d, fromPage); });
    },
  };
}
