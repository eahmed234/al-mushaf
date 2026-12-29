/** Continuous scrolling (src/scroller.ts) on a made-up view, pages of made-up heights and a timer run by hand. Each with an input it
 *  must refuse. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { AHEAD, KEEP, makeScroller, READ_AT, type Made } from "../src/scroller.ts";

const H = 800;
const flush = () => new Promise<void>((r) => setImmediate(r));
type El = { page: number };

/** `guess`: what a page's height is taken for before any is made. `slow`: the pages whose making waits for `give`. */
function world(o: { pages?: number[]; h?: (p: number) => number; guess?: number } = {}) {
  const pages = o.pages ?? Array.from({ length: 100 }, (_, i) => i + 1), h = o.h ?? (() => 500);
  const w = {
    y: 0, height: 0, rested: 0, held: false, none: new Set<number>(), slow: new Set<number>(),
    writes: [] as number[], asked: [] as number[], moved: [] as number[], put: new Map<El, number>(), known: new Map<number, number>(),
    timers: new Map<number, () => void>(), waiting: new Map<number, () => void>(), nextTimer: 0,
  };
  const s = makeScroller<El>({
    view: { get scrollTop() { return w.y; }, set scrollTop(v) { w.y = v; w.writes.push(v); }, clientHeight: H },
    pages: () => pages,
    guess: () => o.guess ?? 500,
    make: (page) => {
      w.asked.push(page);
      const made = (): Made<El> | null => { if (w.none.has(page)) return null; w.known.set(page, h(page)); return { el: { page }, h: h(page) }; };
      return w.slow.has(page) ? new Promise((r) => w.waiting.set(page, () => r(made()))) : Promise.resolve(made());
    },
    put: (el, top) => { w.put.set(el, top); },
    drop: (_, el) => { assert.ok(w.put.delete(el), "dropped what was never put"); },
    height: (px) => { w.height = px; },
    moved: (p) => { w.moved.push(p); },
    rested: () => { w.rested++; },
    held: () => w.held,
    timer: (f) => { w.timers.set(++w.nextTimer, f); return w.nextTimer; },
    untimer: (t) => { w.timers.delete(t as number); },
  });
  /** The pages in the strip, in order. */
  const strip = () => [...w.put].map(([el, top]) => ({ page: el.page, top, h: h(el.page) })).sort((a, b) => a.page - b.page);
  return {
    w, s, strip, pages, h,
    /** A page's top, px under the view's. */
    seen: (p: number) => strip().find((x) => x.page === p)!.top - w.y,
    show: async (...a: Parameters<typeof s.show>) => { const got = await s.show(...a); await flush(); return got; },
    /** The reader's own movement. */
    scroll: async (y: number) => { w.y = y; s.scrolled(); await flush(); },
    fire: async () => { const [k, f] = [...w.timers][0]; w.timers.delete(k); f(); await flush(); },
    give: async (p: number) => { w.slow.delete(p); w.waiting.get(p)!(); w.waiting.delete(p); await flush(); },
    /** Where a page should be: the heights before it, the mean of those made for the others. */
    place: (p: number) => {
      const usual = [...w.known.values()].reduce((a, x) => a + x, 0) / w.known.size;
      return pages.slice(0, pages.indexOf(p)).reduce((a, q) => a + (w.known.get(q) ?? usual), 0);
    },
  };
}
type Strip = readonly { page: number; top: number; h: number }[];
/** Each page follows the one before it, in the list and on the screen. */
const joined = (xs: Strip, pages: readonly number[]) => {
  xs.forEach((x, i) => {
    if (!i) return;
    assert.equal(pages.indexOf(x.page), pages.indexOf(xs[i - 1].page) + 1, `a page left out before ${x.page}`);
    assert.ok(Math.abs(x.top - xs[i - 1].top - xs[i - 1].h) < 1e-6, `a gap before ${x.page}`);
  });
};
/** From `a` to `b` of the strip there is a page everywhere. */
const covered = (xs: Strip, a: number, b: number) => {
  let y = a;
  for (const x of [...xs].sort((p, q) => p.top - q.top)) if (x.top <= y + 1e-6) y = Math.max(y, x.top + x.h);
  assert.ok(y >= b - 1e-6, `bare from ${y} to ${b}`);
};
const uneven = (p: number) => 300 + (p * 137) % 700;

