/** The arithmetic of a finger on the reader (src/turner.ts turns the page, src/sheetdrag.ts drags a sheet away): where
 *  the page is under the finger, whether a release completes, and how long the rest of the way takes. A muṣḥaf opens
 *  right to left: a drag to the right (x > 0) brings the next page in from the left, so +1 is the next page. */

/** A flick, px per ms, and the part of the width (a page) or height (a sheet) past which a slow release completes. */
export const FLICK = 0.35, PAGE_PART = 0.3, SHEET_PART = 0.25;
/** A flick this short, px, is a tap that slid, and turns nothing. */
export const FLICK_MIN = 14;
/** The white between two pages while one slides, px. */
export const GAP = 16;

export type Turn = -1 | 0 | 1;
export const turnOf = (x: number): Turn => (x > 0 ? 1 : x < 0 ? -1 : 0);

/** Where the page is under a finger that has moved `dx`: with it, 1:1, up to the neighbour's own place; where there is no
 *  page that way (the first, the last) it gives way less and less. */
export function pageAt(dx: number, width: number, can: (d: Turn) => boolean): number {
  if (can(turnOf(dx))) return Math.min(width + GAP, Math.max(-width - GAP, dx));
  return turnOf(dx) * width * 0.35 * (1 - 1 / (Math.abs(dx) / Math.max(1, width) + 1));
}

/** On release: the turn to complete, or 0 to spring back. `x` the page's offset, `vx` the finger's speed (px per ms). A
 *  flick decides by its own direction, so a flick back returns a page dragged far; else the distance does. */
export function release(x: number, vx: number, width: number, can: (d: Turn) => boolean): Turn {
  const d = turnOf(x);
  if (!d || !can(d)) return 0;
  if (Math.abs(vx) >= FLICK) return turnOf(vx) === d && Math.abs(x) >= FLICK_MIN ? d : 0;
  return Math.abs(x) > PAGE_PART * width ? d : 0;
}

/** The finger's speed at `now`, from its samples [ms, px], over the last 100 ms; 0 where it came to rest before. */
export function speed(samples: readonly (readonly [number, number])[], now: number): number {
  const last = samples[samples.length - 1];
  if (!last || now - last[0] > 80) return 0;
  const first = samples.find(([t]) => now - t <= 100) ?? last;
  // (a single sample in the window: measured from the one before it)
  const from = first === last ? samples[samples.length - 2] : first;
  return from && last[0] > from[0] ? (last[1] - from[1]) / (last[0] - from[0]) : 0;
}

/** The settle after a release, ms: 180 to 260, by the distance left. */
export const settleMs = (left: number, width: number) => Math.round(180 + 80 * Math.min(1, Math.abs(left) / Math.max(1, width)));

/** A sheet dragged `dy` px towards its own edge (down for a bottom sheet) and let go at `vy` px per ms that way: does it
 *  close? A flick decides by its direction, else a quarter of its height does. */
export function sheetCloses(dy: number, height: number, vy: number): boolean {
  if (dy <= 0) return false;
  if (Math.abs(vy) >= FLICK) return vy > 0;
  return dy > SHEET_PART * height;
}
