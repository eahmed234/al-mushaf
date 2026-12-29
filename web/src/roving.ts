/** A row of toggles as one Tab stop (`role="toolbar"`: the segmented choices): Tab goes to the one pressed, the arrows,
 *  Home and End go among them without pressing, and Space or Enter presses as on any button. */

type Item = Pick<HTMLButtonElement, "hidden" | "disabled" | "getAttribute" | "tabIndex">;
const can = (b: Item) => !b.hidden && !b.disabled;

/** The one of a row its Tab stop is on: the one pressed, else the first that can be (-1: none can). */
export function restAt(items: readonly Item[]): number {
  const on = items.findIndex((b) => can(b) && b.getAttribute("aria-pressed") === "true");
  return on >= 0 ? on : items.findIndex(can);
}
export function rove(items: readonly Item[]): void {
  const at = restAt(items);
  items.forEach((b, i) => { const to = i === at ? 0 : -1; if (b.tabIndex !== to) b.tabIndex = to; });
}
/** The one a key goes to from `i`, round the row, past those that cannot be; null: not a key of the row. `rtl`: the row
 *  runs right to left. */
export function stepTo(items: readonly Item[], i: number, key: string, rtl: boolean): number | null {
  const all = items.map((_, j) => j).filter((j) => can(items[j])), k = all.indexOf(i), n = all.length;
  const d = key === "ArrowDown" ? 1 : key === "ArrowUp" ? -1 : key === "ArrowRight" ? (rtl ? -1 : 1) : key === "ArrowLeft" ? (rtl ? 1 : -1) : 0;
  if (k < 0) return null;
  if (key === "Home") return all[0];
  if (key === "End") return all[n - 1];
  return d ? all[(k + d + n) % n] : null;
}

/** Every `role="toolbar"` of the document, those made later too: its Tab stop kept on the one pressed, and its keys. */
export function wireToolbars(doc: Document): void {
  const buttons = (group: Element) => [...group.querySelectorAll("button")];
  const all = () => doc.querySelectorAll("[role=toolbar]").forEach((g) => rove(buttons(g)));
  new MutationObserver(all).observe(doc.body, { subtree: true, childList: true, attributes: true, attributeFilter: ["aria-pressed", "hidden", "disabled"] });
  all();
  doc.addEventListener("keydown", (e) => {
    const at = e.target as Element, group = at.closest?.("[role=toolbar]");
    if (!group || e.ctrlKey || e.metaKey || e.altKey) return;
    const items = buttons(group), to = stepTo(items, items.indexOf(at as HTMLButtonElement), e.key, getComputedStyle(group).direction === "rtl");
    if (to === null) return;
    e.preventDefault();
    e.stopPropagation();   // (never a turn of the page)
    items.forEach((b, i) => { b.tabIndex = i === to ? 0 : -1; });
    items[to].focus();
  });
}
