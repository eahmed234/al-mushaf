/**
 * Continuous scrolling: the pages one under another in a box the browser scrolls, only those near the view made. It moves boxes and knows
 * nothing of what is in them: what a page is and how high, is the caller's (reader/scroll.ts).
 *
 * A page's height is known once it is made; before that it is guessed from the others. So that a wrong guess never moves what is
 * being read, a page is set against its neighbour on the screen and not at its place in the whole: the ones over it are hung from its top. What
 * that leaves between a page's place and where it should be is put right when the scrolling has stopped (`rest`), by moving
 * the pages and the view together, which is not seen. While a finger or its throw is moving the view, its position is never written: that would stop it.
 */

/** A page made: its element, and its height with the space after it, px. */
export interface Made<E> { el: E; h: number }
export interface ScrollerEnv<E> {
  /** The scrolled box: where it is, and how much it shows. */
  view: { scrollTop: number; readonly clientHeight: number };
  /** The pages there are, in order. */
  pages(): readonly number[];
  /** A page's height before any is known, px. */
  guess(): number;
  /** Make a page, or give the one already made where nothing of it changed. Null: it could not be. */
  make(page: number): Promise<Made<E> | null>;
  /** Put an element at `top` in the scrolled strip (also one that is there already). */
  put(el: E, top: number): void;
  /** Take a page away. */
  drop(page: number, el: E): void;
  /** The whole strip's height, px. */
  height(px: number): void;
  /** The page being read is another. */
  moved(page: number): void;
  /** The scrolling has stopped, and the pages where it stopped have arrived. */
  rested(): void;
  /** A finger is on the view. */
  held?(): boolean;
  timer?: (f: () => void, ms: number) => unknown;
  untimer?: (h: unknown) => void;
}
/** After so long with no movement the scrolling has stopped, ms. */
export const REST_MS = 160;
/** How far beyond the view pages are made, and how far they are kept, in views. */
export const AHEAD = 1.5, KEEP = 3;
/** The page being read is the one at this share of the view from its top. */
export const READ_AT = 0.12;

