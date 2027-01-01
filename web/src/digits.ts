/** A number field in the interface's own digits (docs/render.md, "The reader's shell"). A `number` field shows Latin digits
 *  in every language, so where the interface writes others it is made a text field with a numeric keyboard: what it shows
 *  is in those digits, what the code reads from `value` is Latin, and either kind may be typed. Pure: the caller says how
 *  each is written. */
export function ownDigits(el: HTMLInputElement, shown: (v: string) => string, latin: (v: string) => string): void {
  el.type = "text";   // (`inputmode` keeps the keyboard numeric)
  const own = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(el), "value")!;
  const write = (v: string) => own.set!.call(el, shown(v)), read = (): string => latin(own.get!.call(el));
  Object.defineProperty(el, "value", { configurable: true, get: read, set: (v: string | number) => write(String(v)) });
  if (el.placeholder) el.placeholder = shown(el.placeholder);
  // done typing: whatever was typed is shown in the interface's digits
  for (const done of ["change", "blur"]) el.addEventListener(done, () => write(read()));
  // ↑ and ↓ step it, as a number field's do
  el.addEventListener("keydown", (e) => {
    const d = e.key === "ArrowUp" ? 1 : e.key === "ArrowDown" ? -1 : 0;
    if (!d) return;
    e.preventDefault();
    const n = read() ? Number(read()) + d : Number(el.min || 1);
    if (!Number.isInteger(n) || (el.min && n < Number(el.min)) || (el.max && n > Number(el.max))) return;
    write(String(n));
    for (const type of ["input", "change"]) el.dispatchEvent(new Event(type, { bubbles: true }));
  });
}
