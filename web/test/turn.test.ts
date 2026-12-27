/** The page turn and the sheet's drag: the arithmetic (src/turn.ts) and the turner's one turn at a time (src/turner.ts),
 *  with plain objects for the boxes and a timer run by hand. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { GAP, pageAt, release, settleMs, sheetCloses, speed, type Turn } from "../src/turn.ts";
import { makeTurner, SLIDE_MS } from "../src/turner.ts";
import { dragToClose } from "../src/sheetdrag.ts";

const both = () => true;
const W = 390;

test("the page follows the finger 1:1, and gives way at the first and last page", () => {
  assert.equal(pageAt(137, W, both), 137);
  assert.equal(pageAt(-90, W, both), -90);
  assert.equal(pageAt(9999, W, both), W + GAP, "never past the neighbour's own place");
  const last = (d: Turn) => d < 0;   // no next page
  const held = pageAt(200, W, last);
  assert.ok(held > 0 && held < 70, String(held));
  assert.ok(pageAt(2000, W, last) < W * 0.35, "it never reaches a turn");
  assert.ok(pageAt(2000, W, last) > held);
  assert.equal(pageAt(-200, W, last), -200);
});

test("a release completes past 30% of the width or on a flick, else springs back", () => {
  assert.equal(release(W * 0.31, 0, W, both), 1, "right brings the next");
  assert.equal(release(-W * 0.31, 0, W, both), -1);
  assert.equal(release(W * 0.29, 0, W, both), 0);
  assert.equal(release(40, 0.4, W, both), 1, "a flick");
  assert.equal(release(40, 0.3, W, both), 0, "too slow for a flick");
  assert.equal(release(6, 0.9, W, both), 0, "a tap that slid");
  assert.equal(release(-40, -0.5, W, both), -1);
  assert.equal(release(W * 0.6, -0.5, W, both), 0, "flicked back");
  assert.equal(release(W * 0.6, 1, W, () => false), 0, "no page that way");
  assert.equal(release(0, 1, W, both), 0);
});

test("the settle takes 180 to 260 ms, by the distance left", () => {
  assert.equal(settleMs(0, W), 180);
  assert.equal(settleMs(W, W), 260);
  assert.equal(settleMs(-W / 2, W), 220);
  assert.equal(settleMs(5 * W, W), 260);
});

test("the speed is that of the last 100 ms, and nothing where the finger rested", () => {
  assert.equal(speed([[0, 0], [20, 10], [40, 30]], 45), 30 / 40);
  assert.equal(speed([[0, 0], [500, 300], [550, 280]], 555), -0.4, "the old samples do not count");
  assert.equal(speed([[0, 0], [20, 200]], 400), 0, "rested");
  assert.equal(speed([[0, 0]], 1), 0);
  assert.equal(speed([[0, 0], [300, 60]], 310), 0.2, "one sample in the window: from the one before");
});

test("a sheet closes past a quarter of its height or on a flick towards its edge", () => {
  assert.ok(sheetCloses(101, 400, 0));
  assert.ok(!sheetCloses(99, 400, 0));
  assert.ok(sheetCloses(20, 400, 0.5));
  assert.ok(!sheetCloses(300, 400, -0.5), "flicked back");
  assert.ok(!sheetCloses(0, 400, 1));
});

/** A turner on plain boxes: `commits` what was turned to, `run()` lets the timers that are due fire. */
function rig(opt: { pages?: number; reduced?: boolean } = {}) {
  let page = 5;
  const last = opt.pages ?? 604;
  const commits: number[] = [], filled: Turn[] = [], timers = new Map<number, () => void>();
  let n = 0;
  const main = { style: { transform: "" } }, leaf = { style: { transform: "" }, hidden: true };
  const can = (d: Turn) => d !== 0 && page + d >= 1 && page + d <= last;
  const turner = makeTurner({
    main, leaf, width: () => W, can, fill: (d) => filled.push(d), clear: () => {},
    commit: (d) => { if (can(d)) { page += d; commits.push(page); } },
    reduced: () => !!opt.reduced,
    timer: (f) => { timers.set(++n, f); return n; },
    untimer: (h) => { timers.delete(h as number); },
  });
  const run = () => { for (const [h, f] of [...timers]) { timers.delete(h); f(); } };
  return { turner, main, leaf, commits, filled, timers, run, page: () => page };
}

test("quick presses neither queue up nor lose a page", () => {
  const r = rig();
  for (let i = 0; i < 4; i++) r.turner.slide(1, false);
  assert.deepEqual(r.commits, [6, 7, 8], "each press finishes the one before");
  assert.equal(r.timers.size, 1, "one turn in flight");
  r.run();
  assert.deepEqual(r.commits, [6, 7, 8, 9]);
  assert.equal(r.main.style.transform, "");
  assert.ok(r.leaf.hidden && !r.turner.moving());
  r.run();
  assert.equal(r.commits.length, 4, "nothing is committed twice");
});