export function makeScroller<E>(env: ScrollerEnv<E>) {
  const timer = env.timer ?? ((f, ms) => setTimeout(f, ms));
  const untimer = env.untimer ?? ((h) => clearTimeout(h as number));
  const on = new Map<number, Made<E> & { top: number }>();
  const known = new Map<number, number>();
  let seq = 0, reading = 0, resting: unknown = null, rests = 0, busy = false;
  /** The making of pages under way while `busy`; it ends once they are in. */
  let job: Promise<void> = Promise.resolve();

  /** The height of a page not made: the mean of those that were. */
  const usual = () => { let s = 0; for (const h of known.values()) s += h; return known.size ? s / known.size : env.guess(); };
  /** Where each page should begin, and where the last one ends. */
  const places = (): { at: Map<number, number>; end: number } => {
    const u = usual(), at = new Map<number, number>();
    let y = 0;
    for (const p of env.pages()) { at.set(p, y); y += known.get(p) ?? u; }
    return { at, end: y };
  };
  /** The pages made, in order: they follow each other with none left out. */
  const list = () => [...on].sort(([a], [b]) => a - b).map(([page, m]) => ({ page, ...m }));
  const beside = (page: number, d: 1 | -1): number | undefined => { const ps = env.pages(), k = ps.indexOf(page); return k < 0 ? undefined : ps[k + d]; };
  const make = async (page: number) => { const m = await env.make(page); if (m) known.set(page, m.h); return m; };
  const fitHeight = () => { const all = list(), last = all[all.length - 1]; env.height(Math.ceil(Math.max(places().end, last ? last.top + last.h : 0))); };

  /** The page at `y` of the strip, of those made. */
  const pageAt = (y: number) => list().find((x) => y < x.top + x.h && y >= x.top);
  const read = () => {
    const all = list();
    if (!all.length) return;
    const y = env.view.scrollTop + env.view.clientHeight * READ_AT, got = pageAt(y) ?? (y < all[0].top ? all[0] : all[all.length - 1]);
    if (got.page !== reading) { reading = got.page; env.moved(reading); }
  };

  /** Pages made on both sides until the view and what is next to it are covered; those far from it taken away. */
  const extend = (): Promise<void> => (busy ? job : (job = fill()));
  const fill = async (): Promise<void> => {
    busy = true;
    const my = seq, failed = new Set<number>();   // (a page that could not be made: asked for again when the view next moves)
    try {
      for (;;) {
        if (my !== seq) return;
        const { scrollTop: y, clientHeight: H } = env.view, all = list(), first = all[0], last = all[all.length - 1];
        if (!first) return;
        // thrown or dragged past everything made: the page there, wherever it is
        if (y > last.top + last.h + H || y + H < first.top - H) { busy = false; await there(); return; }
        const near = (p: number | undefined) => (p !== undefined && failed.has(p) ? undefined : p);
        const down = last.top + last.h < y + H * (1 + AHEAD) ? near(beside(last.page, 1)) : undefined;
        const up = first.top > y - H * AHEAD ? near(beside(first.page, -1)) : undefined;
        // the side that is nearer to being seen first
        const below = down !== undefined && (up === undefined || last.top + last.h - (y + H) <= y - first.top);
        const page = below ? down : up;
        if (page === undefined) break;
        const m = await make(page);
        if (my !== seq) return;
        if (!m) { failed.add(page); continue; }
        const top = below ? last.top + last.h : first.top - m.h;
        on.set(page, { ...m, top });
        env.put(m.el, top);
        fitHeight();
      }
      const { scrollTop: y, clientHeight: H } = env.view;
      for (const x of list()) if (x.top + x.h < y - H * KEEP || x.top > y + H * (1 + KEEP)) { on.delete(x.page); env.drop(x.page, x.el); }
      read();
    } finally { if (my === seq) busy = false; }
  };
  /** The view is where no page is made: the page its place falls on, put where the view is, which is not written: it may be moving still. */
  const there = () => {
    const y = env.view.scrollTop, { at } = places(), ps = env.pages();
    let page = ps[0];
    for (const p of ps) { if (at.get(p)! > y) break; page = p; }
    return show(page, y - at.get(page)!, 0, y);
  };

  /** Show `page` with its point `y` (px from its top) `down` px under the view's top. All that will be in view is made
   *  first and put in at once, so nothing is seen to be missing. False: something else was asked for meanwhile, or the page could not be made.
   *  `stay`: the view's place in the strip, which is then left alone and the pages put to it. */
  async function show(page: number, y: number | ((el: E) => number), down = 0, stay?: number): Promise<boolean> {
    const my = ++seq;
    busy = false;
    const first = await make(page);
    if (my !== seq || !first) return false;
    const at = typeof y === "number" ? y : y(first.el), H = env.view.clientHeight, got = new Map<number, Made<E>>([[page, first]]);
    let top = down - at, end = top + first.h, a = page, b = page;
    for (let p = beside(b, 1); end < H && p !== undefined; p = beside(b, 1)) { const m = await make(p); if (my !== seq) return false; if (!m) break; got.set(p, m); end += m.h; b = p; }
    for (let p = beside(a, -1); top > 0 && p !== undefined; p = beside(a, -1)) { const m = await make(p); if (my !== seq) return false; if (!m) break; got.set(p, m); top -= m.h; a = p; }
    // (what was being made for the pages shown till now has no place among these)
    seq++;
    busy = false;
    const { at: where } = places();
    let t = where.get(a)!;
    if (stay !== undefined) { t = stay + down - at; for (const [p, m] of got) if (p < page) t -= m.h; }
    for (const [p, m] of on) if (got.get(p)?.el !== m.el) env.drop(p, m.el);
    on.clear();
    for (const [p, m] of [...got].sort(([x], [z]) => x - z)) { on.set(p, { ...m, top: t }); env.put(m.el, t); t += m.h; }
    fitHeight();
    if (stay === undefined) env.view.scrollTop = Math.max(0, on.get(page)!.top + at - down);
    reading = 0;
    read();
    void extend();
    return true;
  }

  /** Every page moved to its true place, and the view with them. */
  const settle = () => {
    const [first] = list();
    if (!first) return;
    const off = places().at.get(first.page)! - first.top;
    if (Math.abs(off) >= 1) {
      const y = env.view.scrollTop + off;
      for (const [p, m] of on) { on.set(p, { ...m, top: m.top + off }); env.put(m.el, m.top + off); }
      fitHeight();
      env.view.scrollTop = y;
    } else fitHeight();
  };
  const rest = () => {
    resting = null;
    if (env.held?.()) { resting = timer(rest, REST_MS); return; }
    settle();
    // the reader's place is read off the pages, so it is told once those here have been made; a later movement tells its own
    const mine = ++rests;
    void extend().then(() => { if (mine === rests && resting === null && on.size) env.rested(); });
  };

  return {
    show,
    /** The view moved (its scroll event). */
    scrolled(): void {
      if (!on.size) return;
      read();
      void extend();
      if (resting !== null) untimer(resting);
      resting = timer(rest, REST_MS);
    },
    /** What is at `y` px under the view's top: a page, and how far down it. */
    at(y: number): { page: number; el: E; y: number } | null {
      const q = env.view.scrollTop + y, all = list(), x = pageAt(q) ?? (all.length ? (q < all[0].top ? all[0] : all[all.length - 1]) : undefined);
      return x ? { page: x.page, el: x.el, y: q - x.top } : null;
    },
    /** Where a page made is, px under the view's top. */
    topOf: (page: number): number | null => { const x = on.get(page); return x ? x.top - env.view.scrollTop : null; },
    /** A page's element is another now, of the same height. */
    swap(page: number, el: E): void {
      const x = on.get(page);
      if (!x) return;
      on.set(page, { ...x, el });
      env.put(el, x.top);
    },
    reading: () => reading,
    pages: () => list().map((x) => x.page),
    /** The heights are not to be trusted any more (another size, another layout). */
    forget(): void { known.clear(); },
    /** Nothing is shown here any more. */
    clear(): void {
      seq++;
      rests++;
      busy = false;
      if (resting !== null) { untimer(resting); resting = null; }
      for (const [p, m] of on) env.drop(p, m.el);
      on.clear();
      known.clear();
      reading = 0;
    },
  };
}
export type Scroller<E> = ReturnType<typeof makeScroller<E>>;