test("show: the point asked at the place asked, the view covered and what is next to it", async () => {
  const t = world({ h: uneven });
  assert.equal(await t.show(40, 200, 100), true);
  assert.equal(t.seen(40), 100 - 200);
  joined(t.strip(), t.pages);
  covered(t.strip(), t.w.y - H * AHEAD, t.w.y + H * (1 + AHEAD));
  assert.equal(t.s.reading(), t.s.at(H * READ_AT)!.page);
  assert.deepEqual(t.s.pages(), t.strip().map((x) => x.page));
  assert.equal(t.s.topOf(40), -100);
  assert.deepEqual(t.s.at(100), { page: 40, el: t.s.at(100)!.el, y: 200 });
  // the point found in the element made
  await t.show(60, (el) => el.page * 2, 50);
  assert.equal(t.seen(60), 50 - 120);
  // broken inputs: a page taken out of the strip, two the wrong way round
  const xs = t.strip(), k = xs.findIndex((x) => x.page === 60);
  assert.throws(() => joined(xs.toSpliced(k, 1), t.pages), /left out/);
  assert.throws(() => covered(xs.toSpliced(k, 1), t.w.y, t.w.y + H), /bare/);
  assert.throws(() => joined(xs.map((x, i) => (i === k ? { ...x, top: x.top + 1 } : x)), t.pages), /gap/);
});

test("scrolling on and back: pages follow each other with no gap, and those far away are dropped", async () => {
  const t = world({ h: uneven });
  await t.show(20, 0);
  const near = () => {
    joined(t.strip(), t.pages);
    covered(t.strip(), Math.max(t.strip()[0].top, t.w.y - H * AHEAD), t.w.y + H * (1 + AHEAD));
    for (const x of t.strip()) assert.ok(x.top + x.h >= t.w.y - H * KEEP && x.top <= t.w.y + H * (1 + KEEP), `page ${x.page} kept far away`);
  };
  for (let i = 0; i < 30; i++) { await t.scroll(t.w.y + 450); near(); }
  assert.ok(!t.s.pages().includes(20) && t.s.reading() > 35);
  assert.deepEqual(t.w.moved.slice(-2), [...new Set(t.w.moved)].slice(-2));
  const far = t.s.reading();
  for (let i = 0; i < 15; i++) { await t.scroll(t.w.y - 450); near(); }
  assert.ok(t.s.reading() < far);
  // broken input: the first page shown, still kept
  assert.throws(() => { t.w.put.set({ page: 1 }, -1e5); for (const x of t.strip()) assert.ok(x.top + x.h >= t.w.y - H * KEEP, "kept far away"); }, /kept far away/);
});

for (const [name, real] of [["higher", 900], ["lower", 300]] as const)
  test(`a page ${name} than guessed moves nothing that is read; at rest the places are made true, unseen`, async () => {
    const t = world({ h: (p) => (p < 48 ? real : p > 52 ? 1100 - real : 500) });
    await t.show(50, 100, 0);
    assert.equal(t.seen(50), -100);
    const writes = t.w.writes.length;
    // up into pages of another height than the guess
    let y = t.w.y;
    for (let i = 0; i < 8; i++) {
      // a page that stays made moves by the reader's own movement and no more
      const p = t.s.at(0)!.page, was = t.seen(p);
      await t.scroll(y -= 300);
      assert.equal(t.seen(p), was + 300, `page ${p} jumped`);
    }
    assert.equal(t.w.writes.length, writes, "the view was moved while scrolling");
    joined(t.strip(), t.pages);
    const at = t.s.at(0)!, seen = new Map(t.strip().map((x) => [x.page, t.seen(x.page)]));
    const off = () => t.strip()[0].top - t.place(t.strip()[0].page);
    assert.ok(Math.abs(off()) > 100, "nothing to put right");   // (broken input of the check below: not yet at rest)
    await t.fire();
    assert.equal(t.w.rested, 1);
    assert.ok(Math.abs(off()) < 1, `off by ${off()}`);
    joined(t.strip(), t.pages);
    const still = t.strip().filter((x) => seen.has(x.page));
    assert.ok(still.length > 2);
    for (const x of still) assert.equal(t.seen(x.page), seen.get(x.page), `page ${x.page} moved in view`);
    assert.deepEqual([t.s.at(0)!.page, t.s.at(0)!.y], [at.page, at.y]);
    assert.ok(t.w.height >= t.place(t.pages.at(-1)!));
  });

