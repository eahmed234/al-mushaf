/** The bar under the mark while the first page is on its way (index.html `#opening .bar`): how many of the opening's
 *  parts are in, of a fixed number, so that it only goes forward. */

/** The reader's code; the font; the site's own list and the index of the readings; the layout's files; the first page. */
export const OPENING_PARTS: readonly string[] = ["code", "font", "site", "layout", "page"];

/** A bar of `parts`, said to `show` as the share that is in: a part counts once, and what is no part of it not at all. */
export function openingBar(parts: readonly string[], show: (share: number) => void): (part?: string) => void {
  const done = new Set<string>();
  return (part) => {
    if (part !== undefined && parts.includes(part)) done.add(part);
    show(done.size / parts.length);
  };
}

/** The page's own: nothing of it shows without a script, and it goes with the opening. */
export const opened = openingBar(OPENING_PARTS, (share) => {
  const bar = globalThis.document?.querySelector<HTMLElement>("#opening .bar");
  if (!bar) return;
  bar.hidden = false;
  bar.style.setProperty("--share", String(share));
});
