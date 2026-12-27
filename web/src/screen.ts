/** Which layout a screen gets. A phone: the page to its edges, turned by a tap at either one; upright by its width, on
 *  its side by its height and its touch screen (a low window with a mouse is not one, nor a tablet whose keyboard is up:
 *  hence the width there too). Under the page or beside it, the margin is src/margin.ts's (`COLUMN`). index.html's media
 *  queries that name a phone's width are these two, word for word (test/screen.test.ts). */
export const PHONE = "(max-width: 719.98px), (max-width: 960px) and (max-height: 479.98px) and (pointer: coarse)";
export const WIDE = "(min-width: 960.02px), (min-width: 720px) and (min-height: 480px), (min-width: 720px) and (pointer: fine), (min-width: 720px) and (pointer: none)";

/** A fitted page narrower than `COMFORT_MIN` px opens at `COMFORT` (or the area's width) instead, where it may. */
const COMFORT_MIN = 560, COMFORT = 680;
/** The width a page opens at, before the reader sets one: the whole page (`w0`, as it fits an area `W` by `H`). A scrolled
 *  text needs none seen whole, and opens at the comfortable width; so does a page too small to read on a screen with no
 *  column beside it, an upright phone excepted. A gain of a few px is not worth a scroll. */
export function defaultWidth(w0: number, W: number, H: number, on: { scrolls: boolean; column: boolean; phone: boolean }): number {
  const wider = on.scrolls || !on.column && w0 < COMFORT_MIN && (!on.phone || W > H);
  const easy = wider ? Math.floor(Math.min(W, COMFORT)) : w0;
  return easy > w0 * 1.06 ? easy : w0;
}
