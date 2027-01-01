/** Which layout a screen gets. A phone: the page to its edges; upright by its width, on
 *  its side by its height and its touch screen (a low window with a mouse is not one, nor a tablet whose keyboard is up:
 *  hence the width there too). Under the page or beside it, the margin is src/margin.ts's (`COLUMN`). index.html's media
 *  queries that name a phone's width are these two, word for word (test/screen.test.ts). */
export const PHONE = "(max-width: 719.98px), (max-width: 960px) and (max-height: 479.98px) and (pointer: coarse)";
export const WIDE = "(min-width: 960.02px), (min-width: 720px) and (min-height: 480px), (min-width: 720px) and (pointer: fine), (min-width: 720px) and (pointer: none)";

/** A fitted page narrower than `COMFORT_MIN` px opens at `COMFORT` (or the area's width) instead, where it may. */
const COMFORT_MIN = 560, COMFORT = 680;
/** The width at which a page `pw` by `ph` lies whole in an area `W` by `H` with its border (`frame` px, both sides).
 *  `extraAt`: the height that what stands over and under it takes with the border, at a width (null: as it is now); it
 *  grows with the page, so the width is asked again, three times. Never under 120. */
export function fittedWidth(pw: number, ph: number, W: number, H: number, frame: number, extraAt: (w: number | null) => number): number {
  let w: number | null = null;
  for (let i = 0; i < 3; i++) w = Math.max(120, Math.floor(pw * Math.min((W - frame) / pw, (H - extraAt(w)) / ph) + frame));
  return w!;
}
/** The width a page opens at, before the reader sets one: the whole page (`w0`, as it fits an area `W` by `H`). A scrolled
 *  text needs none seen whole, and opens at the comfortable width; so does a page too small to read on an area wider than
 *  it is tall with no column beside it (a phone on its side, a low window). An upright screen, phone or not, opens on the
 *  whole page. A gain of a few px is not worth a scroll. */
export function defaultWidth(w0: number, W: number, H: number, on: { scrolls: boolean; column: boolean }): number {
  const wider = on.scrolls || !on.column && w0 < COMFORT_MIN && W > H;
  const easy = wider ? Math.floor(Math.min(W, COMFORT)) : w0;
  return easy > w0 * 1.06 ? easy : w0;
}