test("a jump past everything made lands on the page there", async () => {
  const t = world({ h: uneven });
  await t.show(1, 0);
  const far = t.place(70) + 10;
  await t.scroll(far);
  const at = t.s.at(0)!;
  assert.ok(Math.abs(at.page - 70) <= 2, `page ${at.page}`);
  assert.ok(!t.s.pages().includes(1));
  joined(t.strip(), t.pages);
  covered(t.strip(), t.w.y, t.w.y + H);
  // broken input: the pages made before the jump do not cover the view after it
  const u = world({ h: uneven });
  await u.show(1, 0);
  assert.throws(() => covered(u.strip(), far, far + H), /bare/);
});

test("the scrolling has rested only once the pages where the view stopped have arrived", async () => {
  /** Every page waited for given, until none is. */
  const giveAll = async (t: ReturnType<typeof world>) => { while (t.w.waiting.size) await t.give([...t.w.waiting.keys()][0]); };
  // thrown past everything made
  const t = world();
  await t.show(1, 0);
  for (let p = 40; p <= 80; p++) t.w.slow.add(p);
  await t.scroll(t.place(60));
  await t.fire();
  assert.equal(t.w.rested, 0, "told before the page there was made");
  await giveAll(t);
  assert.deepEqual([t.w.rested, t.s.reading()], [1, t.s.at(H * READ_AT)!.page]);
  assert.ok(Math.abs(t.s.reading() - 60) <= 1, `page ${t.s.reading()}`);
  // the next pages still being made
  const u = world();
  await u.show(1, 0);
  for (let p = u.s.pages().at(-1)! + 1; p <= 20; p++) u.w.slow.add(p);
  await u.scroll(900);
  await u.fire();
  assert.equal(u.w.rested, 0);
  // broken input: moved again before they came, so it is the later rest that tells, and once
  await u.scroll(1000);
  await giveAll(u);
  assert.equal(u.w.rested, 0);
  await u.fire();
  assert.equal(u.w.rested, 1);
});

test("while a finger is on the view its position is not written and nothing rests", async () => {
  const t = world({ h: (p) => (p < 48 ? 900 : 500) });
  await t.show(50, 0);
  t.w.held = true;
  const writes = t.w.writes.length;
  let y = t.w.y;
  for (let i = 0; i < 5; i++) await t.scroll(y -= 300);
  assert.equal(t.w.timers.size, 1, "one timer, the last");
  await t.fire();
  await t.fire();
  assert.deepEqual([t.w.writes.length, t.w.rested, t.w.timers.size], [writes, 0, 1]);
  // broken input: let go, and it is written
  t.w.held = false;
  await t.fire();
  assert.deepEqual([t.w.writes.length, t.w.rested, t.w.timers.size], [writes + 1, 1, 0]);
});

test("a page made after something else was asked for is not put in", async () => {
  const t = world();
  t.w.slow.add(3);
  const first = t.s.show(3, 0);
  assert.equal(await t.show(30, 0), true);
  await t.give(3);
  assert.equal(await first, false);
  assert.ok(!t.s.pages().includes(3) && t.seen(30) === 0);
  // one being made for the scrolling
  const next = t.s.pages().at(-1)! + 1;
  t.w.slow.add(next);
  await t.scroll(t.w.y + 600);
  assert.ok(t.w.waiting.has(next), `${next} is being made`);
  await t.show(80, 0);
  await t.give(next);
  assert.ok(!t.s.pages().includes(next));
  joined(t.strip(), t.pages);
  // and after clear(): nothing is left, and no timer
  t.w.slow.add(90);
  const gone = t.s.show(90, 0);
  t.s.clear();
  await t.give(90);
  assert.deepEqual([await gone, t.s.pages(), t.w.put.size, t.w.timers.size, t.s.reading()], [false, [], 0, 0, 0]);
  // broken input: with nothing asked for meanwhile it is put in
  t.w.slow.add(3);
  const alone = t.s.show(3, 0);
  await t.give(3);
  assert.ok(await alone && t.s.pages().includes(3));
});