test("at the last page nothing turns", () => {
  const r = rig({ pages: 5 });
  r.turner.slide(1, false);
  r.run();
  assert.deepEqual(r.commits, []);
});

test("a drag moves both boxes; the release commits or springs back", () => {
  const r = rig();
  r.turner.drag(150);
  assert.equal(r.main.style.transform, "translateX(150px)");
  assert.equal(r.leaf.style.transform, `translateX(${150 - W - GAP}px)`, "the next page is on the left");
  r.turner.drag(-20);
  assert.deepEqual(r.filled, [1, -1], "the other neighbour when the finger crosses back");
  assert.equal(r.leaf.style.transform, `translateX(${-20 + W + GAP}px)`);
  r.turner.end(-20, 0);
  r.run();
  assert.deepEqual(r.commits, []);
  r.turner.drag(200);
  r.turner.end(200, 0);
  assert.deepEqual(r.commits, [], "not before it has settled");
  r.run();
  assert.deepEqual(r.commits, [6]);
});

test("a turn given up commits nothing", () => {
  const r = rig();
  r.turner.slide(1, false);
  r.turner.cancel();
  r.run();
  assert.deepEqual(r.commits, []);
  r.turner.drag(100);
  r.turner.back();
  r.run();
  assert.deepEqual(r.commits, []);
  assert.equal(r.main.style.transform, "");
});

test("with reduced motion nothing moves and the page just changes", () => {
  const r = rig({ reduced: true });
  r.turner.drag(200);
  assert.equal(r.main.style.transform, "");
  r.turner.end(200, 0);
  r.turner.slide(1, false);
  assert.deepEqual(r.commits, [6, 7]);
  assert.equal(r.timers.size, 0);
  assert.ok(r.leaf.hidden);
});

test("a turn takes 200 ms for a press", () => {
  assert.equal(SLIDE_MS, 200);
});

test("a sheet follows a touch on its handle only, and closes when dragged far", async () => {
  (globalThis as any).matchMedia = () => ({ matches: false });
  const on = new Map<string, (e: any) => void>();
  const el = { style: { transform: "", transition: "" }, offsetHeight: 400, setPointerCapture() {}, addEventListener: (t: string, f: (e: any) => void) => on.set(t, f) };
  let closed = 0;
  dragToClose(el as unknown as HTMLElement, { active: () => true, handle: (e) => (e as any).onHandle, dir: () => 1, close: () => closed++ });
  const drag = (to: number, more: object = {}) => {
    const e = (y: number, t: number) => ({ pointerId: 1, pointerType: "touch", clientY: y, timeStamp: t, onHandle: true, ...more });
    on.get("pointerdown")!(e(0, 0));
    on.get("pointermove")!(e(to, 500));
    const moved = el.style.transform;
    on.get("pointerup")!(e(to, 1000));
    return moved;
  };
  assert.equal(drag(200, { onHandle: false }), "", "a drag in the content is the content's");
  assert.equal(drag(200, { pointerType: "mouse" }), "");
  assert.equal(drag(60), "translateY(60px)");
  await new Promise((ok) => setTimeout(ok, 250));
  assert.equal(closed, 0, "it returns");
  assert.equal(drag(200), "translateY(200px)");
  await new Promise((ok) => setTimeout(ok, 250));
  assert.equal(closed, 1);
});

test("the lift the margin asked for is kept through a drag, a turn and a spring back", () => {
  const r = rig();
  const lifted = (t: string) => /, -140px\)$|^translateY\(-140px\)$/.test(t);
  r.turner.lift(140);
  assert.ok(lifted(r.main.style.transform), r.main.style.transform);
  r.turner.drag(50);
  assert.equal(r.main.style.transform, "translate(50px, -140px)");
  assert.equal(r.leaf.style.transform, `translate(${50 - (W + GAP)}px, -140px)`, "the neighbour beside it, as far up");
  r.turner.end(50, 0);
  r.run();
  assert.ok(lifted(r.main.style.transform) && lifted(r.leaf.style.transform), r.main.style.transform);
  r.turner.slide(1, false);
  assert.ok(lifted(r.main.style.transform));
  r.run();
  r.turner.cancel();
  assert.ok(lifted(r.main.style.transform));
  r.turner.lift(0);
  assert.equal(r.main.style.transform, "");
  // broken input: the sideways move written alone, which drops the lift
  assert.ok(!lifted("translateX(50px)") && !lifted(""));
});