test("the first and the last page; a page that cannot be made", async () => {
  const pages = [2, 3, 4, 5, 6, 7, 8, 9], t = world({ pages });
  await t.show(2, 0, 300);
  assert.deepEqual([t.w.y, t.seen(2), t.s.pages()[0]], [0, 0, 2]);
  await t.show(9, 0);
  joined(t.strip(), pages);
  assert.equal(t.s.pages().at(-1), 9);
  assert.equal(t.w.height, 8 * 500);
  await t.scroll(t.w.y + 100);
  assert.ok(t.w.asked.every((p) => pages.includes(p)), t.w.asked.join());
  t.s.clear();
  t.w.none.add(5);
  assert.equal(await t.show(5, 0), false);
  assert.deepEqual(t.s.pages(), []);
  // one beside that cannot be made ends the strip there, the other side is still made
  await t.show(4, 0);
  await t.scroll(t.w.y - 400);
  assert.ok(t.s.pages().includes(3) && !t.s.pages().includes(5), t.s.pages().join());
});

test("another element of the same height is put where the old one was", async () => {
  const t = world();
  await t.show(10, 0);
  const el = { page: 10 }, old = [...t.w.put].find(([e]) => e.page === 10)!;
  t.w.put.delete(old[0]);
  t.s.swap(10, el);
  assert.equal(t.w.put.get(el), old[1]);
  assert.equal(t.s.at(0)!.el, el);
  t.s.swap(99, { page: 99 });   // broken input: a page not made
  assert.ok(!t.s.pages().includes(99));
});

test("moved past everything made with a finger on it: the pages come to the view, which is not pulled back", async () => {
  const t = world();
  await t.show(20, 0);
  t.w.held = true;
  t.w.writes.length = 0;
  for (const p of t.pages.slice(60)) t.w.slow.add(p);
  await t.scroll(40000);
  const [page] = t.w.waiting.keys();
  t.w.y = 40300;   // (it moved on while the page was being made)
  for (const p of t.pages) t.w.slow.delete(p);
  await t.give(page);
  assert.deepEqual(t.w.writes, []);
  joined(t.strip(), t.pages);
  covered(t.strip(), 40300, 40300 + H);
  // broken input: a jump asked for writes it
  await t.show(5, 0);
  assert.ok(t.w.writes.length > 0);
});

test("a page still being made for the strip before a jump is not put among the pages jumped to", async () => {
  const t = world();
  await t.show(20, 0);
  t.w.slow.add(27).add(24).add(25);
  const jump = t.show(27, 0);
  await t.scroll(t.w.y + 600);   // (the strip before it goes on being scrolled: a page more is asked for)
  const asked = [...t.w.waiting.keys()].filter((p) => p !== 27);
  assert.ok(asked.length, "broken input: nothing was being made");
  await t.give(27);
  assert.equal(await jump, true);
  for (const p of asked) if (t.w.waiting.has(p)) await t.give(p);
  for (const p of [...t.w.waiting.keys()]) await t.give(p);
  joined(t.strip(), t.pages);
  assert.equal(t.seen(27), 0);
  // broken input: a page left out is seen
  assert.throws(() => joined(t.strip().filter((x) => x.page !== 28), t.pages));
});

test("a page that cannot be made does not keep the other side from being made, and is asked for again", async () => {
  const t = world();
  t.w.none.add(22);
  await t.show(20, 0);
  const got = t.strip();
  assert.ok(!got.some((x) => x.page === 22));
  covered(got, t.w.y - H * AHEAD, t.w.y);
  const n = t.w.asked.filter((p) => p === 22).length;
  t.w.none.clear();
  await t.scroll(t.w.y + 1);
  assert.ok(t.w.asked.filter((p) => p === 22).length > n);
  covered(t.strip(), t.w.y, t.w.y + H);
});
